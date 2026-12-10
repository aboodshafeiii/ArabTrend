package arabtrend.preprocessing

import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._
import org.scalatest.funsuite.AnyFunSuite

/** Check WASM field names and simple Arabic cleaning. */
class PreprocessingSpec extends AnyFunSuite {
  test("clean Arabic text and labeled hashtag") {
    val spark = SparkSession.builder().appName("PreprocessingSpec")
      .master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    try {
      import spark.implicits._
      val raw = Seq(("1", "أهلا https://example.com بالعالم", "#فلسطين"))
        .toDF("tweet_id", "Tweet", "Hashtag")
      val rows = DataPreparation.prepare(raw).collect()
      assert(rows.length == 1)
      assert(rows.head.getAs[String]("post_id") == "1")
      assert(rows.head.getAs[String]("text") == "أهلا بالعالم")
      assert(rows.head.getAs[Seq[String]]("hashtags") == Seq("فلسطين"))
    } finally spark.stop()
  }
}
