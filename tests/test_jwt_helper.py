"""Unit tests for JWT helper"""
import sys
import os
import pytest
from unittest.mock import Mock, patch

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.jwt_helper import JWTHelper, UserContext


class TestJWTHelper:
    """Test JWT helper functions"""

    @patch("utils.jwt_helper.requests.get")
    def test_validate_token_success(self, mock_get, cognito_user_pool):
        """Test validating a valid JWT token"""
        # Mock JWKS response
        mock_response = Mock()
        mock_response.json.return_value = {
            "keys": [
                {
                    "kid": "test-kid",
                    "kty": "RSA",
                    "use": "sig",
                    "n": "test-n",
                    "e": "AQAB",
                }
            ]
        }
        mock_get.return_value = mock_response
        
        helper = JWTHelper()
        
        # Note: In real tests, you'd need a valid JWT token
        # For now, we're testing the structure
        assert helper.user_pool_id == cognito_user_pool
        assert helper.jwks_url is not None

    def test_validate_token_missing(self, cognito_user_pool):
        """Test validating with missing token"""
        helper = JWTHelper()
        
        with pytest.raises(ValueError, match="Token is required"):
            helper.validate_token("")

    def test_extract_user_context_missing_claims(self, cognito_user_pool):
        """Test extracting user context with missing claims"""
        helper = JWTHelper()
        
        # Mock validate_token to return claims without required fields
        with patch.object(helper, "validate_token") as mock_validate:
            mock_validate.return_value = {"sub": "user123"}
            
            with pytest.raises(ValueError, match="missing 'email' claim"):
                helper.extract_user_context("mock-token")

    def test_extract_from_event_missing_header(self, cognito_user_pool):
        """Test extracting from event without Authorization header"""
        helper = JWTHelper()
        
        event = {"headers": {}}
        
        with pytest.raises(ValueError, match="Missing Authorization header"):
            helper.extract_from_event(event)

    def test_extract_from_event_with_header(self, cognito_user_pool):
        """Test extracting from event with Authorization header"""
        helper = JWTHelper()
        
        event = {
            "headers": {
                "Authorization": "Bearer mock-token"
            }
        }
        
        # Mock extract_user_context
        mock_context = UserContext(
            user_id="user123",
            tenant_id="hospital123",
            role="Doctor",
            email="doctor@hospital.com",
            groups=["Doctor"],
            token="mock-token",
        )
        
        with patch.object(helper, "extract_user_context") as mock_extract:
            mock_extract.return_value = mock_context
            
            result = helper.extract_from_event(event)
            
            assert result.user_id == "user123"
            assert result.tenant_id == "hospital123"
            assert result.role == "Doctor"

    def test_verify_role_allowed(self, sample_user_context):
        """Test verifying user has allowed role"""
        helper = JWTHelper()
        
        result = helper.verify_role(
            sample_user_context,
            ["Administrator", "Doctor"]
        )
        
        assert result is True

    def test_verify_role_not_allowed(self, sample_user_context):
        """Test verifying user doesn't have allowed role"""
        helper = JWTHelper()
        
        result = helper.verify_role(
            sample_user_context,
            ["Billing_Staff", "Pharmacy_Staff"]
        )
        
        assert result is False

    def test_verify_tenant_match(self, sample_user_context):
        """Test verifying user belongs to tenant"""
        helper = JWTHelper()
        
        result = helper.verify_tenant(sample_user_context, "hospital123")
        
        assert result is True

    def test_verify_tenant_mismatch(self, sample_user_context):
        """Test verifying user doesn't belong to tenant"""
        helper = JWTHelper()
        
        result = helper.verify_tenant(sample_user_context, "different_hospital")
        
        assert result is False

    def test_user_context_dataclass(self):
        """Test UserContext dataclass"""
        context = UserContext(
            user_id="user123",
            tenant_id="hospital123",
            role="Doctor",
            email="doctor@hospital.com",
            groups=["Doctor"],
            token="mock-token",
        )
        
        assert context.user_id == "user123"
        assert context.tenant_id == "hospital123"
        assert context.role == "Doctor"
        assert context.email == "doctor@hospital.com"
        assert "Doctor" in context.groups
