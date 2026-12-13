# ArabTrend — Arabic Hashtag Trends & Sentiment Analytics

**Big Data Engineering | Fall 2026 | An-Najah National University**

ArabTrend is an end-to-end local big-data analytics system for replaying real Arabic social-media posts, identifying hashtag trends, estimating frequencies and unique users/posts with probabilistic data structures, and displaying sentiment and other insights in an interactive dashboard.

The core pipeline uses **Apache Kafka (KRaft), Apache Spark (Scala), Spark Structured Streaming, Spark SQL, Count-Min Sketch, HyperLogLog, MongoDB, and Streamlit**. An additional sentiment-analysis pipeline uses **Spark MLlib** trained on the **ArSAS** Arabic sentiment dataset.

> **Data interpretation:** WASM records are replayed with simulated event timestamps. Five-minute streaming windows therefore represent **replay-time trends**, not the original historical posting times. Dataset totals may differ from the published source due to preprocessing and deduplication.

## 1. Features

- Preprocess real Arabic posts from **WASM** using Scala Spark.
- Replay prepared JSON events into Kafka at a configurable rate using Python.
- Process Kafka events with Scala Spark Structured Streaming and five-minute windows.
- Use **Count-Min Sketch (CMS)** to approximate hashtag frequencies and **HyperLogLog (HLL)** to approximate distinct post counts.
- Compare probabilistic estimates with exact values and support error/memory/runtime benchmarks.
- Run Spark SQL batch analytics for hashtag counts, rankings, and percentages.
- Train a sentiment model on **ArSAS**, apply it to WASM posts, and aggregate sentiment by hashtag.
- Store batch, sentiment, and streaming results in **MongoDB**.
- Explore results in a multi-page **Streamlit** dashboard.

## 2. Architecture

```text
WASM dataset ──> Scala Spark preprocessing ──> Prepared JSON
                                                  │
                                                  v
                                           Python replay producer
                                                  │
                                                  v
                                            Kafka (KRaft)
                                                  │
                                                  v
                                   Scala Spark Structured Streaming
                                    ├── Exact windowed counts
                                    ├── Count-Min Sketch (CMS)
                                    └── HyperLogLog (HLL)
                                                  │
                                                  v
                                               MongoDB
                                                  │
                                                  v
                                         Streamlit dashboard

ArSAS ──> Scala Spark MLlib training ──> Sentiment model
                                              │
Prepared WASM JSON ──> Scala Spark inference ──> Sentiment analytics
                                              │
                                              v
                                           MongoDB

Prepared WASM JSON ──> Spark SQL batch analytics ──> MongoDB
```

## 3. Technology Stack

| Component | Technology |
|---|---|
| Primary processing | Scala 2.12.18, Apache Spark 3.5.7 |
| Streaming | Spark Structured Streaming, Apache Kafka 3.9.1 (KRaft) |
| Probabilistic structures | Custom Scala CMS and HLL |
| Sentiment analysis | Spark MLlib |
| Producer and dashboard | Python 3, Streamlit, Plotly |
| Database | MongoDB 8.0, MongoDB Spark Connector |
| Containerization | Docker Compose |
| Build and testing | sbt, ScalaTest, Python unittest |

## 4. Requirements

Install the following before running the project locally:

- **Java JDK 17** (check with `java -version`; make sure `JAVA_HOME` points to JDK 17).
- **sbt** compatible with the repository's `project/build.properties` (or an equivalent installed sbt launcher).
- **Python 3.10+**, with `py` or `python` on PATH.
- **Docker Desktop** with Docker Compose enabled and running.
- Internet access for the first build, container downloads, Python dependencies, and original datasets.
- Sufficient free disk space and memory for Spark, Kafka, MongoDB, model training, and dataset processing.

Run all commands from the **repository root** in PowerShell unless stated otherwise.

## 5. Installation

### Step 1 — Clone the repository

```powershell
git clone https://github.com/aboodshafeiii/ArabTrend.git
cd ArabTrend
```

### Step 2 — Create a Python virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-producer.txt
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
.\.venv\Scripts\python.exe -m pip install streamlit-option-menu
```

The final package above is needed by the dashboard's navigation component in the reviewed code snapshot. If a dependency installation fails, inspect the currently committed dependency versions and the Python environment.

### Step 3 — Start infrastructure

```powershell
docker compose up -d
docker compose ps
```

Expected local endpoints:

- Kafka external broker: `localhost:19092`
- MongoDB: `mongodb://127.0.0.1:27018`
- MongoDB database: `arabtrend`

Create the Kafka topic:

