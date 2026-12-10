
import os
import pandas as pd
import streamlit as st

from pymongo import MongoClient
from bson.decimal128 import Decimal128
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://127.0.0.1:27018"
)
DB_NAME = os.getenv("DASHBOARD_DB", "arabtrend")


@st.cache_resource
def get_client():
    return MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000
    )


def get_database():
    return get_client()[DB_NAME]


def check_connection():
    get_client().admin.command("ping")
    return True

@st.cache_data(ttl=10)
def get_collection(collection_name):
    db = get_database()

    documents = list(
        db[collection_name].find({}, {"_id": 0})
    )

    # Convert MongoDB Decimal128 to Python float
    for document in documents:
        for key, value in document.items():
            if isinstance(value, Decimal128):
                document[key] = float(value.to_decimal())

    return pd.DataFrame(documents)


def get_summary():
    return get_collection("batch_summary")


def get_hashtag_counts():
    df = get_collection("batch_hashtag_counts")

    if not df.empty:
        df = df.sort_values(
            ["post_count", "hashtag"],
            ascending=[False, True]
        )

    return df


def get_top_hashtags():
    df = get_collection("batch_top_hashtags")

    if not df.empty:
        df = df.sort_values(
            ["post_count", "hashtag"],
            ascending=[False, True]
        )

    return df


def get_hashtag_percentages():
    df = get_collection("batch_hashtag_percentages")

    if not df.empty:
        df = df.sort_values(
            ["percentage", "hashtag"],
            ascending=[False, True]
        )

    return df


def get_hashtag_ranking():
    df = get_collection("batch_hashtag_ranking")

    if not df.empty:
        df = df.sort_values(
            ["hashtag_rank", "hashtag"]
        )

    return df
