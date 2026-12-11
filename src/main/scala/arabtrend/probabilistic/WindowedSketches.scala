package arabtrend.probabilistic

import java.sql.Timestamp

import arabtrend.database.{ProbabilisticMongoWriter, StreamingMongoWriter}
import arabtrend.streaming.{StreamingJob, WindowAggregations}
import com.mongodb.client.MongoClients
import com.mongodb.client.model.{IndexOptions, Indexes}
import org.apache.spark.sql.DataFrame
import org.apache.spark.sql.functions._
import org.apache.spark.sql.streaming.StreamingQuery

import scala.collection.mutable

object WindowedSketches {
  final case class Settings(cms: CountMinSketch.Config = CountMinSketch.Config(),
                            hll: HyperLogLog.Config = HyperLogLog.Config(),
                            cmsRowsPerWindow: Int = 20) {
    require(cmsRowsPerWindow > 0 && cmsRowsPerWindow <= 1000,
      "CMS comparison rows per window must be in [1, 1000]")
  }

  def settingsFromEnvironment: Settings = Settings(
    CountMinSketch.Config(
      sys.env.getOrElse("CMS_EPSILON", "0.01").toDouble,
      sys.env.getOrElse("CMS_DELTA", "0.001").toDouble),
    HyperLogLog.Config(sys.env.getOrElse("HLL_PRECISION", "12").toInt),
    sys.env.getOrElse("CMS_ROWS_PER_WINDOW", "20").toInt)

  final case class Bounds(window_start: Timestamp, window_end: Timestamp)
  final case class Entity(window_start: Timestamp, window_end: Timestamp,
                          is_hashtag: Boolean, entity: String, count: Long)
  final case class HashtagComparison(hashtag: String, exact_count: Long, estimated_count: Long)
  final case class Comparison(window_start: Timestamp, window_end: Timestamp,
                              hashtags: Seq[HashtagComparison],
                              exact_distinct: Long, estimated_distinct: Long)

  /** Spark emits one exact row per entity after closing its event-time window. */
  def exactEntities(messages: DataFrame): DataFrame = {
    val tags = StreamingJob.hashtagEvents(StreamingJob.parsedPosts(messages))
    tags.select(col("event_ts"), explode(array(
      struct(lit(true).as("is_hashtag"), col("hashtag").as("entity")),
      struct(lit(false).as("is_hashtag"), col("post_id").as("entity"))
    )).as("key"))
      .withWatermark("event_ts", WindowAggregations.WatermarkDelay)
      .groupBy(window(col("event_ts"), WindowAggregations.WindowDuration),
        col("key.is_hashtag"), col("key.entity"))
      .count()
      .select(col("window.start").as("window_start"), col("window.end").as("window_end"),
        col("is_hashtag"), col("entity"), col("count"))
  }

  private final class WindowSketch(settings: Settings) extends Serializable {
    private val cms = new CountMinSketch(settings.cms)
    private val hll = new HyperLogLog(settings.hll)
    private var distinctPosts = 0L
    private val top = mutable.TreeSet.empty[(Long, String)]

    private def keepCandidate(count: Long, hashtag: String): Unit = {
      top.add((count, hashtag))
      if (top.size > settings.cmsRowsPerWindow) top.remove(top.head)
    }

    def add(row: Entity): WindowSketch = {
      if (row.is_hashtag) {
        cms.add(row.entity, row.count)
        keepCandidate(row.count, row.entity)
      } else {
        hll.add(row.entity)
        distinctPosts += 1L
      }
      this
    }

    def merge(other: WindowSketch): WindowSketch = {
      cms.merge(other.cms)
      hll.merge(other.hll)
      distinctPosts += other.distinctPosts
      other.top.foreach { case (count, hashtag) => keepCandidate(count, hashtag) }
      this
    }

    def result(window: Bounds): Comparison =
      Comparison(window.window_start, window.window_end,
        top.toSeq.reverse.map { case (count, hashtag) =>
          HashtagComparison(hashtag, count, cms.estimate(hashtag))
        }, distinctPosts, hll.estimate)
  }

  def compare(finalized: DataFrame, settings: Settings): DataFrame = {
    val spark = finalized.sparkSession
    import spark.implicits._
    finalized.as[Entity].rdd
      .keyBy(row => Bounds(row.window_start, row.window_end))
      .combineByKey[WindowSketch](
        (row: Entity) => new WindowSketch(settings).add(row),
        (sketch: WindowSketch, row: Entity) => sketch.add(row),
        (left: WindowSketch, right: WindowSketch) => left.merge(right))
      .map { case (bounds, sketch) => sketch.result(bounds) }
      .toDF()
  }

  def start(entities: DataFrame, checkpoint: String)
           (sink: (DataFrame, Long) => Unit): StreamingQuery = {
    require(checkpoint.trim.nonEmpty, "A dedicated checkpoint directory is required")
    entities.writeStream.outputMode("append")
      .option("checkpointLocation", checkpoint).foreachBatch(sink).start()
  }

  def ensureMongoKeys(database: String): Unit = {
    val uri = sys.env.getOrElse("MONGO_URI", "mongodb://127.0.0.1:27018")
    val client = MongoClients.create(uri)
    try {
      val db = client.getDatabase(database)
      val unique = new IndexOptions().unique(true)
      val hashtagWindow = Indexes.ascending("hashtag", "window_start", "window_end")
      db.getCollection("streaming_hashtag_counts").createIndex(hashtagWindow, unique)
      db.getCollection("streaming_cms").createIndex(hashtagWindow, unique)
      db.getCollection("streaming_hll")
        .createIndex(Indexes.ascending("window_start", "window_end"), unique)
    } finally client.close()
  }

  def writeMongo(finalized: DataFrame, batchId: Long, database: String, settings: Settings): Unit = {
    val cached = finalized.persist()
    try {
      // Drain even empty batches and materialize every state-store partition once.
      if (cached.count() > 0L) {
        StreamingMongoWriter.writeHashtagCounts(
          cached.filter(col("is_hashtag"))
            .select(col("entity").as("hashtag"), col("count"), col("window_start"), col("window_end")),
          batchId, database)
        val comparisons = compare(cached, settings).persist()
        try {
          ProbabilisticMongoWriter.writeCMSResults(comparisons
            .select(col("window_start"), col("window_end"), explode(col("hashtags")).as("tag"))
            .select("window_start", "window_end", "tag.*"), batchId, database)
          ProbabilisticMongoWriter.writeHLLResults(
            comparisons.select("window_start", "window_end", "exact_distinct", "estimated_distinct"),
            batchId, database)
        } finally comparisons.unpersist()
      }
    } finally cached.unpersist()
  }
}
