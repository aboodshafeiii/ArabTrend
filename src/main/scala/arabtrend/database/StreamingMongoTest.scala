package arabtrend.database

import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._

object StreamingMongoTest {

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-StreamingMongoTest")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .config("spark.sql.session.timeZone", "UTC")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    import spark.implicits._

    val database = "arabtrend_writer_test"

    try {

      // First micro-batch
      val batch1 = Seq(
        ("فلسطين", "2026-12-10 10:00:00",
          "2026-12-10 10:05:00", 100L),

        ("التكنولوجيا", "2026-12-10 10:00:00",
          "2026-12-10 10:05:00", 70L),

        ("الرياضة", "2026-12-10 10:00:00",
          "2026-12-10 10:05:00", 50L)

      ).toDF(
        "hashtag",
        "start_time",
        "end_time",
        "count"
      ).select(
        col("hashtag"),

        struct(
          to_timestamp(col("start_time")).as("start"),
          to_timestamp(col("end_time")).as("end")
        ).as("window"),

        col("count")
      )

      println("===== FIRST MICRO-BATCH =====")

      StreamingMongoWriter.writeHashtagCounts(
        batch1,
        1L,
        database
      )

      // Second micro-batch
      val batch2 = Seq(
        ("فلسطين", "2026-12-10 10:00:00",
          "2026-12-10 10:05:00", 150L),

        ("التكنولوجيا", "2026-12-10 10:00:00",
          "2026-12-10 10:05:00", 90L),

        ("فلسطين", "2026-12-10 10:05:00",
          "2026-12-10 10:10:00", 40L)

      ).toDF(
        "hashtag",
        "start_time",
        "end_time",
        "count"
      ).select(
        col("hashtag"),

        struct(
          to_timestamp(col("start_time")).as("start"),
          to_timestamp(col("end_time")).as("end")
        ).as("window"),

        col("count")
      )

      println("===== SECOND MICRO-BATCH =====")

      StreamingMongoWriter.writeHashtagCounts(
        batch2,
        2L,
        database
      )

      // Read final results from MongoDB
      val results = MongoDBWriter.readFromMongo(
        spark,
        "streaming_hashtag_counts",
        database
      ).cache()

      try {

        println("===== FINAL MONGODB RESULTS =====")

        results.orderBy(
          col("window_start"),
          col("count").desc
        ).show(false)

        val totalDocuments = results.count()

        println(s"TOTAL_DOCUMENTS: $totalDocuments")

        require(
          totalDocuments == 4,
          s"Expected 4 documents, found $totalDocuments"
        )

        val updatedCount = results.filter(
          col("hashtag") === "فلسطين" &&
            col("window_start") ===
              to_timestamp(lit("2026-12-10 10:00:00"))
        ).select("count").first().getLong(0)

        require(
          updatedCount == 150L,
          s"Expected count 150, found $updatedCount"
        )

        println("UPSERT_TEST_PASSED")

        println("===== STREAMING MONGODB TEST SUCCESS =====")

      } finally {
        results.unpersist()
      }

    } finally {
      spark.stop()
    }
  }
}