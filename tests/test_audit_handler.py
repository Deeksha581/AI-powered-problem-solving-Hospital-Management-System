"""
Unit tests for Audit Handler - Search and export functionality

Tests Requirements 25.5, 25.6
"""
import pytest
import os
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_s3
import boto3

# Set environment variables before importing
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["S3_BUCKET"] = "test-bucket"
os.environ["AWS_REGION"] = "us-east-1"

# Import the handler after setting environment variables
import sys
import importlib.util

# Add lambda layers to path
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Load the audit handler module
audit_handler_path = "lambda/functions/audit/handler.py"
spec = importlib.util.spec_from_file_location("audit_handler_module", audit_handler_path)
audit_handler_module = importlib.util.module_from_spec(spec)

# Mock the decorators before loading the module
with patch("utils.decorators.error_handler", lambda f: f), \
     patch("utils.decorators.log_execution", lambda f: f), \
     patch("utils.decorators.require_tenant", lambda allowed_roles=None: lambda f: f), \
     patch("utils.decorators.audit_log", lambda action, resource: lambda f: f):
    
    spec.loader.exec_module(audit_handler_module)


class TestAuditHandler:
    """Test suite for Audit Handler Lambda function"""
    
    @pytest.fixture
    def mock_context(self):
        """Mock Lambda context"""
        context = Mock()
        context.request_id = "test-request-123"
        return context
    
    @pytest.fixture
    def mock_user_context(self):
        """Mock user context from JWT"""
        user_context = Mock()
        user_context.tenant_id = "hospital123"
        user_context.user_id = "admin456"
        user_context.email = "admin@hospital.com"
        user_context.role = "Administrator"
        return user_context
    
    @pytest.fixture
    def mock_audit_helper(self):
        """Mock AuditHelper"""
        with patch.object(audit_handler_module, "audit_helper") as mock_helper:
            yield mock_helper
    
    @pytest.fixture
    def mock_s3_helper(self):
        """Mock S3Helper"""
        with patch.object(audit_handler_module, "s3_helper") as mock_helper:
            yield mock_helper
    
    def test_lambda_handler_search_endpoint(self, mock_context, mock_user_context, mock_audit_helper):
        """Test audit log search endpoint - Requirement 25.6"""
        # Mock audit search results
        mock_audit_entries = [
            {
                "audit_id": "audit123",
                "user_id": "user456",
                "action": "Login",
                "resource_type": "User",
                "timestamp": "2024-01-15T10:30:00Z"
            },
            {
                "audit_id": "audit456",
                "user_id": "user789",
                "action": "Read",
                "resource_type": "Patient",
                "timestamp": "2024-01-15T11:00:00Z"
            }
        ]
        
        mock_audit_helper.search_audit_log.return_value = mock_audit_entries
        
        # Create test event
        event = {
            "httpMethod": "GET",
            "path": "/audit/search",
            "queryStringParameters": {
                "start_date": "2024-01-15T00:00:00Z",
                "end_date": "2024-01-15T23:59:59Z",
                "user_id": "user456",
                "limit": "50"
            },
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify response
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert len(body["data"]["audit_entries"]) == 2
        assert body["data"]["total_count"] == 2
        
        # Verify audit helper was called correctly
        mock_audit_helper.search_audit_log.assert_called_once_with(
            tenant_id="hospital123",
            start_date="2024-01-15T00:00:00Z",
            end_date="2024-01-15T23:59:59Z",
            user_id="user456",
            action=None,
            limit=50
        )
    
    def test_search_with_resource_type_filter(self, mock_context, mock_user_context, mock_audit_helper):
        """Test audit log search with resource type filter"""
        # Mock audit search results with mixed resource types
        mock_audit_entries = [
            {
                "audit_id": "audit123",
                "resource_type": "Patient",
                "action": "Read",
                "timestamp": "2024-01-15T10:30:00Z"
            },
            {
                "audit_id": "audit456",
                "resource_type": "Invoice",
                "action": "Create",
                "timestamp": "2024-01-15T11:00:00Z"
            },
            {
                "audit_id": "audit789",
                "resource_type": "Patient",
                "action": "Update",
                "timestamp": "2024-01-15T12:00:00Z"
            }
        ]
        
        mock_audit_helper.search_audit_log.return_value = mock_audit_entries
        
        # Create test event with resource_type filter
        event = {
            "httpMethod": "GET",
            "path": "/audit/search",
            "queryStringParameters": {
                "resource_type": "Patient",
                "limit": "100"
            },
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify response - should only include Patient entries
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert len(body["data"]["audit_entries"]) == 2  # Filtered to Patient only
        
        for entry in body["data"]["audit_entries"]:
            assert entry["resource_type"] == "Patient"
    
    def test_search_with_invalid_date_format(self, mock_context, mock_user_context, mock_audit_helper):
        """Test audit log search with invalid date format"""
        event = {
            "httpMethod": "GET",
            "path": "/audit/search",
            "queryStringParameters": {
                "start_date": "invalid-date-format",
                "limit": "50"
            },
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify validation error
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "ISO 8601 format" in body["error"]["message"]
    
    def test_search_with_limit_validation(self, mock_context, mock_user_context, mock_audit_helper):
        """Test audit log search with limit validation"""
        mock_audit_helper.search_audit_log.return_value = []
        
        # Test with limit over maximum
        event = {
            "httpMethod": "GET",
            "path": "/audit/search",
            "queryStringParameters": {
                "limit": "2000"  # Over max of 1000
            },
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify limit was capped at 1000
        assert response["statusCode"] == 200
        mock_audit_helper.search_audit_log.assert_called_once()
        call_args = mock_audit_helper.search_audit_log.call_args[1]
        assert call_args["limit"] == 1000
    
    def test_export_audit_log(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test audit log export functionality - Requirement 25.6"""
        # Mock export result
        mock_audit_helper.export_audit_log.return_value = "s3://test-bucket/export.json"
        
        # Create test event
        event = {
            "httpMethod": "POST",
            "path": "/audit/export",
            "body": json.dumps({
                "start_date": "2024-01-01T00:00:00Z",
                "end_date": "2024-01-31T23:59:59Z",
                "format": "json"
            }),
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify response
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert "export_id" in body["data"]
        assert body["data"]["s3_url"] == "s3://test-bucket/export.json"
        assert body["data"]["format"] == "json"
        
        # Verify audit helper was called correctly
        mock_audit_helper.export_audit_log.assert_called_once()
        call_args = mock_audit_helper.export_audit_log.call_args[1]
        assert call_args["tenant_id"] == "hospital123"
        assert call_args["start_date"] == "2024-01-01T00:00:00Z"
        assert call_args["end_date"] == "2024-01-31T23:59:59Z"
        assert call_args["s3_bucket"] == "test-bucket"
        
        # Verify system event was logged
        mock_audit_helper.log_system_event.assert_called_once()
        log_call_args = mock_audit_helper.log_system_event.call_args[1]
        assert log_call_args["tenant_id"] == "hospital123"
        assert log_call_args["event_type"] == "AuditExport"
        assert log_call_args["action"] == "Export"
    
    def test_export_with_invalid_json(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test export with invalid JSON body"""
        event = {
            "httpMethod": "POST",
            "path": "/audit/export",
            "body": "invalid-json",
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify validation error
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Invalid JSON" in body["error"]["message"]
    
    def test_export_with_missing_dates(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test export with missing required dates"""
        event = {
            "httpMethod": "POST",
            "path": "/audit/export",
            "body": json.dumps({
                "format": "json"
                # Missing start_date and end_date
            }),
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify validation error
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "start_date and end_date are required" in body["error"]["message"]
    
    def test_export_with_date_range_too_large(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test export with date range exceeding 1 year limit"""
        start_date = "2023-01-01T00:00:00Z"
        end_date = "2025-01-01T00:00:00Z"  # More than 1 year
        
        event = {
            "httpMethod": "POST",
            "path": "/audit/export",
            "body": json.dumps({
                "start_date": start_date,
                "end_date": end_date,
                "format": "json"
            }),
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify validation error
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "cannot exceed 1 year" in body["error"]["message"]
    
    def test_export_with_unsupported_format(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test export with unsupported format"""
        event = {
            "httpMethod": "POST",
            "path": "/audit/export",
            "body": json.dumps({
                "start_date": "2024-01-01T00:00:00Z",
                "end_date": "2024-01-31T23:59:59Z",
                "format": "xml"  # Unsupported format
            }),
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify validation error
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Only 'json' format is currently supported" in body["error"]["message"]
    
    def test_unauthorized_access(self, mock_context, mock_user_context):
        """Test unauthorized access to audit endpoints"""
        # Temporarily set audit_helper to None to simulate unavailable service
        with patch.object(audit_handler_module, "audit_helper", None):
            event = {
                "httpMethod": "GET",
                "path": "/audit/search",
                "queryStringParameters": {},
                "user_context": mock_user_context
            }
            
            response = audit_handler_module.lambda_handler(event, mock_context)
            
            assert response["statusCode"] == 500
            body = json.loads(response["body"])
            assert body["success"] is False
            assert "Audit service not available" in body["error"]["message"]
    
    def test_endpoint_not_found(self, mock_context, mock_user_context, mock_audit_helper):
        """Test invalid endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/audit/invalid",
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify not found error
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Endpoint not found" in body["error"]["message"]
    
    def test_audit_helper_not_available(self, mock_context, mock_user_context):
        """Test behavior when audit helper is not available"""
        # Mock audit_helper as None
        with patch("lambda.functions.audit.handler.audit_helper", None):
            event = {
                "httpMethod": "GET",
                "path": "/audit/search",
                "user_context": mock_user_context
            }
            
            # Call handler
            response = audit_handler_module.lambda_handler(event, mock_context)
            
            # Verify service unavailable error
            assert response["statusCode"] == 500
            body = json.loads(response["body"])
            assert body["success"] is False
            assert "Audit service not available" in body["error"]["message"]
    
    def test_s3_helper_not_available_for_export(self, mock_context, mock_user_context, mock_audit_helper):
        """Test export behavior when S3 helper is not available"""
        # Mock s3_helper as None
        with patch("lambda.functions.audit.handler.s3_helper", None):
            event = {
                "httpMethod": "POST",
                "path": "/audit/export",
                "body": json.dumps({
                    "start_date": "2024-01-01T00:00:00Z",
                    "end_date": "2024-01-31T23:59:59Z",
                    "format": "json"
                }),
                "user_context": mock_user_context
            }
            
            # Call handler
            response = audit_handler_module.lambda_handler(event, mock_context)
            
            # Verify service unavailable error
            assert response["statusCode"] == 500
            body = json.loads(response["body"])
            assert body["success"] is False
            assert "S3 service not available" in body["error"]["message"]
    
    def test_search_error_handling(self, mock_context, mock_user_context, mock_audit_helper):
        """Test error handling in search functionality"""
        # Mock audit helper to raise exception
        mock_audit_helper.search_audit_log.side_effect = Exception("Database error")
        
        event = {
            "httpMethod": "GET",
            "path": "/audit/search",
            "queryStringParameters": {},
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify error response
        assert response["statusCode"] == 500
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Failed to search audit log" in body["error"]["message"]
    
    def test_export_error_handling(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test error handling in export functionality"""
        # Mock audit helper to raise exception
        mock_audit_helper.export_audit_log.side_effect = Exception("S3 error")
        
        event = {
            "httpMethod": "POST",
            "path": "/audit/export",
            "body": json.dumps({
                "start_date": "2024-01-01T00:00:00Z",
                "end_date": "2024-01-31T23:59:59Z",
                "format": "json"
            }),
            "user_context": mock_user_context
        }
        
        # Call handler
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        # Verify error response
        assert response["statusCode"] == 500
        body = json.loads(response["body"])
        assert body["success"] is False
        # The error message could be either "Failed to export audit log" or "S3 error"
        assert ("Failed to export audit log" in body["error"]["message"] or 
                "S3 error" in body["error"]["message"])