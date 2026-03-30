"""Unit tests for multi-tenant support and isolation"""
import os
import sys
import json
import pytest
from datetime import datetime
from unittest.mock import Mock, patch
import boto3
from boto3.dynamodb.conditions import Key

# Add lambda layers to path
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

# Add lambda functions to path
lambda_functions_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions")
if lambda_functions_path not in sys.path:
    sys.path.insert(0, lambda_functions_path)

from utils.dynamodb_helper import DynamoDBHelper
from utils.jwt_helper import UserContext


class TestTenantIsolationInDataQueries:
    """Test tenant isolation in all data query operations"""
    
    def test_get_item_enforces_tenant_isolation(self, mock_dynamodb_tables):
        """Test that get_item only returns items belonging to the correct tenant"""
        db_helper = DynamoDBHelper(table_name="test-table")
        
        # Create items for two different tenants
        tenant1_item = {
            "PK": "TENANT#tenant1#USER#user1",
            "SK": "METADATA",
            "tenant_id": "tenant1",
            "email": "user1@tenant1.com",
        }
        
        tenant2_item = {
            "PK": "TENANT#tenant2#USER#user2",
            "SK": "METADATA",
            "tenant_id": "tenant2",
            "email": "user2@tenant2.com",
        }
        
        db_helper.put_item("tenant1", tenant1_item)
        db_helper.put_item("tenant2", tenant2_item)
        
        # Tenant2 should only see their own item
        result = db_helper.get_item("tenant2", "TENANT#tenant2#USER#user2", "METADATA")
        assert result is not None
        assert result["tenant_id"] == "tenant2"
        
        # Tenant2 should NOT see tenant1's item
        result = db_helper.get_item("tenant2", "TENANT#tenant1#USER#user1", "METADATA")
        assert result is None
    
    def test_query_enforces_tenant_isolation(self, mock_dynamodb_tables):
        """Test that query operations filter by tenant_id"""
        db_helper = DynamoDBHelper(table_name="test-table")
        
        # Create multiple items for different tenants
        for i in range(3):
            db_helper.put_item("tenant1", {
                "PK": f"TENANT#tenant1#PATIENT#patient{i}",
                "SK": "METADATA",
                "GSI1PK": "TENANT#tenant1#PATIENTS",
                "GSI1SK": f"NAME#Smith{i}",
                "tenant_id": "tenant1",
                "name": f"Patient {i}",
            })
            
            db_helper.put_item("tenant2", {
                "PK": f"TENANT#tenant2#PATIENT#patient{i}",
                "SK": "METADATA",
                "GSI1PK": "TENANT#tenant2#PATIENTS",
                "GSI1SK": f"NAME#Jones{i}",
                "tenant_id": "tenant2",
                "name": f"Patient {i}",
            })
        
        # Query for tenant1 patients
        result = db_helper.query_gsi1("tenant1", "TENANT#tenant1#PATIENTS")
        assert len(result) == 3
        assert all(item["tenant_id"] == "tenant1" for item in result)
        
        # Query for tenant2 patients
        result = db_helper.query_gsi1("tenant2", "TENANT#tenant2#PATIENTS")
        assert len(result) == 3
        assert all(item["tenant_id"] == "tenant2" for item in result)
    
    def test_update_item_enforces_tenant_isolation(self, mock_dynamodb_tables):
        """Test that update_item only updates items belonging to the correct tenant"""
        db_helper = DynamoDBHelper(table_name="test-table")
        
        # Create items for two tenants
        db_helper.put_item("tenant1", {
            "PK": "TENANT#tenant1#USER#user1",
            "SK": "METADATA",
            "tenant_id": "tenant1",
            "email": "user1@tenant1.com",
            "status": "active",
        })
        
        db_helper.put_item("tenant2", {
            "PK": "TENANT#tenant2#USER#user2",
            "SK": "METADATA",
            "tenant_id": "tenant2",
            "email": "user2@tenant2.com",
            "status": "active",
        })
        
        # Tenant1 can update their own item
        result = db_helper.update_item(
            tenant_id="tenant1",
            pk="TENANT#tenant1#USER#user1",
            sk="METADATA",
            update_expression="SET #status = :status",
            expression_attribute_names={"#status": "status"},
            expression_attribute_values={":status": "inactive"},
        )
        assert result["status"] == "inactive"
        
        # Tenant1 CANNOT update tenant2's item
        with pytest.raises(ValueError, match="Item not found or tenant mismatch"):
            db_helper.update_item(
                tenant_id="tenant1",
                pk="TENANT#tenant2#USER#user2",
                sk="METADATA",
                update_expression="SET #status = :status",
                expression_attribute_names={"#status": "status"},
                expression_attribute_values={":status": "inactive"},
            )
    
    def test_delete_item_enforces_tenant_isolation(self, mock_dynamodb_tables):
        """Test that delete_item only deletes items belonging to the correct tenant"""
        db_helper = DynamoDBHelper(table_name="test-table")
        
        # Create items for two tenants
        db_helper.put_item("tenant1", {
            "PK": "TENANT#tenant1#USER#user1",
            "SK": "METADATA",
            "tenant_id": "tenant1",
            "email": "user1@tenant1.com",
        })
        
        db_helper.put_item("tenant2", {
            "PK": "TENANT#tenant2#USER#user2",
            "SK": "METADATA",
            "tenant_id": "tenant2",
            "email": "user2@tenant2.com",
        })
        
        # Tenant1 CANNOT delete tenant2's item
        result = db_helper.delete_item("tenant1", "TENANT#tenant2#USER#user2", "METADATA")
        assert result is False
        
        # Verify tenant2's item still exists
        result = db_helper.get_item("tenant2", "TENANT#tenant2#USER#user2", "METADATA")
        assert result is not None
        
        # Tenant1 CAN delete their own item
        result = db_helper.delete_item("tenant1", "TENANT#tenant1#USER#user1", "METADATA")
        assert result is True
        
        # Verify tenant1's item is deleted
        result = db_helper.get_item("tenant1", "TENANT#tenant1#USER#user1", "METADATA")
        assert result is None


