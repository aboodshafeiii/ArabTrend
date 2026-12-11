package arabtrend.probabilistic

import java.nio.charset.StandardCharsets.UTF_8
import java.nio.file.{Files, Paths}

import arabtrend.streaming.{SparkSessionConfig, StreamingJob}
import org.apache.spark.sql.{DataFrame, Dataset, SparkSession}
import org.apache.spark.sql.functions._

object SketchBenchmark {
  private val cmsConfigs = Seq(CountMinSketch.Config(0.02, 0.01), CountMinSketch.Config())
  private val hllConfigs = Seq(HyperLogLog.Config(10), HyperLogLog.Config())
  private val samples = 20

  private final case class Timing[A](medianMs: Double, result: A)
  private final case class Error(meanAbsolute: Double, meanRelative: Double,
                                 maxAbsolute: Double, exactMatchRate: Double,
                                 meanExact: Double, meanEstimated: Double) {
    def accuracy: Double = math.max(0.0, 1.0 - meanRelative)
  }
  private final case class Result(algorithm: String, source: String, requestedSize: Long,
                                  datasetSize: Long, inputValues: Long, partitions: Int,
                                  warmups: Int, repeats: Int, configuration: String,
                                  exactMs: Double, approximateMs: Double, exactProbeMs: Option[Double],
                                  exactBytes: Long, approximateBytes: Long,
                                  exactMemoryBasis: String, approximateMemoryBasis: String,
                                  answers: Int, error: Error) {
    def csv: String = Seq(algorithm, source, requestedSize, datasetSize, inputValues, partitions,
      warmups, repeats, configuration, exactMs, approximateMs, exactBytes, approximateBytes,
      exactMemoryBasis, approximateMemoryBasis, answers, error.meanExact, error.meanEstimated,
      error.meanAbsolute, error.meanRelative, error.maxAbsolute, error.accuracy, error.exactMatchRate,
      exactProbeMs.fold("")(_.toString))
      .mkString(",")
  }

  private def measure[A](warmups: Int, repeats: Int)(jobs: (() => A)*): Seq[Timing[A]] = {
    def timed[T](work: => T): (Double, T) = {
      val start = System.nanoTime()
      val result = work
      ((System.nanoTime() - start) / 1e6, result)
    }
    def summarize[T](runs: Seq[(Double, T)]): Timing[T] = {
      val times = runs.map(_._1).sorted
      val median = (times((times.size - 1) / 2) + times(times.size / 2)) / 2.0
      Timing(median, runs.last._2)
    }
    for (_ <- 0 until warmups; job <- jobs) job()
    val runs = Array.fill(jobs.size)(scala.collection.mutable.ArrayBuffer.empty[(Double, A)])
    for (repeat <- 0 until repeats; offset <- jobs.indices) {
      val index = (repeat + offset) % jobs.size
      runs(index) += timed(jobs(index)())
    }
    runs.iterator.map(summarize(_)).toVector
  }

  private def errors(exact: Seq[Long], estimated: Seq[Long]): Error = {
    val pairs = exact.zip(estimated)
    val absolute = pairs.map { case (x, y) => math.abs(y - x).toDouble }
    val relative = absolute.zip(exact).map { case (err, expected) => err / math.max(1L, expected) }
    Error(absolute.sum / pairs.size, relative.sum / pairs.size, absolute.max,
      absolute.count(_ == 0.0).toDouble / pairs.size,
      exact.iterator.map(_.toDouble).sum / pairs.size, estimated.iterator.map(_.toDouble).sum / pairs.size)
  }

  private def synthetic(spark: SparkSession, size: Long, partitions: Int): DataFrame = {
    val ids = math.max(1L, size - size / 5)
    spark.range(0L, size, 1L, partitions).select(
      concat(lit("post-"), pmod(col("id"), lit(ids))).as("post_id"),
      array(when(pmod(col("id"), lit(2)) === 0,
        concat(lit("hot-"), pmod(col("id"), lit(20))))
        .otherwise(concat(lit("tail-"), col("id")))).as("hashtags"))
  }

