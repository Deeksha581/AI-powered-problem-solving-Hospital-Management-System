"""S3 helper functions for document management"""
import os
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import boto3
from botocore.exceptions import ClientError


class S3Helper:
    """Helper class for S3 operations with tenant isolation"""

    def __init__(self, bucket_name: Optional[str] = None):
        """
        Initialize S3 helper
        
        Args:
            bucket_name: S3 bucket name (defaults to env var BUCKET_NAME)
        """
        self.s3_client = boto3.client("s3")
        self.bucket_name = bucket_name or os.environ.get("BUCKET_NAME")
        if not self.bucket_name:
            raise ValueError("BUCKET_NAME must be provided or set in environment")

    def _get_tenant_key(self, tenant_id: str, key: str) -> str:
        """Get full S3 key with tenant prefix"""
        return f"tenants/{tenant_id}/{key}"

    def upload_file(
        self,
        tenant_id: str,
        file_content: bytes,
        key: str,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Upload file to S3 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            file_content: File content as bytes
            key: S3 key (without tenant prefix)
            content_type: MIME type of file
            metadata: Optional metadata dict
            
        Returns:
            Full S3 key of uploaded file
        """
        full_key = self._get_tenant_key(tenant_id, key)
        
        try:
            kwargs = {
                "Bucket": self.bucket_name,
                "Key": full_key,
                "Body": file_content,
                "ContentType": content_type,
                "ServerSideEncryption": "aws:kms",
            }
            
            if metadata:
                kwargs["Metadata"] = metadata

            self.s3_client.put_object(**kwargs)
            return full_key
        except ClientError as e:
            raise RuntimeError(f"Failed to upload file: {str(e)}") from e

    def download_file(
        self,
        tenant_id: str,
        key: str,
    ) -> bytes:
        """
        Download file from S3 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            key: S3 key (without tenant prefix)
            
        Returns:
            File content as bytes
        """
        full_key = self._get_tenant_key(tenant_id, key)
        
        try:
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key=full_key,
            )
            return response["Body"].read()
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                raise FileNotFoundError(f"File not found: {key}") from e
            raise RuntimeError(f"Failed to download file: {str(e)}") from e

    def generate_presigned_url(
        self,
        tenant_id: str,
        key: str,
        expiration: int = 3600,
        operation: str = "get_object",
    ) -> str:
        """
        Generate presigned URL for S3 object
        
        Args:
            tenant_id: Tenant identifier
            key: S3 key (without tenant prefix)
            expiration: URL expiration time in seconds (default 1 hour)
            operation: S3 operation (get_object or put_object)
            
        Returns:
            Presigned URL
        """
        full_key = self._get_tenant_key(tenant_id, key)
        
        try:
            url = self.s3_client.generate_presigned_url(
                operation,
                Params={
                    "Bucket": self.bucket_name,
                    "Key": full_key,
                },
                ExpiresIn=expiration,
            )
            return url
        except ClientError as e:
            raise RuntimeError(f"Failed to generate presigned URL: {str(e)}") from e

    def delete_file(
        self,
        tenant_id: str,
        key: str,
    ) -> bool:
        """
        Delete file from S3 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            key: S3 key (without tenant prefix)
            
        Returns:
            True if deleted successfully
        """
        full_key = self._get_tenant_key(tenant_id, key)
        
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=full_key,
            )
            return True
        except ClientError as e:
            raise RuntimeError(f"Failed to delete file: {str(e)}") from e

    def list_files(
        self,
        tenant_id: str,
        prefix: str = "",
        max_keys: int = 1000,
    ) -> list:
        """
        List files in S3 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            prefix: Key prefix to filter (without tenant prefix)
            max_keys: Maximum number of keys to return
            
        Returns:
            List of file keys (without tenant prefix)
        """
        full_prefix = self._get_tenant_key(tenant_id, prefix)
        tenant_prefix_len = len(f"tenants/{tenant_id}/")
        
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=full_prefix,
                MaxKeys=max_keys,
            )
            
            contents = response.get("Contents", [])
            # Remove tenant prefix from keys
            return [obj["Key"][tenant_prefix_len:] for obj in contents]
        except ClientError as e:
            raise RuntimeError(f"Failed to list files: {str(e)}") from e

    def file_exists(
        self,
        tenant_id: str,
        key: str,
    ) -> bool:
        """
        Check if file exists in S3
        
        Args:
            tenant_id: Tenant identifier
            key: S3 key (without tenant prefix)
            
        Returns:
            True if file exists
        """
        full_key = self._get_tenant_key(tenant_id, key)
        
        try:
            self.s3_client.head_object(
                Bucket=self.bucket_name,
                Key=full_key,
            )
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                return False
            raise RuntimeError(f"Failed to check file existence: {str(e)}") from e

    def get_file_metadata(
        self,
        tenant_id: str,
        key: str,
    ) -> Dict[str, Any]:
        """
        Get file metadata from S3
        
        Args:
            tenant_id: Tenant identifier
            key: S3 key (without tenant prefix)
            
        Returns:
            Dict with metadata (size, last_modified, content_type, etc.)
        """
        full_key = self._get_tenant_key(tenant_id, key)
        
        try:
            response = self.s3_client.head_object(
                Bucket=self.bucket_name,
                Key=full_key,
            )
            return {
                "size": response.get("ContentLength"),
                "last_modified": response.get("LastModified"),
                "content_type": response.get("ContentType"),
                "metadata": response.get("Metadata", {}),
                "etag": response.get("ETag"),
            }
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                raise FileNotFoundError(f"File not found: {key}") from e
            raise RuntimeError(f"Failed to get file metadata: {str(e)}") from e
