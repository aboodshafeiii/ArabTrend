package arabtrend.ml

import org.apache.spark.sql.SparkSession
import org.scalatest.funsuite.AnyFunSuite

/** Check the feature steps and stable train/test split. */
class SentimentSpec extends AnyFunSuite {
  test("feature pipeline has four stages") {
    assert(SentimentFeatures.pipeline().getStages.length == 4)
  }

  test("split keeps each text on one side") {
    val spark = SparkSession.builder().appName("SentimentSpec")
      .master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    try {
      import spark.implicits._
      val data = (1 to 100).map(x => (s"نص مختلف $x", "positive"))
        .toDF("text", "sentiment_label")
      val (train, test) = SentimentDataPreparation.split(data)
      val a = train.select("text").as[String].collect().toSet
      val b = test.select("text").as[String].collect().toSet
      assert(a.intersect(b).isEmpty)
      assert(a.size + b.size == 100)
    } finally spark.stop()
  }
}
