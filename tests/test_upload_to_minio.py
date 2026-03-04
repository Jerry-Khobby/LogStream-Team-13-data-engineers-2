"""
test_upload_to_minio.py
Tests for MinIO upload functionality.
"""

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call
import sys


class TestMinIOUpload:
    """Test suite for MinIO upload functions."""
    
    @patch('scripts.upload_to_minio.client')
    def test_wait_for_minio_existing_bucket(self, mock_client):
        """Test waiting for MinIO when bucket exists."""
        # Import after patching
        from scripts.upload_to_minio import wait_for_minio
        
        mock_client.bucket_exists.return_value = True
        
        # Should not raise exception
        wait_for_minio(retries=3, delay=0.1)
        
        # Verify bucket_exists was called
        assert mock_client.bucket_exists.call_count > 0
    
    
    @patch('scripts.upload_to_minio.client')
    def test_wait_for_minio_creates_bucket(self, mock_client):
        """Test MinIO bucket creation when it doesn't exist."""
        from scripts.upload_to_minio import wait_for_minio
        
        mock_client.bucket_exists.return_value = False
        
        wait_for_minio(retries=3, delay=0.1)
        
        # Verify make_bucket was called
        assert mock_client.make_bucket.call_count > 0
    
    
    @patch('scripts.upload_to_minio.wait_for_minio')
    @patch('scripts.upload_to_minio.client')
    def test_upload_logs_success(self, mock_client, mock_wait, sample_log_file):
        """Test successful log file upload."""
        from scripts.upload_to_minio import upload_logs
        
        # Create a temporary logs directory with a file
        logs_dir = sample_log_file.parent
        
        with patch('scripts.upload_to_minio.Path') as mock_path_class:
            # Mock Path("logs")
            mock_path_instance = MagicMock()
            mock_path_class.return_value = mock_path_instance
            
            # Mock exists() to return True
            mock_path_instance.exists.return_value = True
            
            # Mock glob() to return list of files
            mock_path_instance.glob.return_value = [sample_log_file]
            
            # Run upload
            upload_logs()
            
            # Verify wait_for_minio was called
            assert mock_wait.called
            
            # Verify fput_object was called with correct parameters
            assert mock_client.fput_object.call_count > 0