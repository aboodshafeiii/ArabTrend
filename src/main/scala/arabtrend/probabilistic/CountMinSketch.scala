package arabtrend.probabilistic

object CountMinSketch {
  final case class Config(epsilon: Double = 0.01, delta: Double = 0.001) {
    require(epsilon > 0.0 && epsilon < 1.0, "epsilon must be in (0, 1)")
    require(delta > 0.0 && delta < 1.0, "delta must be in (0, 1)")

    private val requestedWidth = math.ceil(math.E / epsilon)
    val depth: Int = math.ceil(-math.log(delta)).toInt
    require(requestedWidth * depth <= 4194304, "CMS table exceeds 32 MiB")
    val width: Int = requestedWidth.toInt
    val estimatedBytes: Long = width.toLong * depth * java.lang.Long.BYTES
  }
}

final class CountMinSketch(val config: CountMinSketch.Config) extends Serializable {
  private val counters = new Array[Long](config.width * config.depth)
  private var total = 0L

  def totalWeight: Long = total

  private def index(value: Array[Byte], row: Int): Int =
    row * config.width + SketchHash.cmsBucket(value, row, config.width)

  def add(value: String, weight: Long = 1L): this.type = {
    require(weight >= 0L, "CMS weight must be non-negative")
    val encoded = SketchHash.utf8(value)
    val newTotal = Math.addExact(total, weight)
    // Each counter is at most total, so checking the total protects every update.
    var row = 0
    while (row < config.depth) {
      counters(index(encoded, row)) += weight
      row += 1
    }
    total = newTotal
    this
  }

  def estimate(value: String): Long = {
    val encoded = SketchHash.utf8(value)
    var minimum = Long.MaxValue
    var row = 0
    while (row < config.depth) {
      minimum = math.min(minimum, counters(index(encoded, row)))
      row += 1
    }
    minimum
  }

  /** Merge into this sketch. Each partial sketch represents disjoint input. */
  def merge(other: CountMinSketch): this.type = {
    require(config.width == other.config.width && config.depth == other.config.depth,
      "CMS dimensions must match")
    val newTotal = Math.addExact(total, other.total)
    var index = 0
    while (index < counters.length) {
      counters(index) += other.counters(index)
      index += 1
    }
    total = newTotal
    this
  }
}
