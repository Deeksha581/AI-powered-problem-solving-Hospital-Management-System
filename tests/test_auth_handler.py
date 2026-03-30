"""Unit tests for authentication Lambda handler"""
import os
import sys
import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_cognitoidp
import boto3

# Set environment variables before importing handler
os.environ["USER_POOL_ID"] = "test-pool-id"
os.environ["CLIENT_ID"] = "test-client-id"
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add auth function to path
auth_function_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "auth")
if auth_function_path not in sys.path:
    sys.path.insert(0, auth_function_path)


@pytest.fixture
def mock_context():
    """Mock Lambda context"""
    context = Mock()
    context.request_id = "test-request-id"
    return context


@pytest.fixture
def auth_handler(aws_credentials):
    """Import auth handler module"""
    # Ensure environment variables are set before importing
    os.environ["USER_POOL_ID"] = "test-pool-id"
    os.environ["CLIENT_ID"] = "test-client-id"
    os.environ["TABLE_NAME"] = "test-table"
    os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
    
    # Import with mocked cognito
    with mock_cognitoidp():
        # Import the specific auth handler module by manipulating sys.modules
        import importlib.util
        auth_handler_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "auth", "handler.py")
        spec = importlib.util.spec_from_file_location("auth_handler_module", auth_handler_path)
        auth_handler_module = importlib.util.module_from_spec(spec)
        
        # Replace the cognito_client before executing the module
        mock_cognito = MagicMock()
        
        # Temporarily patch boto3.client during module load
        with patch("boto3.client") as mock_boto:
            mock_boto.return_value = mock_cognito
            spec.loader.exec_module(auth_handler_module)
        
        # Now replace the cognito_client with our mock
        auth_handler_module.cognito_client = mock_cognito
        auth_handler_module.mock_cognito_client = mock_cognito
        
        yield auth_handler_module


@pytest.fixture
def cognito_setup(aws_credentials):
    """Setup Cognito user pool with test user"""
    with mock_cognitoidp():
        client = boto3.client("cognito-idp", region_name="us-east-1")
        
        # Create user pool
        pool_response = client.create_user_pool(
            PoolName="test-pool",
            Policies={
                "PasswordPolicy": {
                    "MinimumLength": 12,
                    "RequireUppercase": True,
                    "RequireLowercase": True,
                    "RequireNumbers": True,
                    "RequireSymbols": True,
                }
            },
        )
        
        user_pool_id = pool_response["UserPool"]["Id"]
        
        # Create user pool client
        client_response = client.create_user_pool_client(
            UserPoolId=user_pool_id,
            ClientName="test-client",
            ExplicitAuthFlows=["USER_PASSWORD_AUTH", "REFRESH_TOKEN_AUTH"],
        )
        
        client_id = client_response["UserPoolClient"]["ClientId"]
        
        # Set environment variables
        os.environ["USER_POOL_ID"] = user_pool_id
        os.environ["CLIENT_ID"] = client_id
        
        yield {
            "client": client,
            "user_pool_id": user_pool_id,
            "client_id": client_id,
        }


