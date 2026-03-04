"""
data_analytics.py
Downloads logs from MinIO, cleans/validates them, and runs the four
analytics required by the LogStream MVP spec.

Field contract (matches backend log_entries table):
    id, timestamp, level, source, message, service_name, created_at
"""

import os
import json
from io import BytesIO
from datetime import datetime, timedelta

import pandas as pd
from minio import Minio
from minio.error import S3Error
from dotenv import load_dotenv

load_dotenv()

MINIO_ENDPOINT   = os.getenv("MINIO_ENDPOINT")
MINIO_ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
MINIO_SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")
MINIO_BUCKET     = os.getenv("MINIO_BUCKET")
MINIO_SECURE     = os.getenv("MINIO_SECURE", "False").lower() == "true"

client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
)

VALID_LEVELS = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]

# ---------------------------------------------------------------------------
# 1. Download
# ---------------------------------------------------------------------------

def download_logs_from_minio() -> pd.DataFrame:
    """
    Downloads all JSON log files from MinIO and returns a combined DataFrame.
    Each record must have the backend's field names:
        id, timestamp, level, source, message, service_name, created_at
    """
    objects = client.list_objects(MINIO_BUCKET, recursive=True)
    all_logs = []

    for obj in objects:
        if obj.object_name.endswith(".json"):
            try:
                response = client.get_object(MINIO_BUCKET, obj.object_name)
                data = json.load(BytesIO(response.read()))
                if isinstance(data, list):
                    all_logs.extend(data)
                else:
                    all_logs.append(data)
            except S3Error as e:
                print(f"[WARN] Skipping {obj.object_name}: {e}")

    df = pd.DataFrame(all_logs)
    print(f"[download] {len(df)} raw records from MinIO")
    return df


# ---------------------------------------------------------------------------
# 2. Clean & Validate
# ---------------------------------------------------------------------------