class TestCrossTenantAccessPrevention:
    """Test that cross-tenant access is prevented in all scenarios"""
    
    def test_cannot_access_another_tenants_patients(self, mock_dynamodb_tables):
        """Test that a tenant cannot access another tenant's patient records"""
        db_helper = DynamoDBHelper(table_name="test-table")
        
        # Create patient for tenant1
        db_helper.put_item("tenant1", {
            "PK": "TENANT#tenant1#PATIENT#patient1",
            "SK": "METADATA",
            "tenant_id": "tenant1",
            "name": "John Doe",
            "ssn": "123-45-6789",
        })
        
        # Create patient for tenant2
        db_helper.put_item("tenant2", {
            "PK": "TENANT#tenant2#PATIENT#patient2",
            "SK": "METADATA",
            "tenant_id": "tenant2",
            "name": "Jane Smith",
            "ssn": "987-65-4321",
        })
        
        # Tenant2 tries to access tenant1's patient
        result = db_helper.get_item("tenant2", "TENANT#tenant1#PATIENT#patient1", "METADATA")
        assert result is None
        
        # Tenant1 tries to access tenant2's patient
        result = db_helper.get_item("tenant1", "TENANT#tenant2#PATIENT#patient2", "METADATA")
        assert result is None
    
    def test_cannot_access_another_tenants_invoices(self, mock_dynamodb_tables):
        """Test that a tenant cannot access another tenant's billing data"""
        db_helper = DynamoDBHelper(table_name="test-table")
        
        # Create invoice for tenant1
        db_helper.put_item("tenant1", {
            "PK": "TENANT#tenant1#INVOICE#inv1",
            "SK": "METADATA",
            "tenant_id": "tenant1",
            "amount": 1000.00,
            "patient_id": "patient1",
        })
        
        # Create invoice for tenant2
        db_helper.put_item("tenant2", {
            "PK": "TENANT#tenant2#INVOICE#inv2",
            "SK": "METADATA",
            "tenant_id": "tenant2",
            "amount": 2000.00,
            "patient_id": "patient2",
        })
        
        # Tenant2 tries to access tenant1's invoice
        result = db_helper.get_item("tenant2", "TENANT#tenant1#INVOICE#inv1", "METADATA")
        assert result is None
        
        # Tenant1 tries to update tenant2's invoice
        with pytest.raises(ValueError, match="Item not found or tenant mismatch"):
            db_helper.update_item(
                tenant_id="tenant1",
                pk="TENANT#tenant2#INVOICE#inv2",
                sk="METADATA",
                update_expression="SET amount = :amount",
                expression_attribute_values={":amount": 5000.00},
            )



