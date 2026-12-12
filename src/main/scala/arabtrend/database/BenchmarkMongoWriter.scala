
package arabtrend.database

import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.functions._

object BenchmarkMongoWriter {

  private val mongoUri = sys.env.getOrElse(
    "MONGO_URI",
    "mongodb://127.0.0.1:27018"
  )

  def prepareBenchmark(df: DataFrame): DataFrame = {

    val requiredColumns = Set(
      "algorithm",
      "source",
      "requested_size",
      "dataset_size",
      "input_values",
      "partitions",
      "warmups",
      "repeats",
      "configuration",
      "exact_time_ms",
      "approx_time_ms",
      "exact_memory_bytes",
      "approx_memory_bytes",
      "exact_memory_basis",
      "approx_memory_basis",
      "answers",
      "mean_exact",
      "mean_estimated",
      "mean_absolute_error",
      "mean_relative_error",
      "max_absolute_error",
      "accuracy",
      "exact_match_rate",
      "exact_probe_time_ms"
    )

    val missingColumns = requiredColumns.diff(df.columns.toSet)

    require(
      missingColumns.isEmpty,
      s"Missing columns: ${missingColumns.mkString(", ")}"
    )

    val longColumns = Seq(
      "requested_size",
      "dataset_size",
      "input_values",
      "exact_memory_bytes",
      "approx_memory_bytes",
      "answers"
    )

    val integerColumns = Seq(
      "partitions",
      "warmups",
      "repeats"
    )

    val doubleColumns = Seq(
      "exact_time_ms",
      "approx_time_ms",
      "mean_exact",
      "mean_estimated",
      "mean_absolute_error",
      "mean_relative_error",
      "max_absolute_error",
      "accuracy",
      "exact_match_rate",
      "exact_probe_time_ms"
    )

    val withLongs = longColumns.foldLeft(df) {
      (data, name) =>
        data.withColumn(name, col(name).cast("long"))
    }

    val withIntegers = integerColumns.foldLeft(withLongs) {
      (data, name) =>
        data.withColumn(name, col(name).cast("int"))
    }

    val normalized = doubleColumns.foldLeft(withIntegers) {
      (data, name) =>
        data.withColumn(name, col(name).cast("double"))
    }

    normalized
      .withColumn(
        "speedup",
        when(
          col("approx_time_ms") > 0,
          col("exact_time_ms") / col("approx_time_ms")
        )
      )
      .withColumn(
        "memory_reduction_percentage",
        when(
          col("exact_memory_bytes") > 0,
          (
            col("exact_memory_bytes") -
              col("approx_memory_bytes")
            ) * 100.0 / col("exact_memory_bytes")
        )
      )
      .withColumn(
        "relative_error_percentage",
        col("mean_relative_error") * 100.0
      )
      .withColumn(
        "accuracy_percentage",
        col("accuracy") * 100.0
      )
      .withColumn(
        "exact_match_percentage",
        col("exact_match_rate") * 100.0
      )
      .withColumn("updated_at", current_timestamp())
  }

  def writeBenchmark(
                      df: DataFrame,
                      database: String = "arabtrend"
                    ): Unit = {

    df.write
      .format("mongodb")
      .mode("overwrite")
      .option("connection.uri", mongoUri)
      .option("database", database)
      .option("collection", "performance_benchmark")
      .save()

    println(
      s"BENCHMARK_MONGO_WRITE_OK database=$database"
    )
  }

  def main(args: Array[String]): Unit = {

    val inputPath = args.headOption.getOrElse(
      "data/outputs/sketch-benchmark-wasm-reviewed.csv"
    )

    val database = args.lift(1).getOrElse("arabtrend")

    val spark = SparkSession.builder()
      .appName("ArabTrend-Benchmark-MongoDB")
      .master("local[*]")
      .config("spark.ui.enabled", "false")
      .config("spark.sql.session.timeZone", "UTC")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    try {

      val rawDF = spark.read
        .option("header", "true")
        .option("mode", "FAILFAST")
        .csv(inputPath)

      val benchmarkDF = prepareBenchmark(rawDF).cache()

      val totalRows = benchmarkDF.count()

      require(totalRows > 0, "Benchmark CSV is empty")

      println(s"BENCHMARK_ROWS: $totalRows")

      benchmarkDF.select(
        "algorithm",
        "source",
        "dataset_size",
        "configuration",
        "speedup",
        "relative_error_percentage",
        "accuracy_percentage"
      ).show(30, truncate = false)

      writeBenchmark(benchmarkDF, database)

      val savedDF = MongoDBWriter.readFromMongo(
        spark,
        "performance_benchmark",
        database
      )

      val savedRows = savedDF.count()

      require(
        savedRows == totalRows,
        s"Expected $totalRows rows, found $savedRows"
      )

      println(s"BENCHMARK_SAVED_ROWS: $savedRows")
      println("===== BENCHMARK INTEGRATION SUCCESS =====")

      benchmarkDF.unpersist()

    } finally {
      spark.stop()
    }
  }
}
