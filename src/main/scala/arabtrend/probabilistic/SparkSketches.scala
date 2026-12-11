package arabtrend.probabilistic

import org.apache.spark.sql.Dataset

object SparkSketches {
  def frequencies(values: Dataset[String], config: CountMinSketch.Config): CountMinSketch =
    values.rdd.treeAggregate(new CountMinSketch(config))(
      (sketch, value) => sketch.add(value), (left, right) => left.merge(right))

  def cardinality(values: Dataset[String], config: HyperLogLog.Config): HyperLogLog =
    values.rdd.treeAggregate(new HyperLogLog(config))(
      (sketch, value) => sketch.add(value), (left, right) => left.merge(right))
}
