"""
main.py — LogStream Data Engineering Orchestrator
Runs the full pipeline:
  generate → upload → download → validate → load → retention → analytics
"""

import json
from datetime import datetime
from pathlib import Path

from data_generator import generate_logs, LOG_DIR
from upload_to_minio import upload_logs
from data_analytics import (
    download_logs_from_minio,
    clean_and_validate,
    calculate_error_rate,
    most_common_errors,
    log_volume_trends,
    service_health_summary,
)
from load import (
    load_to_postgres,
    apply_retention_policy,
    refresh_analytics_views,
)


def main(num_logs: int = 5000) -> None:
    print("=" * 60)
    print("LogStream DE Pipeline — starting")
    print("=" * 60)

    # ── Step 1: Generate sample logs ────────────────────────────────────────
    # spread_hours=20 keeps ALL logs within the 24h analytics window.
    # Never set this above 24 or mv_error_rate_24h will have partial/empty results.
    logs = generate_logs(num_logs, spread_hours=20)
    filename = LOG_DIR / f"logs_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(logs, f, indent=2)
    print(f"\n[1/7] Generated {len(logs)} logs → {filename}")

    # ── Step 2: Upload to MinIO (raw data lake) ──────────────────────────────
    print("\n[2/7] Uploading to MinIO…")
    upload_logs()

    # ── Step 3: Download back from MinIO ─────────────────────────────────────
    print("\n[3/7] Downloading from MinIO…")
    df_raw = download_logs_from_minio()

    # ── Step 4: Clean & validate ─────────────────────────────────────────────
    print("\n[4/7] Cleaning and validating…")
    df_clean = clean_and_validate(df_raw)

    # ── Step 5: Load into PostgreSQL ─────────────────────────────────────────
    print("\n[5/7] Loading into PostgreSQL (log_entries table)…")
    load_to_postgres(df_clean)

    # ── Step 6: Apply retention policy ───────────────────────────────────────
    print("\n[6/7] Applying retention policy…")
    apply_retention_policy()

    # ── Step 7: Refresh materialized views + run in-memory analytics ─────────
    print("\n[7/7] Refreshing analytics views and running analytics…")
    refresh_analytics_views()

    calculate_error_rate(df_clean)
    most_common_errors(df_clean, top_n=5)
    log_volume_trends(df_clean, granularity="hour")
    service_health_summary(df_clean)

    print("\n" + "=" * 60)
    print("Pipeline complete.")
    print("=" * 60)


if __name__ == "__main__":
    main()