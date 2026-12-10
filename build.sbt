ThisBuild / scalaVersion := "2.12.18"
ThisBuild / organization := "edu.najah.arabtrend"
ThisBuild / version := "0.1.0-SNAPSHOT"

lazy val sparkVersion = "3.5.7"

// Java 17 compatibility with Spark
lazy val sparkJavaOptions = Seq(
  "--add-exports=java.base/sun.nio.ch=ALL-UNNAMED",
  "--add-opens=java.base/java.lang=ALL-UNNAMED",
  "--add-opens=java.base/java.lang.invoke=ALL-UNNAMED",
  "--add-opens=java.base/java.lang.reflect=ALL-UNNAMED",
  "--add-opens=java.base/java.io=ALL-UNNAMED",
  "--add-opens=java.base/java.net=ALL-UNNAMED",
  "--add-opens=java.base/java.nio=ALL-UNNAMED",
  "--add-opens=java.base/java.util=ALL-UNNAMED",
  "--add-opens=java.base/java.util.concurrent=ALL-UNNAMED",
  "--add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED",
  "--add-opens=java.base/sun.nio.ch=ALL-UNNAMED",
  "--add-opens=java.base/sun.nio.cs=ALL-UNNAMED",
  "--add-opens=java.base/sun.security.action=ALL-UNNAMED",
  "--add-opens=java.base/sun.util.calendar=ALL-UNNAMED",
  "-Dfile.encoding=UTF-8"
)

// Windows-specific Hadoop configuration
lazy val windowsJavaOptions = {

  val isWindows =
    sys.props("os.name").toLowerCase.contains("windows")

  if (isWindows) {

    sys.env.get("HADOOP_HOME").toSeq.flatMap { home =>

      Seq(
        s"-Dhadoop.home.dir=$home",
        s"-Djava.library.path=$home/bin"
      )
    }

  } else {

    Seq.empty[String]
  }
}

// Optional Spark temporary directory
lazy val sparkLocalOptions = {

  sys.env.get("SPARK_LOCAL_DIRS").toSeq.map { path =>

    s"-Dspark.local.dir=$path"
  }
}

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

    Compile / run / javaOptions ++=
      sparkJavaOptions ++
        windowsJavaOptions ++
        sparkLocalOptions,

    Test / javaOptions ++=
      sparkJavaOptions ++
        windowsJavaOptions ++
        sparkLocalOptions
  )