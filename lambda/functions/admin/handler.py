"""Admin Service Lambda function handler"""
import os
import json
import boto3
import uuid
from datetime import datetime
from typing import Dict, Any
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.dynamodb_helper import DynamoDBHelper

# Initialize AWS clients
cognito_client = boto3.client("cognito-idp")
ses_client = boto3.client("ses")
USER_POOL_ID = os.environ.get("USER_POOL_ID")
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
FROM_EMAIL = os.environ.get("FROM_EMAIL", "noreply@hospital-system.com")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)
audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME)

# Valid roles
VALID_ROLES = [
    "Administrator",
    "Doctor",
    "Billing_Staff",
    "Pharmacy_Staff",
    "Inventory_Manager",
    "Hospital_Owner",
]


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for admin service endpoints"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/admin/dashboard/kpis" in path:
        if http_method == "GET":
            return handle_get_dashboard_kpis(event, context)
    elif "/admin/users" in path:
        if http_method == "POST":
            return handle_create_user(event, context)
        elif http_method == "PUT":
            return handle_update_user_role(event, context)
        elif http_method == "DELETE":
            return handle_deactivate_user(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_dashboard_kpis(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle dashboard KPI retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Check if we have cached KPIs
        cached_kpis = get_cached_kpis(tenant_id)
        if cached_kpis:
            return ResponseFormatter.success(
                data=cached_kpis,
                request_id=request_id,
            )
        
        # Calculate fresh KPIs
        kpis = calculate_kpis(tenant_id)
        
        # Cache the results with 5-minute TTL
        cache_kpis(tenant_id, kpis)
        
        return ResponseFormatter.success(
            data=kpis,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"KPI calculation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve KPIs",
            request_id=request_id,
        )


def calculate_kpis(tenant_id: str) -> Dict[str, Any]:
    """Calculate all KPIs for the dashboard"""
    
    # Calculate bed occupancy percentage
    bed_occupancy = calculate_bed_occupancy(tenant_id)
    
    # Calculate total patient count for current day
    patient_count = calculate_patient_count(tenant_id)
    
    # Calculate pending billing amount
    pending_billing = calculate_pending_billing(tenant_id)
    
    # Identify critical inventory items
    critical_inventory = identify_critical_inventory(tenant_id)
    
    return {
        "bed_occupancy_percentage": str(bed_occupancy),  # Convert to string for JSON serialization
        "patient_count_today": patient_count,
        "pending_billing_amount": str(pending_billing),  # Convert to string for JSON serialization
        "critical_inventory_items": critical_inventory,
        "last_updated": datetime.utcnow().isoformat() + "Z",
    }


def calculate_bed_occupancy(tenant_id: str) -> float:
    """Calculate current bed occupancy percentage from patient records"""
    
    try:
        # Query all active patients (those with admission_date but no discharge_date)
        # Using GSI1 to query all patients for the tenant
        response = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        # Count patients who are currently admitted (no discharge_date or discharge_date is None)
        occupied_beds = 0
        for item in response:
            if not item.get("discharge_date"):
                occupied_beds += 1
        
        # Get total bed count from tenant configuration
        # For now, we'll use a default of 100 beds if config not found
        config_response = db_helper.get_item(
            tenant_id=tenant_id,
            pk=f"TENANT#{tenant_id}#CONFIG",
            sk="CURRENT",
        )
        
        total_beds = 100  # Default
        if config_response:
            total_beds = config_response.get("bed_count", 100)
        
        # Calculate percentage
        if total_beds > 0:
            occupancy_percentage = (occupied_beds / total_beds) * 100
            return round(occupancy_percentage, 2)
        
        return 0.0
        
    except Exception as e:
        print(f"Bed occupancy calculation error: {str(e)}")
        return 0.0


def calculate_patient_count(tenant_id: str) -> int:
    """Calculate total patient count for current day"""
    
    try:
        # Get today's date in ISO format
        today = datetime.utcnow().date().isoformat()
        
        # Query patients admitted today using GSI2 (date-based queries)
        # We'll count patients whose admission_date is today
        response = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        # Count patients admitted today
        count = 0
        for item in response:
            admission_date = item.get("admission_date", "")
            if admission_date.startswith(today):
                count += 1
        
        return count
        
    except Exception as e:
        print(f"Patient count calculation error: {str(e)}")
        return 0


def calculate_pending_billing(tenant_id: str) -> float:
    """Calculate pending billing amount from unpaid invoices"""
    
    try:
        # Query all pending/overdue invoices using GSI1
        # Status can be "Pending" or "Overdue"
        pending_statuses = ["Pending", "Overdue"]
        total_pending = 0.0
        
        for status in pending_statuses:
            response = db_helper.query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#INVOICES",
                gsi1sk_begins_with=f"STATUS#{status}#",
            )
            
            for item in response:
                total_amount = item.get("total_amount", 0)
                # Handle both Decimal and float types
                if isinstance(total_amount, (int, float)):
                    total_pending += float(total_amount)
                else:
                    # Assume it's a Decimal from DynamoDB
                    total_pending += float(total_amount)
        
        return round(total_pending, 2)
        
    except Exception as e:
        print(f"Pending billing calculation error: {str(e)}")
        return 0.0


def identify_critical_inventory(tenant_id: str) -> list:
    """Identify critical inventory items below reorder level"""
    
    try:
        # Query all inventory items using GSI1
        response = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVENTORY",
        )
        
        critical_items = []
        for item in response:
            current_quantity = item.get("current_quantity", 0)
            reorder_level = item.get("reorder_level", 0)
            
            # Check if current quantity is below reorder level
            if current_quantity < reorder_level:
                critical_items.append({
                    "item_id": item.get("item_id"),
                    "item_name": item.get("item_name"),
                    "category": item.get("category"),
                    "current_quantity": current_quantity,
                    "reorder_level": reorder_level,
                    "unit": item.get("unit", "units"),
                })
        
        return critical_items
        
    except Exception as e:
        print(f"Critical inventory identification error: {str(e)}")
        return []


