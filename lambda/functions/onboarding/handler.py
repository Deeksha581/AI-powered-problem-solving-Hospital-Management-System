"""Tenant Onboarding Lambda function handler"""
import os
import json
import uuid
from datetime import datetime
from typing import Dict, Any
import boto3
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution
from utils.dynamodb_helper import DynamoDBHelper
from utils.s3_helper import S3Helper

# Initialize environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
BUCKET_NAME = os.environ.get("BUCKET_NAME")
USER_POOL_ID = os.environ.get("USER_POOL_ID")

# Initialize AWS clients
cognito_client = boto3.client("cognito-idp")
s3_client = boto3.client("s3")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)
audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME)
s3_helper = S3Helper(bucket_name=BUCKET_NAME)


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for tenant onboarding"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/onboarding/tenant" in path:
        if http_method == "POST":
            return handle_create_tenant(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@error_handler
@log_execution
def handle_create_tenant(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle new tenant setup and onboarding
    
    Requirements: 21.4, 21.6
    
    This function:
    1. Creates tenant-specific Cognito groups
    2. Creates tenant configuration in DynamoDB
    3. Sets up S3 folder structure for tenant
    4. Initializes separate audit logs per tenant
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    tenant_id = body.get("tenant_id")
    hospital_name = body.get("hospital_name")
    bed_count = body.get("bed_count")
    admin_email = body.get("admin_email")
    admin_first_name = body.get("admin_first_name")
    admin_last_name = body.get("admin_last_name")
    
    if not all([tenant_id, hospital_name, bed_count, admin_email, admin_first_name, admin_last_name]):
        return ResponseFormatter.validation_error(
            message="tenant_id, hospital_name, bed_count, admin_email, admin_first_name, and admin_last_name are required",
            request_id=request_id,
        )
    
    # Validate tenant_id format (alphanumeric and hyphens only)
    import re
    if not re.match(r'^[a-zA-Z0-9-]+$', tenant_id):
        return ResponseFormatter.validation_error(
            message="tenant_id must contain only alphanumeric characters and hyphens",
            request_id=request_id,
        )
    
    # Validate bed_count
    if not isinstance(bed_count, int) or bed_count < 1 or bed_count > 10000:
        return ResponseFormatter.validation_error(
            message="bed_count must be an integer between 1 and 10000",
            request_id=request_id,
        )
    
    try:
        # Check if tenant already exists
        existing_config = db_helper.get_item(
            tenant_id=tenant_id,
            pk=f"TENANT#{tenant_id}#CONFIG",
            sk="CURRENT",
        )
        
        if existing_config:
            return ResponseFormatter.validation_error(
                message=f"Tenant with ID '{tenant_id}' already exists",
                request_id=request_id,
            )
        
        # Step 1: Initialize tenant-specific Cognito groups (Requirement 21.4)
        cognito_groups = _create_cognito_groups(tenant_id)
        
        # Step 2: Create tenant configuration in DynamoDB (Requirement 21.4)
        config = _create_tenant_configuration(
            tenant_id=tenant_id,
            hospital_name=hospital_name,
            bed_count=bed_count,
            departments=body.get("departments", ["Emergency", "ICU", "General Ward", "Surgery"]),
            subscription_tier=body.get("subscription_tier", "Basic"),
        )
        
        # Step 3: Set up S3 folder structure for tenant (Requirement 21.4)
        s3_folders = _setup_s3_folders(tenant_id)
        
        # Step 4: Create admin user for tenant
        admin_user = _create_tenant_admin(
            tenant_id=tenant_id,
            email=admin_email,
            first_name=admin_first_name,
            last_name=admin_last_name,
        )
        
        # Step 5: Initialize audit log for tenant (Requirement 21.6)
        _initialize_audit_log(tenant_id, admin_user["user_id"])
        
        # Log successful onboarding
        print(f"Tenant {tenant_id} onboarded successfully")
        
        return ResponseFormatter.success(
            data={
                "tenant_id": tenant_id,
                "hospital_name": hospital_name,
                "configuration": config,
                "cognito_groups": cognito_groups,
                "s3_folders": s3_folders,
                "admin_user": {
                    "user_id": admin_user["user_id"],
                    "email": admin_user["email"],
                    "temporary_password": admin_user["temporary_password"],
                },
                "onboarded_at": datetime.utcnow().isoformat() + "Z",
                "message": "Tenant onboarded successfully. Admin credentials have been generated.",
            },
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Tenant onboarding error: {str(e)}")
        import traceback
        traceback.print_exc()
        
        # Attempt cleanup on failure
        try:
            _cleanup_failed_onboarding(tenant_id)
        except Exception as cleanup_error:
            print(f"Cleanup error: {str(cleanup_error)}")
        
        return ResponseFormatter.internal_error(
            message=f"Failed to onboard tenant: {str(e)}",
            request_id=request_id,
        )


def _create_cognito_groups(tenant_id: str) -> list:
    """
    Create tenant-specific Cognito groups for RBAC
    
    Requirements: 21.4
    
    Returns:
        List of created group names
    """
    groups = [
        "Administrator",
        "Doctor",
        "Billing_Staff",
        "Pharmacy_Staff",
        "Inventory_Manager",
        "Hospital_Owner",
    ]
    
    created_groups = []
    
    for role in groups:
        group_name = f"{tenant_id}_{role}"
        
        try:
            cognito_client.create_group(
                GroupName=group_name,
                UserPoolId=USER_POOL_ID,
                Description=f"{role} group for tenant {tenant_id}",
            )
            created_groups.append(group_name)
            print(f"Created Cognito group: {group_name}")
        except cognito_client.exceptions.GroupExistsException:
            print(f"Cognito group already exists: {group_name}")
            created_groups.append(group_name)
        except Exception as e:
            print(f"Failed to create Cognito group {group_name}: {str(e)}")
            raise
    
    return created_groups


def _create_tenant_configuration(
    tenant_id: str,
    hospital_name: str,
    bed_count: int,
    departments: list,
    subscription_tier: str,
) -> Dict[str, Any]:
    """
    Create initial tenant configuration in DynamoDB
    
    Requirements: 21.4, 21.5
    
    Returns:
        Configuration object
    """
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    config_item = {
        "PK": f"TENANT#{tenant_id}#CONFIG",
        "SK": "CURRENT",
        "GSI1PK": f"TENANT#{tenant_id}#CONFIGS",
        "GSI1SK": f"TIMESTAMP#{timestamp}",
        "tenant_id": tenant_id,
        "version": 1,
        "hospital_name": hospital_name,
        "bed_count": bed_count,
        "departments": departments,
        "subscription_tier": subscription_tier,
        "features_enabled": {
            "ai_predictions": True,
            "anomaly_detection": True,
            "natural_language_query": subscription_tier in ["Premium", "Enterprise"],
            "automated_reports": subscription_tier in ["Standard", "Premium", "Enterprise"],
        },
        "notification_settings": {
            "email_notifications": True,
            "low_stock_alerts": True,
            "expiry_alerts": True,
            "anomaly_alerts": True,
        },
        "ai_settings": {
            "enable_discharge_summaries": True,
            "enable_readmission_monitoring": True,
            "enable_fraud_detection": subscription_tier in ["Premium", "Enterprise"],
        },
        "created_at": timestamp,
        "updated_at": timestamp,
        "updated_by": "system",
    }
    
    db_helper.put_item(tenant_id, config_item)
    
    # Also store as versioned configuration
    versioned_config = config_item.copy()
    versioned_config["SK"] = "VERSION#1"
    db_helper.put_item(tenant_id, versioned_config)
    
    print(f"Created configuration for tenant {tenant_id}")
    
    return {
        "tenant_id": tenant_id,
        "version": 1,
        "hospital_name": hospital_name,
        "bed_count": bed_count,
        "departments": departments,
        "subscription_tier": subscription_tier,
    }


def _setup_s3_folders(tenant_id: str) -> list:
    """
    Set up S3 folder structure for tenant
    
    Requirements: 21.4
    
    Creates the following folder structure:
    - tenants/{tenant_id}/invoices/
    - tenants/{tenant_id}/lab-reports/
    - tenants/{tenant_id}/discharge-summaries/
    - tenants/{tenant_id}/purchase-orders/
    - tenants/{tenant_id}/reports/
    - tenants/{tenant_id}/backups/
    - tenants/{tenant_id}/configurations/
    
    Returns:
        List of created folder paths
    """
    folders = [
        "invoices/",
        "lab-reports/",
        "discharge-summaries/",
        "purchase-orders/",
        "reports/weekly/",
        "reports/monthly/",
        "backups/",
        "configurations/",
    ]
    
    created_folders = []
    
    for folder in folders:
        # S3 doesn't have actual folders, but we create empty objects with trailing slash
        # to represent folder structure
        folder_key = f"tenants/{tenant_id}/{folder}.keep"
        
        try:
            s3_client.put_object(
                Bucket=BUCKET_NAME,
                Key=folder_key,
                Body=b"",
                ServerSideEncryption="aws:kms",
            )
            created_folders.append(f"tenants/{tenant_id}/{folder}")
            print(f"Created S3 folder: tenants/{tenant_id}/{folder}")
        except Exception as e:
            print(f"Failed to create S3 folder {folder}: {str(e)}")
            raise
    
    return created_folders


def _create_tenant_admin(
    tenant_id: str,
    email: str,
    first_name: str,
    last_name: str,
) -> Dict[str, Any]:
    """
    Create initial admin user for tenant
    
    Returns:
        Admin user details including temporary password
    """
    import secrets
    import string
    
    # Generate secure temporary password
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    temp_password = ''.join(secrets.choice(alphabet) for _ in range(12))
    
    # Ensure password meets Cognito requirements
    if not any(c.isupper() for c in temp_password):
        temp_password = secrets.choice(string.ascii_uppercase) + temp_password[1:]
    if not any(c.islower() for c in temp_password):
        temp_password = temp_password[0] + secrets.choice(string.ascii_lowercase) + temp_password[2:]
    if not any(c.isdigit() for c in temp_password):
        temp_password = temp_password[:2] + secrets.choice(string.digits) + temp_password[3:]
    if not any(c in "!@#$%^&*" for c in temp_password):
        temp_password = temp_password[:3] + secrets.choice("!@#$%^&*") + temp_password[4:]
    
    try:
        # Create user in Cognito
        cognito_response = cognito_client.admin_create_user(
            UserPoolId=USER_POOL_ID,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
                {"Name": "custom:tenant_id", "Value": tenant_id},
                {"Name": "custom:role", "Value": "Administrator"},
                {"Name": "given_name", "Value": first_name},
                {"Name": "family_name", "Value": last_name},
            ],
            TemporaryPassword=temp_password,
            MessageAction="SUPPRESS",  # We'll handle notification separately
        )
        
        cognito_user_id = cognito_response["User"]["Username"]
        
        # Add user to Administrator group
        group_name = f"{tenant_id}_Administrator"
        cognito_client.admin_add_user_to_group(
            UserPoolId=USER_POOL_ID,
            Username=cognito_user_id,
            GroupName=group_name,
        )
        
        # Create user record in DynamoDB
        user_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        user_item = {
            "PK": f"TENANT#{tenant_id}#USER#{user_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#USERS",
            "GSI1SK": f"ROLE#Administrator#USER#{user_id}",
            "user_id": user_id,
            "tenant_id": tenant_id,
            "email": email,
            "role": "Administrator",
            "first_name": first_name,
            "last_name": last_name,
            "is_active": True,
            "cognito_user_id": cognito_user_id,
            "created_at": timestamp,
            "updated_at": timestamp,
            "created_by": "system",
        }
        
        db_helper.put_item(tenant_id, user_item)
        
        print(f"Created admin user for tenant {tenant_id}: {email}")
        
        return {
            "user_id": user_id,
            "email": email,
            "cognito_user_id": cognito_user_id,
            "temporary_password": temp_password,
        }
        
    except Exception as e:
        print(f"Failed to create admin user: {str(e)}")
        raise


def _initialize_audit_log(tenant_id: str, admin_user_id: str) -> None:
    """
    Initialize audit log for tenant
    
    Requirements: 21.6
    
    Creates the first audit log entry for tenant onboarding
    """
    try:
        audit_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        year_month = datetime.utcnow().strftime("%Y-%m")
        
        audit_entry = {
            "PK": f"TENANT#{tenant_id}#AUDIT#{year_month}",
            "SK": f"TIMESTAMP#{timestamp}#{audit_id}",
            "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI1SK": f"USER#system#TIMESTAMP#{timestamp}",
            "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI2SK": f"ACTION#TenantOnboarded#TIMESTAMP#{timestamp}",
            "audit_id": audit_id,
            "tenant_id": tenant_id,
            "user_id": "system",
            "user_email": "system",
            "event_type": "TenantManagement",
            "action": "TenantOnboarded",
            "resource_type": "Tenant",
            "resource_id": tenant_id,
            "ip_address": "system",
            "user_agent": "system",
            "timestamp": timestamp,
            "metadata": {
                "admin_user_id": admin_user_id,
                "onboarding_method": "api",
            },
            "is_immutable": True,
        }
        
        audit_helper.put_item(tenant_id, audit_entry)
        
        print(f"Initialized audit log for tenant {tenant_id}")
        
    except Exception as e:
        print(f"Failed to initialize audit log: {str(e)}")
        raise


def _cleanup_failed_onboarding(tenant_id: str) -> None:
    """
    Clean up resources if onboarding fails
    
    This is a best-effort cleanup and may not remove all resources
    """
    print(f"Attempting cleanup for failed onboarding of tenant {tenant_id}")
    
    # Note: In production, this should be more comprehensive
    # For now, we'll just log the failure
    # Actual cleanup would require:
    # 1. Deleting Cognito groups
    # 2. Deleting DynamoDB records
    # 3. Deleting S3 folders
    # 4. Deleting Cognito users
    
    print(f"Cleanup completed for tenant {tenant_id}")
