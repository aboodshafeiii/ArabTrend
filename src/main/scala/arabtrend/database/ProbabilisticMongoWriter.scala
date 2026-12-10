package arabtrend.database

import org.apache.spark.sql.DataFrame
import org.apache.spark.sql.functions._

object ProbabilisticMongoWriter {

  private val mongoUri = sys.env.getOrElse(
    "MONGO_URI",
    "mongodb://127.0.0.1:27018"
  )

  // Generic upsert method
  private def upsert(
                      df: DataFrame,
                      collection: String,
                      idFields: String,
                      database: String
                    ): Unit = {

    df.write
      .format("mongodb")
      .mode("append")
      .option("connection.uri", mongoUri)
      .option("database", database)
      .option("collection", collection)
      .option("operationType", "replace")
      .option("idFieldList", idFields)
      .option("upsertDocument", "true")
      .save()
  }

  // Validate required columns
  private def validateColumns(
                               df: DataFrame,
                               required: Seq[String]
                             ): Unit = {

    val missing = required.filterNot(
      df.columns.contains
    )

    require(
      missing.isEmpty,
      s"Missing columns: ${missing.mkString(", ")}"
    )
  }

  // ==========================================
  // Count-Min Sketch
  // ==========================================

  def writeCMSResults(
                       batchDF: DataFrame,
                       batchId: Long,
                       database: String = "arabtrend"
                     ): Unit = {

    val required = Seq(
      "hashtag",
      "window_start",
      "window_end",
      "exact_count",
      "estimated_count"
    )

    validateColumns(batchDF, required)

    if (batchDF.isEmpty) {

      println(s"EMPTY_CMS_BATCH: $batchId")

      return
    }

    val prepared = batchDF.select(
      col("hashtag").cast("string"),
      col("window_start").cast("timestamp"),
      col("window_end").cast("timestamp"),
      col("exact_count").cast("long"),
      col("estimated_count").cast("long")
    ).withColumn(
      "updated_at",
      current_timestamp()
    )

    upsert(
      prepared,
      "streaming_cms",
      "hashtag,window_start,window_end",
      database
    )

    println(
      s"CMS_MONGO_WRITE_OK batch=$batchId"
    )
  }

  // ==========================================
  // HyperLogLog
  // ==========================================

  def writeHLLResults(
                       batchDF: DataFrame,
                       batchId: Long,
                       database: String = "arabtrend"
                     ): Unit = {

    val required = Seq(
      "window_start",
      "window_end",
      "exact_distinct",
      "estimated_distinct"
    )

    validateColumns(batchDF, required)

    if (batchDF.isEmpty) {

      println(s"EMPTY_HLL_BATCH: $batchId")

      return
    }

    val prepared = batchDF.select(
      col("window_start").cast("timestamp"),
      col("window_end").cast("timestamp"),
      col("exact_distinct").cast("long"),
      col("estimated_distinct").cast("long")
    ).withColumn(
      "updated_at",
      current_timestamp()
    )

    upsert(
      prepared,
      "streaming_hll",
      "window_start,window_end",
      database
    )

    println(
      s"HLL_MONGO_WRITE_OK batch=$batchId"
    )
  }
}