def clean_and_validate(df: pd.DataFrame) -> pd.DataFrame:
    """
    Validates and cleans the raw DataFrame.
    Enforces the same rules the backend's log validation applies:
        - service_name must not be null
        - level must be one of TRACE/DEBUG/INFO/WARN/ERROR
        - message must not be empty
        - timestamp must be parseable
    """
    initial = len(df)

    # ── Required columns check ──────────────────────────────────────────────
    required = {"service_name", "level", "message", "timestamp"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    # ── Drop completely empty rows ───────────────────────────────────────────
    df = df.dropna(how="all")

    # ── service_name ────────────────────────────────────────────────────────
    df = df[df["service_name"].notna() & (df["service_name"].str.strip() != "")]

    # ── Normalize level to uppercase ─────────────────────────────────────────
    df["level"] = df["level"].str.upper().str.strip()
    df = df[df["level"].isin(VALID_LEVELS)]

    # ── message ─────────────────────────────────────────────────────────────
    df = df[df["message"].notna() & (df["message"].str.strip() != "")]

    # ── Parse timestamp (backend stores as ISO string) ───────────────────────
    # Using utc=True then stripping tz ensures consistent naive datetimes throughout
    # the pipeline, so NOW() comparisons in materialized views work correctly.
    df["timestamp"] = (pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dt.tz_localize(None))
    df = df.dropna(subset=["timestamp"])

    # ── Parse created_at if present ──────────────────────────────────────────
    if "created_at" in df.columns:
        df["created_at"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce")

    # ── Ensure source is populated (fall back to service_name) ───────────────
    if "source" not in df.columns:
        df["source"] = df["service_name"]
    else:
        df["source"] = df["source"].fillna(df["service_name"])

    # ── Drop duplicates on natural key ───────────────────────────────────────
    if "id" in df.columns:
        df = df.drop_duplicates(subset=["id"])
    else:
        df = df.drop_duplicates(subset=["service_name", "level", "message", "timestamp"])

    print(f"[validate] {initial} → {len(df)} records after cleaning")
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. Analytics  (match Backend Dev C's API spec exactly)
# ---------------------------------------------------------------------------

def calculate_error_rate(df: pd.DataFrame) -> pd.DataFrame:
    """
    Error rate per service in the last 24 hours.
    Matches Backend Dev C: GET /api/analytics/error-rates
    """
    cutoff = datetime.utcnow().replace(tzinfo=df["timestamp"].dt.tz)
    last_24h = df[df["timestamp"] >= cutoff - timedelta(hours=24)]

    if last_24h.empty:
        print("[analytics] No logs in the last 24h")
        return pd.DataFrame(columns=["service_name", "total", "errors", "error_rate_percent"])

    result = (
        last_24h.groupby("service_name")
        .agg(
            total=("level", "count"),
            errors=("level", lambda x: (x == "ERROR").sum()),
        )
        .assign(error_rate_percent=lambda d: (d["errors"] / d["total"] * 100).round(2))
        .reset_index()
        .sort_values("error_rate_percent", ascending=False)
    )

    print("[analytics] Error Rate (24h):")
    print(result.to_string(index=False))
    return result


def most_common_errors(df: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
    """
    Top N most frequent ERROR messages across all services.
    Matches Backend Dev C: GET /api/analytics/common-errors
    """
    errors = df[df["level"] == "ERROR"]

    if errors.empty:
        print("[analytics] No ERROR records found")
        return pd.DataFrame(columns=["service_name", "message", "occurrences"])

    result = (
        errors.groupby(["service_name", "message"])
        .size()
        .reset_index(name="occurrences")
        .sort_values("occurrences", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )

    print(f"[analytics] Top {top_n} Common Errors:")
    print(result.to_string(index=False))
    return result


def log_volume_trends(df: pd.DataFrame, granularity: str = "hour") -> pd.DataFrame:
    """
    Log volume over time, broken down by service and level.
    Matches Backend Dev C: GET /api/analytics/volume-trends
    granularity: 'hour' | 'day'
    """
    freq = "h" if granularity == "hour" else "D"
    label = "hour" if granularity == "hour" else "day"

    df[label] = df["timestamp"].dt.floor(freq)

    result = (
        df.groupby([label, "service_name", "level"])
        .size()
        .reset_index(name="log_count")
        .sort_values(label)
    )

    print(f"[analytics] Log Volume Trends (by {label}):")
    print(result.head(10).to_string(index=False))
    return result


def service_health_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Per-service health roll-up for the dashboard.
    Matches Backend Dev C: GET /api/health/dashboard
    Columns: service_name, last_log_at, error_rate_24h, status
    """
    now = datetime.utcnow().replace(tzinfo=df["timestamp"].dt.tz)
    window_24h = df[df["timestamp"] >= now - timedelta(hours=24)]
    window_1h  = df[df["timestamp"] >= now - timedelta(hours=1)]

    agg = (
        df.groupby("service_name")
        .agg(last_log_at=("timestamp", "max"))
        .reset_index()
    )

    errors_24h = (
        window_24h.groupby("service_name")
        .agg(
            total_24h=("level", "count"),
            errors_24h=("level", lambda x: (x == "ERROR").sum()),
        )
        .reset_index()
    )
    errors_24h["error_rate_24h"] = (
        errors_24h["errors_24h"] / errors_24h["total_24h"] * 100
    ).round(2)

    errors_1h = (
        window_1h.groupby("service_name")
        .agg(errors_1h=("level", lambda x: (x == "ERROR").sum()))
        .reset_index()
    )

    health = (
        agg.merge(errors_24h[["service_name", "error_rate_24h"]], on="service_name", how="left")
           .merge(errors_1h,                                        on="service_name", how="left")
           .fillna({"error_rate_24h": 0.0, "errors_1h": 0})
    )

    def _status(row):
        if row["errors_1h"] > 10:
            return "CRITICAL"
        if row["error_rate_24h"] > 10:
            return "DEGRADED"
        return "HEALTHY"

    health["status"] = health.apply(_status, axis=1)

    print("[analytics] Service Health:")
    print(health[["service_name", "last_log_at", "error_rate_24h", "status"]].to_string(index=False))
    return health