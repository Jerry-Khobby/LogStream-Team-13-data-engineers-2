"""
data_generator.py
Generates realistic sample logs whose field names exactly match
the backend team's log_entries table:
  id, timestamp, level, source, message, service_name, created_at
"""

import random
import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

# Services seeded in backend's data.sql
SERVICES = {
    "auth-service":         {"error_rate": 0.05},
    "payment-service":      {"error_rate": 0.15},
    "order-service":        {"error_rate": 0.08},
    "notification-service": {"error_rate": 0.03},
    "api-gateway":          {"error_rate": 0.02},   # present in backend seed
    "user-service":         {"error_rate": 0.04},   # present in backend seed
}

LEVEL_WEIGHTS = {
    "normal": (["INFO", "DEBUG", "WARN", "TRACE"], [0.55, 0.25, 0.12, 0.08]),
    "error":  (["ERROR"], [1.0]),
}

ERROR_MESSAGES = [
    "Database connection timeout",
    "JWT token expired",
    "Payment gateway unavailable",
    "Null pointer in OrderProcessor",
    "Cache miss threshold exceeded",
    "Authentication failed for user admin",   # matches backend seed
    "Payment retry attempt 2 of 3",           # matches backend seed
]

INFO_MESSAGES = [
    "Request processed successfully",
    "User authenticated",
    "Order created",
    "Email sent",
    "Metrics updated",
    "Request processed in 245ms",             # matches backend seed
    "User registration completed successfully",  # matches backend seed
]

WARN_MESSAGES = [
    "Slow query detected (>500ms)",
    "Retry attempt {n} of 3",
    "Memory usage at 85%",
    "Connection pool nearing limit",
]

DEBUG_MESSAGES = [
    "Cache lookup for key user:session:{n}",
    "Processing batch of {n} records",
    "Entering OrderProcessor.validate()",
]

TRACE_MESSAGES = [
    "Method entry: processPayment()",
    "SQL: SELECT * FROM users WHERE id={n}",
    "HTTP GET /health → 200",
]

MESSAGE_MAP = {
    "ERROR": ERROR_MESSAGES,
    "INFO":  INFO_MESSAGES,
    "WARN":  WARN_MESSAGES,
    "DEBUG": DEBUG_MESSAGES,
    "TRACE": TRACE_MESSAGES,
}


def _pick_message(level: str) -> str:
    template = random.choice(MESSAGE_MAP[level])
    return template.replace("{n}", str(random.randint(1, 999)))


def generate_log(service_name: str, base_time: datetime | None = None) -> dict:
    """
    Returns one log record with field names matching the backend's log_entries table.
    """
    config = SERVICES[service_name]
    now = base_time or datetime.utcnow()

    if random.random() < config["error_rate"]:
        level = "ERROR"
    else:
        levels, weights = LEVEL_WEIGHTS["normal"]
        level = random.choices(levels, weights=weights)[0]

    message = _pick_message(level)

    return {
        "id":           str(uuid.uuid4()),       # matches UUID PK in backend
        "timestamp":    now.isoformat(),          # matches log_entries.timestamp
        "level":        level,                    # matches log_entries.level
        "source":       service_name,             # matches log_entries.source
        "message":      message,                  # matches log_entries.message
        "service_name": service_name,             # matches log_entries.service_name
        "created_at":   now.isoformat(),          # matches log_entries.created_at
    }


def generate_logs(num_logs: int = 1000, spread_hours: int = 48) -> list[dict]:
    """
    Generates `num_logs` records spread evenly over the past `spread_hours`.
    This gives realistic time-series data for analytics queries.
    """
    logs = []
    services = list(SERVICES.keys())
    start_time = datetime.utcnow() - timedelta(hours=spread_hours)

    for i in range(num_logs):
        service = random.choice(services)
        # Spread timestamps across the window so hourly trends are visible
        offset_seconds = int((spread_hours * 3600) * (i / num_logs))
        log_time = start_time + timedelta(seconds=offset_seconds)
        log = generate_log(service, base_time=log_time)
        logs.append(log)

    return logs


if __name__ == "__main__":
    logs = generate_logs(5000)
    filename = LOG_DIR / f"logs_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(logs, f, indent=2)
    print(f"Generated {len(logs)} logs → {filename}")