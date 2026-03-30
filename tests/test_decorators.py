"""Unit tests for decorators"""
import sys
import os
import pytest
import json
from unittest.mock import Mock, patch

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.decorators import (
    error_handler,
    log_execution,
    require_tenant,
)
from utils.jwt_helper import UserContext


class TestDecorators:
    """Test decorator functions"""

    def test_error_handler_success(self):
        """Test error_handler with successful execution"""
        @error_handler
        def handler(event, context):
            return {"statusCode": 200, "body": "success"}
        
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handler({}, context)
        
        assert result["statusCode"] == 200

    def test_error_handler_value_error(self):
        """Test error_handler catches ValueError"""
        @error_handler
        def handler(event, context):
            raise ValueError("Invalid input")
        
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handler({}, context)
        
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert body["error"]["code"] == "VALIDATION_ERROR"

    def test_error_handler_permission_error(self):
        """Test error_handler catches PermissionError"""
        @error_handler
        def handler(event, context):
            raise PermissionError("Access denied")
        
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handler({}, context)
        
        assert result["statusCode"] == 403
        body = json.loads(result["body"])
        assert body["error"]["code"] == "FORBIDDEN"

    def test_error_handler_file_not_found(self):
        """Test error_handler catches FileNotFoundError"""
        @error_handler
        def handler(event, context):
            raise FileNotFoundError("Resource not found")
        
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handler({}, context)
        
        assert result["statusCode"] == 404
        body = json.loads(result["body"])
        assert body["error"]["code"] == "NOT_FOUND"

    def test_error_handler_unexpected_error(self):
        """Test error_handler catches unexpected errors"""
        @error_handler
        def handler(event, context):
            raise RuntimeError("Unexpected error")
        
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handler({}, context)
        
        assert result["statusCode"] == 500
        body = json.loads(result["body"])
        assert body["error"]["code"] == "INTERNAL_ERROR"

    def test_log_execution(self, caplog):
        """Test log_execution decorator"""
        @log_execution
        def handler(event, context):
            return {"statusCode": 200}
        
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handler({"test": "event"}, context)
        
        assert result["statusCode"] == 200
        # Check that logs were created (function name appears in logs)
        assert "handler" in caplog.text

    def test_require_tenant_success(self, sample_user_context):
        """Test require_tenant with valid token"""
        @require_tenant()
        def handler(event, context):
            user_context = event["user_context"]
            return {
                "statusCode": 200,
                "body": json.dumps({"tenant_id": user_context.tenant_id})
            }
        
        context = Mock()
        context.request_id = "test-request-id"
        
        event = {
            "headers": {
                "Authorization": "Bearer mock-token"
            }
        }
        
        with patch("utils.decorators.JWTHelper") as mock_jwt:
            mock_helper = Mock()
            mock_helper.extract_from_event.return_value = sample_user_context
            mock_jwt.return_value = mock_helper
            
            result = handler(event, context)
            
            assert result["statusCode"] == 200
            body = json.loads(result["body"])
            assert body["tenant_id"] == "hospital123"

    def test_require_tenant_missing_header(self):
        """Test require_tenant with missing Authorization header"""
        @require_tenant()
        def handler(event, context):
            return {"statusCode": 200}
        
        context = Mock()
        context.request_id = "test-request-id"
        
        event = {"headers": {}}
        
        with patch("utils.decorators.JWTHelper") as mock_jwt:
            mock_helper = Mock()
            mock_helper.extract_from_event.side_effect = ValueError("Missing Authorization header")
            mock_jwt.return_value = mock_helper
            
            result = handler(event, context)
            
            assert result["statusCode"] == 401
            body = json.loads(result["body"])
            assert body["error"]["code"] == "UNAUTHORIZED"

    def test_require_tenant_with_role_check(self, sample_user_context):
        """Test require_tenant with role validation"""
        @require_tenant(allowed_roles=["Administrator"])
        def handler(event, context):
            return {"statusCode": 200}
        
        context = Mock()
        context.request_id = "test-request-id"
        
        event = {
            "headers": {
                "Authorization": "Bearer mock-token"
            }
        }
        
        with patch("utils.decorators.JWTHelper") as mock_jwt:
            mock_helper = Mock()
            mock_helper.extract_from_event.return_value = sample_user_context
            mock_helper.verify_role.return_value = True
            mock_jwt.return_value = mock_helper
            
            result = handler(event, context)
            
            assert result["statusCode"] == 200

    def test_require_tenant_role_denied(self, sample_user_context):
        """Test require_tenant with insufficient role"""
        @require_tenant(allowed_roles=["Billing_Staff"])
        def handler(event, context):
            return {"statusCode": 200}
        
        context = Mock()
        context.request_id = "test-request-id"
        
        event = {
            "headers": {
                "Authorization": "Bearer mock-token"
            }
        }
        
        with patch("utils.decorators.JWTHelper") as mock_jwt:
            mock_helper = Mock()
            mock_helper.extract_from_event.return_value = sample_user_context
            mock_helper.verify_role.return_value = False
            mock_jwt.return_value = mock_helper
            
            result = handler(event, context)
            
            assert result["statusCode"] == 403
            body = json.loads(result["body"])
            assert body["error"]["code"] == "FORBIDDEN"

    def test_combined_decorators(self, sample_user_context):
        """Test combining multiple decorators"""
        @error_handler
        @log_execution
        @require_tenant(allowed_roles=["Administrator"])
        def handler(event, context):
            return {"statusCode": 200, "body": json.dumps({"success": True})}
        
        context = Mock()
        context.request_id = "test-request-id"
        
        event = {
            "headers": {
                "Authorization": "Bearer mock-token"
            }
        }
        
        with patch("utils.decorators.JWTHelper") as mock_jwt:
            mock_helper = Mock()
            mock_helper.extract_from_event.return_value = sample_user_context
            mock_helper.verify_role.return_value = True
            mock_jwt.return_value = mock_helper
            
            result = handler(event, context)
            
            assert result["statusCode"] == 200
