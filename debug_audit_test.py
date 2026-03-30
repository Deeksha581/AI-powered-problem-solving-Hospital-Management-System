"""
Debug audit handler test to see the actual error
"""
import pytest
import os
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
import sys
import importlib.util

# Set environment variables before importing
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["S3_BUCKET"] = "test-bucket"
os.environ["AWS_REGION"] = "us-east-1"

# Add lambda layers to path
lambda_layers_path = os.path.join(os.path.dirname(__file__), "lambda", "layers", "shared", "python")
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

# Create mock context
mock_context = Mock()
mock_context.request_id = "test-request-123"

# Create mock user context
mock_user_context = Mock()
mock_user_context.tenant_id = "hospital123"
mock_user_context.user_id = "admin456"
mock_user_context.email = "admin@hospital.com"
mock_user_context.role = "Administrator"

# Mock audit search results
mock_audit_entries = [
    {
        "audit_id": "audit123",
        "user_id": "user456",
        "action": "Login",
        "resource_type": "User",
        "timestamp": "2024-01-15T10:30:00Z"
    }
]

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

# Test with mock
with patch.object(audit_handler_module, "audit_helper") as mock_helper:
    mock_helper.search_audit_log.return_value = mock_audit_entries
    
    # Call handler
    response = audit_handler_module.lambda_handler(event, mock_context)
    
    print("Response status code:", response["statusCode"])
    print("Response body:", response["body"])
    
    if response["statusCode"] != 200:
        body = json.loads(response["body"])
        print("Error:", body.get("error"))
