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

# Test database only
db = client["arabtrend_test"]


def timestamp(hour, minute):

    return datetime(
        2026, 12, 10,
        hour, minute,
        tzinfo=timezone.utc
    )


now = datetime.now(timezone.utc)


# ==========================================
# CMS Demo Data
# ==========================================

cms_data = [

    {
        "hashtag": "فلسطين",
        "window_start": timestamp(10, 0),
        "window_end": timestamp(10, 5),
        "exact_count": 150,
        "estimated_count": 153,
        "updated_at": now
    },

    {
        "hashtag": "التكنولوجيا",
        "window_start": timestamp(10, 0),
        "window_end": timestamp(10, 5),
        "exact_count": 90,
        "estimated_count": 92,
        "updated_at": now
    },

    {
        "hashtag": "الرياضة",
        "window_start": timestamp(10, 0),
        "window_end": timestamp(10, 5),
        "exact_count": 50,
        "estimated_count": 50,
        "updated_at": now
    },

    {
        "hashtag": "فلسطين",
        "window_start": timestamp(10, 5),
        "window_end": timestamp(10, 10),
        "exact_count": 40,
        "estimated_count": 41,
        "updated_at": now
    },

    {
        "hashtag": "التكنولوجيا",
        "window_start": timestamp(10, 5),
        "window_end": timestamp(10, 10),
        "exact_count": 140,
        "estimated_count": 143,
        "updated_at": now
    },

    {
        "hashtag": "الاقتصاد",
        "window_start": timestamp(10, 5),
        "window_end": timestamp(10, 10),
        "exact_count": 80,
        "estimated_count": 80,
        "updated_at": now
    }
]


# ==========================================
# HLL Demo Data
# ==========================================

hll_data = [

    {
        "window_start": timestamp(10, 0),
        "window_end": timestamp(10, 5),
        "exact_distinct": 290,
        "estimated_distinct": 287,
        "updated_at": now
    },

    {
        "window_start": timestamp(10, 5),
        "window_end": timestamp(10, 10),
        "exact_distinct": 260,
        "estimated_distinct": 263,
        "updated_at": now
    }
]


# ==========================================
# Create Unique Indexes
# ==========================================

db.streaming_cms.create_index(
    [
        ("hashtag", 1),
        ("window_start", 1),
        ("window_end", 1)
    ],
    unique=True
)

db.streaming_hll.create_index(
    [
        ("window_start", 1),
        ("window_end", 1)
    ],
    unique=True
)


# ==========================================
# Insert or Update CMS
# ==========================================

cms_operations = [

    UpdateOne(
        {
            "hashtag": doc["hashtag"],
            "window_start": doc["window_start"],
            "window_end": doc["window_end"]
        },
        {"$set": doc},
        upsert=True
    )

    for doc in cms_data
]

db.streaming_cms.bulk_write(cms_operations)


# ==========================================
# Insert or Update HLL
# ==========================================

hll_operations = [

    UpdateOne(
        {
            "window_start": doc["window_start"],
            "window_end": doc["window_end"]
        },
        {"$set": doc},
        upsert=True
    )

    for doc in hll_data
]

db.streaming_hll.bulk_write(hll_operations)


print("===== DEMO DATA INSERTED =====")

print(
    "CMS Documents:",
    db.streaming_cms.count_documents({})
)

print(
    "HLL Documents:",
    db.streaming_hll.count_documents({})
)

print("PROBABILISTIC_DEMO_SUCCESS")

client.close()