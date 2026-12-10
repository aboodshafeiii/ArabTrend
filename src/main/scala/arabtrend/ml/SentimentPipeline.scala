package arabtrend.ml

/** Run training, evaluation, and prediction in the right order. */
object SentimentPipeline {
  def main(args: Array[String]): Unit = {
    // Run each step as a separate Spark job and close its session.
    SentimentTrainer.main(Array.empty[String])
    SentimentEvaluator.main(Array.empty[String])
    SentimentPredictor.main(Array.empty[String])
    println("SENTIMENT_PIPELINE_DONE")
  }
}
