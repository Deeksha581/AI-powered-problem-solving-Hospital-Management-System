"""Unit tests for admin service Lambda handler"""
import os
import sys
import json
import functools
import pytest
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_cognitoidp, mock_ses
import boto3

# Set environment variables before importing handler
os.environ["USER_POOL_ID"] = "test-pool-id"
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["FROM_EMAIL"] = "noreply@hospital-system.com"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add admin function to path
admin_function_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "admin")
if admin_function_path not in sys.path:
    sys.path.insert(0, admin_function_path)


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
        user_id="admin123",
        tenant_id="hospital123",
        role="Administrator",
        email="admin@hospital.com",
        groups=["Administrator"],
        token="mock-token",
    )


@pytest.fixture
def admin_handler(aws_credentials):
    """Import admin handler module with mocked decorators"""
    import importlib.util
    
    # Create a mock require_tenant that just passes through
    def mock_require_tenant(allowed_roles=None):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                # Just pass through, user_context should already be in event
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
    
    # Now import admin handler with patched decorators
    admin_handler_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "admin", "handler.py")
    
    # Create mocks
    mock_cognito = MagicMock()
    mock_ses = MagicMock()
    
    # Patch everything during module load
    with patch("boto3.client") as mock_boto, \
         patch("utils.decorators.require_tenant", mock_require_tenant), \
         patch("utils.decorators.audit_log", mock_audit_log):
        
        def client_factory(service_name, **kwargs):
            if service_name == "cognito-idp":
                return mock_cognito
            elif service_name == "ses":
                return mock_ses
            return MagicMock()
        
        mock_boto.side_effect = client_factory
        
        spec = importlib.util.spec_from_file_location("admin_handler_module", admin_handler_path)
        admin_handler_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(admin_handler_module)
    
    # Store mocks on module for test access
    admin_handler_module.mock_cognito_client = mock_cognito
    admin_handler_module.mock_ses_client = mock_ses
    admin_handler_module.cognito_client = mock_cognito
    admin_handler_module.ses_client = mock_ses
    
    yield admin_handler_module