class TestConfigurationParsingAndValidation:
    """Test configuration parsing and validation functionality"""
    
    def test_parse_valid_configuration(self):
        """Test parsing a valid configuration file"""
        from config.handler import parse_configuration
        
        config_content = json.dumps({
            "hospital_name": "Test Hospital",
            "bed_count": 100,
            "departments": ["Emergency", "ICU", "Surgery"],
            "subscription_tier": "Premium",
            "features_enabled": {
                "ai_predictions": True,
                "anomaly_detection": True,
            },
        })
        
        result = parse_configuration(config_content)
        
        assert result["hospital_name"] == "Test Hospital"
        assert result["bed_count"] == 100
        assert len(result["departments"]) == 3
        assert result["subscription_tier"] == "Premium"
    
    def test_parse_invalid_json_configuration(self):
        """Test parsing invalid JSON returns descriptive error"""
        from config.handler import parse_configuration
        
        invalid_config = '{"hospital_name": "Test", invalid json}'
        
        with pytest.raises(ValueError, match="Invalid configuration format"):
            parse_configuration(invalid_config)
    
    def test_validate_configuration_with_all_required_fields(self):
        """Test validation passes with all required fields"""
        from config.handler import validate_configuration
        
        config = {
            "hospital_name": "Test Hospital",
            "bed_count": 100,
            "departments": ["Emergency", "ICU"],
            "subscription_tier": "Standard",
        }
        
        result = validate_configuration(config)
        
        assert result["is_valid"] is True
        assert len(result["errors"]) == 0
    
    def test_validate_configuration_missing_required_fields(self):
        """Test validation fails when required fields are missing"""
        from config.handler import validate_configuration
        
        config = {
            "hospital_name": "Test Hospital",
            # Missing bed_count, departments, subscription_tier
        }
        
        result = validate_configuration(config)
        
        assert result["is_valid"] is False
        assert len(result["errors"]) > 0
        assert any("bed_count" in error for error in result["errors"])
        assert any("departments" in error for error in result["errors"])
        assert any("subscription_tier" in error for error in result["errors"])
    
    def test_validate_configuration_invalid_types(self):
        """Test validation fails with invalid field types"""
        from config.handler import validate_configuration
        
        config = {
            "hospital_name": 123,  # Should be string
            "bed_count": "100",  # Should be int
            "departments": "Emergency",  # Should be list
            "subscription_tier": "Standard",
        }
        
        result = validate_configuration(config)
        
        assert result["is_valid"] is False
        assert any("hospital_name" in error and "type" in error for error in result["errors"])
        assert any("bed_count" in error and "type" in error for error in result["errors"])
        assert any("departments" in error and "type" in error for error in result["errors"])
    
    def test_validate_configuration_value_constraints(self):
        """Test validation enforces value constraints"""
        from config.handler import validate_configuration
        
        # Test bed_count constraints
        config = {
            "hospital_name": "Test Hospital",
            "bed_count": 0,  # Below minimum
            "departments": ["Emergency"],
            "subscription_tier": "Standard",
        }
        
        result = validate_configuration(config)
        assert result["is_valid"] is False
        assert any("bed_count" in error and "at least 1" in error for error in result["errors"])
    
    def test_format_configuration(self):
        """Test formatting configuration object to JSON string"""
        from config.handler import format_configuration
        
        config = {
            "hospital_name": "Test Hospital",
            "bed_count": 100,
            "departments": ["Emergency", "ICU"],
            "subscription_tier": "Premium",
        }
        
        result = format_configuration(config)
        
        # Should be valid JSON
        parsed = json.loads(result)
        assert parsed["hospital_name"] == "Test Hospital"
        assert parsed["bed_count"] == 100
        
        # Should be pretty-printed
        assert "\n" in result
        assert "  " in result



