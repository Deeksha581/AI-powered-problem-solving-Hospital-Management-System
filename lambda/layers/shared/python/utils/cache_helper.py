"""Caching helper for DynamoDB with TTL support"""
import os
import json
import hashlib
from typing import Any, Optional, Dict, Callable
from datetime import datetime, timedelta
import boto3
from botocore.exceptions import ClientError


class CacheHelper:
    """Helper class for caching frequently accessed data in DynamoDB"""

    def __init__(self, table_name: Optional[str] = None, default_ttl_seconds: int = 300):
        """
        Initialize cache helper
        
        Args:
            table_name: DynamoDB table name for cache (defaults to env var CACHE_TABLE_NAME)
            default_ttl_seconds: Default TTL for cache entries (default: 5 minutes)
        """
        region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
        self.dynamodb = boto3.resource("dynamodb", region_name=region)
        self.table_name = table_name or os.environ.get("CACHE_TABLE_NAME")
        if not self.table_name:
            # Fall back to main table if no cache table specified
            self.table_name = os.environ.get("TABLE_NAME")
        
        if not self.table_name:
            raise ValueError("CACHE_TABLE_NAME or TABLE_NAME must be provided")
        
        self.table = self.dynamodb.Table(self.table_name)
        self.default_ttl_seconds = default_ttl_seconds

    def _generate_cache_key(self, tenant_id: str, key_parts: Dict[str, Any]) -> str:
        """
        Generate a cache key from tenant and key parts
        
        Args:
            tenant_id: Tenant identifier
            key_parts: Dictionary of key components
            
        Returns:
            Cache key string
        """
        # Sort keys for consistent hashing
        sorted_parts = sorted(key_parts.items())
        key_string = json.dumps(sorted_parts, sort_keys=True)
        key_hash = hashlib.sha256(key_string.encode()).hexdigest()[:16]
        return f"TENANT#{tenant_id}#CACHE#{key_hash}"

    def get(
        self,
        tenant_id: str,
        cache_key: str,
        key_parts: Optional[Dict[str, Any]] = None,
    ) -> Optional[Any]:
        """
        Get cached value
        
        Args:
            tenant_id: Tenant identifier
            cache_key: Cache key prefix (e.g., 'dashboard_kpis')
            key_parts: Optional additional key components
            
        Returns:
            Cached value if found and not expired, None otherwise
        """
        if key_parts:
            pk = self._generate_cache_key(tenant_id, {**{"type": cache_key}, **key_parts})
        else:
            pk = f"TENANT#{tenant_id}#CACHE#{cache_key}"
        
        try:
            response = self.table.get_item(
                Key={"PK": pk, "SK": "CACHE"}
            )
            
            item = response.get("Item")
            if not item:
                return None
            
            # Check TTL
            ttl = item.get("ttl", 0)
            current_time = int(datetime.utcnow().timestamp())
            
            if ttl < current_time:
                # Expired, delete it
                self._delete_cache_item(pk)
                return None
            
            # Verify tenant isolation
            if item.get("tenant_id") != tenant_id:
                return None
            
            # Return cached data
            cached_data = item.get("data")
            if isinstance(cached_data, str):
                try:
                    return json.loads(cached_data)
                except json.JSONDecodeError:
                    return cached_data
            return cached_data
            
        except ClientError:
            return None

    def set(
        self,
        tenant_id: str,
        cache_key: str,
        value: Any,
        ttl_seconds: Optional[int] = None,
        key_parts: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Set cached value
        
        Args:
            tenant_id: Tenant identifier
            cache_key: Cache key prefix (e.g., 'dashboard_kpis')
            value: Value to cache
            ttl_seconds: TTL in seconds (defaults to default_ttl_seconds)
            key_parts: Optional additional key components
            
        Returns:
            True if successful, False otherwise
        """
        if key_parts:
            pk = self._generate_cache_key(tenant_id, {**{"type": cache_key}, **key_parts})
        else:
            pk = f"TENANT#{tenant_id}#CACHE#{cache_key}"
        
        ttl = ttl_seconds or self.default_ttl_seconds
        expiry_time = int((datetime.utcnow() + timedelta(seconds=ttl)).timestamp())
        
        # Serialize value if needed
        if not isinstance(value, (str, int, float, bool)):
            data = json.dumps(value, default=str)
        else:
            data = value
        
        try:
            self.table.put_item(
                Item={
                    "PK": pk,
                    "SK": "CACHE",
                    "tenant_id": tenant_id,
                    "cache_key": cache_key,
                    "data": data,
                    "ttl": expiry_time,
                    "created_at": datetime.utcnow().isoformat(),
                }
            )
            return True
        except ClientError:
            return False

    def delete(
        self,
        tenant_id: str,
        cache_key: str,
        key_parts: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Delete cached value
        
        Args:
            tenant_id: Tenant identifier
            cache_key: Cache key prefix
            key_parts: Optional additional key components
            
        Returns:
            True if successful, False otherwise
        """
        if key_parts:
            pk = self._generate_cache_key(tenant_id, {**{"type": cache_key}, **key_parts})
        else:
            pk = f"TENANT#{tenant_id}#CACHE#{cache_key}"
        
        return self._delete_cache_item(pk)

    def _delete_cache_item(self, pk: str) -> bool:
        """Delete cache item by PK"""
        try:
            self.table.delete_item(Key={"PK": pk, "SK": "CACHE"})
            return True
        except ClientError:
            return False

    def get_or_set(
        self,
        tenant_id: str,
        cache_key: str,
        fetch_function: Callable[[], Any],
        ttl_seconds: Optional[int] = None,
        key_parts: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        Get cached value or fetch and cache if not found
        
        Args:
            tenant_id: Tenant identifier
            cache_key: Cache key prefix
            fetch_function: Function to call if cache miss
            ttl_seconds: TTL in seconds
            key_parts: Optional additional key components
            
        Returns:
            Cached or fetched value
        """
        # Try to get from cache
        cached_value = self.get(tenant_id, cache_key, key_parts)
        if cached_value is not None:
            return cached_value
        
        # Cache miss, fetch data
        value = fetch_function()
        
        # Cache the result
        if value is not None:
            self.set(tenant_id, cache_key, value, ttl_seconds, key_parts)
        
        return value

    def invalidate_pattern(
        self,
        tenant_id: str,
        cache_key_prefix: str,
    ) -> int:
        """
        Invalidate all cache entries matching a pattern
        
        Args:
            tenant_id: Tenant identifier
            cache_key_prefix: Cache key prefix to match
            
        Returns:
            Number of items invalidated
        """
        # This is a simplified implementation
        # In production, you might want to use a separate index for efficient pattern matching
        pk_prefix = f"TENANT#{tenant_id}#CACHE#{cache_key_prefix}"
        
        try:
            # Query items with this prefix
            response = self.table.query(
                KeyConditionExpression="begins_with(PK, :pk_prefix) AND SK = :sk",
                ExpressionAttributeValues={
                    ":pk_prefix": pk_prefix,
                    ":sk": "CACHE",
                },
                ProjectionExpression="PK, SK",
            )
            
            items = response.get("Items", [])
            count = 0
            
            # Delete each item
            for item in items:
                if self._delete_cache_item(item["PK"]):
                    count += 1
            
            return count
        except ClientError:
            return 0