def get_cached_kpis(tenant_id: str) -> Dict[str, Any]:
    """Retrieve cached KPI data if available and not expired"""
    
    try:
        pk = f"TENANT#{tenant_id}#KPI_CACHE"
        sk = "CURRENT"
        
        cached_item = db_helper.get_item(tenant_id, pk, sk)
        
        if cached_item:
            # Check if cache is still valid (within 5 minutes)
            cached_time = cached_item.get("cached_at")
            if cached_time:
                cached_datetime = datetime.fromisoformat(cached_time.replace("Z", ""))
                current_datetime = datetime.utcnow()
                time_diff = (current_datetime - cached_datetime).total_seconds()
                
                # If cache is less than 5 minutes old, return it
                if time_diff < 300:  # 300 seconds = 5 minutes
                    return cached_item.get("kpi_data")
        
        return None
        
    except Exception as e:
        print(f"Cache retrieval error: {str(e)}")
        return None


def cache_kpis(tenant_id: str, kpis: Dict[str, Any]):
    """Cache KPI data with 5-minute TTL"""
    
    try:
        from decimal import Decimal
        
        pk = f"TENANT#{tenant_id}#KPI_CACHE"
        sk = "CURRENT"
        current_time = datetime.utcnow()
        
        # Calculate TTL (5 minutes from now)
        ttl_timestamp = int(current_time.timestamp()) + 300  # 300 seconds = 5 minutes
        
        # Convert numeric values to Decimal for DynamoDB storage
        kpi_data_for_storage = {}
        for key, value in kpis.items():
            if isinstance(value, (int, float)):
                kpi_data_for_storage[key] = Decimal(str(value))
            elif isinstance(value, str) and key in ["bed_occupancy_percentage", "pending_billing_amount"]:
                # These are already strings from calculate_kpis
                kpi_data_for_storage[key] = value
            else:
                kpi_data_for_storage[key] = value
        
        cache_item = {
            "PK": pk,
            "SK": sk,
            "tenant_id": tenant_id,
            "kpi_data": kpi_data_for_storage,
            "cached_at": current_time.isoformat() + "Z",
            "ttl": ttl_timestamp,  # DynamoDB TTL attribute
        }
        
        db_helper.put_item(tenant_id, cache_item)
        
    except Exception as e:
        print(f"Cache storage error: {str(e)}")
        # Don't fail the request if caching fails