@pytest.fixture
def audit_table(aws_credentials):
    """Create mock audit table"""
    with mock_dynamodb():
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        
        table = dynamodb.create_table(
            TableName="test-audit-table",
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
                {"AttributeName": "GSI2PK", "AttributeType": "S"},
                {"AttributeName": "GSI2SK", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "GSI2",
                    "KeySchema": [
                        {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        
        os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
        yield table


class TestAuthLogin:
    """Tests for login endpoint"""
    
    def test_successful_login_with_valid_credentials(self, auth_handler, cognito_setup, dynamodb_table, audit_table, mock_context):
        """Test successful login with valid credentials - Requirement 1.1, 1.2"""
        
        # Mock Cognito responses
        mock_cognito = auth_handler.mock_cognito_client
        # Mock initiate_auth response
        mock_cognito.initiate_auth.return_value = {
            "AuthenticationResult": {
                "AccessToken": "mock-access-token",
                "IdToken": "mock-id-token",
                "RefreshToken": "mock-refresh-token",
                "ExpiresIn": 28800,
                "TokenType": "Bearer",
            }
        }
        
        # Mock get_user response
        mock_cognito.get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "user123"},
                {"Name": "email", "Value": "doctor@hospital.com"},
                {"Name": "custom:tenant_id", "Value": "hospital123"},
                {"Name": "custom:role", "Value": "Doctor"},
            ]
        }
        
        # Create login event
        event = {
            "httpMethod": "POST",
            "path": "/auth/login",
            "body": json.dumps({
                "username": "doctor@hospital.com",
                "password": "ValidPassword123!",
            }),
            "headers": {},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        
        # Call handler
        response = auth_handler.handler(event, mock_context)
        
        # Verify response
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert "access_token" in body["data"]
        assert "refresh_token" in body["data"]
        assert body["data"]["user"]["email"] == "doctor@hospital.com"
        assert body["data"]["user"]["role"] == "Doctor"
        assert body["data"]["user"]["tenant_id"] == "hospital123"
    
    def test_failed_login_with_invalid_credentials(self, auth_handler, cognito_setup, dynamodb_table, audit_table, mock_context):
        """Test failed login with invalid credentials - Requirement 1.6"""
        
        mock_cognito = auth_handler.mock_cognito_client
        # Create a proper exception class
        class NotAuthorizedException(Exception):
            pass
        
        # Add the exception to the mock
        mock_cognito.exceptions.NotAuthorizedException = NotAuthorizedException
        
        # Mock authentication failure
        mock_cognito.initiate_auth.side_effect = NotAuthorizedException(
            "Incorrect username or password"
        )
        
        # Mock admin_get_user for audit logging
        mock_cognito.admin_get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "user123"},
                {"Name": "email", "Value": "doctor@hospital.com"},
                {"Name": "custom:tenant_id", "Value": "hospital123"},
                {"Name": "custom:role", "Value": "Doctor"},
            ]
        }
        
        event = {
            "httpMethod": "POST",
            "path": "/auth/login",
            "body": json.dumps({
                "username": "doctor@hospital.com",
                "password": "WrongPassword",
            }),
            "headers": {},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        
        response = auth_handler.handler(event, mock_context)
        
        assert response["statusCode"] == 401
        body = json.loads(response["body"])
        assert body["success"] is False
        assert body["error"]["code"] == "UNAUTHORIZED"


class TestTokenRefresh:
    """Tests for token refresh endpoint"""
    
    def test_token_refresh_with_valid_refresh_token(self, auth_handler, cognito_setup, dynamodb_table, audit_table, mock_context):
        """Test token refresh with valid refresh token - Requirement 1.2"""
        
        mock_cognito = auth_handler.mock_cognito_client
        # Mock initiate_auth response for refresh
        mock_cognito.initiate_auth.return_value = {
            "AuthenticationResult": {
                "AccessToken": "new-access-token",
                "IdToken": "new-id-token",
                "ExpiresIn": 28800,
                "TokenType": "Bearer",
            }
        }
        
        # Mock get_user response
        mock_cognito.get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "user123"},
                {"Name": "email", "Value": "doctor@hospital.com"},
                {"Name": "custom:tenant_id", "Value": "hospital123"},
                {"Name": "custom:role", "Value": "Doctor"},
            ]
        }
        
        event = {
            "httpMethod": "POST",
            "path": "/auth/refresh",
            "body": json.dumps({
                "refresh_token": "valid-refresh-token",
            }),
            "headers": {},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        
        response = auth_handler.handler(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["access_token"] == "new-access-token"


class TestAuthorization:
    """Tests for authorization with different roles"""
    
    def test_authorization_with_administrator_role(self, auth_handler, cognito_setup, dynamodb_table, audit_table, mock_context):
        """Test authorization with Administrator role - Requirement 1.3, 1.4"""
        
        mock_cognito = auth_handler.mock_cognito_client
        mock_cognito.initiate_auth.return_value = {
            "AuthenticationResult": {
                "AccessToken": "admin-token",
                "IdToken": "admin-id-token",
                "RefreshToken": "admin-refresh-token",
                "ExpiresIn": 28800,
                "TokenType": "Bearer",
            }
        }
        
        mock_cognito.get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "admin123"},
                {"Name": "email", "Value": "admin@hospital.com"},
                {"Name": "custom:tenant_id", "Value": "hospital123"},
                {"Name": "custom:role", "Value": "Administrator"},
            ]
        }
        
        event = {
            "httpMethod": "POST",
            "path": "/auth/login",
            "body": json.dumps({
                "username": "admin@hospital.com",
                "password": "AdminPassword123!",
            }),
            "headers": {},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        
        response = auth_handler.handler(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["data"]["user"]["role"] == "Administrator"
