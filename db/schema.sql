-- =============================================================================
-- LogStream Data Engineering Schema
-- Aligned with Backend Team's log_entries + retention_policies tables
-- =============================================================================

-- Services dimension table (DE-owned, enriches backend's service_name field)
CREATE TABLE IF NOT EXISTS services (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) UNIQUE NOT NULL,   -- matches log_entries.service_name
    description TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Mirror / staging of backend's log_entries table
-- Column names intentionally match the backend INSERT exactly
CREATE TABLE IF NOT EXISTS log_entries (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp    TIMESTAMP NOT NULL,                          -- backend: timestamp
    level        VARCHAR(10) NOT NULL CHECK (
                     level IN ('TRACE','DEBUG','INFO','WARN','ERROR')
                 ),
    source       VARCHAR(255),                                -- backend: source
    message      TEXT NOT NULL,                               -- backend: message
    service_name VARCHAR(100) NOT NULL,                       -- backend: service_name
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,         -- backend: created_at

    -- FK to our services dimension (populated via pipeline)
    service_id   INTEGER REFERENCES services(id) ON DELETE SET NULL
);

-- Mirror of backend's retention_policies table
-- DE reads this to know how long to keep data per level
CREATE TABLE IF NOT EXISTS retention_policies (
    id             SERIAL PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,
    retention_days INTEGER NOT NULL,
    log_level      VARCHAR(10) CHECK (log_level IN ('TRACE','DEBUG','INFO','WARN','ERROR')),
    active         BOOLEAN DEFAULT TRUE
);

-- Pre-populate retention policies to match backend seed data
INSERT INTO retention_policies (id, name, retention_days, log_level, active) VALUES
    (1, 'Error Retention',   90, 'ERROR', true),
    (2, 'Warning Retention', 30, 'WARN',  true),
    (3, 'Info Retention',    14, 'INFO',  true),
    (4, 'Debug Retention',    7, 'DEBUG', true)
ON CONFLICT (id) DO NOTHING;

-- =============================================================================
-- Indexes  (tuned for the Search API Backend Dev B is building)
-- =============================================================================
CREATE INDEX IF NOT EXISTS idx_le_service_name  ON log_entries(service_name);
CREATE INDEX IF NOT EXISTS idx_le_level         ON log_entries(level);
CREATE INDEX IF NOT EXISTS idx_le_timestamp     ON log_entries(timestamp);
CREATE INDEX IF NOT EXISTS idx_le_created_at    ON log_entries(created_at);
-- Composite: most common query pattern (service + time window)
CREATE INDEX IF NOT EXISTS idx_le_service_ts    ON log_entries(service_name, timestamp DESC);
-- Full-text search on message (Backend Dev B keyword search)
CREATE INDEX IF NOT EXISTS idx_le_message_gin   ON log_entries USING gin(to_tsvector('english', message));

-- =============================================================================
-- Analytics materialized views
-- =============================================================================

-- Error rate per service (last 24 h) — matches Backend Dev C spec
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_error_rate_24h AS
SELECT
    service_name,
    COUNT(*)                                              AS total_logs,
    COUNT(*) FILTER (WHERE level = 'ERROR')               AS error_count,
    ROUND(
        COUNT(*) FILTER (WHERE level = 'ERROR')::numeric /
        NULLIF(COUNT(*), 0) * 100, 2
    )                                                     AS error_rate_percent,
    MAX(timestamp)                                        AS last_log_at
FROM log_entries
WHERE timestamp >= NOW() - INTERVAL '24 hours'
GROUP BY service_name;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_error_rate_24h_svc
    ON mv_error_rate_24h(service_name);

-- Hourly log volume — matches Backend Dev C spec
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_hourly_log_volume AS
SELECT
    DATE_TRUNC('hour', timestamp)  AS hour,
    service_name,
    level,
    COUNT(*)                       AS log_count
FROM log_entries
GROUP BY 1, 2, 3
ORDER BY 1;

-- Unique index on (hour, service_name, level) enables CONCURRENTLY refresh
-- and enforces no duplicate rows in the view
CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_hourly_volume_unique
    ON mv_hourly_log_volume(hour, service_name, level);

-- Health dashboard roll-up (one row per service)
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_service_health AS
SELECT
    service_name,
    MAX(timestamp)                                                   AS last_log_at,
    COUNT(*)                                                         AS total_logs,
    COUNT(*) FILTER (WHERE level = 'ERROR'
                       AND timestamp >= NOW() - INTERVAL '24 hours') AS errors_24h,
    ROUND(
        COUNT(*) FILTER (WHERE level = 'ERROR'
                           AND timestamp >= NOW() - INTERVAL '24 hours')::numeric /
        NULLIF(COUNT(*) FILTER (WHERE timestamp >= NOW() - INTERVAL '24 hours'), 0) * 100, 2
    )                                                                AS error_rate_24h,
    CASE
        WHEN COUNT(*) FILTER (WHERE level = 'ERROR'
                                AND timestamp >= NOW() - INTERVAL '1 hour') > 10 THEN 'CRITICAL'
        WHEN COUNT(*) FILTER (WHERE level = 'ERROR'
                                AND timestamp >= NOW() - INTERVAL '24 hours')::numeric /
             NULLIF(COUNT(*) FILTER (WHERE timestamp >= NOW() - INTERVAL '24 hours'), 0) > 0.1
             THEN 'DEGRADED'
        ELSE 'HEALTHY'
    END                                                              AS status
FROM log_entries
GROUP BY service_name;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_service_health_svc
    ON mv_service_health(service_name);