@require_tenant(allowed_roles=["Administrator"])
@audit_log(action="Create", resource_type="User")
def handle_create_user(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle user creation with Cognito integration"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    email = body.get("email")
    role = body.get("role")
    first_name = body.get("first_name")
    last_name = body.get("last_name")
    
    if not email or not role or not first_name or not last_name:
        return ResponseFormatter.validation_error(
            message="email, role, first_name, and last_name are required",
            request_id=request_id,
        )
    
    # Validate role
    if role not in VALID_ROLES:
        return ResponseFormatter.validation_error(
            message=f"Invalid role. Must be one of: {', '.join(VALID_ROLES)}",
            request_id=request_id,
        )
    
    try:
        # Generate temporary password
        temp_password = generate_temp_password()
        
        # Create user in Cognito
        cognito_response = cognito_client.admin_create_user(
            UserPoolId=USER_POOL_ID,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
                {"Name": "custom:tenant_id", "Value": tenant_id},
                {"Name": "custom:role", "Value": role},
                {"Name": "given_name", "Value": first_name},
                {"Name": "family_name", "Value": last_name},
            ],
            TemporaryPassword=temp_password,
            MessageAction="SUPPRESS",  # We'll send our own email
        )
        
        # Extract Cognito user ID
        cognito_user_id = cognito_response["User"]["Username"]
        user_id = str(uuid.uuid4())
        
        # Store user metadata in DynamoDB
        user_item = {
            "PK": f"TENANT#{tenant_id}#USER#{user_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#USERS",
            "GSI1SK": f"ROLE#{role}#USER#{user_id}",
            "user_id": user_id,
            "tenant_id": tenant_id,
            "email": email,
            "role": role,
            "first_name": first_name,
            "last_name": last_name,
            "is_active": True,
            "cognito_user_id": cognito_user_id,
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
            "created_by": user_context.user_id,
        }
        
        db_helper.put_item(tenant_id, user_item)
        
        # Send activation email
        send_activation_email(email, first_name, temp_password)
        
        # Log user creation to audit table
        log_user_management_event(
            tenant_id=tenant_id,
            user_id=user_id,
            action="UserCreated",
            performed_by=user_context.user_id,
            details={
                "email": email,
                "role": role,
                "first_name": first_name,
                "last_name": last_name,
            },
        )
        
        # Return user data (without password)
        return ResponseFormatter.success(
            data={
                "user_id": user_id,
                "email": email,
                "role": role,
                "first_name": first_name,
                "last_name": last_name,
                "is_active": True,
                "created_at": user_item["created_at"],
            },
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        # Check by error code or exception name
        error_code = getattr(e, 'response', {}).get('Error', {}).get('Code', '')
        exception_name = type(e).__name__
        
        if error_code == 'UsernameExistsException' or 'UsernameExists' in exception_name:
            return ResponseFormatter.validation_error(
                message="User with this email already exists",
                request_id=request_id,
            )
        
        print(f"User creation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to create user",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator"])
@audit_log(action="Update", resource_type="User")
def handle_update_user_role(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle user role update"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    user_id = body.get("user_id")
    new_role = body.get("new_role")
    
    if not user_id or not new_role:
        return ResponseFormatter.validation_error(
            message="user_id and new_role are required",
            request_id=request_id,
        )
    
    # Validate role
    if new_role not in VALID_ROLES:
        return ResponseFormatter.validation_error(
            message=f"Invalid role. Must be one of: {', '.join(VALID_ROLES)}",
            request_id=request_id,
        )
    
    try:
        # Get existing user from DynamoDB
        pk = f"TENANT#{tenant_id}#USER#{user_id}"
        sk = "METADATA"
        user_item = db_helper.get_item(tenant_id, pk, sk)
        
        if not user_item:
            return ResponseFormatter.not_found(
                message="User not found",
                request_id=request_id,
            )
        
        old_role = user_item.get("role")
        cognito_user_id = user_item.get("cognito_user_id")
        email = user_item.get("email")
        
        # Update role in Cognito
        cognito_client.admin_update_user_attributes(
            UserPoolId=USER_POOL_ID,
            Username=cognito_user_id,
            UserAttributes=[
                {"Name": "custom:role", "Value": new_role},
            ],
        )
        
        # Update role in DynamoDB
        updated_user = db_helper.update_item(
            tenant_id=tenant_id,
            pk=pk,
            sk=sk,
            update_expression="SET #role = :new_role, #gsi1sk = :new_gsi1sk",
            expression_attribute_names={
                "#role": "role",
                "#gsi1sk": "GSI1SK",
            },
            expression_attribute_values={
                ":new_role": new_role,
                ":new_gsi1sk": f"ROLE#{new_role}#USER#{user_id}",
            },
        )
        
        # Log role update to audit table
        log_user_management_event(
            tenant_id=tenant_id,
            user_id=user_id,
            action="RoleUpdated",
            performed_by=user_context.user_id,
            details={
                "email": email,
                "old_role": old_role,
                "new_role": new_role,
            },
        )
        
        return ResponseFormatter.success(
            data={
                "user_id": user_id,
                "email": updated_user.get("email"),
                "role": updated_user.get("role"),
                "first_name": updated_user.get("first_name"),
                "last_name": updated_user.get("last_name"),
                "is_active": updated_user.get("is_active"),
                "updated_at": updated_user.get("updated_at"),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Role update error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to update user role",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator"])
@audit_log(action="Deactivate", resource_type="User")
def handle_deactivate_user(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle user deactivation (preserves historical data)"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get user_id from path parameters
    path_params = event.get("pathParameters", {})
    user_id = path_params.get("userId")
    
    if not user_id:
        return ResponseFormatter.validation_error(
            message="userId is required in path",
            request_id=request_id,
        )
    
    try:
        # Get existing user from DynamoDB
        pk = f"TENANT#{tenant_id}#USER#{user_id}"
        sk = "METADATA"
        user_item = db_helper.get_item(tenant_id, pk, sk)
        
        if not user_item:
            return ResponseFormatter.not_found(
                message="User not found",
                request_id=request_id,
            )
        
        cognito_user_id = user_item.get("cognito_user_id")
        email = user_item.get("email")
        
        # Disable user in Cognito (doesn't delete, preserves data)
        cognito_client.admin_disable_user(
            UserPoolId=USER_POOL_ID,
            Username=cognito_user_id,
        )
        
        # Mark user as inactive in DynamoDB (preserves historical data)
        updated_user = db_helper.update_item(
            tenant_id=tenant_id,
            pk=pk,
            sk=sk,
            update_expression="SET is_active = :inactive, deactivated_at = :deactivated_at",
            expression_attribute_values={
                ":inactive": False,
                ":deactivated_at": datetime.utcnow().isoformat() + "Z",
            },
        )
        
        # Log deactivation to audit table
        log_user_management_event(
            tenant_id=tenant_id,
            user_id=user_id,
            action="UserDeactivated",
            performed_by=user_context.user_id,
            details={
                "email": email,
            },
        )
        
        return ResponseFormatter.success(
            data={
                "user_id": user_id,
                "email": updated_user.get("email"),
                "is_active": updated_user.get("is_active"),
                "deactivated_at": updated_user.get("deactivated_at"),
                "message": "User deactivated successfully. Historical data preserved.",
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"User deactivation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to deactivate user",
            request_id=request_id,
        )


def generate_temp_password() -> str:
    """Generate a secure temporary password"""
    import secrets
    import string
    
    # Generate password with uppercase, lowercase, digits, and special chars
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(secrets.choice(alphabet) for _ in range(12))
    
    # Ensure it has at least one of each required character type
    if not any(c.isupper() for c in password):
        password = secrets.choice(string.ascii_uppercase) + password[1:]
    if not any(c.islower() for c in password):
        password = password[0] + secrets.choice(string.ascii_lowercase) + password[2:]
    if not any(c.isdigit() for c in password):
        password = password[:2] + secrets.choice(string.digits) + password[3:]
    if not any(c in "!@#$%^&*" for c in password):
        password = password[:3] + secrets.choice("!@#$%^&*") + password[4:]
    
    return password


def send_activation_email(email: str, first_name: str, temp_password: str):
    """Send activation email with temporary password via SES"""
    try:
        subject = "Welcome to Hospital Management System - Account Activation"
        body_text = f"""
Hello {first_name},

Your account has been created in the Hospital Management System.

Your login credentials:
Email: {email}
Temporary Password: {temp_password}

Please log in and change your password immediately.

Best regards,
Hospital Management System Team
"""
        
        body_html = f"""
<html>
<head></head>
<body>
  <h2>Welcome to Hospital Management System</h2>
  <p>Hello {first_name},</p>
  <p>Your account has been created in the Hospital Management System.</p>
  <p><strong>Your login credentials:</strong></p>
  <ul>
    <li>Email: {email}</li>
    <li>Temporary Password: {temp_password}</li>
  </ul>
  <p>Please log in and change your password immediately.</p>
  <p>Best regards,<br>Hospital Management System Team</p>
</body>
</html>
"""
        
        ses_client.send_email(
            Source=FROM_EMAIL,
            Destination={"ToAddresses": [email]},
            Message={
                "Subject": {"Data": subject},
                "Body": {
                    "Text": {"Data": body_text},
                    "Html": {"Data": body_html},
                },
            },
        )
        print(f"Activation email sent to {email}")
    except Exception as e:
        print(f"Failed to send activation email: {str(e)}")
        # Don't fail the request if email fails


def log_user_management_event(
    tenant_id: str,
    user_id: str,
    action: str,
    performed_by: str,
    details: Dict[str, Any],
):
    """Log user management event to audit table"""
    try:
        audit_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        year_month = datetime.utcnow().strftime("%Y-%m")
        
        audit_entry = {
            "PK": f"TENANT#{tenant_id}#AUDIT#{year_month}",
            "SK": f"TIMESTAMP#{timestamp}#{audit_id}",
            "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI1SK": f"USER#{performed_by}#TIMESTAMP#{timestamp}",
            "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI2SK": f"ACTION#{action}#TIMESTAMP#{timestamp}",
            "audit_id": audit_id,
            "tenant_id": tenant_id,
            "user_id": performed_by,
            "event_type": "UserManagement",
            "action": action,
            "resource_type": "User",
            "resource_id": user_id,
            "timestamp": timestamp,
            "is_immutable": True,
            "details": details,
        }
        
        audit_helper.put_item(tenant_id, audit_entry)
    except Exception as e:
        print(f"Failed to log user management event: {str(e)}")
