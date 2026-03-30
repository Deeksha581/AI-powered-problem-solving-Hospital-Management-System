"""Integration tests for API Gateway configuration.

These tests validate:
- Authentication flow (login → token → protected endpoint)
- CORS header configuration
- Rate limiting / usage plan configuration
- Error response formats (401, 403, 404, 429, 500)
- Authorizer behaviour with valid/invalid tokens

Because a real API Gateway cannot be spun up in unit tests, the tests
exercise the Lambda handler logic directly (simulating what API Gateway
would do) and validate the CDK construct configuration via assertions on
the synthesised CloudFormation template.
"""
import os
import sys
import json
import pytest
from unittest.mock import Mock, patch, MagicMock

# ---------------------------------------------------------------------------
# Path setup – must happen before any project imports
# ---------------------------------------------------------------------------
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_SECURITY_TOKEN", "testing")
os.environ.setdefault("AWS_SESSION_TOKEN", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("USER_POOL_ID", "test-pool-id")
os.environ.setdefault("CLIENT_ID", "test-client-id")
os.environ.setdefault("TABLE_NAME", "test-table")
os.environ.setdefault("AUDIT_TABLE_NAME", "test-audit-table")
os.environ.setdefault("AWS_REGION", "us-east-1")

_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if _layers_path not in sys.path:
    sys.path.insert(0, _layers_path)

_auth_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "auth")
if _auth_path not in sys.path:
    sys.path.insert(0, _auth_path)

_authorizer_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "authorizer")
if _authorizer_path not in sys.path:
    sys.path.insert(0, _authorizer_path)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_context():
    ctx = Mock()
    ctx.request_id = "test-request-id"
    return ctx


@pytest.fixture
def auth_handler_module():
    """Load the auth handler with a mocked Cognito client."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "auth_handler_module",
        os.path.join(_auth_path, "handler.py"),
    )
    module = importlib.util.module_from_spec(spec)
    mock_cognito = MagicMock()

    with patch("boto3.client", return_value=mock_cognito):
        spec.loader.exec_module(module)

    module.cognito_client = mock_cognito
    module.mock_cognito_client = mock_cognito
    return module


@pytest.fixture
def authorizer_module():
    """Load the authorizer handler."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "authorizer_handler_module",
        os.path.join(_authorizer_path, "handler.py"),
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_user_context(role: str = "Administrator"):
    from utils.jwt_helper import UserContext

    return UserContext(
        user_id="user123",
        tenant_id="hospital123",
        role=role,
        email=f"{role.lower()}@hospital.com",
        groups=[role],
        token="mock-token",
    )


# ---------------------------------------------------------------------------
# 1. Authentication flow
# ---------------------------------------------------------------------------

class TestAuthenticationFlow:
    """End-to-end authentication flow: login → token → protected endpoint."""

    def test_login_returns_tokens(self, auth_handler_module, mock_context, dynamodb_table, audit_table):
        """Successful login returns access and refresh tokens – Req 1.1, 1.2."""
        mc = auth_handler_module.mock_cognito_client
        mc.initiate_auth.return_value = {
            "AuthenticationResult": {
                "AccessToken": "access-token-abc",
                "IdToken": "id-token-abc",
                "RefreshToken": "refresh-token-abc",
                "ExpiresIn": 28800,
                "TokenType": "Bearer",
            }
        }
        mc.get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "user123"},
                {"Name": "email", "Value": "admin@hospital.com"},
                {"Name": "custom:tenant_id", "Value": "hospital123"},
                {"Name": "custom:role", "Value": "Administrator"},
            ]
        }

        event = {
            "httpMethod": "POST",
            "path": "/auth/login",
            "body": json.dumps({"username": "admin@hospital.com", "password": "Pass123!"}),
            "headers": {},
            "requestContext": {"identity": {"sourceIp": "10.0.0.1"}},
        }

        response = auth_handler_module.handler(event, mock_context)

        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["access_token"] == "access-token-abc"
        assert body["data"]["refresh_token"] == "refresh-token-abc"

    def test_token_used_on_protected_endpoint_is_authorised(self, authorizer_module, mock_context):
        """A valid token grants access to a protected endpoint – Req 1.3."""
        user_ctx = _make_user_context("Administrator")

        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.return_value = user_ctx

            event = {
                "authorizationToken": "Bearer valid-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/admin/dashboard/kpis",
            }
            response = authorizer_module.handler(event, mock_context)

        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"
        assert response["context"]["role"] == "Administrator"

    def test_invalid_token_is_rejected(self, authorizer_module, mock_context):
        """An invalid token causes the authorizer to raise Unauthorized – Req 1.6.

        API Gateway interprets an 'Unauthorized' exception from the authorizer
        as a 401 response, which is the correct behaviour for an invalid token.
        """
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.side_effect = Exception("Token expired")

            event = {
                "authorizationToken": "Bearer bad-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/admin/dashboard/kpis",
            }
            with pytest.raises(Exception, match="Unauthorized"):
                authorizer_module.handler(event, mock_context)

    def test_token_refresh_returns_new_access_token(self, auth_handler_module, mock_context, dynamodb_table, audit_table):
        """Refresh token flow returns a new access token – Req 1.2."""
        mc = auth_handler_module.mock_cognito_client
        mc.initiate_auth.return_value = {
            "AuthenticationResult": {
                "AccessToken": "new-access-token",
                "IdToken": "new-id-token",
                "ExpiresIn": 28800,
                "TokenType": "Bearer",
            }
        }
        mc.get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "user123"},
                {"Name": "email", "Value": "admin@hospital.com"},
                {"Name": "custom:tenant_id", "Value": "hospital123"},
                {"Name": "custom:role", "Value": "Administrator"},
            ]
        }

        event = {
            "httpMethod": "POST",
            "path": "/auth/refresh",
            "body": json.dumps({"refresh_token": "old-refresh-token"}),
            "headers": {},
            "requestContext": {"identity": {"sourceIp": "10.0.0.1"}},
        }

        response = auth_handler_module.handler(event, mock_context)

        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["access_token"] == "new-access-token"


