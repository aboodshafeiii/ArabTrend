"""Publish real prepared WASM JSONL at a controlled rate; event_time = replay time UTC."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
from kafka import KafkaProducer
from dotenv import load_dotenv
load_dotenv()
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_REAL=ROOT/'data'/'processed'/'wasm_replay_json'
REQUIRED={'post_id','text','hashtags','timestamp_source','source_dataset'}

def source_files(path:Path):
 if path.is_file():return [path]
 if path.is_dir():return sorted(path.glob('part-*.json'))
 raise FileNotFoundError(f'No real prepared WASM at {path}. Run download + PrepareWasm first.')

def send(path:Path, rate:float, brokers:str, topic:str, limit:int=0):
 if rate<=0:raise ValueError('rate must be positive')
 files=source_files(path)
 if not files:raise FileNotFoundError(f'No part-*.json in {path}; run PrepareWasm')
 client=KafkaProducer(bootstrap_servers=[x.strip() for x in brokers.split(',')],
   value_serializer=lambda d:json.dumps(d,ensure_ascii=False).encode('utf-8'),acks='all',retries=5)
 n=0
 try:
  for file in files:
   with file.open(encoding='utf-8') as fd:
    for line in fd:
     if not line.strip():continue
     row=json.loads(line)
     missing=REQUIRED-row.keys()
     if missing:raise ValueError(f'{file}: missing {sorted(missing)}')
     row['event_time']=datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
     row['timestamp_source']='simulated'
     if not isinstance(row['hashtags'],list):raise ValueError('hashtags must be list')
     client.send(topic,value=row).get(timeout=30)
     n+=1
     if n%100==0:print(f'Sent {n} real WASM posts')
     if limit and n>=limit:break
     time.sleep(1/rate)
   if limit and n>=limit:break
  client.flush(timeout=30)
 finally:client.close(timeout=30)
 print(f'REPLAY_COMPLETE count={n} source=WASM topic={topic}')
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('--file',type=Path,default=DEFAULT_REAL)
 p.add_argument('--rate',type=float,default=10.0)
 p.add_argument('--limit',type=int,default=0,help='0 = all real WASM posts')
 p.add_argument('--brokers',default=os.getenv('KAFKA_BOOTSTRAP_SERVERS','localhost:19092'))
 p.add_argument('--topic',default=os.getenv('KAFKA_TOPIC','arabtrend-posts'))
 a=p.parse_args();send(a.file,a.rate,a.brokers,a.topic,a.limit)