```powershell
docker exec arabtrend-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic arabtrend-posts --partitions 3 --replication-factor 1
```

### Step 4 — Download the published datasets

```powershell
.\.venv\Scripts\python.exe scripts/download_real_data.py
```

The downloader stores publisher files under `data/raw/`. See [`docs/DATASETS.md`](docs/DATASETS.md) for data-source URLs, assumptions, and reproducibility notes. Raw data and generated model files are not included in the Git repository.

### Step 5 — Prepare WASM data with Spark

```powershell
sbt "runMain arabtrend.preprocessing.PrepareWasm"
```

Expected output: `data/processed/wasm_replay_json/` with Spark JSON part files. The producer uses these files, not the original Parquet files.

## 6. Run the Complete System

The following workflow runs the main components from the checked-in source. **Use separate PowerShell windows for the long-running streaming process and the producer.** Start Kafka and MongoDB first as shown above.

### A. Compute batch analytics and save to MongoDB

```powershell
sbt "runMain arabtrend.database.MongoDBWriter"
```

This writes batch summary and hashtag statistics to the `arabtrend` database.

### B. Train and apply the optional sentiment model

Train using ArSAS (first time or when rebuilding the model):

```powershell
sbt "runMain arabtrend.ml.SentimentTrainer"
```

Classify prepared WASM records:

```powershell
sbt "runMain arabtrend.ml.SentimentPredictor"
```

Save sentiment analytics to MongoDB:

```powershell
sbt "runMain arabtrend.database.SentimentMongoWriter"
```

The default generated model directory is `models/sentiment/`, and predicted records are saved under `data/processed/wasm_with_sentiment/`.

### C. Start real-time Kafka → Spark → MongoDB processing

In **PowerShell window A**, set the topic and start the sketch-enabled streaming job:

```powershell
$env:KAFKA_BOOTSTRAP_SERVERS = "localhost:19092"
$env:KAFKA_TOPIC = "arabtrend-posts"
$env:MONGO_URI = "mongodb://127.0.0.1:27018"
$env:SPARK_MASTER = "local[*]"
$env:SPARK_SHUFFLE_PARTITIONS = "4"
$env:CMS_EPSILON = "0.01"
$env:CMS_DELTA = "0.001"
$env:HLL_PRECISION = "12"
sbt "runMain arabtrend.database.StreamingMongoJob arabtrend checkpoints/readme-sketches sketches"
```

Keep this window open. Wait for the `STREAMING QUERY STARTED` message before producing data.

In **PowerShell window B**, replay real prepared WASM events into the same topic:

```powershell
.\.venv\Scripts\python.exe producer/kafka_producer.py --topic arabtrend-posts --rate 10 --limit 1000
```

The `--limit 1000` value is a small demonstration run. Remove `--limit` to replay all prepared records. The rate can be adjusted; producing 1,000 events does **not** guarantee a finalized five-minute window. The sketch-enabled streaming query uses five-minute event-time windows and a ten-minute watermark, so results can appear later than the first Kafka messages.

**Important:** Use a fresh checkpoint path for a new, incompatible streaming experiment, but never remove checkpoints while a streaming job is running. The producer and Spark must use the **same Kafka topic**.

### D. Open the dashboard

In **PowerShell window C**:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Open **http://localhost:8501** in the browser. The dashboard reads results from MongoDB and provides batch trends, sentiment views, live streaming views, probabilistic analysis, and benchmarking visualizations where data is available.

## 7. Observed Project Results

The latest successful local batch and sentiment run processed **91,274 prepared WASM posts**. The following results were observed during that run:

| Metric | Observed value |
|---|---:|
| Prepared WASM posts analyzed | 91,274 |
| Negative sentiment | 39,231 (42.98%) |
| Neutral sentiment | 31,283 (34.27%) |
| Positive sentiment | 20,760 (22.74%) |
| Average model confidence | approximately 0.6563 |
| Unique annotated hashtags | 87 |

**Average prediction confidence is not classification accuracy.** These are run-specific observations, not a promise that every future run or dataset revision will yield identical counts.

Local MongoDB checks also found **43 records in `streaming_cms` and 4 in `streaming_hll`**. These counts confirm that sketch results had been stored; they do **not** by themselves prove those documents were produced by the most recent streaming session.

## 8. Probabilistic Methods

### Count-Min Sketch (CMS)

CMS estimates hashtag frequencies using a compact counter table. Project defaults:

- `CMS_EPSILON=0.01`
- `CMS_DELTA=0.001`
- `CMS_ROWS_PER_WINDOW=20` (maximum number of returned candidate rows per window in the sketch workflow)

