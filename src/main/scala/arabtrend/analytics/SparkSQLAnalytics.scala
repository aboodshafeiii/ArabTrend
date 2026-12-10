
package arabtrend.analytics

import org.apache.spark.sql.{DataFrame, SparkSession}

object SparkSQLAnalytics {

  // Register temporary SQL views
  def registerViews(df: DataFrame): Unit = {

    df.createOrReplaceTempView("posts")

    df.sparkSession.sql("""
      CREATE OR REPLACE TEMP VIEW post_hashtags AS
      SELECT
        post_id,
        EXPLODE(hashtags) AS hashtag
      FROM posts
    """)
  }

  // General dataset statistics
  def summary(spark: SparkSession): DataFrame = {

    spark.sql("""
      SELECT
        COUNT(*) AS total_posts,
        COUNT(DISTINCT post_id) AS unique_posts
      FROM posts
    """)
  }

  // Count posts for each hashtag
  def hashtagStatistics(spark: SparkSession): DataFrame = {

    spark.sql("""
      SELECT
        hashtag,
        COUNT(DISTINCT post_id) AS post_count
      FROM post_hashtags
      GROUP BY hashtag
      ORDER BY post_count DESC, hashtag ASC
    """)
  }

  // Top 10 hashtags
  def topHashtags(spark: SparkSession): DataFrame = {

    spark.sql("""
      SELECT
        hashtag,
        COUNT(DISTINCT post_id) AS post_count
      FROM post_hashtags
      GROUP BY hashtag
      ORDER BY post_count DESC, hashtag ASC
      LIMIT 10
    """)
  }

  // Percentage of posts containing each hashtag
  def hashtagPercentage(spark: SparkSession): DataFrame = {

    spark.sql("""
      WITH hashtag_counts AS (
        SELECT
          hashtag,
          COUNT(DISTINCT post_id) AS post_count
        FROM post_hashtags
        GROUP BY hashtag
      ),
      totals AS (
        SELECT COUNT(DISTINCT post_id) AS total
        FROM posts
      )
      SELECT
        hashtag,
        post_count,
        ROUND(post_count * 100.0 / total, 2) AS percentage
      FROM hashtag_counts
      CROSS JOIN totals
      ORDER BY post_count DESC, hashtag ASC
    """)
  }

  // Rank hashtags by popularity
  def hashtagRanking(spark: SparkSession): DataFrame = {

    spark.sql("""
      WITH counts AS (
        SELECT
          hashtag,
          COUNT(DISTINCT post_id) AS post_count
        FROM post_hashtags
        GROUP BY hashtag
      )
      SELECT
        hashtag,
        post_count,
        DENSE_RANK() OVER (
          ORDER BY post_count DESC
        ) AS hashtag_rank
      FROM counts
      ORDER BY hashtag_rank ASC, hashtag ASC
    """)
  }

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-SparkSQLAnalytics")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    import spark.implicits._

    try {

      val df = if (args.nonEmpty) {
        spark.read.json(args(0))
      } else {

        Seq(
          ("1", "Post about Palestine",
            Seq("Palestine"), "simulated", "WASM"),

          ("2", "Post about technology",
            Seq("Technology"), "simulated", "WASM"),

          ("3", "Another Palestine post",
            Seq("Palestine"), "simulated", "WASM"),

          ("4", "Post about football",
            Seq("Football"), "simulated", "WASM"),

          ("5", "Technology news",
            Seq("Technology"), "simulated", "WASM"),

          ("6", "Palestine news",
            Seq("Palestine"), "simulated", "WASM")

        ).toDF(
          "post_id",
          "text",
          "hashtags",
          "timestamp_source",
          "source_dataset"
        )
      }

      registerViews(df)

      println("===== DATASET SUMMARY =====")
      summary(spark).show(false)

      println("===== HASHTAG STATISTICS =====")
      hashtagStatistics(spark).show(false)

      println("===== TOP 10 HASHTAGS =====")
      topHashtags(spark).show(false)

      println("===== HASHTAG PERCENTAGE =====")
      hashtagPercentage(spark).show(false)

      println("===== HASHTAG RANKING =====")
      hashtagRanking(spark).show(false)

    } finally {
      spark.stop()
    }
  }
}