class TestCreateUser:
    """Tests for user creation endpoint"""
    
    def test_create_user_with_doctor_role(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test user creation with Doctor role - Requirement 3.1, 3.2"""
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_ses = admin_handler.mock_ses_client
        
        # Mock Cognito user creation
        mock_cognito.admin_create_user.return_value = {
            "User": {
                "Username": "cognito-user-id-123",
                "Attributes": [
                    {"Name": "email", "Value": "newdoctor@hospital.com"},
                ],
            }
        }
        
        # Mock SES email sending
        mock_ses.send_email.return_value = {"MessageId": "test-message-id"}
        
        event = {
            "httpMethod": "POST",
            "path": "/admin/users",
            "body": json.dumps({
                "email": "newdoctor@hospital.com",
                "role": "Doctor",
                "first_name": "John",
                "last_name": "Doe",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        # Call the handler function directly, bypassing decorators
        response = admin_handler.handle_create_user(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["email"] == "newdoctor@hospital.com"
        assert body["data"]["role"] == "Doctor"
        assert body["data"]["first_name"] == "John"
        assert body["data"]["last_name"] == "Doe"
        assert body["data"]["is_active"] is True
        
        # Verify Cognito was called
        mock_cognito.admin_create_user.assert_called_once()
        call_args = mock_cognito.admin_create_user.call_args
        assert call_args[1]["Username"] == "newdoctor@hospital.com"
        
        # Verify email was sent
        mock_ses.send_email.assert_called_once()
    
    def test_create_user_with_billing_staff_role(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test user creation with Billing_Staff role - Requirement 3.1, 3.2"""
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_ses = admin_handler.mock_ses_client
        
        mock_cognito.admin_create_user.return_value = {
            "User": {
                "Username": "cognito-user-id-456",
                "Attributes": [
                    {"Name": "email", "Value": "billing@hospital.com"},
                ],
            }
        }
        
        mock_ses.send_email.return_value = {"MessageId": "test-message-id"}
        
        event = {
            "httpMethod": "POST",
            "path": "/admin/users",
            "body": json.dumps({
                "email": "billing@hospital.com",
                "role": "Billing_Staff",
                "first_name": "Jane",
                "last_name": "Smith",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_create_user(event, mock_context)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["role"] == "Billing_Staff"
    
    def test_create_user_with_invalid_role(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test user creation with invalid role returns validation error - Requirement 3.2"""
        
        event = {
            "httpMethod": "POST",
            "path": "/admin/users",
            "body": json.dumps({
                "email": "invalid@hospital.com",
                "role": "InvalidRole",
                "first_name": "Test",
                "last_name": "User",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_create_user(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Invalid role" in body["error"]["message"]
    
    def test_create_user_sends_activation_email(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test user creation sends activation email - Requirement 3.3"""
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_ses = admin_handler.mock_ses_client
        
        mock_cognito.admin_create_user.return_value = {
            "User": {
                "Username": "cognito-user-id-789",
                "Attributes": [
                    {"Name": "email", "Value": "newuser@hospital.com"},
                ],
            }
        }
        
        mock_ses.send_email.return_value = {"MessageId": "test-message-id"}
        
        event = {
            "httpMethod": "POST",
            "path": "/admin/users",
            "body": json.dumps({
                "email": "newuser@hospital.com",
                "role": "Pharmacy_Staff",
                "first_name": "Alice",
                "last_name": "Johnson",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_create_user(event, mock_context)
        
        assert response["statusCode"] == 201
        
        # Verify email was sent with correct parameters
        mock_ses.send_email.assert_called_once()
        call_args = mock_ses.send_email.call_args[1]
        assert call_args["Destination"]["ToAddresses"] == ["newuser@hospital.com"]
        assert "Welcome" in call_args["Message"]["Subject"]["Data"]


class TestUpdateUserRole:
    """Tests for user role update endpoint"""
    
    def test_update_user_role_from_doctor_to_administrator(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test role update from Doctor to Administrator - Requirement 3.4"""
        
        # Create existing user in DynamoDB
        user_id = "user123"
        tenant_id = "hospital123"
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#USER#{user_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#USERS",
            "GSI1SK": f"ROLE#Doctor#USER#{user_id}",
            "user_id": user_id,
            "tenant_id": tenant_id,
            "email": "doctor@hospital.com",
            "role": "Doctor",
            "first_name": "John",
            "last_name": "Doe",
            "is_active": True,
            "cognito_user_id": "cognito-123",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_cognito.admin_update_user_attributes.return_value = {}
        
        event = {
            "httpMethod": "PUT",
            "path": "/admin/users",
            "body": json.dumps({
                "user_id": user_id,
                "new_role": "Administrator",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_update_user_role(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["role"] == "Administrator"
        
        # Verify Cognito was updated
        mock_cognito.admin_update_user_attributes.assert_called_once()
    
    def test_update_user_role_with_invalid_role(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test role update with invalid role returns validation error - Requirement 3.4"""
        
        event = {
            "httpMethod": "PUT",
            "path": "/admin/users",
            "body": json.dumps({
                "user_id": "user123",
                "new_role": "InvalidRole",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_update_user_role(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Invalid role" in body["error"]["message"]


class TestDeactivateUser:
    """Tests for user deactivation endpoint"""
    
    def test_deactivate_user_preserves_historical_data(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test user deactivation preserves historical data - Requirement 3.5"""
        
        # Create existing user in DynamoDB
        user_id = "user456"
        tenant_id = "hospital123"
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#USER#{user_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#USERS",
            "GSI1SK": f"ROLE#Doctor#USER#{user_id}",
            "user_id": user_id,
            "tenant_id": tenant_id,
            "email": "olduser@hospital.com",
            "role": "Doctor",
            "first_name": "Old",
            "last_name": "User",
            "is_active": True,
            "cognito_user_id": "cognito-456",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_cognito.admin_disable_user.return_value = {}
        
        event = {
            "httpMethod": "DELETE",
            "path": f"/admin/users/{user_id}",
            "pathParameters": {"userId": user_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_deactivate_user(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["is_active"] is False
        assert "deactivated_at" in body["data"]
        assert "Historical data preserved" in body["data"]["message"]
        
        # Verify user still exists in DynamoDB
        db_response = dynamodb_table.get_item(
            Key={
                "PK": f"TENANT#{tenant_id}#USER#{user_id}",
                "SK": "METADATA",
            }
        )
        assert "Item" in db_response
        assert db_response["Item"]["is_active"] is False
        assert db_response["Item"]["email"] == "olduser@hospital.com"
        
        # Verify Cognito user was disabled (not deleted)
        mock_cognito.admin_disable_user.assert_called_once()


class TestTenantIsolation:
    """Tests for tenant isolation in user queries"""
    
    def test_tenant_isolation_prevents_cross_tenant_access(self, admin_handler, dynamodb_table, audit_table, mock_context):
        """Test tenant isolation for user queries - Requirement 3, 21"""
        
        # Create users in different tenants
        tenant1_id = "hospital123"
        tenant2_id = "hospital456"
        user_id = "user789"
        
        # User in tenant 1
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant1_id}#USER#{user_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant1_id}#USERS",
            "GSI1SK": f"ROLE#Doctor#USER#{user_id}",
            "user_id": user_id,
            "tenant_id": tenant1_id,
            "email": "user@hospital1.com",
            "role": "Doctor",
            "first_name": "User",
            "last_name": "One",
            "is_active": True,
            "cognito_user_id": "cognito-789",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # User in tenant 2 (different tenant)
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant2_id}#USER#{user_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant2_id}#USERS",
            "GSI1SK": f"ROLE#Doctor#USER#{user_id}",
            "user_id": user_id,
            "tenant_id": tenant2_id,
            "email": "user@hospital2.com",
            "role": "Doctor",
            "first_name": "User",
            "last_name": "Two",
            "is_active": True,
            "cognito_user_id": "cognito-999",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Create user context for tenant 1
        from utils.jwt_helper import UserContext
        user_context_tenant1 = UserContext(
            user_id="admin123",
            tenant_id=tenant1_id,
            role="Administrator",
            email="admin@hospital1.com",
            groups=["Administrator"],
            token="mock-token",
        )
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_cognito.admin_disable_user.return_value = {}
        
        # Try to deactivate user from tenant 1
        event = {
            "httpMethod": "DELETE",
            "path": f"/admin/users/{user_id}",
            "pathParameters": {"userId": user_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": user_context_tenant1,
        }
        
        response = admin_handler.handle_deactivate_user(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["data"]["email"] == "user@hospital1.com"  # Should get tenant 1 user
        
        # Verify tenant 2 user is unaffected
        db_response = dynamodb_table.get_item(
            Key={
                "PK": f"TENANT#{tenant2_id}#USER#{user_id}",
                "SK": "METADATA",
            }
        )
        assert db_response["Item"]["is_active"] is True  # Still active


class TestAuditLogging:
    """Tests for audit logging of user management actions"""
    
    def test_user_creation_logs_to_audit_table(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test user creation logs to audit table - Requirement 3.6, 25.3"""
        
        mock_cognito = admin_handler.mock_cognito_client
        mock_ses = admin_handler.mock_ses_client
        
        mock_cognito.admin_create_user.return_value = {
            "User": {
                "Username": "cognito-audit-test",
                "Attributes": [
                    {"Name": "email", "Value": "audituser@hospital.com"},
                ],
            }
        }
        
        mock_ses.send_email.return_value = {"MessageId": "test-message-id"}
        
        event = {
            "httpMethod": "POST",
            "path": "/admin/users",
            "body": json.dumps({
                "email": "audituser@hospital.com",
                "role": "Doctor",
                "first_name": "Audit",
                "last_name": "Test",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_create_user(event, mock_context)
        
        assert response["statusCode"] == 201
        
        # Scan audit table for the log entry (since we don't know exact timestamp)
        from boto3.dynamodb.conditions import Attr
        audit_response = audit_table.scan(
            FilterExpression=Attr("tenant_id").eq(mock_user_context.tenant_id) & Attr("action").eq("UserCreated")
        )
        
        # Should have at least one audit entry
        assert audit_response["Count"] > 0
        
        # Get the UserCreated audit entry
        audit_entry = audit_response["Items"][0]
        assert audit_entry["event_type"] == "UserManagement"
        assert audit_entry["resource_type"] == "User"
        assert audit_entry["is_immutable"] is True
        assert "timestamp" in audit_entry
        assert audit_entry["tenant_id"] == mock_user_context.tenant_id


class TestKPICalculations:
    """Tests for KPI calculation functions"""
    
    def test_bed_occupancy_calculation_with_active_patients(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test bed occupancy calculation with various patient states - Requirement 2.1"""
        
        tenant_id = "hospital123"
        
        # Create tenant configuration with bed count
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CONFIG",
            "SK": "CURRENT",
            "tenant_id": tenant_id,
            "bed_count": 50,
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Create active patients (admitted, not discharged)
        for i in range(30):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#patient{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                "GSI1SK": f"NAME#Doe#Patient{i}",
                "patient_id": f"patient{i}",
                "tenant_id": tenant_id,
                "first_name": f"Patient{i}",
                "last_name": "Doe",
                "admission_date": "2024-01-15T10:00:00Z",
                # No discharge_date means patient is still admitted
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        # Create discharged patients (should not count)
        for i in range(10):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#discharged{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                "GSI1SK": f"NAME#Smith#Discharged{i}",
                "patient_id": f"discharged{i}",
                "tenant_id": tenant_id,
                "first_name": f"Discharged{i}",
                "last_name": "Smith",
                "admission_date": "2024-01-10T10:00:00Z",
                "discharge_date": "2024-01-14T15:00:00Z",
                "created_at": "2024-01-10T10:00:00Z",
                "updated_at": "2024-01-14T15:00:00Z",
            })
        
        # Calculate bed occupancy
        occupancy = admin_handler.calculate_bed_occupancy(tenant_id)
        
        # 30 active patients / 50 total beds = 60%
        assert occupancy == 60.0
    
    def test_bed_occupancy_with_no_patients(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test bed occupancy calculation with no patients - Requirement 2.1"""
        
        tenant_id = "hospital456"
        
        # Create tenant configuration
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CONFIG",
            "SK": "CURRENT",
            "tenant_id": tenant_id,
            "bed_count": 100,
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # No patients created
        occupancy = admin_handler.calculate_bed_occupancy(tenant_id)
        
        assert occupancy == 0.0
    
    def test_patient_count_for_current_day(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient count calculation for current day - Requirement 2.2"""
        
        from datetime import datetime
        
        tenant_id = "hospital789"
        today = datetime.utcnow().date().isoformat()
        yesterday = "2024-01-14"
        
        # Create patients admitted today
        for i in range(5):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#today{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                "GSI1SK": f"NAME#Today#Patient{i}",
                "patient_id": f"today{i}",
                "tenant_id": tenant_id,
                "first_name": f"Today{i}",
                "last_name": "Patient",
                "admission_date": f"{today}T10:00:00Z",
                "created_at": f"{today}T10:00:00Z",
                "updated_at": f"{today}T10:00:00Z",
            })
        
        # Create patients admitted yesterday (should not count)
        for i in range(3):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#yesterday{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                "GSI1SK": f"NAME#Yesterday#Patient{i}",
                "patient_id": f"yesterday{i}",
                "tenant_id": tenant_id,
                "first_name": f"Yesterday{i}",
                "last_name": "Patient",
                "admission_date": f"{yesterday}T10:00:00Z",
                "created_at": f"{yesterday}T10:00:00Z",
                "updated_at": f"{yesterday}T10:00:00Z",
            })
        
        # Calculate patient count
        count = admin_handler.calculate_patient_count(tenant_id)
        
        # Should only count today's patients
        assert count == 5
    
    def test_pending_billing_calculation(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test pending billing calculation - Requirement 2.3"""
        
        from decimal import Decimal
        
        tenant_id = "hospital999"
        
        # Create pending invoices
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#inv1",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": "STATUS#Pending#DATE#2024-01-15",
            "invoice_id": "inv1",
            "tenant_id": tenant_id,
            "total_amount": Decimal("1500.50"),
            "status": "Pending",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#inv2",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": "STATUS#Pending#DATE#2024-01-16",
            "invoice_id": "inv2",
            "tenant_id": tenant_id,
            "total_amount": Decimal("2300.75"),
            "status": "Pending",
            "created_at": "2024-01-16T10:00:00Z",
            "updated_at": "2024-01-16T10:00:00Z",
        })
        
        # Create overdue invoices
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#inv3",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": "STATUS#Overdue#DATE#2024-01-10",
            "invoice_id": "inv3",
            "tenant_id": tenant_id,
            "total_amount": Decimal("500.00"),
            "status": "Overdue",
            "created_at": "2024-01-10T10:00:00Z",
            "updated_at": "2024-01-10T10:00:00Z",
        })
        
        # Create paid invoice (should not count)
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#INVOICE#inv4",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": "STATUS#Paid#DATE#2024-01-12",
            "invoice_id": "inv4",
            "tenant_id": tenant_id,
            "total_amount": Decimal("1000.00"),
            "status": "Paid",
            "created_at": "2024-01-12T10:00:00Z",
            "updated_at": "2024-01-12T10:00:00Z",
        })
        
        # Calculate pending billing
        pending = admin_handler.calculate_pending_billing(tenant_id)
        
        # 1500.50 + 2300.75 + 500.00 = 4301.25
        assert pending == 4301.25
    
    def test_critical_inventory_identification(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test critical inventory identification - Requirement 2.4"""
        
        tenant_id = "hospital111"
        
        # Create inventory items below reorder level (critical)
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#item1",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVENTORY",
            "GSI1SK": "CATEGORY#Medicine#ITEM#item1",
            "item_id": "item1",
            "tenant_id": tenant_id,
            "item_name": "Aspirin",
            "category": "Medicine",
            "current_quantity": 50,
            "reorder_level": 100,
            "unit": "tablets",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#item2",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVENTORY",
            "GSI1SK": "CATEGORY#Supply#ITEM#item2",
            "item_id": "item2",
            "tenant_id": tenant_id,
            "item_name": "Surgical Gloves",
            "category": "Supply",
            "current_quantity": 10,
            "reorder_level": 50,
            "unit": "boxes",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # Create inventory item above reorder level (not critical)
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#ITEM#item3",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVENTORY",
            "GSI1SK": "CATEGORY#Medicine#ITEM#item3",
            "item_id": "item3",
            "tenant_id": tenant_id,
            "item_name": "Paracetamol",
            "category": "Medicine",
            "current_quantity": 500,
            "reorder_level": 200,
            "unit": "tablets",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # Identify critical inventory
        critical_items = admin_handler.identify_critical_inventory(tenant_id)
        
        # Should return 2 critical items
        assert len(critical_items) == 2
        
        # Check that critical items are correct
        item_names = [item["item_name"] for item in critical_items]
        assert "Aspirin" in item_names
        assert "Surgical Gloves" in item_names
        assert "Paracetamol" not in item_names
        
        # Verify item details
        aspirin = next(item for item in critical_items if item["item_name"] == "Aspirin")
        assert aspirin["current_quantity"] == 50
        assert aspirin["reorder_level"] == 100
        assert aspirin["category"] == "Medicine"
    
    def test_get_dashboard_kpis_endpoint(self, admin_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test dashboard KPI endpoint returns all KPIs - Requirement 2.5"""
        
        tenant_id = "hospital123"
        
        # Set up test data
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#CONFIG",
            "SK": "CURRENT",
            "tenant_id": tenant_id,
            "bed_count": 100,
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
        })
        
        # Create some active patients
        for i in range(20):
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#patient{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                "GSI1SK": f"NAME#Doe#Patient{i}",
                "patient_id": f"patient{i}",
                "tenant_id": tenant_id,
                "first_name": f"Patient{i}",
                "last_name": "Doe",
                "admission_date": "2024-01-15T10:00:00Z",
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
            })
        
        event = {
            "httpMethod": "GET",
            "path": "/admin/dashboard/kpis",
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = admin_handler.handle_get_dashboard_kpis(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify all KPIs are present
        data = body["data"]
        assert "bed_occupancy_percentage" in data
        assert "patient_count_today" in data
        assert "pending_billing_amount" in data
        assert "critical_inventory_items" in data
        assert "last_updated" in data
        
        # Verify bed occupancy is calculated correctly (returned as string with 2 decimal places)
        assert float(data["bed_occupancy_percentage"]) == 20.0  # 20 patients / 100 beds
