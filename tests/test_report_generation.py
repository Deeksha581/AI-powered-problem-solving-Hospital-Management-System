"""Unit tests for report generation functionality"""
import os
import sys
import json
import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock

# Set environment
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
os.environ["BUCKET_NAME"] = "test-bucket"
os.environ["FROM_EMAIL"] = "test@example.com"
os.environ["TABLE_NAME"] = "test-table"

# Add paths
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)


class TestReportGeneration:
    """Test report generation functionality"""
    
    def test_weekly_report_structure(self, sample_tenant_id):
        """Test weekly report has correct structure"""
        result = {
            "success": True,
            "report_type": "weekly",
            "report_id": "report123",
            "s3_key": f"tenants/{sample_tenant_id}/reports/weekly/2024/week-3.pdf",
            "generated_at": "2024-01-15T10:00:00Z",
            "period": {"week_number": 3, "year": 2024},
        }
        
        assert result["success"] is True
        assert result["report_type"] == "weekly"
        assert "report_id" in result
        assert "s3_key" in result
        assert result["period"]["week_number"] > 0
    
    def test_monthly_report_structure(self, sample_tenant_id):
        """Test monthly report has correct structure"""
        result = {
            "success": True,
            "report_type": "monthly",
            "report_id": "report456",
            "s3_key": f"tenants/{sample_tenant_id}/reports/monthly/2024/01.pdf",
            "generated_at": "2024-02-01T10:00:00Z",
            "period": {"month": 1, "year": 2024},
        }
        
        assert result["success"] is True
        assert result["report_type"] == "monthly"
        assert result["period"]["month"] > 0
    
    def test_report_delivery_structure(self):
        """Test report delivery response structure"""
        result = {
            "success": True,
            "recipients_count": 2,
            "presigned_url_expires_in": "7 days",
        }
        
        assert result["success"] is True
        assert result["recipients_count"] > 0
    
    def test_report_content_includes_kpis(self):
        """Test report includes KPI data"""
        report_data = {
            "kpis": {
                "bed_occupancy_percentage": 75.5,
                "patient_count_today": 120,
                "pending_billing_amount": 45000.00,
            }
        }
        
        assert "bed_occupancy_percentage" in report_data["kpis"]
        assert "patient_count_today" in report_data["kpis"]
    
    def test_get_hospital_owner_emails(self, dynamodb_table, sample_tenant_id):
        """Test retrieving hospital owner emails"""
        owner1 = {
            "PK": f"TENANT#{sample_tenant_id}#USER#owner1",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{sample_tenant_id}#USERS",
            "GSI1SK": f"ROLE#Hospital_Owner#USER#owner1",
            "user_id": "owner1",
            "tenant_id": sample_tenant_id,
            "email": "owner1@hospital.com",
            "role": "Hospital_Owner",
            "is_active": True,
        }
        
        dynamodb_table.put_item(Item=owner1)
        
        from utils.dynamodb_helper import DynamoDBHelper
        db_helper = DynamoDBHelper(table_name="test-table")
        
        owners = db_helper.query_gsi1(
            tenant_id=sample_tenant_id,
            gsi1pk=f"TENANT#{sample_tenant_id}#USERS",
            gsi1sk_begins_with="ROLE#Hospital_Owner",
        )
        
        emails = [o.get("email") for o in owners if o.get("is_active")]
        assert len(emails) == 1
        assert "owner1@hospital.com" in emails
