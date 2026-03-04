"""
test_dashboard.py
Tests for dashboard data fetching functions.
"""

import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
from datetime import datetime
import sys


class TestDashboardDataFetching:
    """Test suite for dashboard data functions."""
    
    @patch('dashboard.get_db_connection')
    def test_fetch_error_rates(self, mock_get_conn):
        """Test fetching error rates from database."""
        from scripts.dashboard import fetch_error_rates
        
        mock_conn = MagicMock()
        mock_get_conn.return_value = mock_conn
        
        # Mock pandas read_sql
        with patch('dashboard.pd.read_sql') as mock_read_sql:
            mock_read_sql.return_value = pd.DataFrame({
                'service_name': ['service-a'],
                'total_logs': [100],
                'error_count': [10],
                'error_rate_percent': [10.0],
                'last_log_at': [datetime.now()]
            })
            
            result = fetch_error_rates()
            
            assert not result.empty
            assert 'service_name' in result.columns
    
    
    @patch('dashboard.get_db_connection')
    def test_fetch_service_health(self, mock_get_conn):
        """Test fetching service health data."""
        from scripts.dashboard import fetch_service_health
        
        mock_conn = MagicMock()
        mock_get_conn.return_value = mock_conn
        
        with patch('dashboard.pd.read_sql') as mock_read_sql:
            mock_read_sql.return_value = pd.DataFrame({
                'service_name': ['service-a'],
                'last_log_at': [datetime.now()],
                'total_logs': [100],
                'errors_24h': [5],
                'error_rate_24h': [5.0],
                'status': ['HEALTHY']
            })
            
            result = fetch_service_health()
            
            assert not result.empty
            assert 'status' in result.columns