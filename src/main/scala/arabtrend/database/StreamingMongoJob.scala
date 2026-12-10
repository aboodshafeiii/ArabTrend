package arabtrend.database

import arabtrend.streaming.{
  KafkaStreamReader,
  SparkSessionConfig,
  StreamingJob
}

object StreamingMongoJob {

  def main(args: Array[String]): Unit = {

    val database =
      args.headOption.getOrElse("arabtrend")

    val checkpoint =
      args.lift(1).getOrElse(
        "checkpoints/streaming-mongodb-v1"
      )

    val spark = SparkSessionConfig.create(
      "ArabTrend-Streaming-MongoDB"
    )

    try {

      println("===== STREAMING MONGODB JOB =====")
      println(s"DATABASE: $database")
      println(s"CHECKPOINT: $checkpoint")

      // Read Kafka messages using Rahaf's reader
      val messages = KafkaStreamReader.read(spark)

      // Parse and aggregate using Rahaf's pipeline
      val counts = StreamingJob.results(messages)

      println("===== STREAMING OUTPUT SCHEMA =====")
      counts.printSchema()

      // Connect Rahaf's streaming pipeline
      // to Shuroq's MongoDB writer
      val query = StreamingJob.startWithSink(
        counts,
        checkpoint
      ) { (batchDF, batchId) =>

        StreamingMongoWriter.writeHashtagCounts(
          batchDF,
          batchId,
          database
        )
      }

      println("===== STREAMING QUERY STARTED =====")
      println(s"QUERY_ID: ${query.id}")

      sys.addShutdownHook {
        query.stop()
        spark.stop()
      }

      query.awaitTermination()

    } finally {

      spark.stop()
    }
  }
}