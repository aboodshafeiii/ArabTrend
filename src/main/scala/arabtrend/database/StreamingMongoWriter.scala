package arabtrend.database

import org.apache.spark.sql.DataFrame
import org.apache.spark.sql.functions._

object StreamingMongoWriter {

  private val mongoUri =
    sys.env.getOrElse(
      "MONGO_URI",
      "mongodb://127.0.0.1:27018"
    )

  def prepareHashtagCounts(batchDF: DataFrame): DataFrame = {

    val columns = batchDF.columns.toSet

    require(
      Set("hashtag", "count").subsetOf(columns),
      "Missing hashtag or count columns"
    )

    val normalizedDF =
      if (
        columns.contains("window_start") &&
          columns.contains("window_end")
      ) {

        batchDF.select(
          col("hashtag"),
          col("window_start"),
          col("window_end"),
          col("count")
        )

      } else if (columns.contains("window")) {

        batchDF.select(
          col("hashtag"),
          col("window.start").as("window_start"),
          col("window.end").as("window_end"),
          col("count")
        )

      } else {

        throw new IllegalArgumentException(
          "Missing window columns"
        )
      }

    normalizedDF.select(
      col("hashtag").cast("string"),
      col("window_start").cast("timestamp"),
      col("window_end").cast("timestamp"),
      col("count").cast("long")
    ).withColumn(
      "updated_at",
      current_timestamp()
    )
  }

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
      .option("collection", "streaming_hashtag_counts")
      .option("operationType", "replace")
      .option(
        "idFieldList",
        "hashtag,window_start,window_end"
      )
      .option("upsertDocument", "true")
      .save()

    println(
      s"STREAMING_MONGO_WRITE_OK batch=$batchId database=$database"
    )
  }
}