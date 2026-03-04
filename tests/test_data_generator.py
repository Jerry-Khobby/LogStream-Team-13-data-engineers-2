"""
test_data_generator.py
Tests for the data generation module.
"""

import pytest
from datetime import datetime, timedelta
import sys
sys.path.insert(0, 'scripts')

from scripts.data_generator import (
    generate_log, 
    generate_logs, 
    _pick_message,
    SERVICES,
    VALID_LEVELS
)


class TestDataGenerator:
    """Test suite for data generation functions."""
    
    def test_generate_single_log(self):
        """Test generating a single log entry."""
        log = generate_log("auth-service")
        
        assert "id" in log
        assert "timestamp" in log
        assert "level" in log
        assert "message" in log
        assert "service_name" in log
        assert log["service_name"] == "auth-service"
        assert log["level"] in ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]
    
    
    def test_generate_log_with_custom_time(self):
        """Test log generation with specified timestamp."""
        custom_time = datetime(2025, 1, 1, 12, 0, 0)
        log = generate_log("payment-service", base_time=custom_time)
        
        assert custom_time.isoformat() in log["timestamp"]
    
    
    def test_generate_multiple_logs(self):
        """Test generating multiple logs."""
        num_logs = 50
        logs = generate_logs(num_logs, spread_hours=24)
        
        assert len(logs) == num_logs
        assert all(isinstance(log, dict) for log in logs)
        assert all("id" in log for log in logs)
    
    
    def test_log_time_distribution(self):
        """Test that logs are spread across the specified time window."""
        spread_hours = 12
        logs = generate_logs(100, spread_hours=spread_hours)
        
        timestamps = [datetime.fromisoformat(log["timestamp"]) for log in logs]
        time_range = max(timestamps) - min(timestamps)
        
        # Should span most of the requested window
        assert time_range.total_seconds() / 3600 >= spread_hours * 0.9
    
    
    def test_service_distribution(self):
        """Test that logs are distributed across services."""
        logs = generate_logs(100, spread_hours=24)
        services_used = set(log["service_name"] for log in logs)
        
        # Should use multiple services
        assert len(services_used) >= 3
        assert all(svc in SERVICES for svc in services_used)
    
    
    def test_level_distribution(self):
        """Test that different log levels are generated."""
        logs = generate_logs(100, spread_hours=24)
        levels_used = set(log["level"] for log in logs)
        
        # Should have multiple log levels
        assert len(levels_used) >= 3
        assert all(level in ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"] 
                  for level in levels_used)
    
    
    def test_error_rate_varies_by_service(self):
        """Test that error rates differ between services."""
        # Payment service should have higher error rate
        payment_logs = [generate_log("payment-service") for _ in range(200)]
        payment_errors = sum(1 for log in payment_logs if log["level"] == "ERROR")
        
        # Auth service should have lower error rate
        auth_logs = [generate_log("auth-service") for _ in range(200)]
        auth_errors = sum(1 for log in auth_logs if log["level"] == "ERROR")
        
        # Payment service should have more errors
        assert payment_errors > auth_errors
    
    
    def test_message_generation(self):
        """Test that messages are generated correctly."""
        for level in ["ERROR", "INFO", "WARN", "DEBUG", "TRACE"]:
            message = _pick_message(level)
            assert isinstance(message, str)
            assert len(message) > 0
    
    
    def test_unique_ids(self):
        """Test that generated logs have unique IDs."""
        logs = generate_logs(100, spread_hours=24)
        ids = [log["id"] for log in logs]
        
        assert len(ids) == len(set(ids))  # All IDs should be unique
    
    
    def test_log_structure_completeness(self):
        """Test that all required fields are present."""
        required_fields = ["id", "timestamp", "level", "source", 
                          "message", "service_name", "created_at"]
        
        log = generate_log("user-service")
        
        for field in required_fields:
            assert field in log, f"Missing required field: {field}"