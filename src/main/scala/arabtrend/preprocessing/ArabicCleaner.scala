package arabtrend.preprocessing

import org.apache.spark.sql.Column
import org.apache.spark.sql.functions._

/** Clean text with Spark columns. No Python or local collect is used. */
object ArabicCleaner {
  def clean(input: Column): Column = {
    // Remove links, mentions, and control characters.
    val raw = coalesce(input.cast("string"), lit(""))
    val links = regexp_replace(raw, "(?i)https?://\\S+|www\\.\\S+", " ")
    val mentions = regexp_replace(links, "(?U)(?<!\\S)@[\\p{L}\\p{N}_]+", " ")
    val controls = regexp_replace(mentions, "[\\p{Cntrl}\\u200B-\\u200D]", " ")
    val marks = regexp_replace(controls, "[\\u064B-\\u065F\\u0670\\u0640]", "")
    trim(regexp_replace(marks, "\\s+", " "))
  }

  def hashtag(input: Column): Column = {
    // The WASM hashtag is a label; remove only # and spaces.
    regexp_replace(trim(coalesce(input.cast("string"), lit(""))), "^#+", "")
  }
}
