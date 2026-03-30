"""Unit tests for inventory expiry and purchase order functionality"""
import os
import sys
import json
import functools
import pytest
from unittest.mock import Mock, patch
from moto import mock_dynamodb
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


class TestExpiryAlerts:
    """Tests for medicine expiry alert generation - Requirements 9.1, 9.2, 9.3, 9.4"""
    
    def test_generate_expiry_alert_for_30_days(self, inventory_handler, dynamodb_table, audit_table, mock_context):
        """Test expiry alert generation for medicines expiring within 30 days - Requirement 9.2"""
        
        tenant_id = "hospital123"
        item_id = "item555"
        batch_number = "BATCH-2024-EXP"
        
        # Create inventory item
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Aspirin",
            "category": "Medicine",
            "current_quantity": 100,
            "unit": "tablets",
            "reorder_level": 50,
            "unit_price": Decimal("0.25"),
            "supplier": "PharmaCorp",
        })
        
        # Create batch expiring in 25 days
        expiry_date = (datetime.utcnow() + timedelta(days=25)).strftime("%Y-%m-%d")
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"BATCH#{batch_number}",
            "GSI2PK": f"TENANT#{tenant_id}#BATCHES",
            "GSI2SK": f"EXPIRY#{expiry_date}",
            "batch_number": batch_number,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "quantity": 100,
            "expiry_date": expiry_date,
            "received_date": "2024-01-01",
            "supplier": "PharmaCorp",
        })
        
        # Generate expiry alert
        result = inventory_handler._generate_expiry_alert(
            tenant_id=tenant_id,
            item_id=item_id,
            batch_number=batch_number,
            expiry_date=expiry_date,
            days_until_expiry=25,
            is_critical=False,
        )
        
        assert result is True
    
    def test_mark_alert_as_critical_for_7_days(self, inventory_handler, dynamodb_table, audit_table, mock_context):
        """Test critical alert marking for medicines expiring within 7 days - Requirement 9.4"""
        
        tenant_id = "hospital123"
        item_id = "item666"
        batch_number = "BATCH-2024-CRITICAL"
        
        # Create inventory item
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Insulin",
            "category": "Medicine",
            "current_quantity": 50,
            "unit": "vials",
            "reorder_level": 20,
            "unit_price": Decimal("25.00"),
            "supplier": "PharmaCorp",
        })
        
        # Create batch expiring in 5 days
        expiry_date = (datetime.utcnow() + timedelta(days=5)).strftime("%Y-%m-%d")
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"BATCH#{batch_number}",
            "GSI2PK": f"TENANT#{tenant_id}#BATCHES",
            "GSI2SK": f"EXPIRY#{expiry_date}",
            "batch_number": batch_number,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "quantity": 50,
            "expiry_date": expiry_date,
            "received_date": "2024-01-01",
            "supplier": "PharmaCorp",
        })
        
        # Generate expiry alert with critical flag
        result = inventory_handler._generate_expiry_alert(
            tenant_id=tenant_id,
            item_id=item_id,
            batch_number=batch_number,
            expiry_date=expiry_date,
            days_until_expiry=5,
            is_critical=True,
        )
        
        assert result is True
        
        # Verify alert is marked as critical
        alert_pk = f"TENANT#{tenant_id}#BATCH#{batch_number}#EXPIRY_ALERT"
        alert_sk = "METADATA"
        
        response = dynamodb_table.get_item(Key={"PK": alert_pk, "SK": alert_sk})
        alert = response.get("Item")
        
        assert alert is not None
        assert alert["is_critical"] is True
        assert alert["days_until_expiry"] == 5
    
    def test_prevent_dispensing_expired_medicine(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test prevention of dispensing expired medicines - Requirement 9.5"""
        
        tenant_id = "hospital123"
        item_id = "item777"
        batch_number = "BATCH-2024-EXPIRED"
        
        # Create inventory item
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
        })
        
        # Create expired batch
        expiry_date = (datetime.utcnow() - timedelta(days=10)).strftime("%Y-%m-%d")
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"BATCH#{batch_number}",
            "GSI2PK": f"TENANT#{tenant_id}#BATCHES",
            "GSI2SK": f"EXPIRY#{expiry_date}",
            "batch_number": batch_number,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "quantity": 100,
            "expiry_date": expiry_date,
            "received_date": "2023-01-01",
            "supplier": "PharmaCorp",
        })
        
        # Attempt to consume stock
        event = {
            "httpMethod": "POST",
            "path": f"/inventory/items/{item_id}/consume-stock",
            "pathParameters": {"itemId": item_id},
            "body": json.dumps({
                "quantity": 10,
                "department": "Pharmacy",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_record_stock_consumption(event, mock_context)
        
        # Should return validation error
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "expired" in body["error"]["message"].lower()


class TestPurchaseOrders:
    """Tests for purchase order management - Requirements 10.1, 10.2, 10.3, 10.4, 10.5"""
    
    def test_create_purchase_order_with_unique_po_number(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test PO creation with unique PO number - Requirements 10.1, 10.2"""
        
        tenant_id = "hospital123"
        
        event = {
            "httpMethod": "POST",
            "path": "/inventory/purchase-orders",
            "body": json.dumps({
                "supplier_id": "supplier123",
                "supplier_name": "MedSupply Corp",
                "items": [
                    {
                        "item_id": "item001",
                        "item_name": "Paracetamol",
                        "quantity": 500,
                        "unit_price": "0.50",
                    },
                    {
                        "item_id": "item002",
                        "item_name": "Bandages",
                        "quantity": 200,
                        "unit_price": "1.50",
                    },
                ],
                "expected_delivery_date": "2024-02-15",
                "notes": "Urgent order",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_create_purchase_order(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert "po_id" in data
        assert "po_number" in data
        assert data["po_number"].startswith("PO-")
        assert data["supplier_name"] == "MedSupply Corp"
        assert len(data["items"]) == 2
        assert data["status"] == "Created"
        assert float(data["total_amount"]) == 550.0  # (500 * 0.50) + (200 * 1.50)
    
    def test_update_po_status(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test PO status update - Requirement 10.3"""
        
        tenant_id = "hospital123"
        po_id = "po123"
        
        # Create purchase order
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PO#{po_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PURCHASE_ORDERS",
            "GSI1SK": "STATUS#Created#DATE#2024-02-15",
            "po_id": po_id,
            "po_number": "PO-20240115-ABC123",
            "tenant_id": tenant_id,
            "supplier_id": "supplier123",
            "supplier_name": "MedSupply Corp",
            "items": [
                {
                    "item_id": "item001",
                    "item_name": "Paracetamol",
                    "quantity": 500,
                    "unit_price": "0.50",
                }
            ],
            "total_amount": Decimal("250.00"),
            "status": "Created",
            "expected_delivery_date": "2024-02-15",
            "created_at": "2024-01-15T10:00:00Z",
            "created_by": "inventory123",
        })
        
        event = {
            "httpMethod": "PUT",
            "path": f"/inventory/purchase-orders/{po_id}",
            "pathParameters": {"poId": po_id},
            "body": json.dumps({
                "status": "Sent",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_update_po_status(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["old_status"] == "Created"
        assert data["new_status"] == "Sent"
    
    def test_automatic_stock_update_on_po_receipt(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test automatic stock update when PO status changes to Received - Requirement 10.4"""
        
        tenant_id = "hospital123"
        po_id = "po456"
        item_id = "item888"
        
        # Create inventory item
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": "Paracetamol",
            "category": "Medicine",
            "current_quantity": 100,
            "unit": "tablets",
            "reorder_level": 50,
            "unit_price": Decimal("0.50"),
            "supplier": "PharmaCorp",
        })
        
        # Create purchase order
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PO#{po_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PURCHASE_ORDERS",
            "GSI1SK": "STATUS#Sent#DATE#2024-02-15",
            "po_id": po_id,
            "po_number": "PO-20240115-XYZ789",
            "tenant_id": tenant_id,
            "supplier_id": "supplier123",
            "supplier_name": "PharmaCorp",
            "items": [
                {
                    "item_id": item_id,
                    "item_name": "Paracetamol",
                    "quantity": 500,
                    "unit_price": "0.50",
                }
            ],
            "total_amount": Decimal("250.00"),
            "status": "Sent",
            "expected_delivery_date": "2024-02-15",
            "created_at": "2024-01-15T10:00:00Z",
            "created_by": "inventory123",
        })
        
        # Update PO status to Received
        event = {
            "httpMethod": "PUT",
            "path": f"/inventory/purchase-orders/{po_id}",
            "pathParameters": {"poId": po_id},
            "body": json.dumps({
                "status": "Received",
                "actual_delivery_date": "2024-02-14",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_update_po_status(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["new_status"] == "Received"
        assert len(data["stock_updates"]) == 1
        assert data["stock_updates"][0]["item_id"] == item_id
        assert int(data["stock_updates"][0]["quantity"]) == 500
        
        # Verify stock was updated
        item_response = dynamodb_table.get_item(
            Key={"PK": f"TENANT#{tenant_id}#ITEM#{item_id}", "SK": "METADATA"}
        )
        item = item_response.get("Item")
        assert int(item["current_quantity"]) == 600  # 100 + 500
    
    def test_get_pending_purchase_orders_sorted_by_delivery_date(self, inventory_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test pending PO retrieval sorted by expected delivery date - Requirement 10.5"""
        
        tenant_id = "hospital123"
        
        # Create multiple purchase orders with different delivery dates
        pos = [
            {
                "po_id": "po001",
                "po_number": "PO-20240115-001",
                "status": "Created",
                "expected_delivery_date": "2024-02-20",
            },
            {
                "po_id": "po002",
                "po_number": "PO-20240115-002",
                "status": "Sent",
                "expected_delivery_date": "2024-02-10",
            },
            {
                "po_id": "po003",
                "po_number": "PO-20240115-003",
                "status": "Created",
                "expected_delivery_date": "2024-02-05",
            },
        ]
        
        for po in pos:
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PO#{po['po_id']}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PURCHASE_ORDERS",
                "GSI1SK": f"STATUS#{po['status']}#DATE#{po['expected_delivery_date']}",
                "po_id": po["po_id"],
                "po_number": po["po_number"],
                "tenant_id": tenant_id,
                "supplier_id": "supplier123",
                "supplier_name": "MedSupply Corp",
                "items": [],
                "total_amount": Decimal("100.00"),
                "status": po["status"],
                "expected_delivery_date": po["expected_delivery_date"],
                "created_at": "2024-01-15T10:00:00Z",
                "created_by": "inventory123",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/inventory/purchase-orders",
            "queryStringParameters": {"status": "Created,Sent"},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = inventory_handler.handle_get_purchase_orders(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["count"] == 3
        
        # Verify sorted by delivery date (earliest first)
        po_list = data["purchase_orders"]
        assert po_list[0]["expected_delivery_date"] == "2024-02-05"
        assert po_list[1]["expected_delivery_date"] == "2024-02-10"
        assert po_list[2]["expected_delivery_date"] == "2024-02-20"
