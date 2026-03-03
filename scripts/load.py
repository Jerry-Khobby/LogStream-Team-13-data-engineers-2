import psycopg2
from psycopg2.extras import execute_batch
import os 
import pandas as pd


POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", 5432)


#connection helper 
def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        port=POSTGRES_PORT,
    )
    
    
def load_to_postgres(df: pd.DataFrame):
    """
    Loads cleaned logs into Postgres.
    Handles service dimension automatically.
    """

    conn = get_db_connection()
    cur = conn.cursor()

    # Insert services (dimension table)
    services = df["service"].unique()

    for service in services:
        cur.execute(
            """
            INSERT INTO services (name)
            VALUES (%s)
            ON CONFLICT (name) DO NOTHING;
            """,
            (service,),
        )

    conn.commit()

    # Fetch service IDs
    cur.execute("SELECT id, name FROM services;")
    service_map = {name: id for id, name in cur.fetchall()}

    # Prepare log records
    records = [
        (
            service_map[row.service],
            row.level,
            row.message,
            row.log_timestamp,
        )
        for row in df.itertuples()
    ]

    execute_batch(
        cur,
        """
        INSERT INTO logs (service_id, level, message, log_timestamp)
        VALUES (%s, %s, %s, %s);
        """,
        records,
    )

    conn.commit()
    cur.close()
    conn.close()

    print(f"Loaded {len(records)} records into Postgres.")
    
    

def create_analytics_tables():
    """
    Creates or refreshes aggregated analytics tables.
    """

    conn = get_db_connection()
    cur = conn.cursor()

    # Drop existing materialized views if they exist
    cur.execute("DROP MATERIALIZED VIEW IF EXISTS service_error_rate;")
    cur.execute("DROP MATERIALIZED VIEW IF EXISTS hourly_log_volume;")

    # Error rate per service
    cur.execute("""
        CREATE MATERIALIZED VIEW service_error_rate AS
        SELECT
            s.name AS service,
            COUNT(*) FILTER (WHERE l.level = 'ERROR')::float /
            COUNT(*) * 100 AS error_rate_percent
        FROM logs l
        JOIN services s ON l.service_id = s.id
        GROUP BY s.name;
    """)

    # Hourly volume
    cur.execute("""
        CREATE MATERIALIZED VIEW hourly_log_volume AS
        SELECT
            DATE_TRUNC('hour', log_timestamp) AS hour,
            COUNT(*) AS log_count
        FROM logs
        GROUP BY hour
        ORDER BY hour;
    """)

    conn.commit()
    cur.close()
    conn.close()

    print("Analytics materialized views created/refreshed.")