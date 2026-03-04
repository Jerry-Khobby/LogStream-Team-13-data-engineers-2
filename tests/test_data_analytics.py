"""
test_data_analytics.py
Tests for data analytics and validation functions.
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
import sys

from scripts.data_analytics import (
    clean_and_validate,
    calculate_error_rate,
    most_common_errors,
    log_volume_trends,
    service_health_summary
)


class TestDataValidation:
    """Test suite for data validation functions."""
    
    def test_clean_valid_data(self, sample_dataframe):
        """Test cleaning already valid data."""
        result = clean_and_validate(sample_dataframe.copy())
        
        assert len(result) > 0
        assert all(col in result.columns for col in 
                  ["service_name", "level", "message", "timestamp"])
    
    
    def test_remove_empty_rows(self):
        """Test that completely empty rows are removed."""
        df = pd.DataFrame([
            {"service_name": "test", "level": "INFO", 
             "message": "test", "timestamp": datetime.now()},
            {None: None, None: None},  # Empty row
            {"service_name": "test2", "level": "WARN", 
             "message": "test2", "timestamp": datetime.now()}
        ])
        
        result = clean_and_validate(df)
        assert len(result) == 2
    
    
    def test_validate_log_levels(self, sample_dataframe):
        """Test that invalid log levels are filtered out."""
        df = sample_dataframe.copy()
        df.loc[0, 'level'] = 'INVALID_LEVEL'
        
        result = clean_and_validate(df)
        
        assert 'INVALID_LEVEL' not in result['level'].values
        assert all(level in ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"] 
                  for level in result['level'].values)
    
    
    def test_remove_empty_messages(self, sample_dataframe):
        """Test that logs with empty messages are removed."""
        df = sample_dataframe.copy()
        df.loc[0, 'message'] = ''
        df.loc[1, 'message'] = '   '  # Whitespace only
        
        initial_count = len(df)
        result = clean_and_validate(df)
        
        assert len(result) < initial_count
        assert all(msg.strip() != '' for msg in result['message'].values)
    
    
    def test_timestamp_parsing(self, sample_dataframe):
        """Test that timestamps are parsed correctly."""
        result = clean_and_validate(sample_dataframe.copy())
        
        assert pd.api.types.is_datetime64_any_dtype(result['timestamp'])
        assert result['timestamp'].notna().all()
    
    
    def test_remove_duplicates(self):
        """Test that duplicate logs are removed."""
        log = {
            "id": "test-id",
            "timestamp": datetime.now(),
            "level": "INFO",
            "message": "test",
            "service_name": "test-service",
            "source": "test-service"
        }
        
        df = pd.DataFrame([log, log, log])  # 3 duplicates
        result = clean_and_validate(df)
        
        assert len(result) == 1


class TestErrorRateCalculation:
    """Test suite for error rate analytics."""
    
    def test_calculate_error_rate_basic(self, sample_dataframe):
        """Test basic error rate calculation."""
        result = calculate_error_rate(sample_dataframe)
        
        assert 'service_name' in result.columns
        assert 'total' in result.columns
        assert 'errors' in result.columns
        assert 'error_rate_percent' in result.columns
    
    
    def test_error_rate_percentages(self):
        """Test that error rate percentages are calculated correctly."""
        logs = []
        base_time = datetime.utcnow()
        
        # Create 100 logs: 10 errors, 90 non-errors
        for i in range(10):
            logs.append({
                "service_name": "test-service",
                "level": "ERROR",
                "timestamp": base_time - timedelta(hours=1),
                "message": f"Error {i}"
            })
        
        for i in range(90):
            logs.append({
                "service_name": "test-service",
                "level": "INFO",
                "timestamp": base_time - timedelta(hours=1),
                "message": f"Info {i}"
            })
        
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
        
        result = calculate_error_rate(df)
        
        assert len(result) == 1
        assert result.iloc[0]['error_rate_percent'] == 10.0
    
    
    def test_multiple_services_error_rate(self):
        """Test error rates across multiple services."""
        logs = []
        base_time = datetime.utcnow()
        
        # Service A: 50% error rate
        for i in range(10):
            logs.append({
                "service_name": "service-a",
                "level": "ERROR" if i < 5 else "INFO",
                "timestamp": base_time - timedelta(hours=1),
                "message": f"Message {i}"
            })
        
        # Service B: 20% error rate
        for i in range(10):
            logs.append({
                "service_name": "service-b",
                "level": "ERROR" if i < 2 else "INFO",
                "timestamp": base_time - timedelta(hours=1),
                "message": f"Message {i}"
            })
        
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
        
        result = calculate_error_rate(df)
        
        assert len(result) == 2
        
        service_a = result[result['service_name'] == 'service-a'].iloc[0]
        service_b = result[result['service_name'] == 'service-b'].iloc[0]
        
        assert service_a['error_rate_percent'] == 50.0
        assert service_b['error_rate_percent'] == 20.0


class TestCommonErrors:
    """Test suite for common error detection."""
    
    def test_identify_most_common_errors(self):
        """Test finding most common error messages."""
        logs = []
        base_time = datetime.utcnow()
        
        # Create errors with different frequencies
        error_counts = {
            "Database timeout": 10,
            "Connection failed": 5,
            "Authentication error": 3
        }
        
        for message, count in error_counts.items():
            for i in range(count):
                logs.append({
                    "service_name": "test-service",
                    "level": "ERROR",
                    "timestamp": base_time - timedelta(hours=1),
                    "message": message
                })
        
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
        
        result = most_common_errors(df, top_n=3)
        
        assert len(result) == 3
        assert result.iloc[0]['occurrences'] == 10
        assert result.iloc[0]['message'] == "Database timeout"
    
    
    def test_common_errors_limit(self):
        """Test that top_n parameter works correctly."""
        logs = []
        base_time = datetime.utcnow()
        
        for i in range(20):
            logs.append({
                "service_name": "test-service",
                "level": "ERROR",
                "timestamp": base_time - timedelta(hours=1),
                "message": f"Error {i}"
            })
        
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
        
        result = most_common_errors(df, top_n=5)
        
        assert len(result) <= 5


class TestLogVolumeTrends:
    """Test suite for log volume trend analysis."""
    
    def test_hourly_log_volume(self, sample_dataframe):
        """Test hourly log volume aggregation."""
        result = log_volume_trends(sample_dataframe, granularity="hour")
        
        assert 'hour' in result.columns
        assert 'service_name' in result.columns
        assert 'level' in result.columns
        assert 'log_count' in result.columns
    
    
    def test_daily_log_volume(self, sample_dataframe):
        """Test daily log volume aggregation."""
        result = log_volume_trends(sample_dataframe, granularity="day")
        
        assert 'day' in result.columns
        assert 'log_count' in result.columns


class TestServiceHealth:
    """Test suite for service health monitoring."""
    
    def test_service_health_calculation(self, sample_dataframe):
        """Test service health summary generation."""
        result = service_health_summary(sample_dataframe)
        
        assert 'service_name' in result.columns
        assert 'last_log_at' in result.columns
        assert 'error_rate_24h' in result.columns
        assert 'status' in result.columns
    
    
    def test_health_status_classification(self):
        """Test that health status is classified correctly."""
        logs = []
        base_time = datetime.utcnow()
        
        # Create a service with high error rate (should be CRITICAL or DEGRADED)
        for i in range(100):
            logs.append({
                "service_name": "unhealthy-service",
                "level": "ERROR" if i < 50 else "INFO",  # 50% error rate
                "timestamp": base_time - timedelta(minutes=i),
                "message": f"Message {i}"
            })
        
        # Create a healthy service
        for i in range(100):
            logs.append({
                "service_name": "healthy-service",
                "level": "ERROR" if i < 2 else "INFO",  # 2% error rate
                "timestamp": base_time - timedelta(minutes=i),
                "message": f"Message {i}"
            })
        
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True).dt.tz_localize(None)
        
        result = service_health_summary(df)
        
        unhealthy = result[result['service_name'] == 'unhealthy-service'].iloc[0]
        healthy = result[result['service_name'] == 'healthy-service'].iloc[0]
        
        assert unhealthy['status'] in ['CRITICAL', 'DEGRADED']
        assert healthy['status'] == 'HEALTHY'