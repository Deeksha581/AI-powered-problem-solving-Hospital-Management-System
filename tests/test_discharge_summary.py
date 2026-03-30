"""Unit tests for discharge summary generation functionality"""
import os
import sys
import json
import functools
import pytest
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_s3
import boto3
from decimal import Decimal
from datetime import datetime

# Set environment variables before importing handler
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["BUCKET_NAME"] = "test-bucket"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add doctor function to path
doctor_function_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "doctor")
if doctor_function_path not in sys.path:
    sys.path.insert(0, doctor_function_path)


@pytest.fixture
def mock_context():
    """Mock Lambda context"""
    context = Mock()
    context.request_id = "test-request-id"
    return context


@pytest.fixture
def mock_user_context():
    """Mock user context for authenticated requests"""
    from utils.jwt_helper import UserContext
    return UserContext(
        user_id="doctor123",
        tenant_id="hospital123",
        role="Doctor",
        email="doctor@hospital.com",
        groups=["Doctor"],
        token="mock-token",
    )


@pytest.fixture
def s3_bucket():
    """Create mock S3 bucket"""
    with mock_s3():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="test-bucket")
        yield s3


@pytest.fixture
def doctor_handler(aws_credentials):
    """Import doctor handler module with mocked decorators"""
    import importlib.util
    
    # Create a mock require_tenant that just passes through
    def mock_require_tenant(allowed_roles=None):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                return func(event, context)
            return wrapper
        return decorator
    
    # Create a mock audit_log that just passes through
    def mock_audit_log(action, resource_type):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                return func(event, context)
            return wrapper
        return decorator
    
    # Now import doctor handler with patched decorators
    doctor_handler_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "doctor", "handler.py")
    
    # Patch everything during module load
    with patch("utils.decorators.require_tenant", mock_require_tenant), \
         patch("utils.decorators.audit_log", mock_audit_log):
        
        spec = importlib.util.spec_from_file_location("doctor_handler_module", doctor_handler_path)
        doctor_handler_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(doctor_handler_module)
    
    yield doctor_handler_module


