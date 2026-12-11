# Count-Min Sketch, HyperLogLog, and Spark benchmarks

ArabTrend uses Count-Min Sketch (CMS) to estimate the frequency of annotated WASM hashtags and
HyperLogLog (HLL) to estimate the number of distinct `post_id` values. An occurrence follows the
shared parser's rule of one per valid annotated label per input post, even if the label appears twice
in that post's array. Replaying a Kafka record at a new offset creates another occurrence for CMS.
HLL counts the ID once within the window for posts with at least one valid annotated label.
The dataset supplies post IDs and replay timestamps. See the [data contract](data_contract.md).

Spark's built-in `count_min_sketch` returns a serialized Spark sketch, and
`approx_count_distinct` exposes an HLL++ estimate. Spark also provides binary HLL aggregates
and unions. ArabTrend uses direct Scala implementations to make the counter updates, register
ranks, merge rules and memory costs visible in code and testable outside a Spark session.
[Spark 3.5.7 built-in functions](https://spark.apache.org/docs/3.5.7/sql-ref-functions-builtin.html)

## Count-Min Sketch

For error tolerance ε and failure probability δ, the sketch has width `w = ceil(e / ε)` and depth
`d = ceil(-ln δ)`. Each row hashes a UTF-8 hashtag to one of its `w` counters. A positive update
increments all `d` counters by its weight. The minimum of those counters is the estimated frequency.
Tables with matching dimensions and hashing merge by addition. With nonnegative weights the
estimate always satisfies `f ≤ estimate`. With independent rows and pairwise-independent hashes
within each row,
for a fixed query `estimate ≤ f + εN` with probability at least `1 − δ`, where `N` is the total
weight of all labels. This is an additive bound, so rare labels can have large relative errors.
Each row hashes the UTF-8 value with a fixed-width row and retry prefix using SHA-256.
Rejection sampling avoids modulo bias when mapping 63 hash bits to a bucket. The error probability
describes the ideal hash model. The deterministic SHA-256 construction models its assumptions and
gives reproducible results. [Cormode and Muthukrishnan, 2005](https://cs.au.dk/~gerth/madalgo/old-madalgo.au.dk/img/SumSchoo2007_Lecture%20slides/Bibliography/p14_Cormode_JAl_05.pdf)

With input length `L` in bytes, updates and lookups take expected `O(d × (L + 1))` time.
Merging takes `O(wd)`.
The table uses `8wd` bytes of counter storage. Both ε and δ must be in `(0, 1)`. The table is capped
at 32 MiB per sketch. Negative weights and updates or merges exceeding `Long.MaxValue` are rejected.
CMS answers point queries for supplied hashtags. In the streaming comparison, the exact counts
provide the candidate labels, with up to 20 per window by default.

## HyperLogLog

With precision `p`, HLL has `m = 2^p` byte registers. The high `p` bits of a stable 64-bit hash select
a register. The register stores the maximum observed rank, which is one plus the number of leading
zeroes in the remaining hash bits. Duplicates generate the same register and rank. Sketches with
matching precision merge by register-wise maximum. Given registers `M[j]`, the raw estimate is
`E = α_m × m² / Σ 2^(−M[j])`. When `E ≤ 2.5m` and `V` registers are empty, the implementation
uses the linear-counting estimate `m × ln(m/V)`. This gives zero on empty input. Expected relative
standard error is about `1.04 / sqrt(m)` under the usual hash assumptions. This is a standard
deviation, and a particular input can produce a larger error. [Flajolet et al., 2007](https://algo.inria.fr/flajolet/Publications/FlFuGaMe07.pdf)

A register update takes `O(1)` after hashing. Merging and estimating take `O(m)`. Register
storage is `m` bytes. Precision ranges from 4 to 18. Large-range hash-saturation correction
and HLL++ bias tables are outside the implementation's intended WASM cardinality range.

## Streaming and MongoDB

`StreamingMongoJob` accepts an optional third argument, `sketches`. It uses the existing shared
Spark session, Kafka reader, WASM parser, and hashtag expansion. In this mode the query maintains
exact state by five-minute window and entity key. The ten-minute watermark closes a window
when enough newer event time has arrived. A finalized batch can contain zero or more windows.
There is one Kafka query. The existing update-mode job remains available with its original
two arguments and its own checkpoint.

```mermaid
flowchart LR
    WASM[Prepared WASM posts] --> Replay[Python replay]
    Replay --> Kafka[Kafka KRaft]
    Kafka --> Parser[Shared Scala parser]
    Parser --> Windows[Finalized Spark windows]
    Windows --> Exact[Exact hashtag counts]
    Windows --> Sketches[Partition sketches and window merges]
    Exact --> Mongo[MongoDB]
    Sketches --> Mongo
    Mongo --> Dashboard[Streamlit]
```

For each finalized window, Spark partitions build CMS and HLL summaries from the finalized keys.
Adding an exact hashtag count as a CMS weight gives the same counters as inserting every occurrence.
Inserting each distinct post ID once gives the same HLL registers as inserting all its occurrences.
Spark merges the partial summaries by window. Candidate selection keeps a bounded set of the most
frequent exact hashtags, breaking ties by descending hashtag string. Full posts and exact keys stay
on Spark executors. This demonstration mode stores one exact state key per distinct hashtag and
post ID in each open window. Its state grows with the number of distinct keys. A production
approximation would update sketch state directly from events and use a bounded source of hashtag
candidates. `SparkSketches` and the benchmark already build bounded summaries directly from the
batch input. Their memory estimates describe that sketch payload.

The job uses the existing MongoDB writers. All exact hashtag counts go to
`streaming_hashtag_counts`. Selected hashtag comparisons go to `streaming_cms` and distinct-post
comparisons go to `streaming_hll`. The existing dashboard reads these field names. Each collection
uses replacement upserts keyed by window bounds and, for hashtag rows, by hashtag. Sketches mode
creates matching unique indexes before starting the query. Its MongoDB role needs permission
to create indexes. Existing duplicate keys must be resolved before indexing can succeed.
A retried micro-batch recomputes the same finalized estimates and replaces its rows. Retry can
refresh `updated_at`. The collections are written independently, so a failed batch can be
partially visible until retry. Use one writer per database/window, and keep the same sketch
configuration, implementation version, and dedicated checkpoint across restarts.
[MongoDB compound unique indexes](https://www.mongodb.com/docs/manual/core/index-unique/create-compound/)

Closing a window depends on the arrival of newer event timestamps. A stopped replay can leave
recent windows open. There is no cumulative estimate across windows. [Spark 3.5.7 Structured Streaming guide](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html)

| Environment variable | Default | Effect |
| --- | ---: | --- |
| `CMS_EPSILON` | 0.01 | Counter width and additive error target |
| `CMS_DELTA` | 0.001 | Counter depth and failure probability in the hash model |
| `HLL_PRECISION` | 12 | Number of register index bits |
| `CMS_ROWS_PER_WINDOW` | 20 | Number of hashtag comparison rows, from 1 to 1000 |
| `SPARK_MASTER`, `SPARK_SHUFFLE_PARTITIONS` | `local[*]`, 2 | Shared Spark configuration |
| `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_TOPIC` | `localhost:19092`, `arabtrend-posts` | Shared Kafka source |
| `MONGO_URI` | `mongodb://127.0.0.1:27018` | MongoDB connection used by the existing writers |

## Build and run

Run from the repository root with Java 17 and sbt 1.10.11. On Windows, configure the existing
`HADOOP_HOME` setting for Hadoop's local filesystem support if needed.
The shared build pins Scala 2.12.18, Spark 3.5.7, and MongoDB Spark Connector 10.7.0.
The Spark Kafka connector resolves Kafka client 3.4.1 and connects to the Compose Kafka 3.9.1 broker.

```powershell
sbt compile test
sbt "testOnly arabtrend.probabilistic.SketchSpec arabtrend.streaming.SketchStreamingSpec"

py scripts/download_real_data.py --only wasm
sbt "runMain arabtrend.preprocessing.PrepareWasm"
docker compose up -d
docker exec arabtrend-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic arabtrend-posts --partitions 3 --replication-factor 1

# Terminal A
sbt "runMain arabtrend.database.StreamingMongoJob arabtrend checkpoints/streaming-sketches-v1 sketches"

# Terminal B
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-producer.txt
.\.venv\Scripts\python.exe producer/kafka_producer.py --rate 10

# Optional dashboard, in terminal C
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
$env:DASHBOARD_DB = 'arabtrend'
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Keep replay running past the first window's end plus the watermark delay to see finalized rows.
Kafka stays in KRaft mode. The sentiment and batch analytics jobs can be run separately
through their existing entry points. See [Analytics and Dashboard](ANALYTICS_AND_DASHBOARD.md).

Local verification passed all 15 Scala tests and the existing Python producer test.
The sketch suites check known counts, duplicates, empty inputs, parameter validation,
serialization, compatible merges, and distributed Spark execution. The streaming test
restarts from a checkpoint, injects a sink failure, verifies that the retried batch has
the same estimates, and checks that Spark drops expired input.
A separate smoke check used a local Kafka 3.9.1 KRaft broker and MongoDB 8.0. It published
prepared WASM records with controlled replay timestamps and verified update mode with
`sketches` omitted. With sketches enabled, a MongoDB validator rejected the HLL write after
the first two writes succeeded. Restarting from the same checkpoint preserved the existing
document IDs and filled the missing result. MongoDB rejected duplicate logical keys in all
three collections. The existing Streamlit Probabilistic Analytics page rendered both sketches
from the recovered test data.

## Benchmark

```powershell
$env:SPARK_MASTER = 'local[4]'
$env:SPARK_SHUFFLE_PARTITIONS = '4'
sbt "runMain arabtrend.probabilistic.SketchBenchmark data/outputs/sketch-benchmark-reviewed.csv synthetic 10000,100000,1000000 4 1 3"
sbt "runMain arabtrend.probabilistic.SketchBenchmark data/outputs/sketch-benchmark-wasm-reviewed.csv data/processed/wasm_replay_json 10000,100000,1000000 4 1 3"
```

The arguments are output CSV, input source, comma-separated post counts, partitions,
warm-ups, and measured repeats. The synthetic dataset has duplicate post IDs, frequent
hashtags and a long tail of rare hashtags. WASM uses the prepared JSON and orders by
post ID before selecting rows. Requests above its size are capped at the number available,
with duplicate effective sizes skipped. The input columns are cached in equal numbers of
partitions and materialized before timing. Each method gets its own warm-up. Measured runs rotate
the execution order and report medians of fully evaluated Spark jobs.

The full exact CMS baseline counts every hashtag before returning the bounded probe list
queried against the sketch. The exact-probe baseline filters before counting and validates that
its answers match the full exact baseline. The probe list is known to all methods before timing
and combines 20 popular labels and up to 20
labels selected by a deterministic hash order. HLL processes all post IDs and compares against
Spark's exact distinct count. The memory columns estimate the payload of one sketch or one
logical full exact result, excluding JVM overhead, cached inputs, temporary aggregation and shuffle
buffers. They cannot be read as peak Spark memory. Error columns report means across answers
and maximum absolute error. Relative error is absolute error divided by the exact value
(denominator floored at one). Accuracy is `max(0, 1 − mean relative error)`. Exact-match rate
is the fraction of queries with zero error. The CSV includes actual input sizes, configuration,
memory bases, timings, errors, and accuracy. The existing Performance Benchmark dashboard reads
its own MongoDB collection with one row per algorithm and size. These multi-configuration
results are exported as CSV.

### Measured results

The local run used Spark 3.5.7, Scala 2.12.18, Java 17.0.21.1, Windows 11, four Spark worker
threads and four input partitions. Each row reports the median of three measured runs following
one warm-up. The table uses CMS ε = 0.01, δ = 0.001 and HLL p = 12.

| Source | Posts | CMS full exact / exact probes / sketch (ms) | CMS mean absolute error | HLL exact / sketch (ms) | HLL relative error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic | 10,000 | 313 / 200 / 74 | 13.2 | 415 / 64 | 0.363% |
| Synthetic | 100,000 | 326 / 125 / 194 | 165.1 | 390 / 56 | 0.230% |
| Synthetic | 1,000,000 | 2,062 / 374 / 1,442 | 1,789.7 | 1,455 / 410 | 0.436% |
| WASM | 10,000 | 160 / 138 / 67 | 0 | 300 / 39 | 2.810% |
| WASM | 91,274 | 284 / 175 / 399 | 0 | 415 / 50 | 1.812% |

At one million synthetic posts, the exact HLL baseline found 800,000 IDs and p = 12 estimated
796,509. Increasing precision from 10 to 12 reduced relative error from 1.686% to 0.436% and
increased register payload from 1,024 to 4,096 bytes. The exact distinct key payload was estimated
at 8,688,890 bytes. Tightening CMS from ε = 0.02, δ = 0.01 to the default reduced mean error
from 3,612.2 to 1,789.7 and increased the counter payload from 5,440 to 15,232 bytes. The exact
frequency table's key and counter payload was estimated at 9,444,580 bytes. Many synthetic probe
hashtags occur once, so the CMS mean relative error exceeded 100% even when the absolute error
was below εN. At one million posts the CMS benchmark took 1,442 ms, compared with 2,062 ms
for full exact counting and 374 ms for exact counting of the supplied probes. The probe-only
baseline scans the input and aggregates only the requested labels. CMS builds a summary that
can answer later probes without rescanning the input.

The full prepared WASM input contained 91,274 distinct posts and 97,103 hashtag occurrences.
Both CMS configurations matched all 38 probed hashtags. The exact WASM frequency table's estimated
payload was 3,022 bytes, smaller than either sketch because WASM has few distinct hashtags.
With the default CMS configuration, both exact baselines were faster on the full WASM input.
HLL with p = 12 estimated 92,928 posts and p = 10 estimated 88,761.
At 10,000 WASM posts, p = 10 happened to be closer. The relative standard error describes the
distribution of errors across inputs. Full results are in the locally generated
`data/outputs/sketch-benchmark-reviewed.csv` and `data/outputs/sketch-benchmark-wasm-reviewed.csv`.
