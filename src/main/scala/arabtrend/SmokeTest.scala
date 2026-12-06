package arabtrend

import org.apache.spark.sql.SparkSession

/** Verify Java, Scala, Spark and sbt work before any feature development. */
object SmokeTest {
  def main(args: Array[String]): Unit = {
    val spark = SparkSession.builder()
      .appName("ArabTrend-Spark-SmokeTest")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .getOrCreate()
    try {
      spark.range(1, 4).show(false)
      println(s"SPARK_OK version=${spark.version}")
    } finally spark.stop()
  }
}
