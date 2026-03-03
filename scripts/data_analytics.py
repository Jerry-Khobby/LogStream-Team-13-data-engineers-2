#i would to download the json the data from the minio 
#I would like to clean and validate 
# And I would like to run some very important analytics on it 
#I would like for each of this to have a function because I would importance each into a main.py orchestrator 

# data_analytics.py

import os
import json
from io import BytesIO
from datetime import datetime, timedelta

import pandas as pd
from minio import Minio
from minio.error import S3Error
from dotenv import load_dotenv



# Environment Setup
load_dotenv()

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT")
MINIO_ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
MINIO_SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")
MINIO_BUCKET = os.getenv("MINIO_BUCKET")
MINIO_SECURE = os.getenv("MINIO_SECURE", "False").lower() == "true"

client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
)

VALID_LEVELS = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]



# Download Raw Logs from MinIO


def download_logs_from_minio():
    """
    Downloads all JSON log files from MinIO bucket
    and returns a combined pandas DataFrame.
    """
    objects = client.list_objects(MINIO_BUCKET)

    all_logs = []

    for obj in objects:
        if obj.object_name.endswith(".json"):
            response = client.get_object(MINIO_BUCKET, obj.object_name)
            data = json.load(BytesIO(response.read()))
            all_logs.extend(data)

    df = pd.DataFrame(all_logs)

    print(f"Downloaded {len(df)} records from MinIO")
    return df


def clean_and_validate(df: pd.DataFrame):
    """
    Cleans and validates the log data.
    Removes invalid records.
    """

    initial_count = len(df)

    # Drop completely empty rows
    df = df.dropna(how="all")

    # Validate level
    df = df[df["level"].isin(VALID_LEVELS)]

    # Ensure message is not empty
    df = df[df["message"].notna()]
    df = df[df["message"].str.strip() != ""]

    # Convert timestamp
    df["log_timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")

    # Drop invalid timestamps
    df = df.dropna(subset=["log_timestamp"])

    # Drop duplicates
    df = df.drop_duplicates()

    final_count = len(df)

    print(f"Cleaned dataset: {initial_count} → {final_count} valid records")

    return df



def calculate_error_rate(df: pd.DataFrame):
    """
    Calculates error rate per service in last 24 hours.
    """

    last_24h = datetime.utcnow() - timedelta(hours=24)
    df_recent = df[df["log_timestamp"] >= last_24h]

    result = (
        df_recent.groupby("service")
        .apply(lambda x: (x["level"] == "ERROR").sum() / len(x) * 100)
        .reset_index(name="error_rate_percent")
    )

    print("Error Rate (24h):")
    print(result)

    return result



def most_common_errors(df: pd.DataFrame, top_n=5):
    """
    Returns top N most frequent error messages.
    """

    errors = df[df["level"] == "ERROR"]

    result = (
        errors.groupby("message")
        .size()
        .reset_index(name="occurrences")
        .sort_values(by="occurrences", ascending=False)
        .head(top_n)
    )

    print("Most Common Errors:")
    print(result)

    return result




def log_volume_trends(df: pd.DataFrame):
    """
    Returns hourly log counts.
    """

    df["hour"] = df["log_timestamp"].dt.floor("H")

    result = (
        df.groupby("hour")
        .size()
        .reset_index(name="log_count")
        .sort_values("hour")
    )

    print("Hourly Log Volume:")
    print(result)

    return result