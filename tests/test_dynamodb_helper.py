"""Unit tests for DynamoDB helper"""
import sys
import os
import pytest
from boto3.dynamodb.conditions import Key

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.dynamodb_helper import DynamoDBHelper


class TestDynamoDBHelper:
    """Test DynamoDB helper functions"""

    def test_put_item(self, dynamodb_table, sample_tenant_id):
        """Test putting an item with tenant isolation"""
        helper = DynamoDBHelper()
        
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
            "email": "test@example.com",
            "role": "Doctor",
        }
        
        result = helper.put_item(sample_tenant_id, item)
        
        assert result["tenant_id"] == sample_tenant_id
        assert "created_at" in result
        assert "updated_at" in result
        assert result["user_id"] == "user123"

    def test_get_item(self, dynamodb_table, sample_tenant_id):
        """Test getting an item with tenant isolation"""
        helper = DynamoDBHelper()
        
        # Put item first
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
            "email": "test@example.com",
        }
        helper.put_item(sample_tenant_id, item)
        
        # Get item
        result = helper.get_item(
            sample_tenant_id,
            f"TENANT#{sample_tenant_id}#USER#user123",
            "METADATA"
        )
        
        assert result is not None
        assert result["user_id"] == "user123"
        assert result["tenant_id"] == sample_tenant_id

    def test_get_item_wrong_tenant(self, dynamodb_table, sample_tenant_id):
        """Test that getting item with wrong tenant returns None"""
        helper = DynamoDBHelper()
        
        # Put item for tenant1
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
        }
        helper.put_item(sample_tenant_id, item)
        
        # Try to get with different tenant
        result = helper.get_item(
            "different_tenant",
            f"TENANT#{sample_tenant_id}#USER#user123",
            "METADATA"
        )
        
        assert result is None

    def test_query_with_tenant_isolation(self, dynamodb_table, sample_tenant_id):
        """Test querying items with tenant isolation"""
        helper = DynamoDBHelper()
        
        # Put multiple items for same tenant
        for i in range(3):
            item = {
                "PK": f"TENANT#{sample_tenant_id}#USERS",
                "SK": f"USER#user{i}",
                "GSI1PK": f"TENANT#{sample_tenant_id}#USERS",
                "GSI1SK": f"ROLE#Doctor#USER#user{i}",
                "user_id": f"user{i}",
                "role": "Doctor",
            }
            helper.put_item(sample_tenant_id, item)
        
        # Query items
        result = helper.query(
            sample_tenant_id,
            Key("PK").eq(f"TENANT#{sample_tenant_id}#USERS")
        )
        
        assert result["count"] == 3
        assert len(result["items"]) == 3
        assert all(item["tenant_id"] == sample_tenant_id for item in result["items"])

    def test_update_item(self, dynamodb_table, sample_tenant_id):
        """Test updating an item with tenant isolation"""
        helper = DynamoDBHelper()
        
        # Put item first
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
            "email": "old@example.com",
        }
        helper.put_item(sample_tenant_id, item)
        
        # Update item
        result = helper.update_item(
            sample_tenant_id,
            f"TENANT#{sample_tenant_id}#USER#user123",
            "METADATA",
            "SET email = :email",
            {":email": "new@example.com"}
        )
        
        assert result["email"] == "new@example.com"
        assert "updated_at" in result

    def test_update_item_wrong_tenant(self, dynamodb_table, sample_tenant_id):
        """Test that updating item with wrong tenant fails"""
        helper = DynamoDBHelper()
        
        # Put item for tenant1
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
        }
        helper.put_item(sample_tenant_id, item)
        
        # Try to update with different tenant
        with pytest.raises(ValueError, match="tenant mismatch"):
            helper.update_item(
                "different_tenant",
                f"TENANT#{sample_tenant_id}#USER#user123",
                "METADATA",
                "SET email = :email",
                {":email": "new@example.com"}
            )

    def test_delete_item(self, dynamodb_table, sample_tenant_id):
        """Test deleting an item with tenant isolation"""
        helper = DynamoDBHelper()
        
        # Put item first
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
        }
        helper.put_item(sample_tenant_id, item)
        
        # Delete item
        result = helper.delete_item(
            sample_tenant_id,
            f"TENANT#{sample_tenant_id}#USER#user123",
            "METADATA"
        )
        
        assert result is True
        
        # Verify item is deleted
        get_result = helper.get_item(
            sample_tenant_id,
            f"TENANT#{sample_tenant_id}#USER#user123",
            "METADATA"
        )
        assert get_result is None

    def test_delete_item_wrong_tenant(self, dynamodb_table, sample_tenant_id):
        """Test that deleting item with wrong tenant fails"""
        helper = DynamoDBHelper()
        
        # Put item for tenant1
        item = {
            "PK": f"TENANT#{sample_tenant_id}#USER#user123",
            "SK": "METADATA",
            "user_id": "user123",
        }
        helper.put_item(sample_tenant_id, item)
        
        # Try to delete with different tenant
        result = helper.delete_item(
            "different_tenant",
            f"TENANT#{sample_tenant_id}#USER#user123",
            "METADATA"
        )
        
        assert result is False

    def test_batch_get_items(self, dynamodb_table, sample_tenant_id):
        """Test batch getting items with tenant isolation"""
        helper = DynamoDBHelper()
        
        # Put multiple items
        items = []
        for i in range(3):
            item = {
                "PK": f"TENANT#{sample_tenant_id}#USER#user{i}",
                "SK": "METADATA",
                "user_id": f"user{i}",
            }
            helper.put_item(sample_tenant_id, item)
            items.append({"PK": item["PK"], "SK": item["SK"]})
        
        # Batch get items
        result = helper.batch_get_items(sample_tenant_id, items)
        
        assert len(result) == 3
        assert all(item["tenant_id"] == sample_tenant_id for item in result)
