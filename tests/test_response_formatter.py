"""Unit tests for response formatter"""
import sys
import os
import json
import pytest

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.response_formatter import ResponseFormatter, APIResponse


class TestResponseFormatter:
    """Test response formatter functions"""

    def test_success_response(self):
        """Test formatting successful response"""
        data = {"user_id": "user123", "email": "test@example.com"}
        
        response = ResponseFormatter.success(data, status_code=200)
        
        assert response["statusCode"] == 200
        assert "application/json" in response["headers"]["Content-Type"]
        
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"] == data
        assert "metadata" in body
        assert "timestamp" in body["metadata"]
        assert "requestId" in body["metadata"]

    def test_success_response_with_request_id(self):
        """Test formatting successful response with custom request ID"""
        data = {"test": "data"}
        request_id = "custom-request-id"
        
        response = ResponseFormatter.success(data, request_id=request_id)
        
        body = json.loads(response["body"])
        assert body["metadata"]["requestId"] == request_id

    def test_error_response(self):
        """Test formatting error response"""
        response = ResponseFormatter.error(
            error_code="VALIDATION_ERROR",
            message="Invalid input",
            status_code=400,
            details={"field": "email"}
        )
        
        assert response["statusCode"] == 400
        
        body = json.loads(response["body"])
        assert body["success"] is False
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert body["error"]["message"] == "Invalid input"
        assert body["error"]["details"]["field"] == "email"

    def test_unauthorized_response(self):
        """Test formatting 401 Unauthorized response"""
        response = ResponseFormatter.unauthorized("Invalid token")
        
        assert response["statusCode"] == 401
        
        body = json.loads(response["body"])
        assert body["success"] is False
        assert body["error"]["code"] == "UNAUTHORIZED"
        assert body["error"]["message"] == "Invalid token"

    def test_forbidden_response(self):
        """Test formatting 403 Forbidden response"""
        response = ResponseFormatter.forbidden("Access denied")
        
        assert response["statusCode"] == 403
        
        body = json.loads(response["body"])
        assert body["error"]["code"] == "FORBIDDEN"

    def test_not_found_response(self):
        """Test formatting 404 Not Found response"""
        response = ResponseFormatter.not_found("User not found")
        
        assert response["statusCode"] == 404
        
        body = json.loads(response["body"])
        assert body["error"]["code"] == "NOT_FOUND"

    def test_validation_error_response(self):
        """Test formatting validation error response"""
        details = {"email": "Invalid email format"}
        response = ResponseFormatter.validation_error(
            "Validation failed",
            details=details
        )
        
        assert response["statusCode"] == 400
        
        body = json.loads(response["body"])
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert body["error"]["details"] == details

    def test_internal_error_response(self):
        """Test formatting 500 Internal Server Error response"""
        response = ResponseFormatter.internal_error()
        
        assert response["statusCode"] == 500
        
        body = json.loads(response["body"])
        assert body["error"]["code"] == "INTERNAL_ERROR"

    def test_timeout_error_response(self):
        """Test formatting 504 Gateway Timeout response"""
        response = ResponseFormatter.timeout_error()
        
        assert response["statusCode"] == 504
        
        body = json.loads(response["body"])
        assert body["error"]["code"] == "TIMEOUT"

    def test_cors_headers(self):
        """Test that CORS headers are included"""
        response = ResponseFormatter.success({"test": "data"})
        
        headers = response["headers"]
        assert "Access-Control-Allow-Origin" in headers
        assert "Access-Control-Allow-Headers" in headers
        assert "Access-Control-Allow-Methods" in headers

    def test_api_response_dataclass(self):
        """Test APIResponse dataclass"""
        response = APIResponse(
            success=True,
            data={"test": "data"},
            metadata={"timestamp": "2024-01-01T00:00:00Z"}
        )
        
        assert response.success is True
        assert response.data == {"test": "data"}
        assert response.error is None
        assert response.metadata["timestamp"] == "2024-01-01T00:00:00Z"