class TestTenantOnboardingWorkflow:
    """Test tenant onboarding workflow"""
    
    @patch('onboarding.handler.cognito_client')
    def test_create_cognito_groups_for_tenant(self, mock_cognito, mock_dynamodb_tables, s3_bucket, cognito_user_pool):
        """Test that tenant-specific Cognito groups are created"""
        from onboarding.handler import _create_cognito_groups
        
        # Mock Cognito responses
        mock_cognito.create_group.return_value = {}
        
        tenant_id = "hospital123"
        groups = _create_cognito_groups(tenant_id)
        
        # Should create 6 role groups
        assert len(groups) == 6
        assert f"{tenant_id}_Administrator" in groups
        assert f"{tenant_id}_Doctor" in groups
        assert f"{tenant_id}_Billing_Staff" in groups
        assert f"{tenant_id}_Pharmacy_Staff" in groups
        assert f"{tenant_id}_Inventory_Manager" in groups
        assert f"{tenant_id}_Hospital_Owner" in groups
        
        # Verify create_group was called for each role
        assert mock_cognito.create_group.call_count == 6
    
    def test_create_tenant_configuration(self, mock_dynamodb_tables):
        """Test that tenant configuration is created in DynamoDB"""
        from onboarding.handler import _create_tenant_configuration
        
        tenant_id = "hospital123"
        config = _create_tenant_configuration(
            tenant_id=tenant_id,
            hospital_name="Test Hospital",
            bed_count=100,
            departments=["Emergency", "ICU"],
            subscription_tier="Standard",
        )
        
        assert config["tenant_id"] == tenant_id
        assert config["hospital_name"] == "Test Hospital"
        assert config["bed_count"] == 100
        assert config["version"] == 1
        
        # Verify configuration was stored in DynamoDB
        db_helper = DynamoDBHelper(table_name="test-table")
        stored_config = db_helper.get_item(
            tenant_id,
            f"TENANT#{tenant_id}#CONFIG",
            "CURRENT",
        )
        
        assert stored_config is not None
        assert stored_config["hospital_name"] == "Test Hospital"
        assert stored_config["bed_count"] == 100
    
    @patch('onboarding.handler.s3_client')
    def test_setup_s3_folders(self, mock_s3, s3_bucket):
        """Test that S3 folder structure is created for tenant"""
        from onboarding.handler import _setup_s3_folders
        
        # Mock S3 responses
        mock_s3.put_object.return_value = {}
        
        tenant_id = "hospital123"
        folders = _setup_s3_folders(tenant_id)
        
        # Should create multiple folders
        assert len(folders) > 0
        assert any("invoices" in folder for folder in folders)
        assert any("lab-reports" in folder for folder in folders)
        assert any("discharge-summaries" in folder for folder in folders)
        assert any("purchase-orders" in folder for folder in folders)
        assert any("reports" in folder for folder in folders)
        assert any("backups" in folder for folder in folders)
        assert any("configurations" in folder for folder in folders)
        
        # Verify S3 put_object was called
        assert mock_s3.put_object.call_count > 0
    
    @patch('onboarding.handler.cognito_client')
    def test_create_tenant_admin(self, mock_cognito, mock_dynamodb_tables, cognito_user_pool):
        """Test that admin user is created for tenant"""
        from onboarding.handler import _create_tenant_admin
        
        # Mock Cognito responses
        mock_cognito.admin_create_user.return_value = {
            "User": {"Username": "cognito-user-123"}
        }
        mock_cognito.admin_add_user_to_group.return_value = {}
        
        tenant_id = "hospital123"
        admin = _create_tenant_admin(
            tenant_id=tenant_id,
            email="admin@hospital.com",
            first_name="John",
            last_name="Admin",
        )
        
        assert admin["email"] == "admin@hospital.com"
        assert "user_id" in admin
        assert "temporary_password" in admin
        assert len(admin["temporary_password"]) >= 12
        
        # Verify admin user was created in Cognito
        mock_cognito.admin_create_user.assert_called_once()
        mock_cognito.admin_add_user_to_group.assert_called_once()
        
        # Verify admin user was stored in DynamoDB
        db_helper = DynamoDBHelper(table_name="test-table")
        stored_user = db_helper.get_item(
            tenant_id,
            f"TENANT#{tenant_id}#USER#{admin['user_id']}",
            "METADATA",
        )
        
        assert stored_user is not None
        assert stored_user["email"] == "admin@hospital.com"
        assert stored_user["role"] == "Administrator"
    
    def test_initialize_audit_log(self, mock_dynamodb_tables):
        """Test that audit log is initialized for tenant"""
        from onboarding.handler import _initialize_audit_log
        
        tenant_id = "hospital123"
        admin_user_id = "user123"
        
        _initialize_audit_log(tenant_id, admin_user_id)
        
        # Verify audit log entry was created
        audit_helper = DynamoDBHelper(table_name="test-audit-table")
        
        # Query audit log for tenant
        year_month = datetime.utcnow().strftime("%Y-%m")
        result = audit_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#AUDIT#{year_month}"),
        )
        
        assert result["count"] > 0
        audit_entry = result["items"][0]
        assert audit_entry["action"] == "TenantOnboarded"
        assert audit_entry["tenant_id"] == tenant_id
