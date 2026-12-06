# Module owners (branch convention)
- Kareem (`kareem`): `src/main/scala/arabtrend/preprocessing/`, `producer/`, `src/main/scala/arabtrend/ml/` **all** AI data preparation, training, feature engineering, evaluation, model inference, and inference integration. Also shared project coordination.
- Rahaf (`rahaf`): `src/main/scala/arabtrend/streaming/`: Kafka reader, parser, stateful event-time windows, watermark, checkpoint, delivery of results to downstream stages.
- Shuroq (`shuroq`): `src/main/scala/arabtrend/analytics/`, `src/main/scala/arabtrend/database/`, `dashboard/`: Spark SQL/batch, MongoDB, Streamlit visualization. Display Kareem sentiment results but do NOT implement ML logic.
- Mohammed (`mohammed`): `src/main/scala/arabtrend/probabilistic/`: Count-Min Sketch, HyperLogLog, integration with Spark, exact comparisons and error/memory/time benchmarks.
- All: test own work, PR integration, report contribution, viva preparation.

Everyone downloads **real WASM** source using `py scripts/download_real_data.py`. ArSAS is for Kareem's AI only. Upstream schema is in `docs/data_contract.md`. No need to wait for Kareem to manually send transformed files: Rahaf can start against the real-source preparation job currently on main.
