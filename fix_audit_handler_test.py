"""
Fix audit handler test by correcting the mock patches
"""
import re

# Read the test file
with open("tests/test_audit_handler.py", "r") as f:
    content = f.read()

# Fix 1: Change the patch targets from lambda.functions.audit.handler to audit_handler_module
content = content.replace(
    'with patch("lambda.functions.audit.handler.audit_helper") as mock_helper:',
    'with patch.object(audit_handler_module, "audit_helper") as mock_helper:'
)

content = content.replace(
    'with patch("lambda.functions.audit.handler.s3_helper") as mock_helper:',
    'with patch.object(audit_handler_module, "s3_helper") as mock_helper:'
)

# Fix 2: Update the test_unauthorized_access test to handle the module reload properly
# Find and replace the test_unauthorized_access method
old_unauthorized = '''    def test_unauthorized_access(self, mock_context, mock_user_context, mock_audit_helper):
        """Test unauthorized access to audit endpoints"""
        # Temporarily remove audit_helper to simulate unavailable service
        import importlib
        
        original_helper = audit_handler_module.audit_helper
        audit_handler_module.audit_helper = None
        
        try:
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
        finally:
            # Restore original helper
            audit_handler_module.audit_helper = original_helper
            importlib.reload(audit_handler_module)'''

new_unauthorized = '''    def test_unauthorized_access(self, mock_context, mock_user_context):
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
            assert "Audit service not available" in body["error"]["message"]'''

content = content.replace(old_unauthorized, new_unauthorized)

# Fix 3: Update test_s3_helper_not_available_for_export to use patch.object
old_s3_test = '''    def test_s3_helper_not_available_for_export(self, mock_context, mock_user_context, mock_audit_helper, mock_s3_helper):
        """Test export when S3 helper is not available"""
        # Temporarily remove s3_helper
        original_s3 = audit_handler_module.s3_helper
        audit_handler_module.s3_helper = None
        
        try:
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
            assert "S3 service not available" in body["error"]["message"]
        finally:
            # Restore original helper
            audit_handler_module.s3_helper = original_s3'''

new_s3_test = '''    def test_s3_helper_not_available_for_export(self, mock_context, mock_user_context, mock_audit_helper):
        """Test export when S3 helper is not available"""
        # Set both helpers - audit_helper available but s3_helper not available
        with patch.object(audit_handler_module, "s3_helper", None):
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
            assert "S3 service not available" in body["error"]["message"]'''

content = content.replace(old_s3_test, new_s3_test)

# Write the fixed content
with open("tests/test_audit_handler.py", "w") as f:
    f.write(content)

print("Fixed audit handler test file")
