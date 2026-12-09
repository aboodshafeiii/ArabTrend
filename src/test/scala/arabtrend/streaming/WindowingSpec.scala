package arabtrend.streaming

import java.nio.file.Files
import scala.collection.mutable.ArrayBuffer
import org.apache.spark.sql.{DataFrame, SQLContext, SparkSession}
import org.apache.spark.sql.execution.streaming.MemoryStream
import org.scalatest.BeforeAndAfterAll
import org.scalatest.funsuite.AnyFunSuite

class WindowingSpec extends AnyFunSuite with BeforeAndAfterAll {
  private var session: SparkSession = _
  private var ownsSparkLock = false
  override def beforeAll(): Unit = {
    SparkSuiteLock.semaphore.acquire()
    ownsSparkLock = true
    session = SparkSession.builder().master("local[2]").appName("WindowingSpec")
      .config("spark.driver.bindAddress", "127.0.0.1").config("spark.driver.host", "127.0.0.1")
      .config("spark.ui.enabled", "false").config("spark.sql.session.timeZone", "UTC")
      .config("spark.sql.shuffle.partitions", "2").getOrCreate()
    session.sparkContext.setLogLevel("ERROR")
  }
  override def afterAll(): Unit = {
    try { if (session != null) session.stop() }
    finally { if (ownsSparkLock) SparkSuiteLock.semaphore.release() }
  }
  private def post(id: String, time: String): String =
    s"""{"post_id":"$id","text":"test","hashtags":["tag"],"event_time":"2026-12-06T${time}Z","timestamp_source":"simulated","source_dataset":"WASM"}"""

  test("accept late events within watermark, discard old events after watermark advances") {
    val spark = session
    import spark.implicits._
    implicit val sqlContext: SQLContext = spark.sqlContext
    val input = MemoryStream[String]
    val batches = ArrayBuffer.empty[(Long, Long)]
    val checkpoint = Files.createTempDirectory("arabtrend-watermark-").toString
    val query = StreamingJob.startWithSink(StreamingJob.results(input.toDF().toDF("value")), checkpoint) {
      (batch: DataFrame, _: Long) =>
        val rows = batch.collect()
        batches.synchronized {
          rows.foreach(row => batches += ((row.getAs[java.sql.Timestamp]("window_start").getTime,
            row.getAs[Long]("count"))))
        }
    }
    try {
      input.addData(post("1", "18:01:00")); query.processAllAvailable()
      input.addData(post("2", "18:08:00")); query.processAllAvailable()
      input.addData(post("3", "18:02:00")); query.processAllAvailable()
      val firstWindow = java.time.Instant.parse("2026-12-06T18:00:00Z").toEpochMilli
      assert(batches.synchronized { batches.filter(_._1 == firstWindow).last._2 } == 2L)
      input.addData(post("4", "18:30:00")); query.processAllAvailable()
      val before = batches.synchronized { batches.count(_._1 == firstWindow) }
      input.addData(post("5", "18:03:00")); query.processAllAvailable()
      assert(batches.synchronized { batches.count(_._1 == firstWindow) } == before)
      assert(query.recentProgress.exists(_.stateOperators.exists(_.numRowsDroppedByWatermark > 0)))
    } finally query.stop()
  }

  test("checkpoint restores file source progress and accumulated counts") {
    val root = Files.createTempDirectory("arabtrend-recovery-")
    val source = Files.createDirectory(root.resolve("input"))
    val checkpoint = root.resolve("checkpoint").toString
    val observed = ArrayBuffer.empty[Long]
    def write(name: String, value: String): Unit =
      Files.write(source.resolve(name), (value + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8))
    def start() = {
      val messages = session.readStream.text(source.toString).toDF("value")
      StreamingJob.startWithSink(StreamingJob.results(messages), checkpoint) {
        (batch: DataFrame, _: Long) =>
          val counts = batch.select("count").collect().map(_.getLong(0))
          observed.synchronized { observed ++= counts }
      }
    }
    write("first.json", post("1", "18:01:00"))
    val first = start()
    try first.processAllAvailable() finally first.stop()
    assert(observed.synchronized { observed.last } == 1L)
    write("second.json", post("2", "18:02:00"))
    val second = start()
    try second.processAllAvailable() finally second.stop()
    assert(observed.synchronized { observed.last } == 2L)
  }
}
