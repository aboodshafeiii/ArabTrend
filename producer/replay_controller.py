"""Start a real WASM Kafka replay with clear command arguments."""
import argparse
import os
from pathlib import Path
from kafka_producer import send, DEFAULT_REAL


def main():
    parser = argparse.ArgumentParser(description="Replay real WASM posts to Kafka")
    parser.add_argument("--file", type=Path, default=DEFAULT_REAL)
    parser.add_argument("--rate", type=float, default=10.0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--brokers", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"))
    parser.add_argument("--topic", default=os.getenv("KAFKA_TOPIC", "arabtrend-posts"))
    args = parser.parse_args()
    # The producer sets the event time when it sends each post.
    send(args.file, args.rate, args.brokers, args.topic, args.limit)


if __name__ == "__main__":
    main()
