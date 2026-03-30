"""AI Disclaimer and Feedback System Handlers

This module implements the API handlers for AI disclaimer acknowledgment
and feedback collection endpoints.
"""

import os
from typing import Dict, Any
from utils.response_formatter import ResponseFormatter
from utils.decorators import require_tenant
from utils.dynamodb_helper import DynamoDBHelper
from disclaimer_feedback_functions import (
    acknowledge_ai_disclaimer,
    check_disclaimer_acknowledgment,
    submit_ai_feedback,
    log_ai_recommendation_decision,
    get_ai_feedback_metrics,
)

# Initialize helpers
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")

try:
    db_helper = DynamoDBHelper(table_name=TABLE_NAME)
    audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME)
except Exception:
    db_helper = None
    audit_helper = None


@require_tenant(allowed_roles=["Administrator", "Doctor", "Billing_Staff", "Pharmacy_Staff", "Inventory_Manager", "Hospital_Owner"])
def handle_acknowledge_disclaimer(
    event: Dict[str, Any],
    context: Any,
) -> Dict[str, Any]:
    """
    Handle POST /ai/disclaimer/acknowledge
    Record user acknowledgment of AI disclaimer
    """
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    user_email = user_context.email
    
    try:
        # Get IP address from request context
        ip_address = event.get("requestContext", {}).get("identity", {}).get("sourceIp")
        
        # Record acknowledgment
        acknowledgment = acknowledge_ai_disclaimer(
            db_helper=db_helper,
            audit_helper=audit_helper,
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            ip_address=ip_address,
        )
        
        return ResponseFormatter.success(
            data={
                "message": "AI disclaimer acknowledged successfully",
                "acknowledgment_id": acknowledgment["acknowledgment_id"],
                "acknowledged_at": acknowledgment["acknowledged_at"],
                "disclaimer_version": acknowledgment["disclaimer_version"],
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Error acknowledging AI disclaimer: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to acknowledge AI disclaimer",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Doctor", "Billing_Staff", "Pharmacy_Staff", "Inventory_Manager", "Hospital_Owner"])
def handle_check_disclaimer(
    event: Dict[str, Any],
    context: Any,
) -> Dict[str, Any]:
    """
    Handle GET /ai/disclaimer/status
    Check if user has acknowledged AI disclaimer
    """
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    try:
        # Check for acknowledgment
        acknowledgment = check_disclaimer_acknowledgment(
            db_helper=db_helper,
            tenant_id=tenant_id,
            user_id=user_id,
        )
        
        if acknowledgment:
            return ResponseFormatter.success(
                data={
                    "acknowledged": True,
                    "acknowledgment_id": acknowledgment["acknowledgment_id"],
                    "acknowledged_at": acknowledgment["acknowledged_at"],
                    "disclaimer_version": acknowledgment["disclaimer_version"],
                },
                request_id=request_id,
            )
        else:
            return ResponseFormatter.success(
                data={
                    "acknowledged": False,
                    "disclaimer_text": (
                        "AI provides operational recommendations only, not medical diagnosis. "
                        "All AI-generated content requires human review and approval before implementation. "
                        "Users are responsible for validating AI recommendations against clinical judgment "
                        "and hospital policies."
                    ),
                    "disclaimer_version": "1.0",
                },
                request_id=request_id,
            )
        
    except Exception as e:
        print(f"Error checking AI disclaimer status: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to check AI disclaimer status",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Doctor", "Billing_Staff", "Pharmacy_Staff", "Inventory_Manager", "Hospital_Owner"])
def handle_submit_feedback(
    event: Dict[str, Any],
    context: Any,
) -> Dict[str, Any]:
    """
    Handle POST /ai/feedback
    Submit feedback for an AI recommendation
    """
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    user_email = user_context.email
    
    try:
        # Parse request body
        import json
        body = json.loads(event.get("body", "{}"))
        
        recommendation_id = body.get("recommendation_id")
        recommendation_type = body.get("recommendation_type")
        rating = body.get("rating")
        feedback_text = body.get("feedback_text")
        was_accepted = body.get("was_accepted")
        
        # Validate required fields
        if not recommendation_id:
            return ResponseFormatter.validation_error(
                message="recommendation_id is required",
                request_id=request_id,
            )
        
        if not recommendation_type:
            return ResponseFormatter.validation_error(
                message="recommendation_type is required",
                request_id=request_id,
            )
        
        if rating is None:
            return ResponseFormatter.validation_error(
                message="rating is required",
                request_id=request_id,
            )
        
        # Get IP address
        ip_address = event.get("requestContext", {}).get("identity", {}).get("sourceIp")
        
        # Submit feedback
        feedback = submit_ai_feedback(
            db_helper=db_helper,
            audit_helper=audit_helper,
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            recommendation_id=recommendation_id,
            recommendation_type=recommendation_type,
            rating=rating,
            feedback_text=feedback_text,
            was_accepted=was_accepted,
            ip_address=ip_address,
        )
        
        # If decision was made, log it separately
        if was_accepted is not None:
            decision = "accepted" if was_accepted else "rejected"
            log_ai_recommendation_decision(
                audit_helper=audit_helper,
                tenant_id=tenant_id,
                user_id=user_id,
                user_email=user_email,
                recommendation_id=recommendation_id,
                recommendation_type=recommendation_type,
                decision=decision,
                reason=feedback_text,
                ip_address=ip_address,
            )
        
        return ResponseFormatter.success(
            data={
                "message": "Feedback submitted successfully",
                "feedback_id": feedback["feedback_id"],
                "submitted_at": feedback["submitted_at"],
            },
            request_id=request_id,
        )
        
    except ValueError as e:
        return ResponseFormatter.validation_error(
            message=str(e),
            request_id=request_id,
        )
    except Exception as e:
        print(f"Error submitting AI feedback: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to submit AI feedback",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_feedback_metrics(
    event: Dict[str, Any],
    context: Any,
) -> Dict[str, Any]:
    """
    Handle GET /ai/feedback/metrics
    Get AI recommendation quality metrics
    """
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get query parameters
        query_params = event.get("queryStringParameters") or {}
        recommendation_type = query_params.get("recommendation_type")
        start_date = query_params.get("start_date")
        end_date = query_params.get("end_date")
        
        # Get metrics
        metrics = get_ai_feedback_metrics(
            db_helper=db_helper,
            tenant_id=tenant_id,
            recommendation_type=recommendation_type,
            start_date=start_date,
            end_date=end_date,
        )
        
        return ResponseFormatter.success(
            data=metrics,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Error retrieving AI feedback metrics: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve AI feedback metrics",
            request_id=request_id,
        )