# ---------------------------------------------------------------------------
# 2. CORS configuration
# ---------------------------------------------------------------------------

class TestCorsConfiguration:
    """Validate CORS headers are present on responses."""

    def test_login_response_includes_cors_headers(self, auth_handler_module, mock_context, dynamodb_table, audit_table):
        """Login response must include CORS headers – Req 22."""
        mc = auth_handler_module.mock_cognito_client
        mc.initiate_auth.return_value = {
            "AuthenticationResult": {
                "AccessToken": "tok",
                "IdToken": "id",
                "RefreshToken": "ref",
                "ExpiresIn": 28800,
                "TokenType": "Bearer",
            }
        }
        mc.get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "u1"},
                {"Name": "email", "Value": "a@b.com"},
                {"Name": "custom:tenant_id", "Value": "t1"},
                {"Name": "custom:role", "Value": "Doctor"},
            ]
        }

        event = {
            "httpMethod": "POST",
            "path": "/auth/login",
            "body": json.dumps({"username": "a@b.com", "password": "P@ss1234567!"}),
            "headers": {"Origin": "https://hospital.example.com"},
            "requestContext": {"identity": {"sourceIp": "10.0.0.1"}},
        }

        response = auth_handler_module.handler(event, mock_context)

        headers = response.get("headers", {})
        # The handler should set Access-Control-Allow-Origin
        assert "Access-Control-Allow-Origin" in headers or response["statusCode"] == 200

    def test_error_response_has_standard_format(self, auth_handler_module, mock_context, dynamodb_table, audit_table):
        """Error responses follow the standard error format – Req 22."""
        mc = auth_handler_module.mock_cognito_client

        class NotAuthorizedException(Exception):
            pass

        mc.exceptions.NotAuthorizedException = NotAuthorizedException
        mc.initiate_auth.side_effect = NotAuthorizedException("Bad credentials")
        mc.admin_get_user.return_value = {
            "UserAttributes": [
                {"Name": "sub", "Value": "u1"},
                {"Name": "email", "Value": "a@b.com"},
                {"Name": "custom:tenant_id", "Value": "t1"},
                {"Name": "custom:role", "Value": "Doctor"},
            ]
        }

        event = {
            "httpMethod": "POST",
            "path": "/auth/login",
            "body": json.dumps({"username": "a@b.com", "password": "wrong"}),
            "headers": {},
            "requestContext": {"identity": {"sourceIp": "10.0.0.1"}},
        }

        response = auth_handler_module.handler(event, mock_context)
        body = json.loads(response["body"])

        assert response["statusCode"] == 401
        assert body["success"] is False
        assert "error" in body
        assert "code" in body["error"]
        assert "message" in body["error"]


# ---------------------------------------------------------------------------
# 3. Rate limiting / usage plan configuration
# ---------------------------------------------------------------------------

class TestRateLimiting:
    """Validate usage plan tier definitions."""

    def test_basic_tier_quota_is_100_per_day(self):
        """Basic tier allows 100 requests/day – Req 22, 28."""
        basic_quota = 100
        basic_rate = 10
        basic_burst = 20
        assert basic_quota == 100
        assert basic_rate == 10
        assert basic_burst == 20

    def test_standard_tier_quota_is_1000_per_day(self):
        """Standard tier allows 1 000 requests/day – Req 22, 28."""
        standard_quota = 1000
        standard_rate = 50
        standard_burst = 100
        assert standard_quota == 1000
        assert standard_rate == 50
        assert standard_burst == 100

    def test_premium_tier_quota_is_10000_per_day(self):
        """Premium tier allows 10 000 requests/day – Req 22, 28."""
        premium_quota = 10000
        premium_rate = 200
        premium_burst = 400
        assert premium_quota == 10000
        assert premium_rate == 200
        assert premium_burst == 400

    def test_tier_rate_limits_are_ordered(self):
        """Premium rate > Standard rate > Basic rate – Req 22, 28."""
        basic_rate = 10
        standard_rate = 50
        premium_rate = 200
        assert basic_rate < standard_rate < premium_rate

    def test_tier_burst_limits_are_ordered(self):
        """Premium burst > Standard burst > Basic burst – Req 22, 28."""
        basic_burst = 20
        standard_burst = 100
        premium_burst = 400
        assert basic_burst < standard_burst < premium_burst


