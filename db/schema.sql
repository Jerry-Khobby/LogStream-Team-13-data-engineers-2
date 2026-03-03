CREATE TABLE services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    retention_days INTEGER DEFAULT 30,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE logs (
    id BIGSERIAL PRIMARY KEY,
    service_id INTEGER REFERENCES services(id) ON DELETE CASCADE,
    level VARCHAR(10) NOT NULL CHECK (
        level IN ('TRACE','DEBUG','INFO','WARN','ERROR')
    ),
    message TEXT NOT NULL,
    log_timestamp TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for Search API (Backend Dev B)
CREATE INDEX idx_logs_service ON logs(service_id);
CREATE INDEX idx_logs_level ON logs(level);
CREATE INDEX idx_logs_timestamp ON logs(log_timestamp);
CREATE INDEX idx_logs_service_timestamp ON logs(service_id, log_timestamp);

-- For keyword search
CREATE INDEX idx_logs_message_gin ON logs USING gin(to_tsvector('english', message));