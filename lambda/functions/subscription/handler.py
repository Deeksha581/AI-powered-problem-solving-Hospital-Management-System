"""Subscription Management Service Lambda function handler"""
import os
import json
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any, List
import boto3
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.dynamodb_helper import DynamoDBHelper

# Initialize environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
EVENT_BUS_NAME = os.environ.get("EVENT_BUS_NAME", "default")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)
audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME)
eventbridge_client = boto3.client("events")
ses_client = boto3.client("ses")

# Subscription tier configurations
SUBSCRIPTION_TIERS = {
    "basic": {
        "name": "Basic",
        "max_beds": 50,
        "max_users": 10,
        "features": ["patient_management", "billing", "inventory"],
        "price_per_bed": Decimal("10.00"),
        "price_per_user": Decimal("50.00"),
    },
    "standard": {
        "name": "Standard",
        "max_beds": 200,
        "max_users": 50,
        "features": ["patient_management", "billing", "inventory", "ai_predictions", "reports"],
        "price_per_bed": Decimal("8.00"),
        "price_per_user": Decimal("40.00"),
    },
    "premium": {
        "name": "Premium",
        "max_beds": None,  # Unlimited
        "max_users": None,  # Unlimited
        "features": ["patient_management", "billing", "inventory", "ai_predictions", "reports", "ai_recommendations", "nl_query"],
        "price_per_bed": Decimal("6.00"),
        "price_per_user": Decimal("30.00"),
    },
}


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for subscription service endpoints"""
    
    # Check if this is an EventBridge scheduled event for renewal reminders
    if event.get("source") == "aws.events" and event.get("detail-type") == "Scheduled Event":
        return handle_scheduled_renewal_reminders(event, context)
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/subscription/plans" in path:
        if http_method == "GET":
            return handle_get_subscription_plans(event, context)
        elif http_method == "POST":
            return handle_create_subscription(event, context)
        elif http_method == "PUT":
            return handle_update_subscription(event, context)
    elif "/subscription/status" in path:
        if http_method == "GET":
            return handle_get_subscription_status(event, context)
    elif "/subscription/billing" in path:
        if http_method == "GET":
            return handle_calculate_billing(event, context)
    elif "/subscription/usage" in path:
        if http_method == "GET":
            return handle_get_usage_report(event, context)
    elif "/subscription/features" in path:
        if http_method == "GET":
            return handle_check_feature_access(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Hospital_Owner", "Administrator"])
def handle_get_subscription_plans(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle subscription plans retrieval
    
    Requirements: 28.1
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Format subscription tiers for response
    plans = []
    for tier_id, tier_config in SUBSCRIPTION_TIERS.items():
        plan_data = {
            "tier_id": tier_id,
            "name": tier_config["name"],
            "max_beds": tier_config["max_beds"],
            "max_users": tier_config["max_users"],
            "features": tier_config["features"],
            "price_per_bed": str(tier_config["price_per_bed"]),
            "price_per_user": str(tier_config["price_per_user"]),
        }
        plans.append(plan_data)
    
    return ResponseFormatter.success(
        data={"plans": plans},
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Hospital_Owner", "Administrator"])
@audit_log(action="Create", resource_type="Subscription")
def handle_create_subscription(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle subscription creation
    
    Requirements: 28.1, 28.2
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    tier_id = body.get("tier_id")
    billing_type = body.get("billing_type")  # "bed_count" or "user_count"
    bed_count = body.get("bed_count")
    user_count = body.get("user_count")
    
    if not tier_id or tier_id not in SUBSCRIPTION_TIERS:
        return ResponseFormatter.validation_error(
            message=f"Invalid tier_id. Must be one of: {', '.join(SUBSCRIPTION_TIERS.keys())}",
            request_id=request_id,
        )
    
    if billing_type not in ["bed_count", "user_count"]:
        return ResponseFormatter.validation_error(
            message="billing_type must be 'bed_count' or 'user_count'",
            request_id=request_id,
        )
    
    if billing_type == "bed_count" and not bed_count:
        return ResponseFormatter.validation_error(
            message="bed_count is required when billing_type is 'bed_count'",
            request_id=request_id,
        )
    
    if billing_type == "user_count" and not user_count:
        return ResponseFormatter.validation_error(
            message="user_count is required when billing_type is 'user_count'",
            request_id=request_id,
        )
    
    try:
        tier_config = SUBSCRIPTION_TIERS[tier_id]
        
        # Validate against tier limits
        if tier_config["max_beds"] and bed_count and bed_count > tier_config["max_beds"]:
            return ResponseFormatter.validation_error(
                message=f"Bed count exceeds tier limit of {tier_config['max_beds']}",
                request_id=request_id,
            )
        
        if tier_config["max_users"] and user_count and user_count > tier_config["max_users"]:
            return ResponseFormatter.validation_error(
                message=f"User count exceeds tier limit of {tier_config['max_users']}",
                request_id=request_id,
            )
        
        # Create subscription record
        subscription_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        start_date = body.get("start_date", timestamp)
        
        # Calculate expiration date (default 30 days)
        start_dt = datetime.fromisoformat(start_date.replace("Z", ""))
        expiration_date = (start_dt + timedelta(days=30)).isoformat() + "Z"
        
        subscription_item = {
            "PK": f"TENANT#{tenant_id}#SUBSCRIPTION",
            "SK": f"VERSION#{timestamp}",
            "GSI1PK": f"TENANT#{tenant_id}#SUBSCRIPTIONS",
            "GSI1SK": f"STATUS#Active#DATE#{timestamp}",
            "subscription_id": subscription_id,
            "tenant_id": tenant_id,
            "tier_id": tier_id,
            "tier_name": tier_config["name"],
            "billing_type": billing_type,
            "bed_count": bed_count,
            "user_count": user_count,
            "features_enabled": tier_config["features"],
            "status": "Active",
            "start_date": start_date,
            "expiration_date": expiration_date,
            "created_at": timestamp,
            "created_by": user_id,
            "is_current": True,
        }
        
        db_helper.put_item(tenant_id, subscription_item)
        
        # Mark any previous subscriptions as not current
        _deactivate_previous_subscriptions(tenant_id, subscription_id)
        
        response_data = {
            "subscription_id": subscription_id,
            "tier_id": tier_id,
            "tier_name": tier_config["name"],
            "billing_type": billing_type,
            "bed_count": bed_count,
            "user_count": user_count,
            "features_enabled": tier_config["features"],
            "status": "Active",
            "start_date": start_date,
            "expiration_date": expiration_date,
            "created_at": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Subscription creation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to create subscription",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Hospital_Owner", "Administrator"])
@audit_log(action="Update", resource_type="Subscription")
def handle_update_subscription(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle subscription upgrade/downgrade
    
    Requirements: 28.4
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    new_tier_id = body.get("tier_id")
    
    if not new_tier_id or new_tier_id not in SUBSCRIPTION_TIERS:
        return ResponseFormatter.validation_error(
            message=f"Invalid tier_id. Must be one of: {', '.join(SUBSCRIPTION_TIERS.keys())}",
            request_id=request_id,
        )
    
    try:
        # Get current subscription
        current_subscription = _get_current_subscription(tenant_id)
        
        if not current_subscription:
            return ResponseFormatter.not_found(
                message="No active subscription found",
                request_id=request_id,
            )
        
        current_tier_id = current_subscription.get("tier_id")
        
        if current_tier_id == new_tier_id:
            return ResponseFormatter.validation_error(
                message="New tier is the same as current tier",
                request_id=request_id,
            )
        
        new_tier_config = SUBSCRIPTION_TIERS[new_tier_id]
        
        # Validate new tier limits
        bed_count = body.get("bed_count", current_subscription.get("bed_count"))
        user_count = body.get("user_count", current_subscription.get("user_count"))
        
        if new_tier_config["max_beds"] and bed_count and bed_count > new_tier_config["max_beds"]:
            return ResponseFormatter.validation_error(
                message=f"Bed count exceeds new tier limit of {new_tier_config['max_beds']}",
                request_id=request_id,
            )
        
        if new_tier_config["max_users"] and user_count and user_count > new_tier_config["max_users"]:
            return ResponseFormatter.validation_error(
                message=f"User count exceeds new tier limit of {new_tier_config['max_users']}",
                request_id=request_id,
            )
        
        # Create new subscription version
        subscription_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Keep the same expiration date
        expiration_date = current_subscription.get("expiration_date")
        
        new_subscription_item = {
            "PK": f"TENANT#{tenant_id}#SUBSCRIPTION",
            "SK": f"VERSION#{timestamp}",
            "GSI1PK": f"TENANT#{tenant_id}#SUBSCRIPTIONS",
            "GSI1SK": f"STATUS#Active#DATE#{timestamp}",
            "subscription_id": subscription_id,
            "tenant_id": tenant_id,
            "tier_id": new_tier_id,
            "tier_name": new_tier_config["name"],
            "billing_type": current_subscription.get("billing_type"),
            "bed_count": bed_count,
            "user_count": user_count,
            "features_enabled": new_tier_config["features"],
            "status": "Active",
            "start_date": timestamp,
            "expiration_date": expiration_date,
            "created_at": timestamp,
            "created_by": user_id,
            "is_current": True,
            "previous_tier_id": current_tier_id,
        }
        
        db_helper.put_item(tenant_id, new_subscription_item)
        
        # Mark previous subscription as not current
        _deactivate_previous_subscriptions(tenant_id, subscription_id)
        
        # Determine if upgrade or downgrade
        tier_order = ["basic", "standard", "premium"]
        is_upgrade = tier_order.index(new_tier_id) > tier_order.index(current_tier_id)
        
        response_data = {
            "subscription_id": subscription_id,
            "tier_id": new_tier_id,
            "tier_name": new_tier_config["name"],
            "previous_tier_id": current_tier_id,
            "change_type": "upgrade" if is_upgrade else "downgrade",
            "billing_type": new_subscription_item["billing_type"],
            "bed_count": bed_count,
            "user_count": user_count,
            "features_enabled": new_tier_config["features"],
            "status": "Active",
            "expiration_date": expiration_date,
            "updated_at": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Subscription update error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to update subscription",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Hospital_Owner", "Administrator", "Billing_Staff"])
def handle_get_subscription_status(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle subscription status retrieval
    
    Requirements: 28.2, 28.3
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get current subscription
        subscription = _get_current_subscription(tenant_id)
        
        if not subscription:
            return ResponseFormatter.not_found(
                message="No subscription found for this tenant",
                request_id=request_id,
            )
        
        # Check if subscription is expired
        current_date = datetime.utcnow().isoformat() + "Z"
        expiration_date = subscription.get("expiration_date")
        is_expired = expiration_date < current_date
        
        # Calculate days until expiration
        expiration_dt = datetime.fromisoformat(expiration_date.replace("Z", ""))
        current_dt = datetime.utcnow()
        days_until_expiration = (expiration_dt - current_dt).days
        
        # Update status to Expired if needed
        if is_expired and subscription.get("status") == "Active":
            _expire_subscription(tenant_id, subscription)
            subscription["status"] = "Expired"
        
        # Determine access mode
        access_mode = "read_only" if is_expired else "full_access"
        
        response_data = {
            "subscription_id": subscription.get("subscription_id"),
            "tier_id": subscription.get("tier_id"),
            "tier_name": subscription.get("tier_name"),
            "billing_type": subscription.get("billing_type"),
            "bed_count": subscription.get("bed_count"),
            "user_count": subscription.get("user_count"),
            "features_enabled": subscription.get("features_enabled", []),
            "status": subscription.get("status"),
            "access_mode": access_mode,
            "is_expired": is_expired,
            "start_date": subscription.get("start_date"),
            "expiration_date": expiration_date,
            "days_until_expiration": days_until_expiration,
            "created_at": subscription.get("created_at"),
        }
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Subscription status retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve subscription status",
            request_id=request_id,
        )


def handle_check_feature_access(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle feature access check
    
    Requirements: 28.2, 28.3
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    feature = query_params.get("feature")
    
    if not feature:
        return ResponseFormatter.validation_error(
            message="feature query parameter is required",
            request_id=request_id,
        )
    
    try:
        # Get current subscription
        subscription = _get_current_subscription(tenant_id)
        
        if not subscription:
            return ResponseFormatter.success(
                data={
                    "feature": feature,
                    "has_access": False,
                    "reason": "No active subscription",
                },
                request_id=request_id,
            )
        
        # Check if subscription is expired
        current_date = datetime.utcnow().isoformat() + "Z"
        expiration_date = subscription.get("expiration_date")
        is_expired = expiration_date < current_date
        
        if is_expired:
            # Read-only mode - only allow read operations
            has_access = feature in ["patient_management_read", "billing_read", "inventory_read"]
            reason = "Subscription expired - read-only mode" if not has_access else "Read-only access granted"
        else:
            # Check if feature is enabled in subscription tier
            features_enabled = subscription.get("features_enabled", [])
            has_access = feature in features_enabled
            reason = "Feature enabled in subscription tier" if has_access else "Feature not available in current tier"
        
        response_data = {
            "feature": feature,
            "has_access": has_access,
            "reason": reason,
            "subscription_status": subscription.get("status"),
            "tier_id": subscription.get("tier_id"),
            "is_expired": is_expired,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Feature access check error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to check feature access",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Hospital_Owner", "Administrator", "Billing_Staff"])
def handle_calculate_billing(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle monthly billing calculation based on actual usage
    
    Requirements: 28.5
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    month = query_params.get("month")  # Format: YYYY-MM
    
    if not month:
        # Default to current month
        month = datetime.utcnow().strftime("%Y-%m")
    
    try:
        # Validate month format
        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            return ResponseFormatter.validation_error(
                message="Invalid month format. Use YYYY-MM",
                request_id=request_id,
            )
        
        # Get subscription for the month
        subscription = _get_current_subscription(tenant_id)
        
        if not subscription:
            return ResponseFormatter.not_found(
                message="No subscription found",
                request_id=request_id,
            )
        
        tier_config = SUBSCRIPTION_TIERS.get(subscription.get("tier_id"))
        if not tier_config:
            return ResponseFormatter.internal_error(
                message="Invalid subscription tier configuration",
                request_id=request_id,
            )
        
        # Get actual usage for the month
        billing_type = subscription.get("billing_type")
        
        if billing_type == "bed_count":
            # Calculate based on actual bed usage
            actual_bed_count = _get_actual_bed_usage(tenant_id, month)
            quantity = actual_bed_count
            unit_price = tier_config["price_per_bed"]
            billing_unit = "beds"
        else:  # user_count
            # Calculate based on actual active users
            actual_user_count = _get_actual_user_count(tenant_id, month)
            quantity = actual_user_count
            unit_price = tier_config["price_per_user"]
            billing_unit = "users"
        
        # Calculate monthly charge
        monthly_charge = Decimal(str(quantity)) * unit_price
        
        # Apply any discounts or adjustments
        discount = Decimal("0")
        discount_reason = None
        
        # Calculate tax (example: 10%)
        tax_rate = Decimal("0.10")
        tax = monthly_charge * tax_rate
        
        total_amount = monthly_charge + tax - discount
        
        billing_data = {
            "tenant_id": tenant_id,
            "month": month,
            "subscription_id": subscription.get("subscription_id"),
            "tier_id": subscription.get("tier_id"),
            "tier_name": subscription.get("tier_name"),
            "billing_type": billing_type,
            "billing_unit": billing_unit,
            "quantity": quantity,
            "unit_price": str(unit_price),
            "monthly_charge": str(monthly_charge),
            "tax_rate": str(tax_rate),
            "tax": str(tax),
            "discount": str(discount),
            "discount_reason": discount_reason,
            "total_amount": str(total_amount),
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }
        
        return ResponseFormatter.success(
            data=billing_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Billing calculation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to calculate billing",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Hospital_Owner", "Administrator"])
def handle_get_usage_report(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle usage report generation for billing
    
    Requirements: 28.6
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    start_date = query_params.get("start_date")
    end_date = query_params.get("end_date")
    
    if not start_date or not end_date:
        return ResponseFormatter.validation_error(
            message="start_date and end_date are required (format: YYYY-MM-DD)",
            request_id=request_id,
        )
    
    try:
        # Validate date format
        try:
            datetime.fromisoformat(start_date)
            datetime.fromisoformat(end_date)
        except ValueError:
            return ResponseFormatter.validation_error(
                message="Invalid date format. Use YYYY-MM-DD",
                request_id=request_id,
            )
        
        # Get subscription
        subscription = _get_current_subscription(tenant_id)
        
        if not subscription:
            return ResponseFormatter.not_found(
                message="No subscription found",
                request_id=request_id,
            )
        
        # Generate usage report
        usage_report = {
            "tenant_id": tenant_id,
            "date_range": {
                "start_date": start_date,
                "end_date": end_date,
            },
            "subscription": {
                "tier_id": subscription.get("tier_id"),
                "tier_name": subscription.get("tier_name"),
                "billing_type": subscription.get("billing_type"),
            },
            "usage": {},
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }
        
        # Get usage metrics
        if subscription.get("billing_type") == "bed_count":
            # Get bed usage statistics
            bed_usage = _get_bed_usage_statistics(tenant_id, start_date, end_date)
            usage_report["usage"]["bed_count"] = bed_usage
        else:
            # Get user count statistics
            user_usage = _get_user_count_statistics(tenant_id, start_date, end_date)
            usage_report["usage"]["user_count"] = user_usage
        
        return ResponseFormatter.success(
            data=usage_report,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Usage report generation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to generate usage report",
            request_id=request_id,
        )


def handle_scheduled_renewal_reminders(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Scheduled job to send renewal reminders 7 days before expiration
    
    Requirements: 28.6
    """
    
    print("Starting scheduled renewal reminders check")
    
    try:
        # Calculate date 7 days from now
        seven_days_from_now = datetime.utcnow() + timedelta(days=7)
        target_date = seven_days_from_now.strftime("%Y-%m-%d")
        
        # Query all active subscriptions
        # Note: In production, this would need to iterate through all tenants
        from boto3.dynamodb.conditions import Attr
        
        table = boto3.resource("dynamodb").Table(TABLE_NAME)
        
        # Scan for active subscriptions expiring in 7 days
        response = table.scan(
            FilterExpression=Attr("PK").contains("#SUBSCRIPTION") & 
                           Attr("status").eq("Active") &
                           Attr("is_current").eq(True) &
                           Attr("expiration_date").begins_with(target_date)
        )
        
        subscriptions = response.get("Items", [])
        
        reminders_sent = 0
        
        for subscription in subscriptions:
            tenant_id = subscription.get("tenant_id")
            
            # Send renewal reminder
            reminder_sent = _send_renewal_reminder(tenant_id, subscription)
            
            if reminder_sent:
                reminders_sent += 1
        
        print(f"Renewal reminders check completed. Reminders sent: {reminders_sent}")
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Renewal reminders sent",
                "reminders_sent": reminders_sent,
            })
        }
        
    except Exception as e:
        print(f"Renewal reminders error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Failed to send renewal reminders"})
        }


