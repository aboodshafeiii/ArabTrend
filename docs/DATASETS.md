# Official ArabTrend data sources / reproducibility

## Main data — WASM
- Canonical published Hugging Face copy: https://huggingface.co/datasets/MagedSaeed/wasm
- 101,099 tweets; 87 annotated hashtags. Remote files: `data/train-00000-of-00001.parquet`, `data/test-00000-of-00001.parquet`.
- Verified preview columns: `Hashtag` (string), `Tweet` (string), `number_of_hashtags`, `tweet_id` (64-bit integer), `original_tweet_cleaned`, `distance_from_original_tweet`.
- **No separate original posting timestamp shown** in the preview: use current UTC replay timestamps with `timestamp_source=simulated`. Do not present window counts as real historical minute-level trends.
- The baseline `PrepareWasm` uses the **annotated `Hashtag` column** (one label per record), *not* a claim to extract every hashtag in `Tweet`. Changing that semantic is Kareem's preprocessing responsibility; coordinate the counting policy first.
- Number of rows after de-duplication can be lower than published rows. The ID remains a *string* to prevent precision errors with large tweet IDs.

## Sentiment training — ArSAS (owned entirely by Kareem)
- Canonical published Hugging Face copy: https://huggingface.co/datasets/Qanadil/ArSAS_An_Arabic_Speech-Act_and_Sentiment_Corpus_of_Tweets
- 18,678 rows; `Tweet_text` and `Sentiment_label` are the main ML fields. Train/eval in Scala Spark MLlib; no other member owns model training/inference.

## One command to download *real files* locally
From repo root on Windows: `py scripts/download_real_data.py`.
No dummy dataset is used by the **real pipeline**. Data will go to `data/raw/wasm/` and `data/raw/arsas/`.
Then build JSON records with `sbt "runMain arabtrend.preprocessing.PrepareWasm"`.

## Public GitHub and redistribution
Source files are **publicly accessible** but the retrieved pages did not establish an explicit redistribution license for the original tweets. Therefore **the starter deliberately does not commit raw tweets into a public GitHub repository**. Each collaborator downloads the exact same original files directly from the named publishers, with SHA-256 verification where available. This also follows the instructor's allowance for a data-download script in lieu of committing a full dataset. Check source license/permissions before republishing raw posts.

## Integrity
The downloader pins publisher-listed SHA256 values for WASM train and ArSAS train; WASM test is checked for valid Parquet structure and downloaded from a fixed official path. For stronger reproducibility, record SHA256 of the test file after first download and pin the repository revision.
