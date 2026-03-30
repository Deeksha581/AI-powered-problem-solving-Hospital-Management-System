"""Unit tests for billing service Lambda handler"""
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
os.environ["BUCKET_NAME"] = "test-bucket"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add billing function to path
billing_function_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "billing")
if billing_function_path not in sys.path:
    sys.path.insert(0, billing_function_path)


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
        user_id="billing123",
        tenant_id="hospital123",
        role="Billing_Staff",
        email="billing@hospital.com",
        groups=["Billing_Staff"],
        token="mock-token",
    )


@pytest.fixture
def billing_handler(aws_credentials):
    """Import billing handler module with mocked decorators"""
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
    
    # Import billing handler with patched decorators
    billing_handler_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "billing", "handler.py")
    
    with patch("utils.decorators.require_tenant", mock_require_tenant), \
         patch("utils.decorators.audit_log", mock_audit_log):
        
        spec = importlib.util.spec_from_file_location("billing_handler_module", billing_handler_path)
        billing_handler_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(billing_handler_module)
    
    yield billing_handler_module


class TestGenerateInvoice:
    """Tests for invoice generation endpoint"""
    
    def test_generate_invoice_with_single_service(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test invoice generation with single service - Requirement 6.1, 6.2"""
        
        tenant_id = "hospital123"
        patient_id = "patient123"
        
        # Create patient in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "John",
            "last_name": "Doe",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/invoices",
            "body": json.dumps({
                "patient_id": patient_id,
                "services": [
                    {
                        "service_name": "Consultation",
                        "quantity": 1,
                        "unit_price": 150.00,
                    }
                ],
                "tax_rate": 0.10,
                "discount": 0,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_generate_invoice(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["patient_id"] == patient_id
        assert data["patient_name"] == "John Doe"
        assert data["status"] == "Pending"
        assert "invoice_number" in data
        assert data["invoice_number"].startswith("INV-")
        assert float(data["subtotal"]) == 150.00
        assert float(data["tax"]) == 15.00
        assert float(data["total_amount"]) == 165.00
        assert "s3_document_key" in data
    
    def test_generate_invoice_with_multiple_services(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test invoice generation with multiple services - Requirement 6.1"""
        
        tenant_id = "hospital123"
        patient_id = "patient456"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "Jane",
            "last_name": "Smith",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/invoices",
            "body": json.dumps({
                "patient_id": patient_id,
                "services": [
                    {"service_name": "X-Ray", "quantity": 2, "unit_price": 200.00},
                    {"service_name": "Blood Test", "quantity": 1, "unit_price": 75.00},
                    {"service_name": "Consultation", "quantity": 1, "unit_price": 150.00},
                ],
                "tax_rate": 0.08,
                "discount": 25.00,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_generate_invoice(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        data = body["data"]
        
        # Subtotal: 200*2 + 75 + 150 = 625
        # Tax: 625 * 0.08 = 50
        # Total: 625 + 50 - 25 = 650
        assert float(data["subtotal"]) == 625.00
        assert float(data["tax"]) == 50.00
        assert float(data["discount"]) == 25.00
        assert float(data["total_amount"]) == 650.00
        assert len(data["services"]) == 3
    
    def test_generate_invoice_assigns_unique_invoice_number(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test invoice generation assigns unique invoice number - Requirement 6.2"""
        
        tenant_id = "hospital123"
        patient_id = "patient789"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "Test",
            "last_name": "Patient",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Generate first invoice
        event1 = {
            "httpMethod": "POST",
            "path": "/billing/invoices",
            "body": json.dumps({
                "patient_id": patient_id,
                "services": [{"service_name": "Service1", "quantity": 1, "unit_price": 100.00}],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response1 = billing_handler.handle_generate_invoice(event1, mock_context)
        body1 = json.loads(response1["body"])
        invoice_number1 = body1["data"]["invoice_number"]
        
        # Generate second invoice
        event2 = {
            "httpMethod": "POST",
            "path": "/billing/invoices",
            "body": json.dumps({
                "patient_id": patient_id,
                "services": [{"service_name": "Service2", "quantity": 1, "unit_price": 200.00}],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response2 = billing_handler.handle_generate_invoice(event2, mock_context)
        body2 = json.loads(response2["body"])
        invoice_number2 = body2["data"]["invoice_number"]
        
        # Invoice numbers should be unique
        assert invoice_number1 != invoice_number2
        assert invoice_number1.startswith("INV-")
        assert invoice_number2.startswith("INV-")
    
    def test_generate_invoice_stores_pdf_in_s3(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test invoice generation stores PDF in S3 - Requirement 6.6"""
        
        tenant_id = "hospital123"
        patient_id = "patient999"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "PDF",
            "last_name": "Test",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/invoices",
            "body": json.dumps({
                "patient_id": patient_id,
                "services": [{"service_name": "Test Service", "quantity": 1, "unit_price": 100.00}],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_generate_invoice(event, mock_context)
        body = json.loads(response["body"])
        s3_key = body["data"]["s3_document_key"]
        
        # Verify S3 key format
        assert s3_key.startswith("invoices/")
        assert s3_key.endswith(".pdf")
        
        # Verify file exists in S3
        s3_client = boto3.client("s3", region_name="us-east-1")
        full_key = f"tenants/{tenant_id}/{s3_key}"
        
        try:
            s3_client.head_object(Bucket="test-bucket", Key=full_key)
            file_exists = True
        except:
            file_exists = False
        
        assert file_exists is True


class TestRecordPayment:
    """Tests for payment recording endpoint"""
    
    def test_record_payment_with_cash(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test payment recording with cash payment method - Requirement 6.3"""
        
        tenant_id = "hospital123"
        invoice_id = "invoice123"
        
        # Create invoice in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "invoice_id": invoice_id,
            "invoice_number": "INV-20240115-0001",
            "total_amount": Decimal("500.00"),
            "status": "Pending",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/payments",
            "body": json.dumps({
                "invoice_id": invoice_id,
                "amount": 500.00,
                "payment_method": "Cash",
                "transaction_id": "CASH-001",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_record_payment(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["invoice_id"] == invoice_id
        assert float(data["amount"]) == 500.00
        assert data["payment_method"] == "Cash"
        assert data["transaction_id"] == "CASH-001"
        assert data["invoice_status"] == "Paid"
        assert float(data["remaining_balance"]) == 0.00
    
    def test_record_partial_payment(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test partial payment recording - Requirement 6.3"""
        
        tenant_id = "hospital123"
        invoice_id = "invoice456"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "invoice_id": invoice_id,
            "invoice_number": "INV-20240115-0002",
            "total_amount": Decimal("1000.00"),
            "status": "Pending",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # First partial payment
        event1 = {
            "httpMethod": "POST",
            "path": "/billing/payments",
            "body": json.dumps({
                "invoice_id": invoice_id,
                "amount": 300.00,
                "payment_method": "Card",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response1 = billing_handler.handle_record_payment(event1, mock_context)
        body1 = json.loads(response1["body"])
        
        assert body1["data"]["invoice_status"] == "Pending"
        assert float(body1["data"]["remaining_balance"]) == 700.00
        
        # Second partial payment
        event2 = {
            "httpMethod": "POST",
            "path": "/billing/payments",
            "body": json.dumps({
                "invoice_id": invoice_id,
                "amount": 700.00,
                "payment_method": "Online",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response2 = billing_handler.handle_record_payment(event2, mock_context)
        body2 = json.loads(response2["body"])
        
        assert body2["data"]["invoice_status"] == "Paid"
        assert float(body2["data"]["remaining_balance"]) == 0.00
    
    def test_record_payment_with_different_payment_methods(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test payment recording with different payment methods - Requirement 6.3"""
        
        tenant_id = "hospital123"
        payment_methods = ["Cash", "Card", "Insurance", "Online"]
        
        for idx, method in enumerate(payment_methods):
            invoice_id = f"invoice{idx}"
            
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
                "SK": "METADATA",
                "tenant_id": tenant_id,
                "invoice_id": invoice_id,
                "invoice_number": f"INV-20240115-000{idx}",
                "total_amount": Decimal("100.00"),
                "status": "Pending",
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
            
            event = {
                "httpMethod": "POST",
                "path": "/billing/payments",
                "body": json.dumps({
                    "invoice_id": invoice_id,
                    "amount": 100.00,
                    "payment_method": method,
                }),
                "headers": {"Authorization": "Bearer mock-token"},
                "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
                "user_context": mock_user_context,
            }
            
            response = billing_handler.handle_record_payment(event, mock_context)
            body = json.loads(response["body"])
            
            assert body["data"]["payment_method"] == method
            assert body["data"]["invoice_status"] == "Paid"


class TestOutstandingInvoices:
    """Tests for outstanding invoices retrieval"""
    
    def test_get_outstanding_invoices_sorted_by_due_date(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test outstanding invoices retrieval sorted by due date - Requirement 6.4"""
        
        tenant_id = "hospital123"
        
        # Create pending invoices with different due dates
        invoices = [
            {"id": "inv1", "due_date": "2024-01-20T00:00:00Z", "amount": "100.00"},
            {"id": "inv2", "due_date": "2024-01-18T00:00:00Z", "amount": "200.00"},
            {"id": "inv3", "due_date": "2024-01-25T00:00:00Z", "amount": "150.00"},
        ]
        
        for inv in invoices:
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#INVOICE#{inv['id']}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
                "GSI1SK": f"STATUS#Pending#DATE#2024-01-15",
                "tenant_id": tenant_id,
                "invoice_id": inv["id"],
                "invoice_number": f"INV-{inv['id']}",
                "patient_id": "patient123",
                "patient_name": "Test Patient",
                "total_amount": Decimal(inv["amount"]),
                "status": "Pending",
                "due_date": inv["due_date"],
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/invoices/outstanding",
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_get_outstanding_invoices(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        outstanding = body["data"]["outstanding_invoices"]
        assert len(outstanding) == 3
        
        # Verify sorted by due date (earliest first)
        assert outstanding[0]["due_date"] == "2024-01-18T00:00:00Z"
        assert outstanding[1]["due_date"] == "2024-01-20T00:00:00Z"
        assert outstanding[2]["due_date"] == "2024-01-25T00:00:00Z"
    
    def test_get_outstanding_invoices_includes_overdue(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test outstanding invoices includes overdue invoices - Requirement 6.4"""
        
        tenant_id = "hospital123"
        
        # Create pending invoice
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#pending1",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": "STATUS#Pending#DATE#2024-01-15",
            "tenant_id": tenant_id,
            "invoice_id": "pending1",
            "invoice_number": "INV-PENDING-001",
            "patient_id": "patient123",
            "patient_name": "Test Patient",
            "total_amount": Decimal("100.00"),
            "status": "Pending",
            "due_date": "2024-02-15T00:00:00Z",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # Create overdue invoice
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#overdue1",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": "STATUS#Overdue#DATE#2024-01-10",
            "tenant_id": tenant_id,
            "invoice_id": "overdue1",
            "invoice_number": "INV-OVERDUE-001",
            "patient_id": "patient456",
            "patient_name": "Overdue Patient",
            "total_amount": Decimal("200.00"),
            "status": "Overdue",
            "due_date": "2024-01-10T00:00:00Z",
            "created_at": "2024-01-10T10:00:00Z",
            "updated_at": "2024-01-10T10:00:00Z",
        })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/invoices/outstanding",
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_get_outstanding_invoices(event, mock_context)
        body = json.loads(response["body"])
        
        outstanding = body["data"]["outstanding_invoices"]
        assert len(outstanding) == 2
        
        # Check both pending and overdue are included
        statuses = [inv["status"] for inv in outstanding]
        assert "Pending" in statuses or "Overdue" in statuses


class TestRevenueCalculation:
    """Tests for revenue calculation endpoint"""
    
    def test_calculate_revenue_for_date_range(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test revenue calculation for specified date range - Requirement 6.5"""
        
        tenant_id = "hospital123"
        
        # Create payments in date range
        payments = [
            {"date": "2024-01-15", "amount": "500.00", "method": "Cash"},
            {"date": "2024-01-16", "amount": "750.00", "method": "Card"},
            {"date": "2024-01-17", "amount": "300.00", "method": "Online"},
        ]
        
        for idx, payment in enumerate(payments):
            invoice_id = f"invoice{idx}"
            payment_id = f"payment{idx}"
            timestamp = f"{payment['date']}T10:00:00Z"
            
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
                "SK": f"PAYMENT#{timestamp}#{payment_id}",
                "GSI2PK": f"TENANT#{tenant_id}#PAYMENTS",
                "GSI2SK": f"DATE#{payment['date']}",
                "tenant_id": tenant_id,
                "payment_id": payment_id,
                "invoice_id": invoice_id,
                "amount": Decimal(payment["amount"]),
                "payment_method": payment["method"],
                "timestamp": timestamp,
                "recorded_by": "billing123",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/revenue",
            "queryStringParameters": {
                "start_date": "2024-01-15",
                "end_date": "2024-01-17",
            },
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_calculate_revenue(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert float(data["summary"]["total_revenue"]) == 1550.00
        assert data["summary"]["payment_count"] == 3
        assert len(data["revenue_by_date"]) == 3
        assert len(data["revenue_by_payment_method"]) == 3
    
    def test_calculate_revenue_aggregates_by_payment_method(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test revenue calculation aggregates by payment method - Requirement 6.5"""
        
        tenant_id = "hospital123"
        
        # Create payments with different methods
        payments = [
            {"date": "2024-01-15", "amount": "100.00", "method": "Cash"},
            {"date": "2024-01-15", "amount": "200.00", "method": "Cash"},
            {"date": "2024-01-15", "amount": "300.00", "method": "Card"},
            {"date": "2024-01-15", "amount": "150.00", "method": "Online"},
        ]
        
        for idx, payment in enumerate(payments):
            invoice_id = f"invoice{idx}"
            payment_id = f"payment{idx}"
            timestamp = f"{payment['date']}T{10+idx}:00:00Z"
            
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
                "SK": f"PAYMENT#{timestamp}#{payment_id}",
                "GSI2PK": f"TENANT#{tenant_id}#PAYMENTS",
                "GSI2SK": f"DATE#{payment['date']}",
                "tenant_id": tenant_id,
                "payment_id": payment_id,
                "invoice_id": invoice_id,
                "amount": Decimal(payment["amount"]),
                "payment_method": payment["method"],
                "timestamp": timestamp,
                "recorded_by": "billing123",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/revenue",
            "queryStringParameters": {
                "start_date": "2024-01-15",
                "end_date": "2024-01-15",
            },
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_calculate_revenue(event, mock_context)
        body = json.loads(response["body"])
        
        revenue_by_method = body["data"]["revenue_by_payment_method"]
        
        # Find Cash revenue
        cash_revenue = next(r for r in revenue_by_method if r["payment_method"] == "Cash")
        assert float(cash_revenue["total_revenue"]) == 300.00
        assert cash_revenue["transaction_count"] == 2
        
        # Find Card revenue
        card_revenue = next(r for r in revenue_by_method if r["payment_method"] == "Card")
        assert float(card_revenue["total_revenue"]) == 300.00
        assert card_revenue["transaction_count"] == 1
        
        # Find Online revenue
        online_revenue = next(r for r in revenue_by_method if r["payment_method"] == "Online")
        assert float(online_revenue["total_revenue"]) == 150.00
        assert online_revenue["transaction_count"] == 1
    
    def test_calculate_revenue_with_no_payments(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test revenue calculation with no payments in date range - Requirement 6.5"""
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/revenue",
            "queryStringParameters": {
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
            },
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_calculate_revenue(event, mock_context)
        body = json.loads(response["body"])
        
        assert float(body["data"]["summary"]["total_revenue"]) == 0.00
        assert body["data"]["summary"]["payment_count"] == 0
        assert len(body["data"]["revenue_by_date"]) == 0
        assert len(body["data"]["revenue_by_payment_method"]) == 0


class TestValidation:
    """Tests for input validation"""
    
    def test_generate_invoice_requires_patient_id(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test invoice generation requires patient_id"""
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/invoices",
            "body": json.dumps({
                "services": [{"service_name": "Test", "quantity": 1, "unit_price": 100.00}],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_generate_invoice(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "patient_id" in body["error"]["message"]
    
    def test_record_payment_requires_valid_payment_method(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test payment recording requires valid payment method"""
        
        tenant_id = "hospital123"
        invoice_id = "invoice123"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "invoice_id": invoice_id,
            "total_amount": Decimal("100.00"),
            "status": "Pending",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/payments",
            "body": json.dumps({
                "invoice_id": invoice_id,
                "amount": 100.00,
                "payment_method": "InvalidMethod",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_record_payment(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "payment_method" in body["error"]["message"]
    
    def test_calculate_revenue_requires_date_parameters(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test revenue calculation requires start_date and end_date"""
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/revenue",
            "queryStringParameters": {},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_calculate_revenue(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "start_date" in body["error"]["message"] or "end_date" in body["error"]["message"]



class TestInsuranceClaims:
    """Tests for insurance claims management"""
    
    def test_create_insurance_claim_with_valid_data(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test insurance claim creation with valid data - Requirement 7.1"""
        
        tenant_id = "hospital123"
        patient_id = "patient123"
        invoice_id = "invoice123"
        
        # Create patient in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "John",
            "last_name": "Doe",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Create invoice in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "invoice_id": invoice_id,
            "invoice_number": "INV-20240115-0001",
            "total_amount": Decimal("1000.00"),
            "status": "Pending",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/claims",
            "body": json.dumps({
                "patient_id": patient_id,
                "invoice_id": invoice_id,
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123456",
                "claim_amount": 1000.00,
                "treatment_codes": ["CPT-99213", "CPT-80053"],
                "supporting_documents": ["invoices/2024/01/invoice123.pdf"],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_create_insurance_claim(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["patient_id"] == patient_id
        assert data["patient_name"] == "John Doe"
        assert data["invoice_id"] == invoice_id
        assert data["insurance_provider"] == "Blue Cross"
        assert data["policy_number"] == "BC123456"
        assert float(data["claim_amount"]) == 1000.00
        assert data["status"] == "Submitted"
        assert "claim_number" in data
        assert data["claim_number"].startswith("CLM-")
        assert len(data["treatment_codes"]) == 2
        assert len(data["supporting_documents"]) == 1
    
    def test_create_insurance_claim_assigns_unique_claim_number(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim creation assigns unique claim number - Requirement 7.1"""
        
        tenant_id = "hospital123"
        patient_id = "patient456"
        
        # Create patient
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "Jane",
            "last_name": "Smith",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Create invoices
        for i in range(2):
            invoice_id = f"invoice{i}"
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
                "SK": "METADATA",
                "tenant_id": tenant_id,
                "invoice_id": invoice_id,
                "invoice_number": f"INV-2024-000{i}",
                "total_amount": Decimal("500.00"),
                "status": "Pending",
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        # Create first claim
        event1 = {
            "httpMethod": "POST",
            "path": "/billing/claims",
            "body": json.dumps({
                "patient_id": patient_id,
                "invoice_id": "invoice0",
                "insurance_provider": "Aetna",
                "policy_number": "AET123",
                "claim_amount": 500.00,
                "treatment_codes": ["CPT-99213"],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response1 = billing_handler.handle_create_insurance_claim(event1, mock_context)
        body1 = json.loads(response1["body"])
        claim_number1 = body1["data"]["claim_number"]
        
        # Create second claim
        event2 = {
            "httpMethod": "POST",
            "path": "/billing/claims",
            "body": json.dumps({
                "patient_id": patient_id,
                "invoice_id": "invoice1",
                "insurance_provider": "Aetna",
                "policy_number": "AET123",
                "claim_amount": 500.00,
                "treatment_codes": ["CPT-99214"],
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response2 = billing_handler.handle_create_insurance_claim(event2, mock_context)
        body2 = json.loads(response2["body"])
        claim_number2 = body2["data"]["claim_number"]
        
        # Claim numbers should be unique
        assert claim_number1 != claim_number2
        assert claim_number1.startswith("CLM-")
        assert claim_number2.startswith("CLM-")
    
    def test_update_claim_status_to_under_review(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim status update to Under_Review - Requirement 7.2"""
        
        tenant_id = "hospital123"
        claim_id = "claim123"
        
        # Create claim in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CLAIM#{claim_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
            "GSI1SK": "STATUS#Submitted#DATE#2024-01-15",
            "tenant_id": tenant_id,
            "claim_id": claim_id,
            "claim_number": "CLM-20240115-0001",
            "patient_id": "patient123",
            "patient_name": "John Doe",
            "invoice_id": "invoice123",
            "insurance_provider": "Blue Cross",
            "policy_number": "BC123456",
            "claim_amount": Decimal("1000.00"),
            "status": "Submitted",
            "treatment_codes": ["CPT-99213"],
            "supporting_documents": [],
            "submitted_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "PUT",
            "path": f"/billing/claims/{claim_id}",
            "body": json.dumps({
                "status": "Under_Review",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_update_claim_status(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["claim_id"] == claim_id
        assert data["status"] == "Under_Review"
        assert data["previous_status"] == "Submitted"
    
    def test_update_claim_status_to_approved(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim status update to Approved - Requirement 7.2"""
        
        tenant_id = "hospital123"
        claim_id = "claim456"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CLAIM#{claim_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
            "GSI1SK": "STATUS#Under_Review#DATE#2024-01-15",
            "tenant_id": tenant_id,
            "claim_id": claim_id,
            "claim_number": "CLM-20240115-0002",
            "patient_id": "patient456",
            "patient_name": "Jane Smith",
            "invoice_id": "invoice456",
            "insurance_provider": "Aetna",
            "policy_number": "AET456",
            "claim_amount": Decimal("750.00"),
            "status": "Under_Review",
            "treatment_codes": ["CPT-99214"],
            "supporting_documents": [],
            "submitted_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T11:00:00Z",
        })
        
        event = {
            "httpMethod": "PUT",
            "path": f"/billing/claims/{claim_id}",
            "body": json.dumps({
                "status": "Approved",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_update_claim_status(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        data = body["data"]
        assert data["status"] == "Approved"
        assert data["previous_status"] == "Under_Review"
    
    def test_update_claim_status_to_rejected(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim status update to Rejected - Requirement 7.2"""
        
        tenant_id = "hospital123"
        claim_id = "claim789"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CLAIM#{claim_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
            "GSI1SK": "STATUS#Under_Review#DATE#2024-01-15",
            "tenant_id": tenant_id,
            "claim_id": claim_id,
            "claim_number": "CLM-20240115-0003",
            "patient_id": "patient789",
            "patient_name": "Bob Johnson",
            "invoice_id": "invoice789",
            "insurance_provider": "Cigna",
            "policy_number": "CIG789",
            "claim_amount": Decimal("500.00"),
            "status": "Under_Review",
            "treatment_codes": ["CPT-99215"],
            "supporting_documents": [],
            "submitted_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T11:00:00Z",
        })
        
        event = {
            "httpMethod": "PUT",
            "path": f"/billing/claims/{claim_id}",
            "body": json.dumps({
                "status": "Rejected",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_update_claim_status(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        data = body["data"]
        assert data["status"] == "Rejected"
        assert data["previous_status"] == "Under_Review"
    
    def test_get_claims_with_no_filters(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test get all claims without filters - Requirement 7"""
        
        tenant_id = "hospital123"
        
        # Create multiple claims
        claims = [
            {"id": "claim1", "status": "Submitted", "amount": "500.00"},
            {"id": "claim2", "status": "Under_Review", "amount": "750.00"},
            {"id": "claim3", "status": "Approved", "amount": "1000.00"},
        ]
        
        for claim in claims:
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#CLAIM#{claim['id']}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
                "GSI1SK": f"STATUS#{claim['status']}#DATE#2024-01-15",
                "tenant_id": tenant_id,
                "claim_id": claim["id"],
                "claim_number": f"CLM-{claim['id']}",
                "patient_id": "patient123",
                "patient_name": "Test Patient",
                "invoice_id": "invoice123",
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123",
                "claim_amount": Decimal(claim["amount"]),
                "status": claim["status"],
                "treatment_codes": ["CPT-99213"],
                "supporting_documents": [],
                "submitted_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/claims",
            "queryStringParameters": {},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_get_claims(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        data = body["data"]
        assert data["count"] == 3
        assert len(data["claims"]) == 3
    
    def test_get_claims_filtered_by_status(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test get claims filtered by status - Requirement 7"""
        
        tenant_id = "hospital123"
        
        # Create claims with different statuses
        statuses = ["Submitted", "Under_Review", "Approved", "Rejected"]
        for idx, status in enumerate(statuses):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#CLAIM#claim{idx}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
                "GSI1SK": f"STATUS#{status}#DATE#2024-01-15",
                "tenant_id": tenant_id,
                "claim_id": f"claim{idx}",
                "claim_number": f"CLM-000{idx}",
                "patient_id": "patient123",
                "patient_name": "Test Patient",
                "invoice_id": "invoice123",
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123",
                "claim_amount": Decimal("500.00"),
                "status": status,
                "treatment_codes": ["CPT-99213"],
                "supporting_documents": [],
                "submitted_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        # Query for Approved claims only
        event = {
            "httpMethod": "GET",
            "path": "/billing/claims",
            "queryStringParameters": {
                "status": "Approved",
            },
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_get_claims(event, mock_context)
        body = json.loads(response["body"])
        
        claims = body["data"]["claims"]
        assert len(claims) == 1
        assert claims[0]["status"] == "Approved"
    
    def test_get_claims_filtered_by_patient(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test get claims filtered by patient - Requirement 7"""
        
        tenant_id = "hospital123"
        patient_id = "patient456"
        
        # Create claims for specific patient
        for i in range(3):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#CLAIM#claim{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
                "GSI1SK": f"STATUS#Submitted#DATE#2024-01-15",
                "GSI3PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}#CLAIMS",
                "GSI3SK": f"DATE#2024-01-15",
                "tenant_id": tenant_id,
                "claim_id": f"claim{i}",
                "claim_number": f"CLM-000{i}",
                "patient_id": patient_id,
                "patient_name": "Specific Patient",
                "invoice_id": f"invoice{i}",
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123",
                "claim_amount": Decimal("500.00"),
                "status": "Submitted",
                "treatment_codes": ["CPT-99213"],
                "supporting_documents": [],
                "submitted_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/claims",
            "queryStringParameters": {
                "patient_id": patient_id,
            },
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_get_claims(event, mock_context)
        body = json.loads(response["body"])
        
        claims = body["data"]["claims"]
        assert len(claims) == 3
        for claim in claims:
            assert claim["patient_id"] == patient_id
    
    def test_calculate_claim_approval_rate(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim approval rate calculation - Requirement 7.4"""
        
        tenant_id = "hospital123"
        
        # Create claims with different statuses
        # 6 Approved, 2 Rejected, 2 Under_Review
        claim_statuses = ["Approved"] * 6 + ["Rejected"] * 2 + ["Under_Review"] * 2
        
        for idx, status in enumerate(claim_statuses):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#CLAIM#claim{idx}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
                "GSI1SK": f"STATUS#{status}#DATE#2024-01-15",
                "tenant_id": tenant_id,
                "claim_id": f"claim{idx}",
                "claim_number": f"CLM-000{idx}",
                "patient_id": "patient123",
                "patient_name": "Test Patient",
                "invoice_id": "invoice123",
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123",
                "claim_amount": Decimal("500.00"),
                "status": status,
                "treatment_codes": ["CPT-99213"],
                "supporting_documents": [],
                "submitted_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/billing/claims",
            "queryStringParameters": {
                "calculate_approval_rate": "true",
            },
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_get_claims(event, mock_context)
        body = json.loads(response["body"])
        
        approval_rate = body["data"]["approval_rate"]
        assert approval_rate["total_claims"] == 10
        assert approval_rate["approved_claims"] == 6
        assert approval_rate["rejected_claims"] == 2
        assert approval_rate["under_review_claims"] == 2
        assert approval_rate["finalized_claims"] == 8  # Approved + Rejected
        # Approval rate = 6 / 8 * 100 = 75%
        assert approval_rate["approval_rate_percentage"] == 75.0
    
    def test_claim_with_supporting_documents(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim creation with supporting documents from S3 - Requirement 7.5"""
        
        tenant_id = "hospital123"
        patient_id = "patient123"
        invoice_id = "invoice123"
        
        # Create patient and invoice
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "first_name": "John",
            "last_name": "Doe",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "invoice_id": invoice_id,
            "invoice_number": "INV-20240115-0001",
            "total_amount": Decimal("1000.00"),
            "status": "Pending",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # Supporting documents (S3 keys)
        supporting_docs = [
            "invoices/2024/01/invoice123.pdf",
            "lab-reports/2024/01/patient123/report456.pdf",
        ]
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/claims",
            "body": json.dumps({
                "patient_id": patient_id,
                "invoice_id": invoice_id,
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123456",
                "claim_amount": 1000.00,
                "treatment_codes": ["CPT-99213", "CPT-80053"],
                "supporting_documents": supporting_docs,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_create_insurance_claim(event, mock_context)
        body = json.loads(response["body"])
        
        data = body["data"]
        assert len(data["supporting_documents"]) == 2
        assert data["supporting_documents"] == supporting_docs


class TestClaimValidation:
    """Tests for insurance claim validation"""
    
    def test_create_claim_requires_patient_id(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim creation requires patient_id"""
        
        event = {
            "httpMethod": "POST",
            "path": "/billing/claims",
            "body": json.dumps({
                "invoice_id": "invoice123",
                "insurance_provider": "Blue Cross",
                "policy_number": "BC123",
                "claim_amount": 1000.00,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_create_insurance_claim(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "patient_id" in body["error"]["message"]
    
    def test_update_claim_status_requires_valid_status(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim status update requires valid status value"""
        
        tenant_id = "hospital123"
        claim_id = "claim123"
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CLAIM#{claim_id}",
            "SK": "METADATA",
            "tenant_id": tenant_id,
            "claim_id": claim_id,
            "claim_number": "CLM-20240115-0001",
            "status": "Submitted",
            "submitted_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "PUT",
            "path": f"/billing/claims/{claim_id}",
            "body": json.dumps({
                "status": "InvalidStatus",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_update_claim_status(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "status" in body["error"]["message"]
    
    def test_update_claim_status_for_nonexistent_claim(self, billing_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context):
        """Test claim status update for nonexistent claim returns 404"""
        
        claim_id = "nonexistent_claim"
        
        event = {
            "httpMethod": "PUT",
            "path": f"/billing/claims/{claim_id}",
            "body": json.dumps({
                "status": "Approved",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {"identity": {"sourceIp": "192.168.1.1"}},
            "user_context": mock_user_context,
        }
        
        response = billing_handler.handle_update_claim_status(event, mock_context)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "not found" in body["error"]["message"].lower()
