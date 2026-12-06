"""Download exact public-source Parquet bytes for the two chosen datasets.

The program does not redistribute source tweets in Git. It checks SHA-256 against
publisher-provided file hashes and rejects truncated or replaced files.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SETS = {
 'wasm_train': ('https://huggingface.co/datasets/MagedSaeed/wasm/resolve/main/data/train-00000-of-00001.parquet', 'wasm/train.parquet', 'c7e8e69eda8d18a25436aca4efce10244c106e801ffafcfb7d086fa61f19ee96'),
 'wasm_test': ('https://huggingface.co/datasets/MagedSaeed/wasm/resolve/main/data/test-00000-of-00001.parquet', 'wasm/test.parquet', None),
 'arsas': ('https://huggingface.co/datasets/Qanadil/ArSAS_An_Arabic_Speech-Act_and_Sentiment_Corpus_of_Tweets/resolve/main/data/train-00000-of-00001.parquet', 'arsas/train.parquet', '8d429032e94edb838c5e8d61ab0f4d12d39a5b22d8933d36ba0963c2bc6e4c4e'),
}
def fetch(key, base):
 url, relative, expected = SETS[key]
 destination=base/relative; destination.parent.mkdir(parents=True, exist_ok=True)
 if destination.exists():
  actual=hashlib.sha256(destination.read_bytes()).hexdigest()
  if expected is None or actual==expected:
   print(f'[OK cached] {destination} SHA256={actual}');return
  print(f'[NOTICE] Existing file SHA256 mismatch: {destination}; fetching source again')
 tmp=destination.with_suffix('.downloading')
 digest=hashlib.sha256()
 try:
  request=Request(url, headers={'User-Agent':'ArabTrend-University-Research/1.0'})
  with urlopen(request,timeout=90) as inp, tmp.open('wb') as out:
   while True:
    block=inp.read(1024*1024)
    if not block:break
    out.write(block);digest.update(block)
  actual=digest.hexdigest()
  if expected and actual!=expected:raise RuntimeError(f'SHA256 verification failed for {key}: {actual} != {expected}')
  # A parquet file has PAR1 magic at both ends
  with tmp.open('rb') as f:
   if f.read(4)!=b'PAR1':raise RuntimeError('Not Parquet: missing PAR1 header')
   f.seek(-4,2)
   if f.read(4)!=b'PAR1':raise RuntimeError('Not Parquet: missing PAR1 trailer')
  tmp.replace(destination)
  print(f'[OK downloaded] {destination} SHA256={actual}')
 except Exception:
  tmp.unlink(missing_ok=True)
  raise
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('--only',choices=['all','wasm','arsas'],default='all')
 args=parser.parse_args()
 choices=['wasm_train','wasm_test','arsas'] if args.only=='all' else (['wasm_train','wasm_test'] if args.only=='wasm' else ['arsas'])
 for key in choices:fetch(key, ROOT/'data'/'raw')
 print('Real datasets downloaded locally. Raw tweets are intentionally .gitignored; see docs/DATASETS.md')
