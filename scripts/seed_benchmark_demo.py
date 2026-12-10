import os

from datetime import datetime, timezone
from pymongo import MongoClient, UpdateOne
from dotenv import load_dotenv


load_dotenv()

client = MongoClient(
    os.getenv(
        "MONGO_URI",
        "mongodb://127.0.0.1:27018"
    ),
    serverSelectionTimeoutMS=5000
)

db = client["arabtrend_test"]

now = datetime.now(timezone.utc)


# Synthetic demonstration data only

rows = [

    # CMS
    ("Count-Min Sketch", 1000,
     25.0, 12.0, 120000, 80000),

    ("Count-Min Sketch", 10000,
     180.0, 70.0, 900000, 80000),

    ("Count-Min Sketch", 50000,
     850.0, 280.0, 4500000, 80000),

    ("Count-Min Sketch", 91274,
     1600.0, 500.0, 8200000, 80000),

    # HLL
    ("HyperLogLog", 1000,
     20.0, 9.0, 100000, 16384),

    ("HyperLogLog", 10000,
     140.0, 45.0, 850000, 16384),

    ("HyperLogLog", 50000,
     700.0, 190.0, 4200000, 16384),

    ("HyperLogLog", 91274,
     1350.0, 340.0, 7600000, 16384)
]


db.performance_benchmark.create_index(
    [
        ("algorithm", 1),
        ("dataset_size", 1)
    ],
    unique=True
)


operations = []

for row in rows:

    document = {

        "algorithm": row[0],

        "dataset_size": row[1],

        "exact_time_ms": row[2],

        "approx_time_ms": row[3],

        "exact_memory_bytes": row[4],

        "approx_memory_bytes": row[5],

        "updated_at": now
    }

    operations.append(

        UpdateOne(
            {
                "algorithm": document["algorithm"],
                "dataset_size": document["dataset_size"]
            },
            {"$set": document},
            upsert=True
        )
    )


db.performance_benchmark.bulk_write(
    operations
)

print("===== BENCHMARK DEMO INSERTED =====")

print(
    "Benchmark Documents:",
    db.performance_benchmark.count_documents({})
)

print("BENCHMARK_DEMO_SUCCESS")

client.close()