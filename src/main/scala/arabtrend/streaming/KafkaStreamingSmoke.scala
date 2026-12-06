package arabtrend.streaming

import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._
import org.apache.spark.sql.types._

/** Working Kafka->Spark Structured Streaming example; not the complete project pipeline. */
object KafkaStreamingSmoke {
  def main(args: Array[String]): Unit = {
    val brokers = sys.env.getOrElse("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
    val topic = sys.env.getOrElse("KAFKA_TOPIC", "arabtrend-posts")
    val spark = SparkSession.builder()
      .appName("ArabTrend-Kafka-Streaming-Smoke")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .config("spark.sql.shuffle.partitions", "2")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    val schema = new StructType()
      .add("post_id", StringType)
      .add("text", StringType)
      .add("hashtags", ArrayType(StringType))
      .add("event_time", StringType)
      .add("timestamp_source", StringType)
      .add("source_dataset", StringType)

    val kafka = spark.readStream.format("kafka")
      .option("kafka.bootstrap.servers", brokers)
      .option("subscribe", topic)
      .option("startingOffsets", "earliest")
      .load()

    val posts = kafka.select(from_json(col("value").cast("string"), schema).as("post"))
      .select("post.*")
      .filter(col("post_id").isNotNull)
      .withColumn("event_ts", to_timestamp(col("event_time")))
      .filter(col("event_ts").isNotNull)

    val hashtagEvents = posts
      .withColumn("hashtag", explode(array_distinct(col("hashtags"))))
    val counts = hashtagEvents
      .withWatermark("event_ts", "10 minutes")
      .groupBy(window(col("event_ts"), "5 minutes"), col("hashtag"))
      .count()

    val query = counts.writeStream
      .format("console")
      .outputMode("update")
      .option("truncate", "false")
      .option("checkpointLocation", "checkpoints/kafka-smoke")
      .start()
    sys.addShutdownHook { query.stop(); spark.stop() }
    query.awaitTermination()
  }
}
