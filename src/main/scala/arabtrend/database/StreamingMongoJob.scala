package arabtrend.database

import arabtrend.probabilistic.WindowedSketches
import arabtrend.streaming.{
  KafkaStreamReader,
  SparkSessionConfig,
  StreamingJob
}

object StreamingMongoJob {

  def main(args: Array[String]): Unit = {

    val withSketches = args.lift(2).contains("sketches")
    val database =
      args.headOption.getOrElse("arabtrend")

    val checkpoint =
      args.lift(1).getOrElse(
        if (withSketches) "checkpoints/streaming-sketches-v1" else "checkpoints/streaming-mongodb-v1"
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

      val query = if (withSketches) {
        val settings = WindowedSketches.settingsFromEnvironment
        WindowedSketches.ensureMongoKeys(database)
        WindowedSketches.start(WindowedSketches.exactEntities(messages), checkpoint) { (batchDF, batchId) =>
          WindowedSketches.writeMongo(batchDF, batchId, database, settings)
        }
      } else {
        val counts = StreamingJob.results(messages)
        println("===== STREAMING OUTPUT SCHEMA =====")
        counts.printSchema()
        StreamingJob.startWithSink(counts, checkpoint) { (batchDF, batchId) =>
          StreamingMongoWriter.writeHashtagCounts(batchDF, batchId, database)
        }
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
