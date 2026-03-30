"""
Unit tests for enhanced audit logging decorators

Tests Requirements 25.1, 25.2, 25.3, 25.4
"""
import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# Set environment variables before importing
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["AWS_REGION"] = "us-east-1"

# Add the lambda layers to Python path
import sys
sys.path.append("lambda/layers/shared/python")

from utils.decorators import audit_log


class TestAuditDecorators:
    """Test suite for enhanced audit logging decorators"""
    
    @pytest.fixture
    def mock_user_context(self):
        """Mock user context from JWT"""
        user_context = Mock()
        user_context.tenant_id = "hospital123"
        user_context.user_id = "doctor456"
        user_context.email = "doctor@hospital.com"
        user_context.role = "Doctor"
        return user_context
    
    @pytest.fixture
    def mock_event(self, mock_user_context):
        """Mock Lambda event"""
        return {
            "httpMethod": "GET",
            "path": "/patients/patient123",
            "pathParameters": {
                "patientId": "patient123"
            },
            "headers": {
                "User-Agent": "Mozilla/5.0 (Test Browser)"
            },
            "requestContext": {
                "identity": {
                    "sourceIp": "192.168.1.100"
                }
            },
            "user_context": mock_user_context
        }
    
    @pytest.fixture
    def mock_context(self):
        """Mock Lambda context"""
        context = Mock()
        context.request_id = "test-request-123"
        return context
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_authentication_event(self, mock_audit_helper_class, mock_event, mock_context):
        """Test audit logging for authentication events - Requirement 25.1"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Create test function with audit decorator
        @audit_log("Login", "User")
        def test_login_function(event, context):
            return {"statusCode": 200, "body": "Success"}
        
        # Call function
        result = test_login_function(mock_event, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify audit helper was initialized
        mock_audit_helper_class.assert_called_once_with(table_name="test-audit-table")
        
        # Verify authentication event was logged
        mock_audit_helper.log_authentication_event.assert_called_once_with(
            tenant_id="hospital123",
            user_id="doctor456",
            user_email="doctor@hospital.com",
            event_type="Login",
            ip_address="192.168.1.100",
            user_agent="Mozilla/5.0 (Test Browser)"
        )
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_patient_access_event(self, mock_audit_helper_class, mock_event, mock_context):
        """Test audit logging for patient access events - Requirement 25.2"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Create test function with audit decorator
        @audit_log("Read", "Patient")
        def test_patient_access_function(event, context):
            return {"statusCode": 200, "body": "Patient data"}
        
        # Call function
        result = test_patient_access_function(mock_event, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify patient access event was logged
        mock_audit_helper.log_patient_access_event.assert_called_once_with(
            tenant_id="hospital123",
            user_id="doctor456",
            user_email="doctor@hospital.com",
            patient_id="patient123",
            action="Read",
            ip_address="192.168.1.100",
            user_agent="Mozilla/5.0 (Test Browser)"
        )
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_data_modification_event(self, mock_audit_helper_class, mock_event, mock_context):
        """Test audit logging for data modification events - Requirement 25.3"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Modify event for update operation - remove patientId and add invoiceId
        mock_event["httpMethod"] = "PUT"
        mock_event["pathParameters"] = {"invoiceId": "invoice789"}
        
        # Create test function with audit decorator
        @audit_log("Update", "Invoice")
        def test_data_modification_function(event, context):
            return {"statusCode": 200, "body": "Invoice updated"}
        
        # Call function
        result = test_data_modification_function(mock_event, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify data modification event was logged
        mock_audit_helper.log_data_modification_event.assert_called_once_with(
            tenant_id="hospital123",
            user_id="doctor456",
            user_email="doctor@hospital.com",
            resource_type="Invoice",
            resource_id="invoice789",
            action="Update",
            ip_address="192.168.1.100",
            user_agent="Mozilla/5.0 (Test Browser)"
        )
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_system_event(self, mock_audit_helper_class, mock_event, mock_context):
        """Test audit logging for system events"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Remove pathParameters to test "unknown" resource_id
        mock_event["pathParameters"] = {}
        
        # Create test function with audit decorator for system action
        @audit_log("BackupCompleted", "Database")
        def test_system_function(event, context):
            return {"statusCode": 200, "body": "Backup completed"}
        
        # Call function
        result = test_system_function(mock_event, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify system event was logged
        mock_audit_helper.log_system_event.assert_called_once_with(
            tenant_id="hospital123",
            event_type="SystemAction",
            action="BackupCompleted",
            resource_type="Database",
            resource_id="unknown",  # No specific resource ID in path
            user_id="doctor456",
            user_email="doctor@hospital.com",
            metadata={
                "ip_address": "192.168.1.100",
                "user_agent": "Mozilla/5.0 (Test Browser)"
            }
        )
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_resource_id_extraction(self, mock_audit_helper_class, mock_event, mock_context):
        """Test resource ID extraction from different path parameters"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Test different path parameter names
        test_cases = [
            ("itemId", "item123"),
            ("userId", "user456"),
            ("claimId", "claim789"),
            ("poId", "po101112")
        ]
        
        for param_name, param_value in test_cases:
            # Update event with specific path parameter
            mock_event["pathParameters"] = {param_name: param_value}
            
            @audit_log("Read", "TestResource")
            def test_function(event, context):
                return {"statusCode": 200, "body": "Success"}
            
            # Call function
            test_function(mock_event, mock_context)
            
            # Verify correct resource ID was extracted
            last_call = mock_audit_helper.log_system_event.call_args
            assert last_call[1]["resource_id"] == param_value
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_no_logging_on_error(self, mock_audit_helper_class, mock_event, mock_context):
        """Test that audit logging doesn't occur for failed requests"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Create test function that returns error
        @audit_log("Read", "Patient")
        def test_error_function(event, context):
            return {"statusCode": 500, "body": "Internal error"}
        
        # Call function
        result = test_error_function(mock_event, mock_context)
        
        # Verify function returned error
        assert result["statusCode"] == 500
        
        # Verify no audit logging occurred
        mock_audit_helper.log_authentication_event.assert_not_called()
        mock_audit_helper.log_patient_access_event.assert_not_called()
        mock_audit_helper.log_data_modification_event.assert_not_called()
        mock_audit_helper.log_system_event.assert_not_called()
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_no_user_context(self, mock_audit_helper_class, mock_context):
        """Test audit logging behavior without user context"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Create event without user_context
        event_no_user = {
            "httpMethod": "GET",
            "path": "/test",
            "pathParameters": {},
            "headers": {},
            "requestContext": {"identity": {}}
        }
        
        # Create test function with audit decorator
        @audit_log("Read", "TestResource")
        def test_function(event, context):
            return {"statusCode": 200, "body": "Success"}
        
        # Call function
        result = test_function(event_no_user, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify no audit logging occurred (no user context)
        mock_audit_helper.log_authentication_event.assert_not_called()
        mock_audit_helper.log_patient_access_event.assert_not_called()
        mock_audit_helper.log_data_modification_event.assert_not_called()
        mock_audit_helper.log_system_event.assert_not_called()
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_missing_audit_table(self, mock_audit_helper_class, mock_event, mock_context):
        """Test audit logging behavior when audit table is not configured"""
        # Mock missing audit table environment variable
        with patch.dict(os.environ, {}, clear=True):
            # Setup mock to raise exception for missing table
            mock_audit_helper_class.side_effect = ValueError("AUDIT_TABLE_NAME environment variable is required")
            
            # Create test function with audit decorator
            @audit_log("Read", "TestResource")
            def test_function(event, context):
                return {"statusCode": 200, "body": "Success"}
            
            # Call function - should not fail even if audit logging fails
            result = test_function(mock_event, mock_context)
            
            # Verify function executed successfully despite audit logging failure
            assert result["statusCode"] == 200
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_exception_handling(self, mock_audit_helper_class, mock_event, mock_context):
        """Test that audit logging exceptions don't break the main function"""
        # Setup mock to raise exception
        mock_audit_helper = Mock()
        mock_audit_helper.log_patient_access_event.side_effect = Exception("Audit logging failed")
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Create test function with audit decorator
        @audit_log("Read", "Patient")
        def test_function(event, context):
            return {"statusCode": 200, "body": "Success"}
        
        # Call function - should not fail even if audit logging fails
        result = test_function(mock_event, mock_context)
        
        # Verify function executed successfully despite audit logging failure
        assert result["statusCode"] == 200
        
        # Verify audit logging was attempted
        mock_audit_helper.log_patient_access_event.assert_called_once()
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_token_refresh_event(self, mock_audit_helper_class, mock_event, mock_context):
        """Test audit logging for token refresh events"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Create test function with audit decorator for token refresh
        @audit_log("TokenRefresh", "User")
        def test_token_refresh_function(event, context):
            return {"statusCode": 200, "body": "Token refreshed"}
        
        # Call function
        result = test_token_refresh_function(mock_event, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify authentication event was logged for token refresh
        mock_audit_helper.log_authentication_event.assert_called_once_with(
            tenant_id="hospital123",
            user_id="doctor456",
            user_email="doctor@hospital.com",
            event_type="TokenRefresh",
            ip_address="192.168.1.100",
            user_agent="Mozilla/5.0 (Test Browser)"
        )
    
    @patch('utils.audit_helper.AuditHelper')
    def test_audit_log_view_action_as_data_access(self, mock_audit_helper_class, mock_event, mock_context):
        """Test that View/Access actions are logged as DataAccess events"""
        # Setup mock
        mock_audit_helper = Mock()
        mock_audit_helper_class.return_value = mock_audit_helper
        
        # Test View action
        @audit_log("View", "Patient")
        def test_view_function(event, context):
            return {"statusCode": 200, "body": "Patient viewed"}
        
        # Call function
        result = test_view_function(mock_event, mock_context)
        
        # Verify function executed successfully
        assert result["statusCode"] == 200
        
        # Verify patient access event was logged for View action
        mock_audit_helper.log_patient_access_event.assert_called_once_with(
            tenant_id="hospital123",
            user_id="doctor456",
            user_email="doctor@hospital.com",
            patient_id="patient123",
            action="View",
            ip_address="192.168.1.100",
            user_agent="Mozilla/5.0 (Test Browser)"
        )