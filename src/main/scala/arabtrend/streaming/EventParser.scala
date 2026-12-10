package arabtrend.streaming

import org.apache.spark.sql.DataFrame
import org.apache.spark.sql.functions._
import org.apache.spark.sql.types._

object EventParser {
  val schema: StructType = new StructType()
    .add("post_id", StringType).add("text", StringType)
    .add("hashtags", ArrayType(StringType))
    .add("event_time", StringType).add("timestamp_source", StringType)
    .add("source_dataset", StringType)

  /** Accept Kafka's value column (binary or string). Invalid records are excluded. */
  def parse(messages: DataFrame): DataFrame = messages
    .select(from_json(col("value").cast("string"), schema).as("post"))
    .select("post.*")
    .withColumn("event_ts", to_timestamp(col("event_time")))
    .filter(col("post_id").isNotNull && length(trim(col("post_id"))) > 0)
    .filter(col("text").isNotNull && col("event_ts").isNotNull)
    .filter(col("timestamp_source") === "simulated" && col("source_dataset") === "WASM")
    .filter(col("hashtags").isNotNull && size(col("hashtags")) > 0)

  /** One occurrence per annotated hashtag per input post; never extract labels from text. */
  def hashtagEvents(posts: DataFrame): DataFrame = posts
    .withColumn("hashtag", explode(array_distinct(col("hashtags"))))
    .filter(col("hashtag").isNotNull && length(trim(col("hashtag"))) > 0)
}
