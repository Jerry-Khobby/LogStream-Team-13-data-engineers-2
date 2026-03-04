"""
conftest.py
Pytest fixtures shared across all test modules.
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
import json
from pathlib import Path
import psycopg2
from unittest.mock import MagicMock
import sys

# ─── Sample Data Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def sample_log_entry():
    """Single valid log entry."""
    return {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "timestamp": datetime.utcnow().isoformat(),
        "level": "INFO",
        "source": "test-service",
        "message": "Test log message",
        "service_name": "test-service",
        "created_at": datetime.utcnow().isoformat()
    }


@pytest.fixture
def sample_logs_list():
    """List of sample log entries."""
    services = ["auth-service", "payment-service", "order-service"]
    levels = ["INFO", "WARN", "ERROR", "DEBUG", "TRACE"]
    logs = []
    
    base_time = datetime.utcnow() - timedelta(hours=12)
    
    for i in range(100):
        logs.append({
            "id": f"550e8400-e29b-41d4-a716-{i:012d}",
            "timestamp": (base_time + timedelta(minutes=i)).isoformat(),
            "level": levels[i % len(levels)],
            "source": services[i % len(services)],
            "message": f"Test message {i}",
            "service_name": services[i % len(services)],
            "created_at": (base_time + timedelta(minutes=i)).isoformat()
        })
    
    return logs


@pytest.fixture
def sample_dataframe(sample_logs_list):
    """Sample pandas DataFrame with log entries."""
    df = pd.DataFrame(sample_logs_list)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['created_at'] = pd.to_datetime(df['created_at'])
    return df


@pytest.fixture
def invalid_logs_list():
    """List of invalid log entries for validation testing."""
    return [
        {"id": "invalid-1", "level": "INFO"},  # Missing required fields
        {"id": "invalid-2", "timestamp": "not-a-date", "level": "INFO", 
         "message": "test", "service_name": "test"},  # Invalid timestamp
        {"id": "invalid-3", "timestamp": datetime.utcnow().isoformat(), 
         "level": "INVALID", "message": "test", "service_name": "test"},  # Invalid level
        {"id": "invalid-4", "timestamp": datetime.utcnow().isoformat(), 
         "level": "INFO", "message": "", "service_name": "test"},  # Empty message
    ]


# ─── Mock Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def mock_minio_client():
    """Mock MinIO client."""
    mock = MagicMock()
    mock.bucket_exists.return_value = True
    mock.list_objects.return_value = []
    return mock


@pytest.fixture
def mock_postgres_connection():
    """Mock PostgreSQL connection."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    return mock_conn


@pytest.fixture
def temp_log_directory(tmp_path):
    """Temporary directory for test log files."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    return log_dir


# ─── Test Data Files ────────────────────────────────────────────────────────

@pytest.fixture
def sample_log_file(temp_log_directory, sample_logs_list):
    """Create a temporary JSON log file."""
    log_file = temp_log_directory / "test_logs.json"
    with open(log_file, 'w') as f:
        json.dump(sample_logs_list, f, indent=2)
    return log_file