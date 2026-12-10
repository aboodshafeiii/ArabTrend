package arabtrend.preprocessing

import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.functions._

/** Convert real WASM columns to the agreed Kafka fields. */
object DataPreparation {
  def loadWasm(spark: SparkSession, root: String): DataFrame = {
    val raw = spark.read.parquet(s"$root/train.parquet", s"$root/test.parquet")
    val required = Seq("tweet_id", "Tweet", "Hashtag")
    val missing = required.filterNot(raw.columns.contains)
    require(missing.isEmpty, s"WASM columns missing: ${missing.mkString(", ")}")
    raw
  }

  def prepare(raw: DataFrame): DataFrame = {
    val cleaned = raw.select(
      trim(col("tweet_id").cast("string")).as("post_id"),
      ArabicCleaner.clean(col("Tweet")).as("text"),
      HashtagExtractor.labeledHashtag(col("Hashtag")).as("hashtag")
    ).filter(
      col("post_id").isNotNull && length(col("post_id")) > 0 &&
      length(col("text")) > 0 && length(col("hashtag")) > 0
    ).dropDuplicates("post_id", "hashtag")

    // Use one stable text per ID if duplicated rows have different text.
    cleaned.groupBy("post_id")
      .agg(min("text").as("text"),
        HashtagExtractor.labelsForPost(col("hashtag")).as("hashtags"))
      .withColumn("timestamp_source", lit("simulated"))
      .withColumn("source_dataset", lit("WASM"))
      .select("post_id", "text", "hashtags", "timestamp_source", "source_dataset")
  }
}
