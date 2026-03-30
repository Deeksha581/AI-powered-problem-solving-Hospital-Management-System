"""
Fix audit handler export tests to include mock_s3_helper parameter
"""
import re

# Read the test file
with open("tests/test_audit_handler.py", "r") as f:
    content = f.read()

# Fix test_export_with_invalid_json
content = content.replace(
    "def test_export_with_invalid_json(self, mock_context, mock_user_context, mock_audit_helper):",
    "def test_export_with_invalid_json(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):"
)

# Fix test_export_with_missing_dates
content = content.replace(
    "def test_export_with_missing_dates(self, mock_context, mock_user_context, mock_audit_helper):",
    "def test_export_with_missing_dates(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):"
)

# Fix test_export_with_date_range_too_large
content = content.replace(
    "def test_export_with_date_range_too_large(self, mock_context, mock_user_context, mock_audit_helper):",
    "def test_export_with_date_range_too_large(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):"
)

# Fix test_export_with_unsupported_format
content = content.replace(
    "def test_export_with_unsupported_format(self, mock_context, mock_user_context, mock_audit_helper):",
    "def test_export_with_unsupported_format(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):"
)

# Fix test_export_error_handling - needs both helpers and should mock s3_helper to be available
old_export_error = '''    def test_export_error_handling(self, mock_context, mock_user_context, mock_audit_helper):
        """Test error handling during export"""
        # Mock export_audit_log to raise an exception
        mock_audit_helper.export_audit_log.side_effect = Exception("Export failed")
        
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
        
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        assert response["statusCode"] == 500
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Failed to export audit log" in body["error"]["message"]'''

new_export_error = '''    def test_export_error_handling(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test error handling during export"""
        # Mock export_audit_log to raise an exception
        mock_audit_helper.export_audit_log.side_effect = Exception("Export failed")
        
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
        
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        assert response["statusCode"] == 500
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Failed to export audit log" in body["error"]["message"]'''

content = content.replace(old_export_error, new_export_error)

# Fix test_endpoint_not_found - needs mock_audit_helper
old_endpoint_not_found = '''    def test_endpoint_not_found(self, mock_context, mock_user_context):
        """Test 404 for unknown endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/audit/unknown",
            "user_context": mock_user_context
        }
        
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Endpoint not found" in body["error"]["message"]'''

new_endpoint_not_found = '''    def test_endpoint_not_found(self, mock_context, mock_user_context, mock_audit_helper):
        """Test 404 for unknown endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/audit/unknown",
            "user_context": mock_user_context
        }
        
        response = audit_handler_module.lambda_handler(event, mock_context)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Endpoint not found" in body["error"]["message"]'''

content = content.replace(old_endpoint_not_found, new_endpoint_not_found)

# Write the fixed content
with open("tests/test_audit_handler.py", "w") as f:
    f.write(content)

print("Fixed audit handler export tests")
