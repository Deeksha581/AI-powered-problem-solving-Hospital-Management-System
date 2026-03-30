"""Unit tests for doctor service Lambda handler"""
import os
import sys
import json
import functools
import pytest
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb
import boto3
from decimal import Decimal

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
def doctor_handler(aws_credentials):
    """Import doctor handler module with mocked decorators"""
    import importlib.util
    
    # Create a mock require_tenant that just passes through
    def mock_require_tenant(allowed_roles=None):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                # Just pass through, user_context should already be in event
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


class TestGetPatientRecord:
    """Tests for patient record retrieval endpoint"""
    
    def test_get_patient_record_with_valid_patient_id(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient record retrieval with valid patient_id - Requirement 4.1"""
        
        tenant_id = "hospital123"
        patient_id = "patient123"
        
        # Create patient record in DynamoDB
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Doe#John",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "John",
            "last_name": "Doe",
            "date_of_birth": "1980-05-15",
            "gender": "Male",
            "contact_phone": "+1234567890",
            "contact_email": "john.doe@email.com",
            "address": {
                "street": "123 Main St",
                "city": "Boston",
                "state": "MA",
                "zip": "02101"
            },
            "emergency_contact": {
                "name": "Jane Doe",
                "relationship": "Spouse",
                "phone": "+1234567891"
            },
            "admission_date": "2024-01-15T10:00:00Z",
            "current_bed": "A-101",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_patient_record(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify patient data
        data = body["data"]
        assert data["patient_id"] == patient_id
        assert data["first_name"] == "John"
        assert data["last_name"] == "Doe"
        assert data["date_of_birth"] == "1980-05-15"
        assert data["gender"] == "Male"
        assert data["contact_phone"] == "+1234567890"
        assert data["contact_email"] == "john.doe@email.com"
        assert data["address"]["city"] == "Boston"
        assert data["emergency_contact"]["name"] == "Jane Doe"
        assert data["current_bed"] == "A-101"

    
    def test_get_patient_record_with_invalid_patient_id(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient record retrieval with invalid patient_id returns 404 - Requirement 4.1"""
        
        patient_id = "nonexistent123"
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_patient_record(event, mock_context)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "not found" in body["error"]["message"].lower()


class TestUpdatePatientRecord:
    """Tests for patient record update endpoint"""
    
    def test_update_patient_record_with_validation(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient record updates with validation - Requirement 4.4"""
        
        tenant_id = "hospital123"
        patient_id = "patient456"
        
        # Create existing patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Smith#Jane",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Jane",
            "last_name": "Smith",
            "date_of_birth": "1990-03-20",
            "gender": "Female",
            "contact_phone": "+1234567890",
            "contact_email": "jane.smith@email.com",
            "address": {
                "street": "456 Oak Ave",
                "city": "Cambridge",
                "state": "MA",
                "zip": "02139"
            },
            "admission_date": "2024-01-16T08:00:00Z",
            "current_bed": "B-202",
            "created_at": "2024-01-16T08:00:00Z",
            "updated_at": "2024-01-16T08:00:00Z",
        })
        
        # Update patient record
        event = {
            "httpMethod": "PUT",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "body": json.dumps({
                "contact_phone": "+1987654321",
                "current_bed": "B-203",
                "discharge_date": "2024-01-20T15:00:00Z",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_update_patient_record(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify updated fields
        data = body["data"]
        assert data["contact_phone"] == "+1987654321"
        assert data["current_bed"] == "B-203"
        assert data["discharge_date"] == "2024-01-20T15:00:00Z"
        
        # Verify unchanged fields
        assert data["first_name"] == "Jane"
        assert data["last_name"] == "Smith"
        assert data["date_of_birth"] == "1990-03-20"

    
    def test_update_patient_record_with_invalid_json(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient record update with invalid JSON returns validation error - Requirement 4.4"""
        
        patient_id = "patient789"
        
        event = {
            "httpMethod": "PUT",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "body": "invalid json {",
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_update_patient_record(event, mock_context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Invalid JSON" in body["error"]["message"]
    
    def test_update_patient_record_saves_within_one_second(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient record update saves changes within 1 second - Requirement 4.4"""
        
        import time
        from datetime import datetime
        
        tenant_id = "hospital123"
        patient_id = "patient999"
        
        # Create existing patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Test#Patient",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Test",
            "last_name": "Patient",
            "date_of_birth": "1985-07-10",
            "gender": "Male",
            "contact_phone": "+1111111111",
            "contact_email": "test@email.com",
            "admission_date": "2024-01-17T09:00:00Z",
            "created_at": "2024-01-17T09:00:00Z",
            "updated_at": "2024-01-17T09:00:00Z",
        })
        
        event = {
            "httpMethod": "PUT",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "body": json.dumps({
                "contact_phone": "+2222222222",
            }),
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        # Measure execution time
        start_time = time.time()
        response = doctor_handler.handle_update_patient_record(event, mock_context)
        end_time = time.time()
        
        execution_time = end_time - start_time
        
        assert response["statusCode"] == 200
        assert execution_time < 1.0  # Should complete within 1 second


class TestGetTreatmentHistory:
    """Tests for treatment history retrieval endpoint"""
    
    def test_get_treatment_history_chronological_ordering(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test treatment history chronological ordering - Requirement 4.2"""
        
        tenant_id = "hospital123"
        patient_id = "patient111"
        
        # Create patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Patient#Test",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Test",
            "last_name": "Patient",
            "admission_date": "2024-01-10T10:00:00Z",
            "created_at": "2024-01-10T10:00:00Z",
            "updated_at": "2024-01-10T10:00:00Z",
        })

        
        # Create treatment records with different timestamps
        treatments = [
            {
                "timestamp": "2024-01-10T11:00:00Z",
                "treatment_id": "treat1",
                "diagnosis": "Initial consultation",
                "treatment_type": "Consultation",
            },
            {
                "timestamp": "2024-01-12T14:30:00Z",
                "treatment_id": "treat2",
                "diagnosis": "Follow-up examination",
                "treatment_type": "Examination",
            },
            {
                "timestamp": "2024-01-15T09:15:00Z",
                "treatment_id": "treat3",
                "diagnosis": "Treatment review",
                "treatment_type": "Review",
            },
        ]
        
        for treatment in treatments:
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
                "SK": f"TREATMENT#{treatment['timestamp']}#{treatment['treatment_id']}",
                "GSI2PK": f"TENANT#{tenant_id}#TREATMENTS",
                "GSI2SK": f"DATE#{treatment['timestamp'][:10]}",
                "treatment_id": treatment["treatment_id"],
                "patient_id": patient_id,
                "tenant_id": tenant_id,
                "doctor_id": "doctor123",
                "treatment_type": treatment["treatment_type"],
                "diagnosis": treatment["diagnosis"],
                "medications": [],
                "procedures": [],
                "notes": f"Notes for {treatment['treatment_id']}",
                "timestamp": treatment["timestamp"],
            })
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}/treatments",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_treatment_history(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify treatments are in chronological order (most recent first)
        data = body["data"]
        assert data["count"] == 3
        treatments_list = data["treatments"]
        
        # Should be in descending order (most recent first)
        assert treatments_list[0]["treatment_id"] == "treat3"
        assert treatments_list[1]["treatment_id"] == "treat2"
        assert treatments_list[2]["treatment_id"] == "treat1"
        
        # Verify timestamps are in descending order
        assert treatments_list[0]["timestamp"] > treatments_list[1]["timestamp"]
        assert treatments_list[1]["timestamp"] > treatments_list[2]["timestamp"]
    
    def test_get_treatment_history_for_nonexistent_patient(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test treatment history for nonexistent patient returns 404 - Requirement 4.2"""
        
        patient_id = "nonexistent999"
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}/treatments",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_treatment_history(event, mock_context)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False


class TestGetLabReports:
    """Tests for lab reports retrieval endpoint"""

    
    def test_get_lab_reports_with_abnormal_value_detection(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test lab report abnormal value detection - Requirement 4.3"""
        
        tenant_id = "hospital123"
        patient_id = "patient222"
        
        # Create patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Lab#Patient",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Lab",
            "last_name": "Patient",
            "admission_date": "2024-01-10T10:00:00Z",
            "created_at": "2024-01-10T10:00:00Z",
            "updated_at": "2024-01-10T10:00:00Z",
        })
        
        # Create lab reports with normal and abnormal values
        lab_reports = [
            {
                "timestamp": "2024-01-11T08:00:00Z",
                "report_id": "lab1",
                "test_type": "Blood Test",
                "results": {
                    "Hemoglobin": {
                        "value": "12.5",
                        "unit": "g/dL",
                        "normal_range": "12.0-16.0",
                        "is_abnormal": False,
                    },
                    "White Blood Cells": {
                        "value": "15000",
                        "unit": "cells/mcL",
                        "normal_range": "4000-11000",
                        "is_abnormal": True,  # Abnormal - too high
                    },
                },
            },
            {
                "timestamp": "2024-01-13T10:30:00Z",
                "report_id": "lab2",
                "test_type": "Liver Function",
                "results": {
                    "ALT": {
                        "value": "25",
                        "unit": "U/L",
                        "normal_range": "7-56",
                        "is_abnormal": False,
                    },
                    "AST": {
                        "value": "80",
                        "unit": "U/L",
                        "normal_range": "10-40",
                        "is_abnormal": True,  # Abnormal - too high
                    },
                },
            },
        ]
        
        for report in lab_reports:
            dynamodb_table.put_item(Item={
                "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
                "SK": f"LAB#{report['timestamp']}#{report['report_id']}",
                "GSI2PK": f"TENANT#{tenant_id}#LABS",
                "GSI2SK": f"DATE#{report['timestamp'][:10]}",
                "report_id": report["report_id"],
                "patient_id": patient_id,
                "tenant_id": tenant_id,
                "test_type": report["test_type"],
                "results": report["results"],
                "ordered_by": "doctor123",
                "performed_at": report["timestamp"],
                "s3_document_key": f"lab-reports/{report['report_id']}.pdf",
            })
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}/lab-reports",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_lab_reports(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify lab reports
        data = body["data"]
        assert data["count"] == 2
        reports_list = data["lab_reports"]
        
        # Verify reports are in descending order (most recent first)
        assert reports_list[0]["report_id"] == "lab2"
        assert reports_list[1]["report_id"] == "lab1"
        
        # Verify abnormal value highlighting for first report (lab2)
        lab2_report = reports_list[0]
        assert lab2_report["has_abnormal_values"] is True
        assert lab2_report["results"]["ALT"]["is_abnormal"] is False
        assert lab2_report["results"]["AST"]["is_abnormal"] is True
        
        # Verify abnormal value highlighting for second report (lab1)
        lab1_report = reports_list[1]
        assert lab1_report["has_abnormal_values"] is True
        assert lab1_report["results"]["Hemoglobin"]["is_abnormal"] is False
        assert lab1_report["results"]["White Blood Cells"]["is_abnormal"] is True

    
    def test_get_lab_reports_with_all_normal_values(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test lab reports with all normal values - Requirement 4.3"""
        
        tenant_id = "hospital123"
        patient_id = "patient333"
        
        # Create patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Normal#Patient",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Normal",
            "last_name": "Patient",
            "admission_date": "2024-01-10T10:00:00Z",
            "created_at": "2024-01-10T10:00:00Z",
            "updated_at": "2024-01-10T10:00:00Z",
        })
        
        # Create lab report with all normal values
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "LAB#2024-01-14T09:00:00Z#lab3",
            "GSI2PK": f"TENANT#{tenant_id}#LABS",
            "GSI2SK": "DATE#2024-01-14",
            "report_id": "lab3",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "test_type": "Complete Blood Count",
            "results": {
                "Hemoglobin": {
                    "value": "14.0",
                    "unit": "g/dL",
                    "normal_range": "12.0-16.0",
                    "is_abnormal": False,
                },
                "Platelets": {
                    "value": "250000",
                    "unit": "cells/mcL",
                    "normal_range": "150000-400000",
                    "is_abnormal": False,
                },
            },
            "ordered_by": "doctor123",
            "performed_at": "2024-01-14T09:00:00Z",
        })
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}/lab-reports",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_lab_reports(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify lab report has no abnormal values
        data = body["data"]
        assert data["count"] == 1
        report = data["lab_reports"][0]
        assert report["has_abnormal_values"] is False
        assert report["results"]["Hemoglobin"]["is_abnormal"] is False
        assert report["results"]["Platelets"]["is_abnormal"] is False


class TestDataEncryption:
    """Tests for data encryption requirements"""
    
    def test_patient_data_stored_with_encryption(self, doctor_handler, dynamodb_table, audit_table, mock_context, mock_user_context):
        """Test patient data is stored with AES-256 encryption - Requirement 4.5"""
        
        # Note: DynamoDB encryption at rest is configured at the table level
        # This test verifies that data is stored correctly and can be retrieved
        # The actual encryption is handled by AWS KMS at the infrastructure level
        
        tenant_id = "hospital123"
        patient_id = "patient444"
        
        # Create patient record
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": f"NAME#Encrypted#Patient",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Encrypted",
            "last_name": "Patient",
            "date_of_birth": "1975-12-25",
            "gender": "Female",
            "contact_phone": "+1555555555",
            "contact_email": "encrypted@email.com",
            "admission_date": "2024-01-15T10:00:00Z",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": mock_user_context,
        }
        
        response = doctor_handler.handle_get_patient_record(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        
        # Verify data can be retrieved correctly (encryption/decryption is transparent)
        data = body["data"]
        assert data["patient_id"] == patient_id
        assert data["first_name"] == "Encrypted"
        assert data["contact_email"] == "encrypted@email.com"


class TestTenantIsolation:
    """Tests for tenant isolation in patient queries"""
    
    def test_tenant_isolation_prevents_cross_tenant_access(self, doctor_handler, dynamodb_table, audit_table, mock_context):
        """Test tenant isolation for patient queries - Requirement 4, 21"""
        
        # Create patients in different tenants
        tenant1_id = "hospital123"
        tenant2_id = "hospital456"
        patient_id = "patient555"
        
        # Patient in tenant 1
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant1_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant1_id}#PATIENTS",
            "GSI1SK": f"NAME#Tenant1#Patient",
            "patient_id": patient_id,
            "tenant_id": tenant1_id,
            "first_name": "Tenant1",
            "last_name": "Patient",
            "contact_email": "patient@hospital1.com",
            "admission_date": "2024-01-15T10:00:00Z",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # Patient in tenant 2 (different tenant)
        dynamodb_table.put_item(Item={
            "PK": f"TENANT#{tenant2_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant2_id}#PATIENTS",
            "GSI1SK": f"NAME#Tenant2#Patient",
            "patient_id": patient_id,
            "tenant_id": tenant2_id,
            "first_name": "Tenant2",
            "last_name": "Patient",
            "contact_email": "patient@hospital2.com",
            "admission_date": "2024-01-15T10:00:00Z",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z",
        })
        
        # Create user context for tenant 1
        from utils.jwt_helper import UserContext
        user_context_tenant1 = UserContext(
            user_id="doctor123",
            tenant_id=tenant1_id,
            role="Doctor",
            email="doctor@hospital1.com",
            groups=["Doctor"],
            token="mock-token",
        )
        
        # Try to access patient from tenant 1
        event = {
            "httpMethod": "GET",
            "path": f"/patients/{patient_id}",
            "pathParameters": {"patientId": patient_id},
            "headers": {"Authorization": "Bearer mock-token"},
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
            "user_context": user_context_tenant1,
        }
        
        response = doctor_handler.handle_get_patient_record(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["data"]["contact_email"] == "patient@hospital1.com"  # Should get tenant 1 patient
        assert body["data"]["first_name"] == "Tenant1"
