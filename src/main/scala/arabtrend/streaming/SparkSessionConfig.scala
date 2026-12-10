package arabtrend.streaming

import org.apache.spark.sql.SparkSession

object SparkSessionConfig {
  def create(appName: String = "ArabTrend-Streaming"): SparkSession = {
    val spark = SparkSession.builder().appName(appName)
      .master(sys.env.getOrElse("SPARK_MASTER", "local[*]"))
      .config("spark.sql.session.timeZone", "UTC")
      .config("spark.sql.shuffle.partitions", sys.env.getOrElse("SPARK_SHUFFLE_PARTITIONS", "2"))
      .config("spark.sql.ansi.enabled", "false")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    spark
  }
}