# Helper functions

def _get_current_subscription(tenant_id: str) -> Dict[str, Any]:
    """Get the current active subscription for a tenant"""
    try:
        from boto3.dynamodb.conditions import Key
        
        result = db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#SUBSCRIPTION"),
            scan_index_forward=False,  # Most recent first
            limit=10,
        )
        
        items = result.get("items", [])
        
        # Find the current subscription
        for item in items:
            if item.get("is_current"):
                return item
        
        return None
        
    except Exception as e:
        print(f"Error getting current subscription: {str(e)}")
        return None


def _deactivate_previous_subscriptions(tenant_id: str, new_subscription_id: str) -> None:
    """Mark all previous subscriptions as not current"""
    try:
        from boto3.dynamodb.conditions import Key
        
        result = db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#SUBSCRIPTION"),
        )
        
        items = result.get("items", [])
        
        for item in items:
            if item.get("subscription_id") != new_subscription_id and item.get("is_current"):
                db_helper.update_item(
                    tenant_id=tenant_id,
                    pk=item["PK"],
                    sk=item["SK"],
                    update_expression="SET is_current = :false",
                    expression_attribute_values={":false": False},
                )
        
    except Exception as e:
        print(f"Error deactivating previous subscriptions: {str(e)}")


def _expire_subscription(tenant_id: str, subscription: Dict[str, Any]) -> None:
    """Mark subscription as expired and restrict to read-only mode"""
    try:
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=subscription["PK"],
            sk=subscription["SK"],
            update_expression="SET #status = :status, GSI1SK = :gsi1sk",
            expression_attribute_names={"#status": "status"},
            expression_attribute_values={
                ":status": "Expired",
                ":gsi1sk": f"STATUS#Expired#DATE#{subscription.get('created_at', '')}",
            },
        )
        
        # Publish subscription expired event
        _publish_subscription_event(
            tenant_id=tenant_id,
            event_type="subscription.expired",
            subscription_id=subscription.get("subscription_id"),
            tier_id=subscription.get("tier_id"),
        )
        
    except Exception as e:
        print(f"Error expiring subscription: {str(e)}")


