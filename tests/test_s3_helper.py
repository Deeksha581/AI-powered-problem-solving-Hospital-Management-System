"""Unit tests for S3 helper"""
import sys
import os
import pytest

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.s3_helper import S3Helper


class TestS3Helper:
    """Test S3 helper functions"""

    def test_upload_file(self, s3_bucket, sample_tenant_id):
        """Test uploading a file with tenant isolation"""
        helper = S3Helper()
        
        file_content = b"Test file content"
        key = "documents/test.txt"
        
        result = helper.upload_file(
            sample_tenant_id,
            file_content,
            key,
            content_type="text/plain"
        )
        
        assert result == f"tenants/{sample_tenant_id}/{key}"

    def test_download_file(self, s3_bucket, sample_tenant_id):
        """Test downloading a file with tenant isolation"""
        helper = S3Helper()
        
        # Upload file first
        file_content = b"Test file content"
        key = "documents/test.txt"
        helper.upload_file(sample_tenant_id, file_content, key)
        
        # Download file
        result = helper.download_file(sample_tenant_id, key)
        
        assert result == file_content

    def test_download_nonexistent_file(self, s3_bucket, sample_tenant_id):
        """Test downloading a file that doesn't exist"""
        helper = S3Helper()
        
        with pytest.raises(FileNotFoundError):
            helper.download_file(sample_tenant_id, "nonexistent.txt")

    def test_generate_presigned_url(self, s3_bucket, sample_tenant_id):
        """Test generating presigned URL"""
        helper = S3Helper()
        
        # Upload file first
        file_content = b"Test file content"
        key = "documents/test.txt"
        helper.upload_file(sample_tenant_id, file_content, key)
        
        # Generate presigned URL
        url = helper.generate_presigned_url(sample_tenant_id, key, expiration=3600)
        
        assert url is not None
        assert "test-bucket" in url
        assert f"tenants/{sample_tenant_id}/{key}" in url

    def test_delete_file(self, s3_bucket, sample_tenant_id):
        """Test deleting a file"""
        helper = S3Helper()
        
        # Upload file first
        file_content = b"Test file content"
        key = "documents/test.txt"
        helper.upload_file(sample_tenant_id, file_content, key)
        
        # Delete file
        result = helper.delete_file(sample_tenant_id, key)
        
        assert result is True
        
        # Verify file is deleted
        assert not helper.file_exists(sample_tenant_id, key)

    def test_list_files(self, s3_bucket, sample_tenant_id):
        """Test listing files with tenant isolation"""
        helper = S3Helper()
        
        # Upload multiple files
        for i in range(3):
            helper.upload_file(
                sample_tenant_id,
                b"content",
                f"documents/file{i}.txt"
            )
        
        # List files
        result = helper.list_files(sample_tenant_id, prefix="documents/")
        
        assert len(result) == 3
        assert all("documents/file" in key for key in result)

    def test_file_exists(self, s3_bucket, sample_tenant_id):
        """Test checking if file exists"""
        helper = S3Helper()
        
        key = "documents/test.txt"
        
        # File doesn't exist yet
        assert not helper.file_exists(sample_tenant_id, key)
        
        # Upload file
        helper.upload_file(sample_tenant_id, b"content", key)
        
        # File exists now
        assert helper.file_exists(sample_tenant_id, key)

    def test_get_file_metadata(self, s3_bucket, sample_tenant_id):
        """Test getting file metadata"""
        helper = S3Helper()
        
        # Upload file with metadata
        file_content = b"Test file content"
        key = "documents/test.txt"
        metadata = {"author": "test_user", "version": "1.0"}
        
        helper.upload_file(
            sample_tenant_id,
            file_content,
            key,
            content_type="text/plain",
            metadata=metadata
        )
        
        # Get metadata
        result = helper.get_file_metadata(sample_tenant_id, key)
        
        assert result["size"] == len(file_content)
        assert result["content_type"] == "text/plain"
        assert result["metadata"]["author"] == "test_user"
        assert result["metadata"]["version"] == "1.0"

    def test_tenant_isolation(self, s3_bucket):
        """Test that different tenants can't access each other's files"""
        helper = S3Helper()
        
        tenant1 = "hospital1"
        tenant2 = "hospital2"
        
        # Upload file for tenant1
        helper.upload_file(tenant1, b"tenant1 content", "test.txt")
        
        # Upload file for tenant2
        helper.upload_file(tenant2, b"tenant2 content", "test.txt")
        
        # Each tenant can only see their own file
        content1 = helper.download_file(tenant1, "test.txt")
        content2 = helper.download_file(tenant2, "test.txt")
        
        assert content1 == b"tenant1 content"
        assert content2 == b"tenant2 content"
