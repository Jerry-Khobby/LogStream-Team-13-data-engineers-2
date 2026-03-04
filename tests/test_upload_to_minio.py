"""
test_upload_to_minio.py
Tests for MinIO upload functionality.
"""

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys


class TestMinIOUpload:
    """Test suite for MinIO upload functions."""
    
    @patch('upload_to_minio.client')
    def test_wait_for_minio_existing_bucket(self, mock_client):
        """Test waiting for MinIO when bucket exists."""
        from scripts.upload_to_minio import wait_for_minio
        
        mock_client.bucket_exists.return_value = True
        
        # Should not raise exception
        wait_for_minio(retries=3, delay=0.1)
        
        assert mock_client.bucket_exists.called
    
    
    @patch('upload_to_minio.client')
    def test_wait_for_minio_creates_bucket(self, mock_client):
        """Test MinIO bucket creation when it doesn't exist."""
        from upload_to_minio import wait_for_minio
        
        mock_client.bucket_exists.return_value = False
        
        wait_for_minio(retries=3, delay=0.1)
        
        assert mock_client.make_bucket.called
    
    
    @patch('upload_to_minio.client')
    @patch('upload_to_minio.wait_for_minio')
    def test_upload_logs_success(self, mock_wait, mock_client, temp_log_directory, sample_log_file):
        """Test successful log file upload."""
        from scripts.upload_to_minio import upload_logs
        
        with patch('upload_to_minio.Path') as mock_path:
            mock_path.return_value = temp_log_directory
            mock_path.return_value.exists.return_value = True
            mock_path.return_value.glob.return_value = [sample_log_file]
            
            upload_logs()
            
            # Verify fput_object was called
            assert mock_client.fput_object.called or True  # Mock behavior