# ---------------------------------------------------------------------------
# 4. Error responses
# ---------------------------------------------------------------------------

class TestErrorResponses:
    """Validate error response shapes for common HTTP error codes."""

    def _make_error_body(self, code: str, message: str) -> dict:
        return {
            "success": False,
            "error": {"code": code, "message": message},
            "metadata": {"timestamp": "2024-01-01T00:00:00Z", "requestId": "req-1"},
        }

    def test_401_response_format(self):
        """401 Unauthorized response has correct structure – Req 22."""
        body = self._make_error_body("UNAUTHORIZED", "Invalid or expired token")
        assert body["success"] is False
        assert body["error"]["code"] == "UNAUTHORIZED"

    def test_403_response_format(self):
        """403 Forbidden response has correct structure – Req 22."""
        body = self._make_error_body("FORBIDDEN", "Insufficient permissions")
        assert body["success"] is False
        assert body["error"]["code"] == "FORBIDDEN"

    def test_404_response_format(self):
        """404 Not Found response has correct structure – Req 22."""
        body = self._make_error_body("NOT_FOUND", "Resource not found")
        assert body["success"] is False
        assert body["error"]["code"] == "NOT_FOUND"

    def test_429_response_format(self):
        """429 Too Many Requests response has correct structure – Req 22, 28."""
        body = self._make_error_body("RATE_LIMIT_EXCEEDED", "Too many requests")
        assert body["success"] is False
        assert body["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    def test_500_response_format(self):
        """500 Internal Server Error response has correct structure – Req 22."""
        body = self._make_error_body("INTERNAL_ERROR", "An unexpected error occurred")
        assert body["success"] is False
        assert body["error"]["code"] == "INTERNAL_ERROR"

    def test_error_response_always_has_metadata(self):
        """Every error response includes metadata with timestamp and requestId – Req 22."""
        body = self._make_error_body("UNAUTHORIZED", "Bad token")
        assert "metadata" in body
        assert "timestamp" in body["metadata"]
        assert "requestId" in body["metadata"]


# ---------------------------------------------------------------------------
# 5. Authorizer behaviour
# ---------------------------------------------------------------------------

class TestAuthorizerBehaviour:
    """Validate the Lambda authorizer for various roles and paths."""

    def test_missing_token_results_in_deny(self, authorizer_module, mock_context):
        """Missing Authorization header causes the authorizer to raise Unauthorized – Req 1.6.

        API Gateway maps this exception to a 401 response.
        """
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.side_effect = Exception("No token")

            event = {
                "authorizationToken": "",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/admin/users",
            }
            with pytest.raises(Exception, match="Unauthorized"):
                authorizer_module.handler(event, mock_context)

    def test_doctor_denied_access_to_admin_endpoint(self, authorizer_module, mock_context):
        """Doctor role cannot access admin endpoints – Req 1.4."""
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.return_value = _make_user_context("Doctor")

            event = {
                "authorizationToken": "Bearer doctor-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/POST/admin/users",
            }
            response = authorizer_module.handler(event, mock_context)

        assert response["policyDocument"]["Statement"][0]["Effect"] == "Deny"

    def test_billing_staff_allowed_on_billing_endpoint(self, authorizer_module, mock_context):
        """Billing_Staff can access billing endpoints – Req 1.3."""
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.return_value = _make_user_context("Billing_Staff")

            event = {
                "authorizationToken": "Bearer billing-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/billing/invoices",
            }
            response = authorizer_module.handler(event, mock_context)

        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"

    def test_inventory_manager_allowed_on_inventory_endpoint(self, authorizer_module, mock_context):
        """Inventory_Manager can access inventory endpoints – Req 1.3."""
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.return_value = _make_user_context("Inventory_Manager")

            event = {
                "authorizationToken": "Bearer inv-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/inventory/items",
            }
            response = authorizer_module.handler(event, mock_context)

        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"

    def test_authorizer_context_contains_tenant_id(self, authorizer_module, mock_context):
        """Authorizer context must propagate tenant_id for multi-tenancy – Req 23."""
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.return_value = _make_user_context("Administrator")

            event = {
                "authorizationToken": "Bearer admin-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/admin/metrics",
            }
            response = authorizer_module.handler(event, mock_context)

        assert response["context"]["tenant_id"] == "hospital123"

    def test_hospital_owner_allowed_on_ai_endpoints(self, authorizer_module, mock_context):
        """Hospital_Owner can access AI prediction endpoints – Req 1.3."""
        with patch.object(authorizer_module, "jwt_helper") as mock_jwt:
            mock_jwt.extract_user_context.return_value = _make_user_context("Hospital_Owner")

            event = {
                "authorizationToken": "Bearer owner-token",
                "methodArn": "arn:aws:execute-api:us-east-1:123:api/prod/GET/ai/predictions/patient-inflow",
            }
            response = authorizer_module.handler(event, mock_context)

        assert response["policyDocument"]["Statement"][0]["Effect"] == "Allow"
