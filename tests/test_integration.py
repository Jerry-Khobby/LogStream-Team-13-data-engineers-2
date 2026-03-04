"""
test_integration.py
Integration tests for the complete pipeline.
"""

import pytest
from datetime import datetime
import sys
sys.path.insert(0, 'scripts')

from scripts.data_generator import generate_logs
from scripts.data_analytics import clean_and_validate, calculate_error_rate
import pandas as pd


class TestPipelineIntegration:
    """Integration tests for end-to-end pipeline."""
    
    def test_generate_to_analytics_pipeline(self):
        """Test the flow from generation to analytics."""
        # Step 1: Generate logs
        logs = generate_logs(100, spread_hours=12)
        assert len(logs) == 100
        
        # Step 2: Convert to DataFrame
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['created_at'] = pd.to_datetime(df['created_at'])
        
        # Step 3: Clean and validate
        df_clean = clean_and_validate(df)
        assert len(df_clean) > 0
        
        # Step 4: Calculate analytics
        error_rates = calculate_error_rate(df_clean)
        assert not error_rates.empty
    
    
    def test_full_dataframe_pipeline(self):
        """Test complete DataFrame transformation pipeline."""
        # Generate → Clean → Analyze
        logs = generate_logs(200, spread_hours=20)
        df = pd.DataFrame(logs)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['created_at'] = pd.to_datetime(df['created_at'])
        
        df_clean = clean_and_validate(df)
        
        # Verify data integrity through pipeline
        assert df_clean['service_name'].notna().all()
        assert df_clean['level'].isin(["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]).all()
        assert df_clean['message'].str.len().gt(0).all()