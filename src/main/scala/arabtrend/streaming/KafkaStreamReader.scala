package arabtrend.streaming

import org.apache.spark.sql.{DataFrame, SparkSession}

object KafkaStreamReader {
  def read(spark: SparkSession,
           brokers: String = sys.env.getOrElse("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"),
           topic: String = sys.env.getOrElse("KAFKA_TOPIC", "arabtrend-posts")): DataFrame = {
    require(brokers.trim.nonEmpty && topic.trim.nonEmpty, "Kafka brokers and topic must be nonempty")
    spark.readStream.format("kafka")
      .option("kafka.bootstrap.servers", brokers)
      .option("subscribe", topic)
      .option("startingOffsets", "earliest")
      .option("failOnDataLoss", "true")
      .load()
  }
}
