package arabtrend.probabilistic

import java.io._

import org.scalatest.funsuite.AnyFunSuite

class SketchSpec extends AnyFunSuite {
  private def roundTrip[A <: Serializable](value: A): A = {
    val bytes = new ByteArrayOutputStream()
    val output = new ObjectOutputStream(bytes)
    try output.writeObject(value) finally output.close()
    val input = new ObjectInputStream(new ByteArrayInputStream(bytes.toByteArray))
    try input.readObject().asInstanceOf[A] finally input.close()
  }

  test("CMS handles empty, duplicate, weighted and Unicode values") {
    val sketch = new CountMinSketch(CountMinSketch.Config())
    assert(sketch.estimate("غزة") == 0L)
    sketch.add("غزة").add("غزة", 6).add("أخبار", 2).add("other", 0)
    assert(sketch.totalWeight == 9L)
    assert(sketch.estimate("غزة") == 7L)
    assert(sketch.estimate("أخبار") == 2L)
    assert(roundTrip(sketch).estimate("غزة") == 7L)
  }

  test("CMS merging matches serial ingestion and bounded error for fixed probes") {
    val config = CountMinSketch.Config(0.02, 0.001)
    val exact = (0 until 1000).map(i => s"tag-$i" -> (i % 17 + 1).toLong)
    val single = new CountMinSketch(config)
    val left = new CountMinSketch(config)
    val right = new CountMinSketch(config)
    exact.zipWithIndex.foreach { case ((tag, count), i) =>
      single.add(tag, count)
      (if (i % 2 == 0) left else right).add(tag, count)
    }
    left.merge(right)
    assert(left.totalWeight == single.totalWeight)
    exact.take(50).foreach { case (tag, count) =>
      val estimate = left.estimate(tag)
      assert(estimate == single.estimate(tag))
      assert(estimate >= count && estimate <= count + config.epsilon * single.totalWeight)
    }
  }

  test("CMS rejects invalid configurations and prevents partial updates on overflow") {
    for (epsilon <- Seq(0.0, 1.0, -0.1, Double.NaN, Double.PositiveInfinity, 1e-15)) {
      intercept[IllegalArgumentException](CountMinSketch.Config(epsilon, 0.01))
    }
    for (delta <- Seq(0.0, 1.0, Double.NaN)) {
      intercept[IllegalArgumentException](CountMinSketch.Config(0.01, delta))
    }
    val config = CountMinSketch.Config()
    val sketch = new CountMinSketch(config)
    intercept[IllegalArgumentException](sketch.add("tag", -1L))
    intercept[IllegalArgumentException](sketch.add(null))
    intercept[IllegalArgumentException](sketch.merge(new CountMinSketch(CountMinSketch.Config(0.1))))
    sketch.add("tag", Long.MaxValue)
    intercept[ArithmeticException](sketch.add("tag"))
    intercept[ArithmeticException](sketch.merge(new CountMinSketch(config).add("tag")))
    assert(sketch.totalWeight == Long.MaxValue && sketch.estimate("tag") == Long.MaxValue)
  }

  test("HLL handles empty, duplicate, overlapping and serialized sketches") {
    val config = HyperLogLog.Config()
    val left = new HyperLogLog(config)
    val right = new HyperLogLog(config)
    assert(left.estimate == 0)
    left.add("1").add("1")
    assert(left.estimate == 1)
    (2 to 50).foreach(i => left.add(i.toString))
    (25 to 100).foreach(i => right.add(i.toString))
    val serial = new HyperLogLog(config)
    (1 to 100).foreach(i => serial.add(i.toString))
    left.merge(right)
    assert(left.estimate == serial.estimate)
    assert(math.abs(left.estimate - 100L) <= 5L)
    assert(roundTrip(left).estimate == left.estimate)
    intercept[IllegalArgumentException](left.merge(new HyperLogLog(HyperLogLog.Config(10))))
    intercept[IllegalArgumentException](left.add(null))
    intercept[IllegalArgumentException](HyperLogLog.Config(3))
    intercept[IllegalArgumentException](HyperLogLog.Config(19))
  }

  test("HLL estimates known large cardinality within three relative standard errors") {
    val config = HyperLogLog.Config(12)
    val sketch = new HyperLogLog(config)
    val distinct = 50000
    (0 until distinct).foreach(i => sketch.add(s"post-$i"))
    val relativeError = math.abs(sketch.estimate - distinct).toDouble / distinct
    assert(relativeError < 3 * config.relativeStandardError)
  }

  test("HLL uses every high-bit index and ranks the remaining bits, including a zero suffix") {
    val sketch = new HyperLogLog(HyperLogLog.Config(4))
    // Every register has rank 5, so linear counting is bypassed and alpha * 16 * 2^5 rounds to 345.
    for (index <- 0 until 16) sketch.addHash((index.toLong << 60) | (1L << 55))
    assert(sketch.estimate == 345L)
    // Replace register zero's rank with 61. A later smaller rank must preserve the maximum.
    sketch.addHash(0L).addHash(1L << 59)
    assert(sketch.estimate == 368L)
  }
}
