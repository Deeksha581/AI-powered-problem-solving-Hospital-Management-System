"""DynamoDB helper functions with tenant isolation"""
import os
from decimal import Decimal
from typing import Dict, List, Optional, Any
from datetime import datetime
import boto3
from boto3.dynamodb.conditions import Key, Attr
from botocore.exceptions import ClientError
from .performance_helper import monitor_performance, retry_on_throttle


def _convert_floats(obj: Any) -> Any:
    """Recursively convert float values to Decimal for DynamoDB compatibility"""
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, dict):
        return {k: _convert_floats(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_floats(i) for i in obj]
    return obj


class DynamoDBHelper:
    """Helper class for DynamoDB operations with tenant isolation"""

    def __init__(self, table_name: Optional[str] = None):
        """
        Initialize DynamoDB helper
        
        Args:
            table_name: DynamoDB table name (defaults to env var TABLE_NAME)
        """
        self.dynamodb = boto3.resource("dynamodb")
        self.table_name = table_name or os.environ.get("TABLE_NAME")
        if not self.table_name:
            raise ValueError("TABLE_NAME must be provided or set in environment")
        self.table = self.dynamodb.Table(self.table_name)

    def _add_tenant_prefix(self, tenant_id: str, key: str) -> str:
        """Add tenant prefix to key for isolation"""
        return f"TENANT#{tenant_id}#{key}"

    @retry_on_throttle(max_retries=3)
    @monitor_performance("dynamodb_put", tenant_id_param="tenant_id")
    def put_item(
        self,
        tenant_id: str,
        item: Dict[str, Any],
        condition_expression: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Put item into DynamoDB with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            item: Item to store (must include PK and SK)
            condition_expression: Optional condition for put
            
        Returns:
            The stored item
            
        Raises:
            ValueError: If PK or SK missing
            ClientError: If DynamoDB operation fails
        """
        if "PK" not in item or "SK" not in item:
            raise ValueError("Item must include PK and SK")

        # Add tenant_id to item
        item["tenant_id"] = tenant_id
        item["updated_at"] = datetime.utcnow().isoformat()
        
        if "created_at" not in item:
            item["created_at"] = item["updated_at"]

        # Convert floats to Decimal for DynamoDB compatibility
        item = _convert_floats(item)

        try:
            kwargs = {"Item": item}
            if condition_expression:
                kwargs["ConditionExpression"] = condition_expression

            self.table.put_item(**kwargs)
            return item
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ValueError("Condition check failed") from e
            raise

    @retry_on_throttle(max_retries=3)
    @monitor_performance("dynamodb_get", tenant_id_param="tenant_id")
    def get_item(
        self,
        tenant_id: str,
        pk: str,
        sk: str,
        consistent_read: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """
        Get item from DynamoDB with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            pk: Partition key value
            sk: Sort key value
            consistent_read: Whether to use consistent read
            
        Returns:
            Item if found, None otherwise
        """
        try:
            response = self.table.get_item(
                Key={"PK": pk, "SK": sk},
                ConsistentRead=consistent_read,
            )
            item = response.get("Item")
            
            # Verify tenant isolation
            if item and item.get("tenant_id") != tenant_id:
                return None
                
            return item
        except ClientError:
            return None

    @retry_on_throttle(max_retries=3)
    @monitor_performance("dynamodb_query", tenant_id_param="tenant_id")
    def query(
        self,
        tenant_id: str,
        key_condition_expression: Any,
        filter_expression: Optional[Any] = None,
        index_name: Optional[str] = None,
        limit: Optional[int] = None,
        scan_index_forward: bool = True,
        exclusive_start_key: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Query DynamoDB with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            key_condition_expression: Key condition for query
            filter_expression: Optional filter expression
            index_name: Optional GSI name
            limit: Maximum items to return
            scan_index_forward: Sort order (True=ascending, False=descending)
            exclusive_start_key: Pagination token
            
        Returns:
            Dict with 'items' and optional 'last_evaluated_key'
        """
        kwargs = {
            "KeyConditionExpression": key_condition_expression,
            "ScanIndexForward": scan_index_forward,
        }

        # Add tenant filter to ensure isolation
        tenant_filter = Attr("tenant_id").eq(tenant_id)
        if filter_expression:
            kwargs["FilterExpression"] = filter_expression & tenant_filter
        else:
            kwargs["FilterExpression"] = tenant_filter

        if index_name:
            kwargs["IndexName"] = index_name
        if limit:
            kwargs["Limit"] = limit
        if exclusive_start_key:
            kwargs["ExclusiveStartKey"] = exclusive_start_key

        try:
            response = self.table.query(**kwargs)
            return {
                "items": response.get("Items", []),
                "last_evaluated_key": response.get("LastEvaluatedKey"),
                "count": response.get("Count", 0),
            }
        except ClientError as e:
            raise RuntimeError(f"Query failed: {str(e)}") from e

    def update_item(
        self,
        tenant_id: str,
        pk: str,
        sk: str,
        update_expression: str,
        expression_attribute_values: Dict[str, Any],
        expression_attribute_names: Optional[Dict[str, str]] = None,
        condition_expression: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update item in DynamoDB with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            pk: Partition key value
            sk: Sort key value
            update_expression: Update expression
            expression_attribute_values: Values for update expression
            expression_attribute_names: Optional attribute name mappings
            condition_expression: Optional condition for update
            
        Returns:
            Updated item attributes
        """
        # Add updated_at timestamp
        if ":updated_at" not in expression_attribute_values:
            expression_attribute_values[":updated_at"] = datetime.utcnow().isoformat()
            if "SET" in update_expression:
                update_expression += ", updated_at = :updated_at"
            else:
                update_expression = "SET updated_at = :updated_at"

        # Convert floats to Decimal for DynamoDB compatibility
        expression_attribute_values = _convert_floats(expression_attribute_values)

        # Add tenant isolation condition
        tenant_condition = "tenant_id = :tenant_id"
        expression_attribute_values[":tenant_id"] = tenant_id
        
        if condition_expression:
            condition_expression = f"{condition_expression} AND {tenant_condition}"
        else:
            condition_expression = tenant_condition

        kwargs = {
            "Key": {"PK": pk, "SK": sk},
            "UpdateExpression": update_expression,
            "ExpressionAttributeValues": expression_attribute_values,
            "ConditionExpression": condition_expression,
            "ReturnValues": "ALL_NEW",
        }

        if expression_attribute_names:
            kwargs["ExpressionAttributeNames"] = expression_attribute_names

        try:
            response = self.table.update_item(**kwargs)
            return response.get("Attributes", {})
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ValueError("Item not found or tenant mismatch") from e
            raise

    def delete_item(
        self,
        tenant_id: str,
        pk: str,
        sk: str,
        condition_expression: Optional[str] = None,
    ) -> bool:
        """
        Delete item from DynamoDB with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            pk: Partition key value
            sk: Sort key value
            condition_expression: Optional condition for delete
            
        Returns:
            True if deleted, False otherwise
        """
        # Add tenant isolation condition
        tenant_condition = "tenant_id = :tenant_id"
        expression_attribute_values = {":tenant_id": tenant_id}
        
        if condition_expression:
            condition_expression = f"{condition_expression} AND {tenant_condition}"
        else:
            condition_expression = tenant_condition

        try:
            self.table.delete_item(
                Key={"PK": pk, "SK": sk},
                ConditionExpression=condition_expression,
                ExpressionAttributeValues=expression_attribute_values,
            )
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise

    def batch_get_items(
        self,
        tenant_id: str,
        keys: List[Dict[str, str]],
    ) -> List[Dict[str, Any]]:
        """
        Batch get items from DynamoDB with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            keys: List of keys (each with PK and SK)
            
        Returns:
            List of items (filtered by tenant)
        """
        if not keys:
            return []

        try:
            response = self.dynamodb.batch_get_item(
                RequestItems={
                    self.table_name: {
                        "Keys": keys,
                    }
                }
            )
            items = response.get("Responses", {}).get(self.table_name, [])
            
            # Filter by tenant
            return [item for item in items if item.get("tenant_id") == tenant_id]
        except ClientError as e:
            raise RuntimeError(f"Batch get failed: {str(e)}") from e

    def query_gsi1(
        self,
        tenant_id: str,
        gsi1pk: str,
        gsi1sk_begins_with: Optional[str] = None,
        limit: Optional[int] = None,
        scan_index_forward: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Query GSI1 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            gsi1pk: GSI1 partition key value
            gsi1sk_begins_with: Optional GSI1 sort key prefix
            limit: Maximum items to return
            scan_index_forward: Sort order (True=ascending, False=descending)
            
        Returns:
            List of items
        """
        if gsi1sk_begins_with:
            key_condition = Key("GSI1PK").eq(gsi1pk) & Key("GSI1SK").begins_with(gsi1sk_begins_with)
        else:
            key_condition = Key("GSI1PK").eq(gsi1pk)
        
        result = self.query(
            tenant_id=tenant_id,
            key_condition_expression=key_condition,
            index_name="GSI1",
            limit=limit,
            scan_index_forward=scan_index_forward,
        )
        
        return result.get("items", [])

    def query_gsi2(
        self,
        tenant_id: str,
        gsi2pk: str,
        gsi2sk_begins_with: Optional[str] = None,
        limit: Optional[int] = None,
        scan_index_forward: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Query GSI2 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            gsi2pk: GSI2 partition key value
            gsi2sk_begins_with: Optional GSI2 sort key prefix
            limit: Maximum items to return
            scan_index_forward: Sort order (True=ascending, False=descending)
            
        Returns:
            List of items
        """
        if gsi2sk_begins_with:
            key_condition = Key("GSI2PK").eq(gsi2pk) & Key("GSI2SK").begins_with(gsi2sk_begins_with)
        else:
            key_condition = Key("GSI2PK").eq(gsi2pk)
        
        result = self.query(
            tenant_id=tenant_id,
            key_condition_expression=key_condition,
            index_name="GSI2",
            limit=limit,
            scan_index_forward=scan_index_forward,
        )
        
        return result.get("items", [])

    def query_gsi3(
        self,
        tenant_id: str,
        gsi3pk: str,
        gsi3sk_begins_with: Optional[str] = None,
        limit: Optional[int] = None,
        scan_index_forward: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Query GSI3 with tenant isolation
        
        Args:
            tenant_id: Tenant identifier
            gsi3pk: GSI3 partition key value
            gsi3sk_begins_with: Optional GSI3 sort key prefix
            limit: Maximum items to return
            scan_index_forward: Sort order (True=ascending, False=descending)
            
        Returns:
            List of items
        """
        if gsi3sk_begins_with:
            key_condition = Key("GSI3PK").eq(gsi3pk) & Key("GSI3SK").begins_with(gsi3sk_begins_with)
        else:
            key_condition = Key("GSI3PK").eq(gsi3pk)
        
        result = self.query(
            tenant_id=tenant_id,
            key_condition_expression=key_condition,
            index_name="GSI3",
            limit=limit,
            scan_index_forward=scan_index_forward,
        )
        
        return result.get("items", [])