def _get_actual_bed_usage(tenant_id: str, month: str) -> int:
    """Get actual bed usage for a month"""
    try:
        # Query configuration to get bed count
        config_pk = f"TENANT#{tenant_id}#CONFIG"
        
        from boto3.dynamodb.conditions import Key
        
        result = db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(config_pk),
            scan_index_forward=False,
            limit=1,
        )
        
        items = result.get("items", [])
        
        if items:
            return items[0].get("bed_count", 0)
        
        return 0
        
    except Exception as e:
        print(f"Error getting bed usage: {str(e)}")
        return 0


def _get_actual_user_count(tenant_id: str, month: str) -> int:
    """Get actual active user count for a month"""
    try:
        # Query active users
        users = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
        )
        
        # Count active users
        active_count = sum(1 for user in users if user.get("is_active", False))
        
        return active_count
        
    except Exception as e:
        print(f"Error getting user count: {str(e)}")
        return 0


def _get_bed_usage_statistics(tenant_id: str, start_date: str, end_date: str) -> Dict[str, Any]:
    """Get bed usage statistics for a date range"""
    try:
        # Get configuration
        config_pk = f"TENANT#{tenant_id}#CONFIG"
        
        from boto3.dynamodb.conditions import Key
        
        result = db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(config_pk),
            scan_index_forward=False,
            limit=1,
        )
        
        items = result.get("items", [])
        
        if items:
            bed_count = items[0].get("bed_count", 0)
        else:
            bed_count = 0
        
        return {
            "total_beds": bed_count,
            "average_occupancy": "N/A",  # Would require historical data
            "peak_usage": bed_count,
        }
        
    except Exception as e:
        print(f"Error getting bed usage statistics: {str(e)}")
        return {}