class TestGenerateDischargeSummary:
    """Tests for discharge summary generation endpoint"""
    
    def test_generate_discharge_summary_with_complete_data(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test discharge summary generation with complete patient data - Requirement 5.1, 5.2"""
        
        tenant_id = "hospital123"
        patient_id = "patient123"
        
        # Create patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "John",
            "last_name": "Doe",
            "date_of_birth": "1980-05-15",
            "gender": "Male",
            "admission_date": "2024-01-15T10:00:00Z",
        })
        
        # Create treatment records
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "TREATMENT#2024-01-16T10:00:00Z#treat1",
            "treatment_id": "treat1",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "doctor_id": "doctor123",
            "treatment_type": "Surgery",
            "diagnosis": "Appendicitis",
            "medications": [
                {"name": "Amoxicillin", "dosage": "500mg", "frequency": "3x daily"}
            ],
            "procedures": ["Appendectomy"],
            "notes": "Successful surgery",
            "timestamp": "2024-01-16T10:00:00Z",
        })
        
        # Create lab report
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "LAB#2024-01-15T14:00:00Z#lab1",
            "report_id": "lab1",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "test_type": "Blood Test",
            "results": {
                "WBC": {"value": "12000", "unit": "cells/mcL", "is_abnormal": True}
            },
            "performed_at": "2024-01-15T14:00:00Z",
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/patients/{patient_id}/discharge-summary",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_generate_discharge_summary(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify response data
        data = body["data"]
        assert "summary_id" in data
        assert data["patient_id"] == patient_id
        assert data["status"] == "draft"
        assert "ai_generated_content" in data
        assert "DISCHARGE SUMMARY" in data["ai_generated_content"]
        
        # Verify AI disclaimer is present (Requirement 5.5, 27.3)
        assert "ai_disclaimer" in data
        disclaimer = data["ai_disclaimer"]
        assert "AI" in disclaimer["message"]
        assert disclaimer["requires_acknowledgment"] is True
        assert disclaimer["requires_human_approval"] is True
    
    def test_generate_discharge_summary_with_incomplete_data(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test discharge summary generation with incomplete patient data - Requirement 5"""
        
        tenant_id = "hospital123"
        patient_id = "patient456"
        
        # Create patient record with minimal data
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Jane",
            "last_name": "Smith",
            "date_of_birth": "1990-03-20",
            "gender": "Female",
            "admission_date": "2024-01-18T08:00:00Z",
        })
        
        # No treatment or lab records
        
        # Mock Bedrock response with fallback template
        with patch.object(doctor_handler, "bedrock_runtime") as mock_bedrock:
            mock_bedrock.invoke_model.side_effect = Exception("Bedrock unavailable")
            
            event = {
                "httpMethod": "POST",
                "path": f"/patients/{patient_id}/discharge-summary",
                "pathParameters": {"patientId": patient_id},
                "headers": {"Authorization": "Bearer mock-token"},
                "requestContext": {
                    "identity": {"sourceIp": "192.168.1.1"}
                },
                "user_context": mock_user_context,
            }
            
            response = doctor_handler.handle_generate_discharge_summary(event, mock_context)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["success"] is True
            
            # Should still generate a summary using fallback template
            data = body["data"]
            assert "summary_id" in data
            assert data["patient_id"] == patient_id
            assert "ai_generated_content" in data
            assert "DISCHARGE SUMMARY" in data["ai_generated_content"]
            assert "Jane Smith" in data["ai_generated_content"]
    
    def test_generate_discharge_summary_completes_within_10_seconds(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test discharge summary generation completes within 10 seconds - Requirement 5.3"""
        
        import time
        
        tenant_id = "hospital123"
        patient_id = "patient789"
        
        # Create patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Test",
            "last_name": "Patient",
            "date_of_birth": "1985-07-10",
            "gender": "Male",
            "admission_date": "2024-01-19T09:00:00Z",
        })
        
        # Mock Bedrock response
        with patch.object(doctor_handler, "bedrock_runtime") as mock_bedrock:
            mock_bedrock.invoke_model.return_value = {
                "body": MagicMock(read=lambda: json.dumps({
                    "content": [{"text": "Test discharge summary"}]
                }).encode())
            }
            
            event = {
                "httpMethod": "POST",
                "path": f"/patients/{patient_id}/discharge-summary",
                "pathParameters": {"patientId": patient_id},
                "headers": {"Authorization": "Bearer mock-token"},
                "requestContext": {
                    "identity": {"sourceIp": "192.168.1.1"}
                },
                "user_context": mock_user_context,
            }
            
            start_time = time.time()
            response = doctor_handler.handle_generate_discharge_summary(event, mock_context)
            end_time = time.time()
            
            execution_time = end_time - start_time
            
            assert response["statusCode"] == 200
            assert execution_time < 10.0  # Should complete within 10 seconds
            
            body = json.loads(response["body"])
            data = body["data"]
            assert data["generation_time_seconds"] < 10.0


class TestEditDischargeSummary:
    """Tests for discharge summary editing endpoint"""
    
    def test_edit_discharge_summary_workflow(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test editing AI-generated discharge summary - Requirement 5.4"""
        
        tenant_id = "hospital123"
        patient_id = "patient111"
        summary_id = "summary111"
        timestamp = "2024-01-20T10:00:00Z"
        
        # Create discharge summary record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": f"DISCHARGE_SUMMARY#{timestamp}#{summary_id}",
            "summary_id": summary_id,
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "generated_by": "doctor123",
            "ai_generated_content": "Original AI-generated summary content",
            "edited_content": None,
            "status": "draft",
            "ai_disclaimer_acknowledged": False,
            "created_at": timestamp,
            "updated_at": timestamp,
        })
        
        # Edit the summary
        edited_content = "Edited discharge summary with doctor's modifications"
        
        event = {
            "httpMethod": "PUT",
            "path": f"/patients/{patient_id}/discharge-summary/{summary_id}",
            "pathParameters": {
                "patientId": patient_id,
                "summaryId": summary_id,
            },
            "body": json.dumps({
                "edited_content": edited_content,
                "ai_disclaimer_acknowledged": True,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_edit_discharge_summary(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify edited content
        data = body["data"]
        assert data["summary_id"] == summary_id
        assert data["edited_content"] == edited_content
        assert data["ai_disclaimer_acknowledged"] is True
        assert data["ai_generated_content"] == "Original AI-generated summary content"
    
    def test_edit_discharge_summary_requires_content(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test editing discharge summary requires edited_content - Requirement 5.4"""
        
        patient_id = "patient222"
        summary_id = "summary222"
        
        event = {
            "httpMethod": "PUT",
            "path": f"/patients/{patient_id}/discharge-summary/{summary_id}",
            "pathParameters": {
                "patientId": patient_id,
                "summaryId": summary_id,
            },
            "body": json.dumps({
                "ai_disclaimer_acknowledged": True,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_edit_discharge_summary(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "edited_content is required" in body["error"]["message"]


class TestApproveDischargeSummary:
    """Tests for discharge summary approval endpoint"""
    
    def test_approve_discharge_summary_workflow(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test approval workflow for discharge summary - Requirement 5.4, 27.4"""
        
        tenant_id = "hospital123"
        patient_id = "patient333"
        summary_id = "summary333"
        timestamp = "2024-01-20T11:00:00Z"
        
        # Create discharge summary record with edited content
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": f"DISCHARGE_SUMMARY#{timestamp}#{summary_id}",
            "summary_id": summary_id,
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "generated_by": "doctor123",
            "ai_generated_content": "Original AI content",
            "edited_content": "Edited and reviewed content",
            "status": "draft",
            "ai_disclaimer_acknowledged": True,
            "created_at": timestamp,
            "updated_at": timestamp,
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/patients/{patient_id}/discharge-summary/{summary_id}/approve",
            "pathParameters": {
                "patientId": patient_id,
                "summaryId": summary_id,
            },
            "body": json.dumps({
                "ai_recommendation_rating": 4,
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_approve_discharge_summary(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify approval data
        data = body["data"]
        assert data["summary_id"] == summary_id
        assert data["status"] == "approved"
        assert data["final_content"] == "Edited and reviewed content"
        assert "s3_document_key" in data
        assert data["approved_by"] == "doctor123"
        assert data["ai_recommendation_logged"] is True
        
        # Verify audit log entry was created (Requirement 27.5)
        from boto3.dynamodb.conditions import Key
        audit_result = audit_table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(f"TENANT#{tenant_id}#AUDIT") & Key("GSI2SK").begins_with("ACTION#AI_RECOMMENDATION_APPROVED")
        )
        audit_entries = audit_result.get("Items", [])
        assert len(audit_entries) > 0
        
        # Find the AI recommendation approval entry
        approval_entry = next(
            (e for e in audit_entries if e.get("action") == "AI_RECOMMENDATION_APPROVED"),
            None
        )
        assert approval_entry is not None
        assert approval_entry["resource_type"] == "DischargeSummary"
        assert approval_entry["resource_id"] == summary_id
    
    def test_approve_discharge_summary_stores_in_s3(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test approved summary is stored in S3 with encryption - Requirement 5.6"""
        
        tenant_id = "hospital123"
        patient_id = "patient444"
        summary_id = "summary444"
        timestamp = "2024-01-20T12:00:00Z"
        
        # Create discharge summary record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": f"DISCHARGE_SUMMARY#{timestamp}#{summary_id}",
            "summary_id": summary_id,
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "generated_by": "doctor123",
            "ai_generated_content": "Final approved content for S3 storage",
            "edited_content": None,
            "status": "draft",
            "ai_disclaimer_acknowledged": True,
            "created_at": timestamp,
            "updated_at": timestamp,
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/patients/{patient_id}/discharge-summary/{summary_id}/approve",
            "pathParameters": {
                "patientId": patient_id,
                "summaryId": summary_id,
            },
            "body": json.dumps({}),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_approve_discharge_summary(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        data = body["data"]
        
        # Verify S3 storage
        s3_key = data["s3_document_key"]
        assert "discharge-summaries" in s3_key
        assert patient_id in s3_key
        assert summary_id in s3_key
        
        # Verify file exists in S3
        full_s3_key = f"tenants/{tenant_id}/{s3_key}"
        s3_object = s3_bucket.get_object(Bucket="test-bucket", Key=full_s3_key)
        content = s3_object["Body"].read().decode("utf-8")
        assert content == "Final approved content for S3 storage"
        
        # Verify encryption is enabled (ServerSideEncryption)
        assert s3_object.get("ServerSideEncryption") == "aws:kms"
    
    def test_approve_discharge_summary_requires_disclaimer_acknowledgment(
        self, doctor_handler, dynamodb_table, audit_table, s3_bucket, mock_context, mock_user_context
    ):
        """Test approval requires AI disclaimer acknowledgment - Requirement 27.2"""
        
        tenant_id = "hospital123"
        patient_id = "patient555"
        summary_id = "summary555"
        timestamp = "2024-01-20T13:00:00Z"
        
        # Create discharge summary without disclaimer acknowledgment
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": f"DISCHARGE_SUMMARY#{timestamp}#{summary_id}",
            "summary_id": summary_id,
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "generated_by": "doctor123",
            "ai_generated_content": "Content without acknowledgment",
            "status": "draft",
            "ai_disclaimer_acknowledged": False,  # Not acknowledged
            "created_at": timestamp,
            "updated_at": timestamp,
        })
        
        event = {
            "httpMethod": "POST",
            "path": f"/patients/{patient_id}/discharge-summary/{summary_id}/approve",
            "pathParameters": {
                "patientId": patient_id,
                "summaryId": summary_id,
            },
            "body": json.dumps({}),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_approve_discharge_summary(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "disclaimer must be acknowledged" in body["error"]["message"].lower()
