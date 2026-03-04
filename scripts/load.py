"""
load.py
Loads cleaned log data into PostgreSQL.
Table structure mirrors the backend team's log_entries + retention_policies schema.
"""

import os
import psycopg2
from psycopg2.extras import execute_batch
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

POSTGRES_HOST     = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB       = os.getenv("POSTGRES_DB")
POSTGRES_USER     = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
POSTGRES_PORT     = int(os.getenv("POSTGRES_PORT", 5432))


def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        port=POSTGRES_PORT,
    )


# ---------------------------------------------------------------------------
# Services dimension  (DE-managed lookup table)
# ---------------------------------------------------------------------------

def upsert_services(df: pd.DataFrame) -> dict[str, int]:
    """
    Inserts any new service names into the `services` table and returns
    a mapping of {service_name: id}.
    """
    conn = get_db_connection()
    cur  = conn.cursor()

    for name in df["service_name"].unique():
        cur.execute(
            """
            INSERT INTO services (name)
            VALUES (%s)
            ON CONFLICT (name) DO NOTHING;
            """,
            (name,),
        )

    conn.commit()

    cur.execute("SELECT id, name FROM services;")
    mapping = {name: sid for sid, name in cur.fetchall()}

    cur.close()
    conn.close()
    return mapping


# ---------------------------------------------------------------------------
# Log ingestion into log_entries (mirrors backend table)
# ---------------------------------------------------------------------------

def load_to_postgres(df: pd.DataFrame, batch_size: int = 500) -> None:
    """
    Upserts cleaned log records into the `log_entries` table.
    Uses ON CONFLICT (id) DO NOTHING so re-runs are idempotent.
    """
    service_map = upsert_services(df)

    conn = get_db_connection()
    cur  = conn.cursor()

    records = []
    for row in df.itertuples(index=False):
        # Strip timezone info before inserting — Postgres column is TIMESTAMP (no tz).
        # Keeping tz-aware datetimes causes a silent type mismatch that breaks
        # the NOW() comparisons in the materialized views.
        ts = row.timestamp
        if hasattr(ts, "tzinfo") and ts.tzinfo is not None:
            ts = ts.replace(tzinfo=None)

        cat = row.created_at if hasattr(row, "created_at") else row.timestamp
        if hasattr(cat, "tzinfo") and cat is not None and hasattr(cat, "tzinfo") and cat.tzinfo is not None:
            cat = cat.replace(tzinfo=None)

        records.append((
            str(row.id) if hasattr(row, "id") and row.id else None,
            ts,                                      # log_entries.timestamp (naive UTC)
            row.level,                               # log_entries.level
            row.source,                              # log_entries.source
            row.message,                             # log_entries.message
            row.service_name,                        # log_entries.service_name
            cat,                                     # log_entries.created_at (naive UTC)
            service_map.get(row.service_name),       # our FK enrichment
        ))

    execute_batch(
        cur,
        """
        INSERT INTO log_entries
            (id, timestamp, level, source, message, service_name, created_at, service_id)
        VALUES
            (COALESCE(%s::uuid, gen_random_uuid()), %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING;
        """,
        records,
        page_size=batch_size,
    )

    conn.commit()
    cur.close()
    conn.close()

    print(f"[load] Inserted {len(records)} records into log_entries")


# ---------------------------------------------------------------------------
# Retention-aware expiry  (respects retention_policies table)
# ---------------------------------------------------------------------------

def apply_retention_policy() -> None:
    """
    Deletes log_entries whose age exceeds the retention days defined for
    their level in the retention_policies table.
    Matches Backend Dev B's automated log cleanup requirement.
    """
    conn = get_db_connection()
    cur  = conn.cursor()

    cur.execute("""
        DELETE FROM log_entries le
        USING retention_policies rp
        WHERE le.level     = rp.log_level
          AND rp.active    = TRUE
          AND le.timestamp < NOW() - (rp.retention_days || ' days')::INTERVAL;
    """)

    deleted = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()

    print(f"[retention] Deleted {deleted} expired log records")


# ---------------------------------------------------------------------------
# Analytics materialized views  (refresh, not recreate)
# ---------------------------------------------------------------------------

def refresh_analytics_views() -> None:
    """
    Refreshes all analytics materialized views.

    Idempotency notes:
    - mv_error_rate_24h    → has unique index on service_name, supports CONCURRENTLY
    - mv_hourly_log_volume → no unique index (hour+service_name+level combo),
                             uses plain REFRESH (brief lock, acceptable for our volume)
    - mv_service_health    → has unique index on service_name, supports CONCURRENTLY

    Each view is refreshed in its own transaction so one failure doesn't
    block the others.
    """
    # Views that have a unique index → safe for CONCURRENTLY (no table lock)
    concurrent_views = [
        "mv_error_rate_24h",
        "mv_hourly_log_volume",   # unique index: (hour, service_name, level)
        "mv_service_health",
    ]

    # Views without a unique index → plain refresh (acquires brief exclusive lock)
    plain_views: list[str] = []

    for view in concurrent_views:
        conn = get_db_connection()
        try:
            conn.autocommit = True          # CONCURRENTLY cannot run inside a transaction
            cur = conn.cursor()
            cur.execute(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view};")
            cur.close()
            print(f"[views] Refreshed (concurrent) {view}")
        except Exception as e:
            print(f"[views] ERROR refreshing {view}: {e}")
        finally:
            conn.close()

    for view in plain_views:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute(f"REFRESH MATERIALIZED VIEW {view};")
            conn.commit()
            cur.close()
            print(f"[views] Refreshed {view}")
        except Exception as e:
            conn.rollback()
            print(f"[views] ERROR refreshing {view}: {e}")
        finally:
            conn.close()