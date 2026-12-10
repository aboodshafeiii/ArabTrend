package arabtrend.database

import org.apache.spark.sql.DataFrame
import org.apache.spark.sql.functions._

object StreamingMongoWriter {

  private val mongoUri = sys.env.getOrElse(
    "MONGO_URI",
    "mongodb://127.0.0.1:27018"
  )

  // Convert Spark window structure to separate fields
  def prepareHashtagCounts(
                            batchDF: DataFrame
                          ): DataFrame = {

    batchDF.select(
      col("hashtag"),
      col("window.start").as("window_start"),
      col("window.end").as("window_end"),
      col("count").cast("long")
    ).withColumn(
      "updated_at",
      current_timestamp()
    )
  }

  // Write or update hashtag counts in MongoDB
  def writeHashtagCounts(
                          batchDF: DataFrame,
                          batchId: Long,
                          database: String = "arabtrend"
                        ): Unit = {

    if (batchDF.isEmpty) {

      println(s"EMPTY_BATCH: $batchId")

      return
    }

    val prepared = prepareHashtagCounts(batchDF)

    prepared.write
      .format("mongodb")
      .mode("append")
      .option("connection.uri", mongoUri)
      .option("database", database)
      .option(
        "collection",
        "streaming_hashtag_counts"
      )
      .option("operationType", "replace")
      .option(
        "idFieldList",
        "hashtag,window_start,window_end"
      )
      .option("upsertDocument", "true")
      .save()

    println(
      s"STREAMING_MONGO_WRITE_OK batch=$batchId"
    )
  }
}