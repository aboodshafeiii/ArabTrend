# ArabTrend — Real-Dataset Team Starter

**Course:** Big Data Engineering — An-Najah National University, Fall 2026.
**Goal:** End-to-end REAL data replay: WASM → Scala Spark preprocessing → Python producer → Kafka/KRaft → Scala Spark Streaming + SQL + CMS/HLL → MongoDB → Streamlit dashboard. Kareem owns optional sentiment **entirely** in Scala Spark MLlib trained on ArSAS.

**Important:** The starter implements source data download, a real-WASM preparation job, a Kafka producer and a Scala Spark stateful-streaming *console* example. It does **not yet** implement SQL, CMS/HLL, MongoDB writes, dashboard, or trained sentiment model. Those are upcoming team deliverables.

## Requirements
- Java 17, sbt 1.10.x, Python 3.10+, Docker Desktop
- Scala 2.12.18, Spark 3.5.7, Kafka 3.9.1 (KRaft), MongoDB 8.0
- Internet for initial Maven/Docker/publisher dataset downloads.

## Quick start from root (PowerShell)
```powershell
# 1. Download REAL publisher data (WASM ~19.3MB, ArSAS ~2.8MB)
py scripts/download_real_data.py

# 2. Preprocess REAL WASM via SCALA SPARK; creates part-*.json for Kafka
sbt "runMain arabtrend.preprocessing.PrepareWasm"

# 3. Start Kafka KRaft + MongoDB
 docker compose up -d
 docker exec arabtrend-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic arabtrend-posts --partitions 3 --replication-factor 1

# 4. Start REAL Scala Structured Streaming (in PowerShell terminal A)
sbt "runMain arabtrend.streaming.KafkaStreamingSmoke"

# 5. Start REAL WASM data replay (in terminal B)
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-producer.txt
.\.venv\Scripts\python.exe producer/kafka_producer.py --rate 10 --limit 100
```
- Default producer sends **all** records if `--limit` omitted. `--limit 100` is real source data at small volume for first smoke validation, not synthetic data.
- Source data stored under `data/raw/` and processed results under `data/processed/`, both ignored in Git; every member can download the **same** source via one command. See [data notes](docs/DATASETS.md).
- For actual 5-minute windows, replay data long enough (not merely a handful of events) to see time window boundaries. This is replay-time analysis, **not historical tweet time**.
- Spark demo currently prints counts only; it does not yet write MongoDB.

## Real data schema and shared work
See [docs/data_contract.md](docs/data_contract.md) and [docs/team_ownership.md](docs/team_ownership.md). Do not edit the same person's module or change field semantics without a PR.

## Git workflow
Merge this shared setup through `setup/starter` PR to `main`. Then each team member updates their personal branch from main and starts the actual task. Everyone commits on their own GitHub account. Do not publish .env secrets, Docker data, compiled jars, or unverified third-party tweet corpora.

## Instructor constraints
Spark-related code in **Scala** per in-class clarification. Producer in Python allowed. Kafka + Spark stateful streaming + Spark SQL batch + probabilistic structure evaluation vs exact (error/memory/time) + MongoDB + visualization mandatory. 5-min in-class Kafka→Spark progress check. Sentiment is an additive feature, never a substitute for core pipeline. Cite sources and acknowledge AI assistance in final report.
