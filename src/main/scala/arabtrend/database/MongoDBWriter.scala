package arabtrend.database

import org.apache.spark.sql.{DataFrame, SparkSession}
import arabtrend.analytics.SparkSQLAnalytics

object MongoDBWriter {

  val mongoUri: String =
    sys.env.getOrElse(
      "MONGO_URI",
      "mongodb://127.0.0.1:27018"
    )

  // Write a DataFrame to MongoDB
  def writeToMongo(
                    df: DataFrame,
                    collection: String,
                    database: String
                  ): Unit = {

    df.write
      .format("mongodb")
      .mode("overwrite")
      .option("connection.uri", mongoUri)
      .option("database", database)
      .option("collection", collection)
      .save()

    println(s"MONGO_WRITE_OK: $database.$collection")
  }

  // Read a collection from MongoDB
  def readFromMongo(
                     spark: SparkSession,
                     collection: String,
                     database: String
                   ): DataFrame = {

    spark.read
      .format("mongodb")
      .option("connection.uri", mongoUri)
      .option("database", database)
      .option("collection", collection)
      .load()
  }

  // Save all batch analytics results
  def saveAnalytics(
                     spark: SparkSession,
                     database: String
                   ): Unit = {

    writeToMongo(
      SparkSQLAnalytics.summary(spark),
      "batch_summary",
      database
    )

    writeToMongo(
      SparkSQLAnalytics.hashtagStatistics(spark),
      "batch_hashtag_counts",
      database
    )

    writeToMongo(
      SparkSQLAnalytics.topHashtags(spark),
      "batch_top_hashtags",
      database
    )

    writeToMongo(
      SparkSQLAnalytics.hashtagPercentage(spark),
      "batch_hashtag_percentages",
      database
    )

    writeToMongo(
      SparkSQLAnalytics.hashtagRanking(spark),
      "batch_hashtag_ranking",
      database
    )
  }

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-MongoDBWriter")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    try {

      val inputPath = args.headOption.getOrElse(
        "data/processed/wasm_replay_json"
      )

      val database = args.lift(1).getOrElse(
        "arabtrend"
      )

      println(s"INPUT_PATH: $inputPath")
      println(s"DATABASE: $database")

      // Read real WASM dataset
      val df = spark.read.json(inputPath).cache()

      try {

        val totalPosts = df.count()

        require(totalPosts > 0, "Input dataset is empty")

        println("===== REAL DATASET LOADED =====")
        println(s"TOTAL_POSTS: $totalPosts")

        // Register Spark SQL views
        SparkSQLAnalytics.registerViews(df)

        // Save analytics results
        saveAnalytics(spark, database)

        // Verify stored summary
        println("===== MONGODB SUMMARY =====")

        readFromMongo(
          spark,
          "batch_summary",
          database
        ).show(false)

        // Verify stored hashtags
        println("===== MONGODB TOP HASHTAGS =====")

        readFromMongo(
          spark,
          "batch_top_hashtags",
          database
        ).orderBy(
          org.apache.spark.sql.functions.desc("post_count"),
          org.apache.spark.sql.functions.asc("hashtag")
        ).show(false)

        println("===== MONGODB INTEGRATION SUCCESS =====")

      } finally {
        df.unpersist()
      }

    } finally {
      spark.stop()
    }
  }
}