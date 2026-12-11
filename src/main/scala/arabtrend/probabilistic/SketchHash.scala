package arabtrend.probabilistic

import java.nio.ByteBuffer
import java.nio.charset.StandardCharsets.UTF_8
import java.security.MessageDigest

private[probabilistic] object SketchHash {
  private val sha256 = new ThreadLocal[MessageDigest] {
    override def initialValue(): MessageDigest = MessageDigest.getInstance("SHA-256")
  }

  def utf8(value: String): Array[Byte] = {
    require(value != null, "Sketch values must be non-null")
    value.getBytes(UTF_8)
  }

  def hash64(value: String): Long =
    ByteBuffer.wrap(sha256.get().digest(utf8(value))).getLong

  private def updateInt(digest: MessageDigest, value: Int): Unit = {
    digest.update((value >>> 24).toByte)
    digest.update((value >>> 16).toByte)
    digest.update((value >>> 8).toByte)
    digest.update(value.toByte)
  }

  def cmsBucket(value: Array[Byte], row: Int, width: Int): Int = {
    val digest = sha256.get()
    var attempt = 0
    var sample = 0L
    var bucket = 0L
    do {
      updateInt(digest, row)
      updateInt(digest, attempt)
      sample = ByteBuffer.wrap(digest.digest(value)).getLong >>> 1
      bucket = sample % width
      attempt += 1
      // Reject the incomplete range at the top of the 63-bit domain.
    } while (sample - bucket + (width - 1L) < 0L)
    bucket.toInt
  }
}
