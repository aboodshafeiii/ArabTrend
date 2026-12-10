
package arabtrend.analytics

import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.functions._

object BatchAnalytics {

  // Calculate total number of posts
  def totalPosts(df: DataFrame): Long = {
    df.count()
  }

  // Calculate number of unique posts
  def uniquePosts(df: DataFrame): Long = {
    df.select("post_id").distinct().count()
  }

  // Calculate hashtag frequencies
  def hashtagCounts(df: DataFrame): DataFrame = {
    df.select(
        col("post_id"),
        explode(col("hashtags")).as("hashtag")
      )
      .groupBy("hashtag")
      .agg(countDistinct("post_id").as("post_count"))
      .orderBy(desc("post_count"), asc("hashtag"))
  }

  // Get top N hashtags
  def topHashtags(df: DataFrame, n: Int = 10): DataFrame = {
    hashtagCounts(df).limit(n)
  }

  // Calculate number of unique hashtags
  def uniqueHashtags(df: DataFrame): Long = {
    df.select(explode(col("hashtags")).as("hashtag"))
      .distinct()
      .count()
  }

  def main(args: Array[String]): Unit = {

    val spark = SparkSession.builder()
      .appName("ArabTrend-BatchAnalytics")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    import spark.implicits._

    try {

      val df = if (args.nonEmpty) {
        spark.read.json(args(0))
      } else {

        // Temporary sample data for testing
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

      println("===== DATA SCHEMA =====")
      df.printSchema()

      println("===== TOTAL POSTS =====")
      println(totalPosts(df))

      println("===== UNIQUE POSTS =====")
      println(uniquePosts(df))

      println("===== UNIQUE HASHTAGS =====")
      println(uniqueHashtags(df))

      println("===== HASHTAG COUNTS =====")
      hashtagCounts(df).show(false)

      println("===== TOP 10 HASHTAGS =====")
      topHashtags(df).show(false)

    } finally {
      spark.stop()
    }
  }
}
