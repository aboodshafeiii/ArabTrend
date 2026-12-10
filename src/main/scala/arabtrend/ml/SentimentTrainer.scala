package arabtrend.ml

import org.apache.spark.ml.feature.StringIndexer
import org.apache.spark.sql.SparkSession

/** Train the model with Spark MLlib and save it for later use. */
object SentimentTrainer {
  def main(args: Array[String]): Unit = {
    val input = if (args.nonEmpty) args(0) else "data/raw/arsas/train.parquet"
    val output = if (args.length > 1) args(1) else "models/sentiment"
    val spark = SparkSession.builder().appName("ArabTrend-Sentiment-Train")
      .master("local[*]").config("spark.ui.enabled", "false").getOrCreate()
    try {
      spark.sparkContext.setLogLevel("WARN")
      val records = SentimentDataPreparation.load(spark, input)
      val (training, test) = SentimentDataPreparation.split(records)
      val trainSize = training.count()
      require(trainSize > 100, s"Not enough training rows: $trainSize")
      require(test.count() > 0, "Test split is empty")

      // Fit the label index only on training records.
      val labels = new StringIndexer().setInputCol("sentiment_label")
        .setOutputCol("label").setHandleInvalid("skip").fit(training)
      require(labels.labels.length == 3,
        s"Expected three labels, got ${labels.labels.mkString(", ")}")
      val labeledTrain = labels.transform(training)
      val pipeline = SentimentFeatures.pipeline().fit(labeledTrain)
      pipeline.write.overwrite().save(s"$output/pipeline")
      labels.write.overwrite().save(s"$output/label_indexer")
      println(s"SENTIMENT_MODEL_SAVED path=$output train_rows=$trainSize")
      // Keep the held-out data untouched during training.
      println("NEXT: run SentimentEvaluator to measure accuracy and F1")
    } finally spark.stop()
  }
}
