package arabtrend.analytics

import org.apache.spark.sql.{DataFrame, SparkSession}

object SentimentAnalytics {

  def registerViews(df: DataFrame): Unit = {
    df.createOrReplaceTempView("sentiment_posts")

    df.sparkSession.sql("""
      CREATE OR REPLACE TEMP VIEW sentiment_hashtags AS
      SELECT
        post_id,
        EXPLODE(hashtags) AS hashtag,
        sentiment,
        sentiment_score
      FROM sentiment_posts
    """)
  }

  // 1. Sentiment distribution
  def sentimentDistribution(spark: SparkSession): DataFrame = {
    spark.sql("""
      SELECT
        sentiment,
        COUNT(DISTINCT post_id) AS post_count
      FROM sentiment_posts
      GROUP BY sentiment
      ORDER BY post_count DESC
    """)
  }

  // 2. Sentiment percentages
  def sentimentPercentages(spark: SparkSession): DataFrame = {
    spark.sql("""
      WITH sentiment_counts AS (
        SELECT
          sentiment,
          COUNT(DISTINCT post_id) AS post_count
        FROM sentiment_posts
        GROUP BY sentiment
      ),
      total AS (
        SELECT COUNT(DISTINCT post_id) AS total_posts
        FROM sentiment_posts
      )
      SELECT
        sentiment,
        post_count,
        ROUND(
          post_count * 100.0 / total_posts, 2
        ) AS percentage
      FROM sentiment_counts
      CROSS JOIN total
      ORDER BY post_count DESC
    """)
  }

  // 3. Sentiment per hashtag
  def sentimentPerHashtag(spark: SparkSession): DataFrame = {
    spark.sql("""
      SELECT
        hashtag,
        sentiment,
        COUNT(DISTINCT post_id) AS post_count
      FROM sentiment_hashtags
      GROUP BY hashtag, sentiment
      ORDER BY hashtag, post_count DESC
    """)
  }

  // 4. Average prediction confidence
  def averageConfidence(spark: SparkSession): DataFrame = {
    spark.sql("""
      SELECT
        sentiment,
        ROUND(AVG(sentiment_score), 4)
          AS average_confidence
      FROM sentiment_posts
      GROUP BY sentiment
      ORDER BY average_confidence DESC
    """)
  }

  // 5. Sentiment summary
  def sentimentSummary(spark: SparkSession): DataFrame = {
    spark.sql("""
      SELECT
        COUNT(DISTINCT post_id) AS total_posts,

        COUNT(DISTINCT CASE
          WHEN sentiment = 'positive'
          THEN post_id END) AS positive_posts,

        COUNT(DISTINCT CASE
          WHEN sentiment = 'negative'
          THEN post_id END) AS negative_posts,

        COUNT(DISTINCT CASE
          WHEN sentiment = 'neutral'
          THEN post_id END) AS neutral_posts,

        ROUND(AVG(sentiment_score), 4)
          AS average_confidence

      FROM sentiment_posts
    """)
  }

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-SentimentAnalytics")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    try {

      val inputPath = args.headOption.getOrElse(
        "data/processed/wasm_with_sentiment"
      )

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

        registerViews(df)

        println("===== SENTIMENT SUMMARY =====")
        sentimentSummary(spark).show(false)

        println("===== SENTIMENT DISTRIBUTION =====")
        sentimentDistribution(spark).show(false)

        println("===== SENTIMENT PERCENTAGES =====")
        sentimentPercentages(spark).show(false)

        println("===== SENTIMENT PER HASHTAG =====")
        sentimentPerHashtag(spark).show(20, false)

        println("===== AVERAGE CONFIDENCE =====")
        averageConfidence(spark).show(false)

        println("===== SENTIMENT ANALYTICS SUCCESS =====")

      } finally {
        df.unpersist()
      }

    } finally {
      spark.stop()
    }
  }
}