  private def benchmark(posts: DataFrame, source: String, requested: Long, partitions: Int,
                        warmups: Int, repeats: Int): Seq[Result] = {
    val spark = posts.sparkSession
    import spark.implicits._
    val tags = StreamingJob.hashtagEvents(posts).select("hashtag").as[String].repartition(partitions).persist()
    val ids = posts.select("post_id").as[String].repartition(partitions).persist()

    def utf8Bytes(column: String) = coalesce(sum(length(encode(col(column), "UTF-8"))), lit(0L))

    try {
      val postCount = ids.count()
      val tagCount = tags.count()
      require(postCount > 0L && tagCount > 0L, "Benchmark input must have usable posts and hashtags")
      val pilot = tags.toDF("hashtag").groupBy("hashtag").count().persist()
      val (probes, exactCMSBytes) = try {
        val popular = pilot.orderBy(col("count").desc, col("hashtag")).limit(samples)
        val sampled = pilot.orderBy(xxhash64(col("hashtag")), col("hashtag")).limit(samples)
        val candidates = popular.union(sampled).select("hashtag").as[String].collect().distinct.toSeq
        val bytes = pilot.select((utf8Bytes("hashtag") + count(lit(1)) * 8L).as("bytes"))
          .first().getLong(0)
        (candidates, bytes)
      } finally pilot.unpersist()
      val exactHLLBytes = ids.toDF("post_id").distinct().select(utf8Bytes("post_id")).first().getLong(0)
      val probeSet = probes.toSet

      val cms = cmsConfigs.map { config =>
        val Seq(exact, approx, exactProbes) = measure(warmups, repeats)(() => {
          val counts = tags.rdd.map(_ -> 1L).reduceByKey(_ + _)
            .filter { case (tag, _) => probeSet.contains(tag) }.collectAsMap()
          probes.map(counts)
        }, () => {
          val sketch = SparkSketches.frequencies(tags, config)
          probes.map(sketch.estimate)
        }, () => {
          val counts = tags.rdd.filter(probeSet.contains).map(_ -> 1L)
            .reduceByKey(_ + _).collectAsMap()
          probes.map(counts)
        })
        require(exact.result == exactProbes.result, "CMS exact baselines must agree")
        Result("Count-Min Sketch", source, requested, postCount, tagCount, partitions, warmups, repeats,
          s"epsilon=${config.epsilon}|delta=${config.delta}|width=${config.width}|depth=${config.depth}",
          exact.medianMs, approx.medianMs, Some(exactProbes.medianMs), exactCMSBytes, config.estimatedBytes,
          "estimated_unique_utf8_keys_plus_long_counts", "estimated_long_counter_array", probes.size,
          errors(exact.result, approx.result))
      }

      val hll = hllConfigs.map { config =>
        val Seq(exact, approx) = measure(warmups, repeats)(
          () => ids.distinct().count(), () => SparkSketches.cardinality(ids, config).estimate)
        Result("HyperLogLog", source, requested, postCount, postCount, partitions, warmups, repeats,
          s"precision=${config.precision}|registers=${config.registerCount}",
          exact.medianMs, approx.medianMs, None, exactHLLBytes, config.registerCount.toLong,
          "estimated_distinct_utf8_keys", "estimated_byte_register_array", 1,
          errors(Seq(exact.result), Seq(approx.result)))
      }
      cms ++ hll
    } finally {
      tags.unpersist(blocking = true)
      ids.unpersist(blocking = true)
    }
  }

  def main(args: Array[String]): Unit = {
    require(args.length <= 6, "Usage: SketchBenchmark [output.csv] [synthetic|prepared-json] " +
      "[sizes] [partitions] [warmups] [repeats]")
    val output = Paths.get(args.headOption.getOrElse("data/outputs/sketch-benchmark.csv"))
      .toAbsolutePath.normalize()
    val input = args.lift(1).getOrElse("synthetic")
    val sizes = args.lift(2).getOrElse("10000,100000,1000000").split(",", -1).map(_.toLong)
    val partitions = args.lift(3).fold(4)(_.toInt)
    val warmups = args.lift(4).fold(1)(_.toInt)
    val repeats = args.lift(5).fold(3)(_.toInt)
    require(sizes.forall(n => n > 0L && n <= Int.MaxValue) &&
      partitions > 0 && warmups > 0 && repeats >= 2, "Use positive sizes, partitions and warm-ups, and at least two repeats")

    val spark = SparkSessionConfig.create("ArabTrend-SketchBenchmark")
    try {
      val source = if (input == "synthetic") "synthetic" else "WASM"
      val real = if (input == "synthetic") None else Some(spark.read.json(input)
        .select("post_id", "hashtags").filter(col("post_id").isNotNull && size(col("hashtags")) > 0))
      val available = real.map(_.count())
      require(available.forall(_ > 0L), "Prepared WASM input is empty")
      val runs = sizes.foldLeft(Vector.empty[(Long, Long)]) { (schedule, requested) =>
        val size = available.fold(requested)(math.min(requested, _))
        if (schedule.exists(_._2 == size)) schedule else schedule :+ (requested -> size)
      }
      val results = runs.flatMap { case (requested, size) =>
        val posts = real.map(_.orderBy("post_id").limit(size.toInt))
          .getOrElse(synthetic(spark, size, partitions))
        val results = benchmark(posts, source, requested, partitions, warmups, repeats)
        results.foreach(result => println(result.csv))
        results
      }
      val header = "algorithm,source,requested_size,dataset_size,input_values,partitions,warmups,repeats," +
        "configuration,exact_time_ms,approx_time_ms,exact_memory_bytes,approx_memory_bytes," +
        "exact_memory_basis,approx_memory_basis,answers,mean_exact,mean_estimated," +
        "mean_absolute_error,mean_relative_error,max_absolute_error,accuracy,exact_match_rate,exact_probe_time_ms"
      Files.createDirectories(output.getParent)
      Files.write(output, (header +: results.toSeq.map(_.csv)).mkString("", "\n", "\n").getBytes(UTF_8))
      println(s"Benchmark CSV: $output")
    } finally spark.stop()
  }
}
