package arabtrend.streaming

import org.apache.spark.sql.SparkSession
import org.scalatest.BeforeAndAfterAll
import org.scalatest.funsuite.AnyFunSuite

private[streaming] object SparkSuiteLock {
  val semaphore = new java.util.concurrent.Semaphore(1)
}

class StreamingSpec extends AnyFunSuite with BeforeAndAfterAll {
  private var session: SparkSession = _
  private var ownsSparkLock = false
  override def beforeAll(): Unit = {
    SparkSuiteLock.semaphore.acquire()
    ownsSparkLock = true
    session = SparkSession.builder().master("local[2]").appName("StreamingSpec")
      .config("spark.driver.bindAddress", "127.0.0.1").config("spark.driver.host", "127.0.0.1")
      .config("spark.ui.enabled", "false").config("spark.sql.session.timeZone", "UTC")
      .config("spark.sql.shuffle.partitions", "2").getOrCreate()
    session.sparkContext.setLogLevel("ERROR")
  }
  override def afterAll(): Unit = {
    try { if (session != null) session.stop() }
    finally { if (ownsSparkLock) SparkSuiteLock.semaphore.release() }
  }

  private def post(id: String, time: String = "2026-12-06T18:01:00Z",
                   labels: String = "[\"غزة\",\"غزة\",null,\"\"]"): String =
    s"""{"post_id":"$id","text":"نص #extra","hashtags":$labels,"event_time":"$time","timestamp_source":"simulated","source_dataset":"WASM"}"""

  test("parse contract fields, reject invalid messages, count each supplied label once") {
    val spark = session
    import spark.implicits._
    val messages = Seq(post("1"), "not-json", post(""), post("2", "bad-time"),
      post("3").replace("WASM", "other"), post("4", labels = "null")) .toDF("value")
    val posts = EventParser.parse(messages)
    assert(posts.count() == 1)
    assert(posts.select("post_id").as[String].head() == "1")
    assert(EventParser.hashtagEvents(posts).select("hashtag").as[String].collect().toSeq == Seq("غزة"))
    assert(posts.select("event_ts").head().getTimestamp(0).toInstant.toString == "2026-12-06T18:01:00Z")
  }

  test("static aggregation has downstream schema and correct five minute boundaries") {
    val spark = session
    import spark.implicits._
    val counts = StreamingJob.results(Seq(post("1"), post("2", "2026-12-06T18:04:59Z"),
      post("3", "2026-12-06T18:05:00Z")).toDF("value")).orderBy("window_start")
    assert(counts.columns.toSeq == Seq("hashtag", "count", "window_start", "window_end"))
    val rows = counts.collect()
    assert(rows.map(_.getLong(1)).toSeq == Seq(2L, 1L))
    assert(rows(0).getTimestamp(2).toInstant.toString == "2026-12-06T18:00:00Z")
    assert(rows(0).getTimestamp(3).toInstant.toString == "2026-12-06T18:05:00Z")
  }
}
