package arabtrend.streaming

import org.apache.spark.sql.DataFrame
import org.apache.spark.sql.functions._

object WindowAggregations {
  val WindowDuration = "5 minutes"
  val WatermarkDelay = "10 minutes"

  def aggregate(hashtagEvents: DataFrame): DataFrame = hashtagEvents
    .withWatermark("event_ts", WatermarkDelay)
    .groupBy(window(col("event_ts"), WindowDuration), col("hashtag"))
    .count()
    .select(col("hashtag"), col("count"),
      col("window.start").as("window_start"), col("window.end").as("window_end"))
}
