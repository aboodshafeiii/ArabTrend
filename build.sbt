ThisBuild / scalaVersion := "2.12.18"
ThisBuild / organization := "edu.najah.arabtrend"
ThisBuild / version := "0.1.0-SNAPSHOT"

lazy val sparkVersion = "3.5.7"

lazy val root = (project in file("."))
  .settings(
    name := "ArabTrend",

    libraryDependencies ++= Seq(
      "org.apache.spark" %% "spark-core" % sparkVersion,
      "org.apache.spark" %% "spark-sql" % sparkVersion,
      "org.apache.spark" %% "spark-sql-kafka-0-10" % sparkVersion,
      "org.apache.spark" %% "spark-mllib" % sparkVersion,
      "org.mongodb.spark" %% "mongo-spark-connector" % "10.7.0",
      "org.scalatest" %% "scalatest" % "3.2.19" % Test
    ),

    Compile / run / fork := true,
    Test / fork := true,

    javaOptions ++= Seq(
      "--add-exports=java.base/sun.nio.ch=ALL-UNNAMED"
    ),

    Test / javaOptions ++= Seq(
      "--add-exports=java.base/sun.nio.ch=ALL-UNNAMED"
    ),

    // Hadoop configuration for Windows
    javaOptions ++= {
      val isWindows =
        sys.props("os.name").toLowerCase.contains("windows")

      if (isWindows) {
        sys.env.get("HADOOP_HOME").toSeq.flatMap { home =>
          Seq(
            s"-Dhadoop.home.dir=$home",
            s"-Djava.library.path=$home/bin",
            "-Dspark.local.dir=C:/spark-temp",
            "-Dfile.encoding=UTF-8"
          )
        }
      } else {
        Seq.empty[String]
      }
    }
  )