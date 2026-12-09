package arabtrend.streaming

import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.streaming.StreamingQuery

object StreamingJob {
  /** Public integration points: retain post_id and event_ts for the sketch owner. */
  def parsedPosts(messages: DataFrame): DataFrame = EventParser.parse(messages)
  def hashtagEvents(posts: DataFrame): DataFrame = EventParser.hashtagEvents(posts)
  def results(messages: DataFrame): DataFrame =
    WindowAggregations.aggregate(hashtagEvents(parsedPosts(messages)))

  /** Update batches contain replacement counts, not count deltas.
    * A database sink must upsert by (hashtag, window_start, window_end).
    * Replayed batches must be safe to write again after checkpoint recovery.
    */
  def startWithSink(counts: DataFrame, checkpoint: String)
                   (sink: (DataFrame, Long) => Unit): StreamingQuery = {
    require(checkpoint.trim.nonEmpty, "A durable, unique checkpoint directory is required")
    counts.writeStream.outputMode("update")
      .option("checkpointLocation", checkpoint).foreachBatch(sink).start()
  }

  def startConsole(counts: DataFrame, checkpoint: String): StreamingQuery = {
    require(checkpoint.trim.nonEmpty, "A checkpoint directory is required")
    counts.writeStream.format("console").outputMode("update")
      .option("truncate", "false").option("checkpointLocation", checkpoint).start()
  }

  def main(args: Array[String]): Unit = {
    val spark: SparkSession = SparkSessionConfig.create()
    val checkpoint = sys.env.getOrElse("STREAMING_CHECKPOINT", "checkpoints/rahaf-streaming-v1")
    try {
      val query = startConsole(results(KafkaStreamReader.read(spark)), checkpoint)
      sys.addShutdownHook { query.stop(); spark.stop() }
      query.awaitTermination()
    } finally spark.stop()
  }
}
