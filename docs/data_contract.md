# ArabTrend data contract v1 — REAL WASM

**Fixed data source:** WASM, not invented examples. **ML source:** ArSAS, owned solely by Kareem.

Kafka topic: `arabtrend-posts`, JSON UTF-8 one record per message. Field schema:
- `post_id`: string (WASM's `tweet_id`, cast to STRING)
- `text`: string (WASM's `Tweet`, cleaned)
- `hashtags`: array of strings, initially *one* annotated WASM `Hashtag` per record without leading #. This is an annotated label, not necessarily all surface hashtags appearing in text.
- `event_time`: UTC ISO-8601 timestamp; assigned by producer at publish time
- `timestamp_source`: `simulated`; historical tweet posting time is not supplied in selected WASM fields
- `source_dataset`: `WASM`

**Meaning of counts:** count each annotated hashtag once per post, not multiple times if mentioned in text. 5-min event-time window / 10-min watermark initial defaults; modify only by shared PR. Compare CMS to exact counts on the SAME records and windows. HLL distinct post_ids, not invent unique users.

Downstream Spark window results: `hashtag`, `count`, `window_start`, `window_end`. Shuroq/Mohammed coordinate Mongo/sketch result fields in a separate shared PR.
Host Kafka: `localhost:19092` / MongoDB: `localhost:27018`; Docker Kafka: `kafka:9092` / MongoDB `mongodb:27017`.