def _get_user_count_statistics(tenant_id: str, start_date: str, end_date: str) -> Dict[str, Any]:
    """Get user count statistics for a date range"""
    try:
        # Query all users
        users = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
        )
        
        active_count = sum(1 for user in users if user.get("is_active", False))
        total_count = len(users)
        
        return {
            "total_users": total_count,
            "active_users": active_count,
            "inactive_users": total_count - active_count,
        }
        
    except Exception as e:
        print(f"Error getting user count statistics: {str(e)}")
        return {}


def _send_renewal_reminder(tenant_id: str, subscription: Dict[str, Any]) -> bool:
    """Send renewal reminder email to Hospital Owners"""
    try:
        # Get Hospital Owner emails
        hospital_owners = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
            gsi1sk_begins_with="ROLE#Hospital_Owner#",
        )
        
        if not hospital_owners:
            print(f"No Hospital Owners found for tenant {tenant_id}")
            return False
        
        # Get active Hospital Owner emails
        owner_emails = [
            owner.get("email")
            for owner in hospital_owners
            if owner.get("is_active", False) and owner.get("email")
        ]
        
        if not owner_emails:
            print(f"No active Hospital Owner emails found for tenant {tenant_id}")
            return False
        
        # Prepare email content
        expiration_date = subscription.get("expiration_date", "")
        tier_name = subscription.get("tier_name", "")
        
        subject = "Subscription Renewal Reminder - Hospital Management System"
        
        body_text = f"""
Subscription Renewal Reminder

Your subscription to the Hospital Management System will expire in 7 days.

Subscription Details:
- Tier: {tier_name}
- Expiration Date: {expiration_date[:10]}

To avoid service interruption, please renew your subscription before the expiration date.

After expiration, your account will be restricted to read-only mode until renewal.

Please log in to the Hospital Management System to renew your subscription.

This is an automated reminder. Please do not reply to this email.
"""
        
        body_html = f"""
<html>
<head></head>
<body>
  <h2>Subscription Renewal Reminder</h2>
  
  <p>Your subscription to the Hospital Management System will expire in <strong>7 days</strong>.</p>
  
  <h3>Subscription Details:</h3>
  <table style="border-collapse: collapse; width: 100%; max-width: 600px;">
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Tier:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">{tier_name}</td>
    </tr>
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Expiration Date:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">{expiration_date[:10]}</td>
    </tr>
  </table>
  
  <p style="margin-top: 20px;">
    To avoid service interruption, please renew your subscription before the expiration date.
  </p>
  
  <p style="color: #d9534f; font-weight: bold;">
    After expiration, your account will be restricted to read-only mode until renewal.
  </p>
  
  <p style="margin-top: 20px;">
    Please log in to the Hospital Management System to renew your subscription.
  </p>
  
  <p style="color: #666; font-size: 12px; margin-top: 30px;">
    This is an automated reminder. Please do not reply to this email.
  </p>
</body>
</html>
"""
        
        # Send email to all Hospital Owners
        ses_sender_email = os.environ.get("SES_SENDER_EMAIL", "noreply@hospital-system.com")
        
        for email in owner_emails:
            try:
                ses_client.send_email(
                    Source=ses_sender_email,
                    Destination={"ToAddresses": [email]},
                    Message={
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": {
                            "Text": {"Data": body_text, "Charset": "UTF-8"},
                            "Html": {"Data": body_html, "Charset": "UTF-8"},
                        },
                    },
                )
                print(f"Sent renewal reminder to {email}")
            except Exception as e:
                print(f"Failed to send email to {email}: {str(e)}")
        
        return True
        
    except Exception as e:
        print(f"Error sending renewal reminder: {str(e)}")
        return False


def _publish_subscription_event(
    tenant_id: str,
    event_type: str,
    subscription_id: str,
    tier_id: str,
) -> None:
    """Publish subscription event to EventBridge"""
    try:
        event_detail = {
            "tenant_id": tenant_id,
            "subscription_id": subscription_id,
            "tier_id": tier_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        
        eventbridge_client.put_events(
            Entries=[
                {
                    "Source": "hospital.subscription",
                    "DetailType": event_type,
                    "Detail": json.dumps(event_detail),
                    "EventBusName": EVENT_BUS_NAME,
                }
            ]
        )
        
        print(f"Published {event_type} event for subscription {subscription_id}")
        
    except Exception as e:
        print(f"Failed to publish subscription event: {str(e)}")
