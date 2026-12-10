package arabtrend.database

import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._

object ProbabilisticMongoTest {

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-ProbabilisticMongoTest")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .config("spark.sql.session.timeZone", "UTC")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    import spark.implicits._

    val database = "arabtrend_writer_test"

    try {

      // ==========================================
      // CMS Test Data
      // ==========================================

      val cmsDF = Seq(

        ("فلسطين",
          "2026-12-10 10:00:00",
          "2026-12-10 10:05:00",
          150L, 153L),

        ("التكنولوجيا",
          "2026-12-10 10:00:00",
          "2026-12-10 10:05:00",
          90L, 92L),

        ("الرياضة",
          "2026-12-10 10:00:00",
          "2026-12-10 10:05:00",
          50L, 50L)

      ).toDF(
        "hashtag",
        "window_start",
        "window_end",
        "exact_count",
        "estimated_count"
      ).withColumn(
        "window_start",
        to_timestamp(col("window_start"))
      ).withColumn(
        "window_end",
        to_timestamp(col("window_end"))
      )

      // ==========================================
      // HLL Test Data
      // ==========================================

      val hllDF = Seq(

        ("2026-12-10 10:00:00",
          "2026-12-10 10:05:00",
          290L, 287L)

      ).toDF(
        "window_start",
        "window_end",
        "exact_distinct",
        "estimated_distinct"
      ).withColumn(
        "window_start",
        to_timestamp(col("window_start"))
      ).withColumn(
        "window_end",
        to_timestamp(col("window_end"))
      )

      // ==========================================
      // First Write
      // ==========================================

      println("===== FIRST WRITE =====")

      ProbabilisticMongoWriter.writeCMSResults(
        cmsDF,
        1L,
        database
      )

      ProbabilisticMongoWriter.writeHLLResults(
        hllDF,
        1L,
        database
      )

      // ==========================================
      // Update Existing Results
      // ==========================================

      val updatedCMS = cmsDF
        .filter(col("hashtag") === "فلسطين")
        .withColumn("exact_count", lit(200L))
        .withColumn("estimated_count", lit(204L))

      val updatedHLL = hllDF
        .withColumn("exact_distinct", lit(340L))
        .withColumn("estimated_distinct", lit(337L))

      println("===== SECOND WRITE =====")

      ProbabilisticMongoWriter.writeCMSResults(
        updatedCMS,
        2L,
        database
      )

      ProbabilisticMongoWriter.writeHLLResults(
        updatedHLL,
        2L,
        database
      )

      // ==========================================
      // Read Results
      // ==========================================

      val cmsResults = MongoDBWriter.readFromMongo(
        spark,
        "streaming_cms",
        database
      ).cache()

      val hllResults = MongoDBWriter.readFromMongo(
        spark,
        "streaming_hll",
        database
      ).cache()

      try {

        println("===== CMS RESULTS =====")

        cmsResults.show(false)

        println("===== HLL RESULTS =====")

        hllResults.show(false)

        // Verify no duplicate documents

        require(
          cmsResults.count() == 3,
          "CMS duplicate documents detected"
        )

        require(
          hllResults.count() == 1,
          "HLL duplicate documents detected"
        )

        // Verify updated CMS values

        val cmsRow = cmsResults
          .filter(col("hashtag") === "فلسطين")
          .select("exact_count", "estimated_count")
          .first()

        require(
          cmsRow.getLong(0) == 200L &&
            cmsRow.getLong(1) == 204L,
          "CMS update failed"
        )

        // Verify updated HLL values

        val hllRow = hllResults
          .select(
            "exact_distinct",
            "estimated_distinct"
          )
          .first()

        require(
          hllRow.getLong(0) == 340L &&
            hllRow.getLong(1) == 337L,
          "HLL update failed"
        )

        println("CMS_UPSERT_TEST_PASSED")

        println("HLL_UPSERT_TEST_PASSED")

        println(
          "===== PROBABILISTIC MONGODB TEST SUCCESS ====="
        )

      } finally {

        cmsResults.unpersist()

        hllResults.unpersist()
      }

    } finally {

      spark.stop()
    }
  }
}