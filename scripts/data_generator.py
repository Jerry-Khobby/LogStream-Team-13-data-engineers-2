import random
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

SERVICES = {
    "auth-service": {"error_rate": 0.05},
    "payment-service": {"error_rate": 0.15},
    "order-service": {"error_rate": 0.08},
    "notification-service": {"error_rate": 0.03},
    "analytics-service": {"error_rate": 0.02},
}

LEVELS = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]

ERROR_MESSAGES = [
    "Database connection timeout",
    "JWT token expired",
    "Payment gateway unavailable",
    "Null pointer in OrderProcessor",
    "Cache miss threshold exceeded",
]

INFO_MESSAGES = [
    "Request processed successfully",
    "User authenticated",
    "Order created",
    "Email sent",
    "Metrics updated",
]


def generate_log(service_name):
    config = SERVICES[service_name]
    now = datetime.utcnow()

    if random.random() < config["error_rate"]:
        level = "ERROR"
        message = random.choice(ERROR_MESSAGES)
    else:
        level = random.choices(
            ["INFO", "DEBUG", "WARN"],
            weights=[0.6, 0.25, 0.15],
        )[0]
        message = random.choice(INFO_MESSAGES)

    return {
        "service": service_name,
        "level": level,
        "message": message,
        "timestamp": now.isoformat()
    }


def generate_logs(num_logs=1000):
    logs = []
    services = list(SERVICES.keys())

    for _ in range(num_logs):
        service = random.choice(services)
        log = generate_log(service)
        logs.append(log)

    return logs


if __name__ == "__main__":
    logs = generate_logs(5000)

    filename = LOG_DIR / f"logs_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"

    with open(filename, "w") as f:
        json.dump(logs, f, indent=2)

    print(f"Generated {len(logs)} logs at {filename}")