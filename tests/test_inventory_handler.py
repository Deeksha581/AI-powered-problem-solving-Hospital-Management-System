"""Unit tests for inventory service Lambda handler"""
import os
import sys
import json
import functools
import pytest
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_s3
import boto3
from decimal import Decimal
from datetime import datetime, timedelta

# Set environment variables before importing handler
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["EVENT_BUS_NAME"] = "test-event-bus"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add inventory function to path
inventory_function_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "inventory")
if inventory_function_path not in sys.path:
    sys.path.insert(0, inventory_function_path)


@pytest.fixture
def mock_context():
    """Mock Lambda context"""
    context = Mock()
    context.request_id = "test-request-id"
    return context


@pytest.fixture
def mock_user_context():
    """Mock user context for authenticated requests"""
    from utils.jwt_helper import UserContext
    return UserContext(
        user_id="inventory123",
        tenant_id="hospital123",
        role="Inventory_Manager",
        email="inventory@hospital.com",
        groups=["Inventory_Manager"],
        token="mock-token",
    )


@pytest.fixture
def inventory_handler(aws_credentials):
    """Import inventory handler module with mocked decorators"""
    import importlib.util
    
    # Create a mock require_tenant that just passes through
    def mock_require_tenant(allowed_roles=None):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                return func(event, context)
            return wrapper
        return decorator
    
    # Create a mock audit_log that just passes through
    def mock_audit_log(action, resource_type):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                return func(event, context)
            return wrapper
        return decorator
    
    # Import inventory handler with patched decorators
    inventory_handler_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "inventory", "handler.py")
    
    with patch("utils.decorators.require_tenant", mock_require_tenant), \
         patch("utils.decorators.audit_log", mock_audit_log):
        
        spec = importlib.util.spec_from_file_location("inventory_handler_module", inventory_handler_path)
        inventory_handler_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inventory_handler_module)
    
    yield inventory_handler_module


class TestStockAddition:
    """Tests for stock addition with batch tracking - Requirements 8.2, 8.6"""
    
    def test_add_stock_with_batch_tracking(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test stock addition with batch information - Requirement 8.2"""
        
        tenant_id = "hospital123"
        item_id = "item123"
        
        # Create inventory item in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Paracetamol 500mg",
            "category": "Medicine",
            "current_quantity": 100,
            "unit": "tablets",
            "reorder_level": 50,
            "unit_price": Decimal("0.50"),
            "supplier": "PharmaCorp",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/inventory/items/{item_id}/add-stock",
            "pathParameters": {"itemId": item_id},
            "body": json.dumps({
                "quantity": 200,
                "batch_number": "BATCH-2024-001",
                "supplier": "PharmaCorp",
                "expiry_date": "2025-12-31",
                "notes": "New stock arrival",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_record_stock_addition(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["item_id"] == item_id
        assert data["transaction_type"] == "Addition"
        assert data["quantity"] == 200
        assert data["batch_number"] == "BATCH-2024-001"
        assert int(data["previous_quantity"]) == 100
        assert int(data["new_quantity"]) == 300
        assert "transaction_id" in data


class TestStockConsumption:
    """Tests for stock consumption with department tracking - Requirement 8.3"""
    
    def test_consume_stock_with_department_tracking(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test stock consumption with department tracking - Requirement 8.3"""
        
        tenant_id = "hospital123"
        item_id = "item789"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Bandages",
            "category": "Supplies",
            "current_quantity": 200,
            "unit": "rolls",
            "reorder_level": 50,
            "unit_price": Decimal("1.50"),
            "supplier": "MedSupply",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/inventory/items/{item_id}/consume-stock",
            "pathParameters": {"itemId": item_id},
            "body": json.dumps({
                "quantity": 50,
                "department": "Emergency",
                "batch_number": "BATCH-2024-001",
                "notes": "Emergency department usage",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_record_stock_consumption(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["item_id"] == item_id
        assert data["transaction_type"] == "Consumption"
        assert data["quantity"] == 50
        assert data["department"] == "Emergency"
        assert int(data["previous_quantity"]) == 200
        assert int(data["new_quantity"]) == 150
        assert "transaction_id" in data


class TestLowStockAlerts:
    """Tests for low stock alert generation - Requirement 8.4"""
    
    def test_generate_low_stock_alert_on_consumption(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test low stock alert generation when quantity falls below reorder level - Requirement 8.4"""
        
        tenant_id = "hospital123"
        item_id = "item111"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Insulin",
            "category": "Medicine",
            "current_quantity": 60,
            "unit": "vials",
            "reorder_level": 50,
            "unit_price": Decimal("25.00"),
            "supplier": "PharmaCorp",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/inventory/items/{item_id}/consume-stock",
            "pathParameters": {"itemId": item_id},
            "body": json.dumps({
                "quantity": 15,
                "department": "Pharmacy",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_record_stock_consumption(event, mock_context)
        
        body = json.loads(response["body"])
        data = body["data"]
        
        # Verify alert was generated
        assert data["is_low_stock"] is True
        assert data["alert_generated"] is True
        assert int(data["new_quantity"]) == 45


class TestRealTimeUpdates:
    """Tests for real-time stock quantity updates - Requirement 8.6"""
    
    def test_stock_quantity_updates_within_one_second(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test stock quantity updates in real-time within 1 second - Requirement 8.6"""
        
        tenant_id = "hospital123"
        item_id = "item333"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Antibiotics",
            "category": "Medicine",
            "current_quantity": 100,
            "unit": "tablets",
            "reorder_level": 30,
            "unit_price": Decimal("5.00"),
            "supplier": "PharmaCorp",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Test addition
        start_time = datetime.utcnow()
        
        add_event = {
            "httpMethod": "POST",
            "path": f"/inventory/items/{item_id}/add-stock",
            "pathParameters": {"itemId": item_id},
            "body": json.dumps({
                "quantity": 50,
                "batch_number": "BATCH-2024-003",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_record_stock_addition(add_event, mock_context)
        add_time = (datetime.utcnow() - start_time).total_seconds()
        
        assert add_time < 1.0
        assert int(json.loads(response["body"])["data"]["new_quantity"]) == 150
