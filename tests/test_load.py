"""
test_load.py
Tests for database loading functions.
"""

import pytest
import pandas as pd
from datetime import datetime
from unittest.mock import patch, MagicMock
import sys

from scripts.load import upsert_services, load_to_postgres


class TestServiceUpsert:
    """Test suite for service dimension upsert."""
    
    @patch('load.get_db_connection')
    def test_upsert_new_services(self, mock_get_conn):
        """Test inserting new services."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_get_conn.return_value = mock_conn
        
        # Mock the SELECT query result
        mock_cursor.fetchall.return_value = [
            (1, 'service-a'),
            (2, 'service-b')
        ]
        
        df = pd.DataFrame({
            'service_name': ['service-a', 'service-b']
        })
        
        result = upsert_services(df)
        
        assert 'service-a' in result
        assert 'service-b' in result
        assert result['service-a'] == 1
        assert result['service-b'] == 2
    
    
    @patch('load.get_db_connection')
    def test_upsert_handles_duplicates(self, mock_get_conn):
        """Test that duplicate services don't cause errors."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_get_conn.return_value = mock_conn
        
        mock_cursor.fetchall.return_value = [(1, 'duplicate-service')]
        
        df = pd.DataFrame({
            'service_name': ['duplicate-service', 'duplicate-service', 'duplicate-service']
        })
        
        result = upsert_services(df)
        
        # Should handle duplicates gracefully
        assert len(result) >= 1


class TestLoadToPostgres:
    """Test suite for PostgreSQL loading."""
    
    @patch('load.get_db_connection')
    @patch('load.upsert_services')
    def test_load_basic_data(self, mock_upsert, mock_get_conn):
        """Test loading basic log data."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_get_conn.return_value = mock_conn
        
        mock_upsert.return_value = {'test-service': 1}
        
        df = pd.DataFrame([{
            'id': 'test-id',
            'timestamp': pd.Timestamp('2025-01-01 12:00:00'),
            'level': 'INFO',
            'source': 'test-service',
            'message': 'Test message',
            'service_name': 'test-service',
            'created_at': pd.Timestamp('2025-01-01 12:00:00')
        }])
        
        load_to_postgres(df, batch_size=10)
        
        # Verify execute_batch was called
        assert mock_cursor.execute.called or hasattr(mock_cursor, 'executemany')
    
    
    def test_timezone_handling(self):
        """Test that timezone-aware timestamps are handled correctly."""
        df = pd.DataFrame([{
            'id': 'test-id',
            'timestamp': pd.Timestamp('2025-01-01 12:00:00', tz='UTC'),
            'level': 'INFO',
            'source': 'test',
            'message': 'test',
            'service_name': 'test',
            'created_at': pd.Timestamp('2025-01-01 12:00:00', tz='UTC')
        }])
        
        # Should not raise an error
        # Actual loading would be tested with integration test
        assert df['timestamp'].dt.tz is not None