"""Unit tests for API Gateway custom authorizer"""
import os
import sys
import pytest
import importlib
from unittest.mock import Mock, patch

# Set required environment variables before importing handler
os.environ["USER_POOL_ID"] = "test-pool-id"
os.environ["AWS_REGION"] = "us-east-1"

# Clean up sys.path to avoid conflicts with other test modules
# Remove any AI handler paths that might have been added by other tests
sys.path = [p for p in sys.path if 'functions/ai' not in p]

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add authorizer function to path with highest priority
authorizer_function_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "authorizer")
if authorizer_function_path not in sys.path:
    sys.path.insert(0, authorizer_function_path)

# Import authorizer handler explicitly using importlib to ensure we get the right module
import importlib.util
handler_spec = importlib.util.spec_from_file_location(
    "authorizer_handler",
    os.path.join(authorizer_function_path, "handler.py")
)
authorizer_handler = importlib.util.module_from_spec(handler_spec)
handler_spec.loader.exec_module(authorizer_handler)


@pytest.fixture
def mock_context():
    """Mock Lambda context"""
    context = Mock()
    context.request_id = "test-request-id"
    return context


@pytest.fixture
def mock_jwt_helper():
    """Mock JWT helper"""
    # Create a mock JWTHelper instance
    mock_helper = Mock()
    # Patch the jwt_helper instance in the authorizer_handler module
    with patch.object(authorizer_handler, "jwt_helper", mock_helper):
        yield mock_helper


@pytest.fixture
def sample_user_context():
    """Sample user context"""
    from utils.jwt_helper import UserContext
    
    return UserContext(
        user_id="user123",
        tenant_id="hospital123",
        role="Administrator",
        email="admin@hospital.com",
        groups=["Administrator"],
        token="mock-token",
    )


class TestAuthorizerValidation:
    """Tests for token validation"""
    
    def test_authorization_with_valid_token_and_role(self, mock_context, mock_jwt_helper, sample_user_context):
        """Test authorization with valid token and allowed role - Requirement 1.3, 1.4"""
        # Mock JWT validation
        mock_jwt_helper.extract_user_context.return_value = sample_user_context
        
        event = {
            "authorizationToken": "Bearer valid-token",
            "methodArn": "arn:aws:execute-api:us-east-1:123456789:api123/prod/GET/admin/dashboard",
        }
        
        response = authorizer_handler.handler(event, mock_context)
        
        assert response["principalId"] == "user123"
        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"
        assert response["context"]["user_id"] == "user123"
        assert response["context"]["tenant_id"] == "hospital123"
        assert response["context"]["role"] == "Administrator"
    
    def test_authorization_denied_for_insufficient_role(self, mock_context, mock_jwt_helper):
        """Test authorization denied when user lacks required role - Requirement 1.4"""
        from utils.jwt_helper import UserContext
        
        # Create user with Doctor role
        doctor_context = UserContext(
            user_id="doctor123",
            tenant_id="hospital123",
            role="Doctor",
            email="doctor@hospital.com",
            groups=["Doctor"],
            token="mock-token",
        )
        
        mock_jwt_helper.extract_user_context.return_value = doctor_context
        
        # Try to access admin-only endpoint
        event = {
            "authorizationToken": "Bearer valid-token",
            "methodArn": "arn:aws:execute-api:us-east-1:123456789:api123/prod/POST/admin/users",
        }
        
        response = authorizer_handler.handler(event, mock_context)
        
        assert response["principalId"] == "doctor123"
        assert response["policyDocument"]["Statement"][0]["Effect"] == "Deny"


class TestRBACEnforcement:
    """Tests for RBAC enforcement"""
    
    def test_administrator_can_access_admin_endpoints(self, mock_context, mock_jwt_helper):
        """Test that Administrator can access admin endpoints - Requirement 1.3"""
        from utils.jwt_helper import UserContext
        
        admin_context = UserContext(
            user_id="admin123",
            tenant_id="hospital123",
            role="Administrator",
            email="admin@hospital.com",
            groups=["Administrator"],
            token="mock-token",
        )
        
        mock_jwt_helper.extract_user_context.return_value = admin_context
        
        event = {
            "authorizationToken": "Bearer valid-token",
            "methodArn": "arn:aws:execute-api:us-east-1:123456789:api123/prod/GET/admin/dashboard",
        }
        
        response = authorizer_handler.handler(event, mock_context)
        
        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"
    
    def test_doctor_can_access_patient_endpoints(self, mock_context, mock_jwt_helper):
        """Test that Doctor can access patient endpoints - Requirement 1.3"""
        from utils.jwt_helper import UserContext
        
        doctor_context = UserContext(
            user_id="doctor123",
            tenant_id="hospital123",
            role="Doctor",
            email="doctor@hospital.com",
            groups=["Doctor"],
            token="mock-token",
        )
        
        mock_jwt_helper.extract_user_context.return_value = doctor_context
        
        event = {
            "authorizationToken": "Bearer valid-token",
            "methodArn": "arn:aws:execute-api:us-east-1:123456789:api123/prod/GET/patients/patient123",
        }
        
        response = authorizer_handler.handler(event, mock_context)
        
        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"
    
    def test_doctor_cannot_access_billing_endpoints(self, mock_context, mock_jwt_helper):
        """Test that Doctor cannot access billing endpoints - Requirement 1.4"""
        from utils.jwt_helper import UserContext
        
        doctor_context = UserContext(
            user_id="doctor123",
            tenant_id="hospital123",
            role="Doctor",
            email="doctor@hospital.com",
            groups=["Doctor"],
            token="mock-token",
        )
        
        mock_jwt_helper.extract_user_context.return_value = doctor_context
        
        event = {
            "authorizationToken": "Bearer valid-token",
            "methodArn": "arn:aws:execute-api:us-east-1:123456789:api123/prod/GET/billing/invoices",
        }
        
        response = authorizer_handler.handler(event, mock_context)
        
        assert response["policyDocument"]["Statement"][0]["Effect"] == "Deny"
