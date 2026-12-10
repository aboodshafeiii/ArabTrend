package arabtrend.ml

import org.apache.spark.ml.PipelineModel
import org.apache.spark.ml.feature.{IndexToString, StringIndexerModel}
import org.apache.spark.ml.functions.vector_to_array
import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._

/** Score WASM posts and keep the shared Kafka fields. */
object SentimentPredictor {
  def main(args: Array[String]): Unit = {
    val input = if (args.nonEmpty) args(0) else "data/processed/wasm_replay_json"
    val modelRoot = if (args.length > 1) args(1) else "models/sentiment"
    val output = if (args.length > 2) args(2) else "data/processed/wasm_with_sentiment"
    val spark = SparkSession.builder().appName("ArabTrend-Sentiment-Predict")
      .master("local[*]").config("spark.ui.enabled", "false").getOrCreate()
    try {
      spark.sparkContext.setLogLevel("WARN")
      val posts = spark.read.json(input)
      val required = Seq("post_id", "text", "hashtags", "timestamp_source", "source_dataset")
      require(required.forall(posts.columns.contains), "WASM replay JSON schema is not valid")
      val labels = StringIndexerModel.load(s"$modelRoot/label_indexer")
      val model = PipelineModel.load(s"$modelRoot/pipeline")
      val scored = model.transform(posts)
      val names = new IndexToString().setInputCol("prediction")
        .setOutputCol("sentiment").setLabels(labels.labels).transform(scored)
      val result = names.withColumn("scores", vector_to_array(col("probability")))
        .withColumn("sentiment_score", expr("scores[cast(prediction as int)]"))
        .select("post_id", "text", "hashtags", "timestamp_source", "source_dataset",
          "sentiment", "sentiment_score")
      val count = result.count()
      require(count > 0, "No posts available for prediction")
      // Producer will add event_time when it sends each JSON record.
      result.write.mode("overwrite").json(output)
      println(s"SENTIMENT_PREDICTED rows=$count folder=$output")
    } finally spark.stop()
  }
}
