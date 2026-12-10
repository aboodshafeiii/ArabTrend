package arabtrend.preprocessing

import org.apache.spark.sql.SparkSession

/** Prepare official WASM posts for replay into Kafka. */
object PrepareWasm {
  def main(args: Array[String]): Unit = {
    val input = if (args.nonEmpty) args(0) else "data/raw/wasm"
    val output = if (args.length > 1) args(1) else "data/processed/wasm_replay_json"
    val spark = SparkSession.builder().appName("ArabTrend-PrepareWasm")
      .master("local[*]").config("spark.ui.enabled", "false").getOrCreate()
    try {
      spark.sparkContext.setLogLevel("WARN")
      val posts = DataPreparation.prepare(DataPreparation.loadWasm(spark, input))
      val count = posts.count()
      require(count > 0, "WASM has no usable posts")
      // Spark writes many JSON part files. Producer reads all of them.
      posts.write.mode("overwrite").json(output)
      println(s"WASM_PREPARED rows=$count folder=$output")
    } finally spark.stop()
  }
}
