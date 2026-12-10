package arabtrend.ml

import arabtrend.preprocessing.ArabicCleaner
import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.functions._

/** Read real ArSAS text and keep three sentiment classes. */
object SentimentDataPreparation {
  def load(spark: SparkSession, input: String): DataFrame = {
    val raw = spark.read.parquet(input)
    val required = Seq("Tweet_text", "Sentiment_label")
    val missing = required.filterNot(raw.columns.contains)
    require(missing.isEmpty, s"ArSAS columns missing: ${missing.mkString(", ")}")

    raw.select(ArabicCleaner.clean(col("Tweet_text")).as("text"),
      lower(trim(col("Sentiment_label").cast("string"))).as("sentiment_label"))
      .filter(length(col("text")) > 0 &&
        col("sentiment_label").isin("positive", "negative", "neutral"))
      .groupBy("text").agg(min("sentiment_label").as("sentiment_label")) // One stable label per text.
  }

  def split(data: DataFrame): (DataFrame, DataFrame) = {
    // Stable split by text, so later evaluation uses the same holdout.
    val keyed = data.withColumn("split_bucket", pmod(xxhash64(col("text")), lit(100)))
    (keyed.filter(col("split_bucket") < 80).drop("split_bucket"),
      keyed.filter(col("split_bucket") >= 80).drop("split_bucket"))
  }
}