The theoretical counter-table dimensions are `ceil(e / epsilon)` by `ceil(-ln(delta))`. The approximate frequency can overestimate the exact count because of hash collisions. See [`docs/PROBABILISTIC.md`](docs/PROBABILISTIC.md) for assumptions and details.

### HyperLogLog (HLL)

HLL estimates the number of distinct post IDs with fixed-size registers. The default precision is `HLL_PRECISION=12`, corresponding to **4,096 registers**, with expected relative standard error of about **1.63%** under standard assumptions. This is a statistical expectation, not an error bound on every observed run.

For a source-level discussion of exact versus approximate computations, error, memory, and benchmarking methodology, see [`docs/PROBABILISTIC.md`](docs/PROBABILISTIC.md).

## 9. Verification and Tests

Run Scala tests:

```powershell
sbt test
```

Run the producer unit tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Local checks previously completed **15/15 Scala tests** and **1/1 Python producer test**, but rerun tests after new code or dependency changes.

Verify MongoDB collections:

```powershell
docker exec arabtrend-mongodb mongosh --quiet --eval "let d=db.getSiblingDB('arabtrend'); for (let n of ['batch_summary','sentiment_distribution','streaming_cms','streaming_hll']) print(n + ': ' + d.getCollection(n).countDocuments({}))"
```

## 10. Project Structure

```text
ArabTrend/
├── build.sbt                        # Scala/Spark dependencies
├── docker-compose.yml               # Kafka (KRaft) and MongoDB
├── producer/                        # Python Kafka producer and replay control
├── dashboard/                       # Streamlit UI and analytics pages
├── scripts/                         # Dataset download and demo data scripts
├── src/main/scala/arabtrend/
│   ├── preprocessing/               # WASM preparation and Arabic text cleaning
│   ├── streaming/                   # Kafka reader and Structured Streaming
│   ├── analytics/                   # Spark SQL and sentiment aggregations
│   ├── probabilistic/               # CMS, HLL, windowed sketches, benchmarks
│   ├── database/                    # MongoDB batch and streaming writers
│   └── ml/                          # ArSAS model training and predictions
├── src/test/scala/                  # Scala automated tests
├── tests/                           # Python producer tests
├── docs/                            # Technical docs and final report
│   └── ArabTrend_Report_2026.pdf    # Final project report (merged into main)
└── README.md
```

Generated or machine-specific directories such as `data/raw/`, `data/processed/`, `models/`, `checkpoints/`, `.venv/`, and `logs/` are kept out of version control where applicable.

## 11. Team Contributions

| Team member | Main responsibility |
|---|---|
| **Abd Alkareem Marwan Shafie** | Team leadership; Arabic preprocessing; Spark MLlib sentiment training and prediction; integration and verification |
| **Rahaf Najeh Ahmad Haj Ali** | Kafka producer/integration, Spark Structured Streaming, and associated pipeline work |
| **Mohammed Shalapi** | Count-Min Sketch, HyperLogLog, probabilistic evaluations, and database integration |
| **Shuroq Haythem Enab** | Streamlit dashboard, visualizations, and analytics presentation |

All team contributions were integrated through the university GitHub repository and pull-request workflow.

## 12. Documentation

- [Final project report (PDF)](docs/ArabTrend_Report_2026.pdf)
- [Dataset sources and licensing considerations](docs/DATASETS.md)
- [Probabilistic methods and benchmarks](docs/PROBABILISTIC.md)
- [Data schema and contract](docs/data_contract.md)
- [Analytics and dashboard](docs/ANALYTICS_AND_DASHBOARD.md)
- [Team ownership](docs/team_ownership.md)

## 13. Limitations and Reproducibility Notes

- Replay timestamps are generated during Kafka publication; they are **not** the original tweet publication timestamps.
- Original datasets must be downloaded from their publishers; do not redistribute their contents without checking their licenses and usage permissions.
- MongoDB and Kafka run locally for the course demonstration; the Docker configuration is **not** a production-hardened deployment.
- Training and Spark startup times depend on available RAM/CPU, local Java configuration, and cached dependencies.
- Sketch error estimates and benchmark timings depend on the data, selected parameters, and environment. Do not interpret theoretical error as a guarantee for each run.

## 14. Stop Local Services

Stop the producer and streaming jobs with **Ctrl+C** in their respective terminals, then stop the containers:

```powershell
docker compose down
```

Avoid `docker compose down -v` unless you deliberately want to erase persistent Kafka and MongoDB volumes.

---

**ArabTrend — Big Data Engineering Course Project, An-Najah National University, Fall 2026.**
