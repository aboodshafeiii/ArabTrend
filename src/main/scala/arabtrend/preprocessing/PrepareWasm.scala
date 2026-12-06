package arabtrend.preprocessing

import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._

/** Read *real* WASM Parquet, retain original annotated hashtag, emit replay-ready JSONL.
  * Timestamp assigned by producer at replay-time; no fabricated original publish time.
  * Stable ID comes from dataset tweet_id cast to string, avoiding 64-bit precision loss.
  */
object PrepareWasm {
  def main(args: Array[String]): Unit = {
    val root = if (args.nonEmpty) args(0) else "data/raw/wasm"
    val output = if (args.length > 1) args(1) else "data/processed/wasm_replay_json"
    val spark = SparkSession.builder.appName("ArabTrend-PrepareWasm").master("local[*]")
      .config("spark.ui.enabled", "false").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    val source = spark.read.parquet(s"$root/train.parquet", s"$root/test.parquet")
    val expected = Seq("tweet_id", "Tweet", "Hashtag")
    val missing = expected.filterNot(source.columns.contains)
    require(missing.isEmpty, s"WASM schema changed; missing: ${missing.mkString(", ")}")
    val rows = source
      .select(col("tweet_id").cast("string").as("post_id"),
        trim(regexp_replace(col("Tweet"), "https?://\\S+", " ")).as("text"),
        regexp_replace(trim(col("Hashtag")), "^#", "").as("hashtag"))
      .filter(col("post_id").isNotNull && col("text").isNotNull && length(col("text")) > 0 && length(col("hashtag")) > 0)
      .dropDuplicates("post_id")
      .withColumn("hashtags", array(col("hashtag")))
      .withColumn("timestamp_source", lit("simulated"))
      .withColumn("source_dataset", lit("WASM"))
      .select("post_id", "text", "hashtags", "timestamp_source", "source_dataset")
    val n = rows.count()
    require(n > 0, "WASM parsed zero usable rows")
    rows.write.mode("overwrite").json(output)
    println(s"WASM_PREPARED rows=$n folder=$output")
    println("IMPORTANT: This uses WASM's annotated Hashtag, not all text hashtags; review semantics in docs/DATASETS.md")
    spark.stop()
  }
}
