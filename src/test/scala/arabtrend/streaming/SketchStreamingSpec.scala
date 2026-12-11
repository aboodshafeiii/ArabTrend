package arabtrend.streaming

import java.nio.charset.StandardCharsets.UTF_8
import java.nio.file.Files
import java.time.Instant

import arabtrend.probabilistic.{CountMinSketch, HyperLogLog, SparkSketches, WindowedSketches}
import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.streaming.StreamingQueryException
import org.scalatest.BeforeAndAfterAll
import org.scalatest.funsuite.AnyFunSuite

import scala.collection.mutable.ArrayBuffer

class SketchStreamingSpec extends AnyFunSuite with BeforeAndAfterAll {
  private var session: SparkSession = _

  override def beforeAll(): Unit = {
    SparkSuiteLock.semaphore.acquire()
    try {
      session = SparkSession.builder().master("local[2]").appName("SketchStreamingSpec")
        .config("spark.driver.bindAddress", "127.0.0.1").config("spark.driver.host", "127.0.0.1")
        .config("spark.ui.enabled", "false").config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "2").getOrCreate()
      session.sparkContext.setLogLevel("ERROR")
    } catch {
      case error: Throwable =>
        SparkSuiteLock.semaphore.release()
        throw error
    }
  }

  override def afterAll(): Unit =
    if (session != null) {
      try session.stop()
      finally SparkSuiteLock.semaphore.release()
    }

  test("partitioned Spark sketches match exact results for known inputs and handle empty data") {
    val spark = session
    import spark.implicits._
    val values = Seq("a", "a", "a", "b", "b", "c").toDS().repartition(4)
    val cmsConfig = CountMinSketch.Config()
    val hllConfig = HyperLogLog.Config()
    val exact = values.groupBy("value").count().as[(String, Long)].collect().toMap
    val cms = SparkSketches.frequencies(values, cmsConfig)
    exact.foreach { case (tag, count) => assert(cms.estimate(tag) == count) }
    assert(SparkSketches.cardinality(values, hllConfig).estimate == values.distinct().count())
    assert(SparkSketches.frequencies(values.limit(0), cmsConfig).totalWeight == 0L)
    assert(SparkSketches.cardinality(values.limit(0), hllConfig).estimate == 0L)
  }

  test("finalized windows match parser semantics, survive restart and exclude expired input") {
    val spark = session
    import spark.implicits._
    val root = Files.createTempDirectory("arabtrend-sketch-stream-")
    val source = Files.createDirectory(root.resolve("input"))
    val checkpoint = root.resolve("checkpoint").toString
    val observed = ArrayBuffer.empty[WindowedSketches.Comparison]
    val failedPayload = ArrayBuffer.empty[(Long, Seq[WindowedSketches.Comparison])]
    val replayedPayload = ArrayBuffer.empty[(Long, Seq[WindowedSketches.Comparison])]
    val settings = WindowedSketches.Settings(cmsRowsPerWindow = 2)
    def post(id: String, time: String, tags: String): String =
      s"""{"post_id":"$id","text":"#ignored","hashtags":$tags,"event_time":"2026-12-06T${time}Z","timestamp_source":"simulated","source_dataset":"WASM"}"""
    def write(name: String, lines: String*): Unit =
      Files.write(source.resolve(name), lines.mkString("", "\n", "\n").getBytes(UTF_8))
    def start(failOnWrite: Boolean = false) = {
      val messages = spark.readStream.text(source.toString)
      WindowedSketches.start(WindowedSketches.exactEntities(messages), checkpoint) {
        (batch: DataFrame, batchId: Long) =>
          val results = WindowedSketches.compare(batch, settings)
            .as[WindowedSketches.Comparison].orderBy("window_start").collect().toVector
          if (results.nonEmpty && failOnWrite) {
            failedPayload.synchronized { failedPayload += ((batchId, results)) }
            throw new IllegalStateException("simulated sink failure")
          }
          if (results.nonEmpty) replayedPayload.synchronized { replayedPayload += ((batchId, results)) }
          observed.synchronized { observed ++= results }
      }
    }

    write("first.json", post("1", "18:01:00", """["a","a","b"]"""),
      post("1", "18:02:00", """["a"]"""), "invalid")
    val first = start()
    try first.processAllAvailable() finally first.stop()
    assert(observed.synchronized { observed.isEmpty })

    val second = start(failOnWrite = true)
    try {
      write("early.json", post("2", "18:04:59", """["a","c"]"""),
        post("3", "18:05:00", """["a"]"""))
      second.processAllAvailable()
      write("advance.json", post("4", "18:30:00", """["a"]"""))
      val failure = intercept[StreamingQueryException](second.processAllAvailable())
      assert(failure.getMessage.contains("simulated sink failure"))
    } finally second.stop()

    val recovered = start()
    try {
      recovered.processAllAvailable()
      assert(failedPayload.synchronized { failedPayload.size } == 1)
      assert(replayedPayload.synchronized { replayedPayload.toVector } ==
        failedPayload.synchronized { failedPayload.toVector })
      val window = observed.synchronized {
        observed.filter(_.window_start.toInstant == Instant.parse("2026-12-06T18:00:00Z")).toList
      }
      assert(window.size == 1)
      assert(window.head.window_end.toInstant == Instant.parse("2026-12-06T18:05:00Z"))
      assert(window.head.exact_distinct == 2 && window.head.estimated_distinct == 2)
      assert(window.head.hashtags.size == 2 && window.head.hashtags.head.hashtag == "a")
      assert(window.head.hashtags.head.exact_count == 3 && window.head.hashtags.head.estimated_count == 3)
      write("expired.json", post("5", "18:03:00", """["a"]"""))
      recovered.processAllAvailable()
      assert(recovered.recentProgress.exists(_.stateOperators.exists(_.numRowsDroppedByWatermark > 0)))
      assert(observed.synchronized {
        observed.count(_.window_start.toInstant == Instant.parse("2026-12-06T18:00:00Z")) == 1
      })
    } finally recovered.stop()
  }
}
