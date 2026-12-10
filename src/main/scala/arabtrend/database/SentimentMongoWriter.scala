package arabtrend.database

import arabtrend.analytics.SentimentAnalytics
import org.apache.spark.sql.SparkSession

object SentimentMongoWriter {

  def saveSentimentAnalytics(
                              spark: SparkSession,
                              database: String
                            ): Unit = {

    MongoDBWriter.writeToMongo(
      SentimentAnalytics.sentimentSummary(spark),
      "sentiment_summary",
      database
    )

    MongoDBWriter.writeToMongo(
      SentimentAnalytics.sentimentDistribution(spark),
      "sentiment_distribution",
      database
    )

    MongoDBWriter.writeToMongo(
      SentimentAnalytics.sentimentPercentages(spark),
      "sentiment_percentages",
      database
    )

    MongoDBWriter.writeToMongo(
      SentimentAnalytics.sentimentPerHashtag(spark),
      "sentiment_per_hashtag",
      database
    )

    MongoDBWriter.writeToMongo(
      SentimentAnalytics.averageConfidence(spark),
      "sentiment_confidence",
      database
    )
  }

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-SentimentMongoWriter")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    try {

      val inputPath = args.headOption.getOrElse(
        "data/processed/wasm_with_sentiment"
      )

      val database = args.lift(1).getOrElse("arabtrend")

      println(s"INPUT_PATH: $inputPath")
      println(s"DATABASE: $database")

      val df = spark.read.json(inputPath).cache()

      try {

        val required = Seq(
          "post_id",
          "hashtags",
          "sentiment",
          "sentiment_score"
        )

        require(
          required.forall(df.columns.contains),
          "Invalid sentiment dataset schema"
        )

        val totalPosts = df.count()

        require(totalPosts > 0, "Dataset is empty")

        println(s"TOTAL_POSTS: $totalPosts")

        SentimentAnalytics.registerViews(df)

        saveSentimentAnalytics(spark, database)

        println("===== MONGODB SENTIMENT SUMMARY =====")

        MongoDBWriter.readFromMongo(
          spark,
          "sentiment_summary",
          database
        ).show(false)

        println("===== MONGODB SENTIMENT PERCENTAGES =====")

        MongoDBWriter.readFromMongo(
          spark,
          "sentiment_percentages",
          database
        ).show(false)

        println("===== SENTIMENT MONGODB SUCCESS =====")

      } finally {
        df.unpersist()
      }

    } finally {
      spark.stop()
    }
  }
}