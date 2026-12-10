package arabtrend.ml

import org.apache.spark.ml.PipelineModel
import org.apache.spark.ml.evaluation.MulticlassClassificationEvaluator
import org.apache.spark.ml.feature.StringIndexerModel
import org.apache.spark.sql.SparkSession
import org.apache.spark.sql.functions._

/** Evaluate on the held-out ArSAS split, not on training data. */
object SentimentEvaluator {
  def main(args: Array[String]): Unit = {
    val input = if (args.nonEmpty) args(0) else "data/raw/arsas/train.parquet"
    val modelRoot = if (args.length > 1) args(1) else "models/sentiment"
    val output = if (args.length > 2) args(2) else "data/outputs/sentiment_evaluation"
    val spark = SparkSession.builder().appName("ArabTrend-Sentiment-Evaluate")
      .master("local[*]").config("spark.ui.enabled", "false").getOrCreate()
    try {
      spark.sparkContext.setLogLevel("WARN")
      val data = SentimentDataPreparation.load(spark, input)
      val (_, heldOut) = SentimentDataPreparation.split(data)
      val labels = StringIndexerModel.load(s"$modelRoot/label_indexer")
      val pipeline = PipelineModel.load(s"$modelRoot/pipeline")
      val predicted = pipeline.transform(labels.transform(heldOut)).cache()
      try {
        val n = predicted.count()
        require(n > 0, "No held-out predictions")
        def metric(name: String): Double = {
          new MulticlassClassificationEvaluator().setLabelCol("label")
            .setPredictionCol("prediction").setMetricName(name).evaluate(predicted)
        }
        val accuracy = metric("accuracy")
        val f1 = metric("f1")
        val precision = metric("weightedPrecision")
        val recall = metric("weightedRecall")
        println(f"SENTIMENT_EVAL rows=$n accuracy=$accuracy%.4f weighted_f1=$f1%.4f precision=$precision%.4f recall=$recall%.4f")
        println("SENTIMENT_LABELS " + labels.labels.zipWithIndex
          .map { case (name, index) => s"$index:$name" }.mkString(" "))
        // Print a simple confusion matrix for the final report.
        predicted.groupBy("sentiment_label", "prediction").count()
          .orderBy("sentiment_label", "prediction").show(20, false)
        import spark.implicits._
        Seq((n, accuracy, f1, precision, recall)).toDF("test_rows", "accuracy",
          "weighted_f1", "weighted_precision", "weighted_recall")
          .coalesce(1).write.mode("overwrite").json(output)
        println(s"SENTIMENT_REPORT folder=$output")
      } finally predicted.unpersist()
    } finally spark.stop()
  }
}
