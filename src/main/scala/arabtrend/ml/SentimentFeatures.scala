package arabtrend.ml

import org.apache.spark.ml.Pipeline
import org.apache.spark.ml.classification.LogisticRegression
import org.apache.spark.ml.feature.{HashingTF, IDF, RegexTokenizer}

/** Turn Arabic text into numbers used by Spark MLlib. */
object SentimentFeatures {
  def pipeline(): Pipeline = {
    // Split words; then build TF-IDF features.
    val words = new RegexTokenizer().setInputCol("text").setOutputCol("words")
      .setPattern("[^\\p{L}\\p{N}_]+")
      .setMinTokenLength(2).setToLowercase(true)
    val tf = new HashingTF().setInputCol("words").setOutputCol("tf")
      .setNumFeatures(1 << 15)
    val idf = new IDF().setInputCol("tf").setOutputCol("features")
    val model = new LogisticRegression().setLabelCol("label")
      .setFeaturesCol("features").setFamily("multinomial")
      .setRegParam(0.1).setMaxIter(40)
    new Pipeline().setStages(Array(words, tf, idf, model))
  }
}
