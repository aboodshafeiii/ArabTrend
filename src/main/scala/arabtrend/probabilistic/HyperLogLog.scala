package arabtrend.probabilistic

object HyperLogLog {
  final case class Config(precision: Int = 12) {
    require(precision >= 4 && precision <= 18, "HLL precision must be in [4, 18]")
    val registerCount: Int = 1 << precision
    val relativeStandardError: Double = 1.04 / math.sqrt(registerCount)
  }
}

final class HyperLogLog(val config: HyperLogLog.Config) extends Serializable {
  private val registers = new Array[Byte](config.registerCount)

  def add(value: String): this.type = addHash(SketchHash.hash64(value))

  private[probabilistic] def addHash(hash: Long): this.type = {
    val index = (hash >>> (64 - config.precision)).toInt
    // The sentinel caps the rank when every suffix bit is zero.
    val suffix = (hash << config.precision) | (1L << (config.precision - 1))
    val rank = java.lang.Long.numberOfLeadingZeros(suffix) + 1
    registers(index) = math.max(registers(index).toInt, rank).toByte
    this
  }

  def estimate: Long = {
    val m = registers.length
    val alpha = m match {
      case 16 => 0.673
      case 32 => 0.697
      case 64 => 0.709
      case _ => 0.7213 / (1.0 + 1.079 / m)
    }
    var inverseSum = 0.0
    var zeros = 0
    var index = 0
    while (index < m) {
      val rank = registers(index).toInt
      inverseSum += Math.scalb(1.0, -rank)
      if (rank == 0) zeros += 1
      index += 1
    }
    val raw = alpha * m * m / inverseSum
    val corrected = if (raw <= 2.5 * m && zeros > 0) m * math.log(m.toDouble / zeros) else raw
    math.round(corrected)
  }

  /** Merge into this sketch using register-wise maxima. */
  def merge(other: HyperLogLog): this.type = {
    require(config == other.config, "HLL precision must match")
    var index = 0
    while (index < registers.length) {
      registers(index) = math.max(registers(index).toInt, other.registers(index).toInt).toByte
      index += 1
    }
    this
  }
}
