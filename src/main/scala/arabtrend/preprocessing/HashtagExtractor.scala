package arabtrend.preprocessing

import org.apache.spark.sql.Column
import org.apache.spark.sql.functions._

/** Use the labeled hashtag supplied by WASM. */
object HashtagExtractor {
  def labeledHashtag(source: Column): Column = {
    // Keep underscores and Arabic letters in the label.
    ArabicCleaner.hashtag(source)
  }

  def labelsForPost(source: Column): Column = {
    // Spark may aggregate one or more labels for the same post.
    sort_array(collect_set(source))
  }
}
