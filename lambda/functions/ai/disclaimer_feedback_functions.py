"""AI Disclaimer and Feedback System Functions

This module implements the AI disclaimer acknowledgment and feedback collection
mechanisms to ensure transparency and human oversight of AI-generated content.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, List, Optional
from utils.dynamodb_helper import DynamoDBHelper


def acknowledge_ai_disclaimer(
    db_helper: DynamoDBHelper,
    audit_helper: DynamoDBHelper,
    tenant_id: str,
    user_id: str,
    user_email: str,
    ip_address: str = None,
) -> Dict[str, Any]:
    """
    Record user acknowledgment of AI disclaimer
    
    Args:
        db_helper: DynamoDB helper for main table
        audit_helper: DynamoDB helper for audit table
        tenant_id: Tenant identifier
        user_id: User identifier
        user_email: User email address
        ip_address: User IP address
        
    Returns:
        Acknowledgment record
    """
    acknowledgment_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Create acknowledgment record
    acknowledgment = {
        "PK": f"TENANT#{tenant_id}#USER#{user_id}#AI_DISCLAIMER",
        "SK": "ACKNOWLEDGMENT",
        "GSI1PK": f"TENANT#{tenant_id}#AI_DISCLAIMERS",
        "GSI1SK": f"USER#{user_id}#DATE#{timestamp}",
        "acknowledgment_id": acknowledgment_id,
        "tenant_id": tenant_id,
        "user_id": user_id,
        "user_email": user_email,
        "acknowledged_at": timestamp,
        "ip_address": ip_address or "unknown",
        "disclaimer_version": "1.0",
        "disclaimer_text": (
            "AI provides operational recommendations only, not medical diagnosis. "
            "All AI-generated content requires human review and approval before implementation. "
            "Users are responsible for validating AI recommendations against clinical judgment "
            "and hospital policies."
        ),
    }
    
    # Store acknowledgment
    db_helper.put_item(tenant_id, acknowledgment)
    
    # Log to audit table
    audit_entry = {
        "PK": f"TENANT#{tenant_id}#AUDIT#{datetime.utcnow().strftime('%Y-%m')}",
        "SK": f"TIMESTAMP#{timestamp}#{str(uuid.uuid4())}",
        "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
        "GSI1SK": f"USER#{user_id}#TIMESTAMP#{timestamp}",
        "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
        "GSI2SK": f"ACTION#AI_DISCLAIMER_ACKNOWLEDGED#TIMESTAMP#{timestamp}",
        "audit_id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "user_id": user_id,
        "user_email": user_email,
        "event_type": "AI_Disclaimer",
        "action": "Acknowledged",
        "resource_type": "AI_Disclaimer",
        "resource_id": acknowledgment_id,
        "ip_address": ip_address or "unknown",
        "timestamp": timestamp,
        "metadata": {
            "disclaimer_version": "1.0",
        },
        "is_immutable": True,
    }
    
    audit_helper.put_item(tenant_id, audit_entry)
    
    return acknowledgment


def check_disclaimer_acknowledgment(
    db_helper: DynamoDBHelper,
    tenant_id: str,
    user_id: str,
) -> Optional[Dict[str, Any]]:
    """
    Check if user has acknowledged AI disclaimer
    
    Args:
        db_helper: DynamoDB helper
        tenant_id: Tenant identifier
        user_id: User identifier
        
    Returns:
        Acknowledgment record if exists, None otherwise
    """
    pk = f"TENANT#{tenant_id}#USER#{user_id}#AI_DISCLAIMER"
    sk = "ACKNOWLEDGMENT"
    
    return db_helper.get_item(tenant_id, pk, sk)


def submit_ai_feedback(
    db_helper: DynamoDBHelper,
    audit_helper: DynamoDBHelper,
    tenant_id: str,
    user_id: str,
    user_email: str,
    recommendation_id: str,
    recommendation_type: str,
    rating: int,
    feedback_text: str = None,
    was_accepted: bool = None,
    ip_address: str = None,
) -> Dict[str, Any]:
    """
    Submit feedback for an AI recommendation
    
    Args:
        db_helper: DynamoDB helper for main table
        audit_helper: DynamoDB helper for audit table
        tenant_id: Tenant identifier
        user_id: User identifier
        user_email: User email address
        recommendation_id: ID of the recommendation being rated
        recommendation_type: Type of recommendation (staffing, inventory, etc.)
        rating: Quality rating (1-5)
        feedback_text: Optional feedback text
        was_accepted: Whether recommendation was accepted
        ip_address: User IP address
        
    Returns:
        Feedback record
    """
    if not 1 <= rating <= 5:
        raise ValueError("Rating must be between 1 and 5")
    
    feedback_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Create feedback record
    feedback = {
        "PK": f"TENANT#{tenant_id}#AI_FEEDBACK#{feedback_id}",
        "SK": "METADATA",
        "GSI1PK": f"TENANT#{tenant_id}#AI_FEEDBACK",
        "GSI1SK": f"TYPE#{recommendation_type}#DATE#{timestamp}",
        "GSI2PK": f"TENANT#{tenant_id}#AI_FEEDBACK",
        "GSI2SK": f"RATING#{rating}#DATE#{timestamp}",
        "feedback_id": feedback_id,
        "tenant_id": tenant_id,
        "user_id": user_id,
        "user_email": user_email,
        "recommendation_id": recommendation_id,
        "recommendation_type": recommendation_type,
        "rating": rating,
        "feedback_text": feedback_text or "",
        "was_accepted": was_accepted,
        "submitted_at": timestamp,
        "ip_address": ip_address or "unknown",
    }
    
    # Store feedback
    db_helper.put_item(tenant_id, feedback)
    
    # Log to audit table
    audit_entry = {
        "PK": f"TENANT#{tenant_id}#AUDIT#{datetime.utcnow().strftime('%Y-%m')}",
        "SK": f"TIMESTAMP#{timestamp}#{str(uuid.uuid4())}",
        "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
        "GSI1SK": f"USER#{user_id}#TIMESTAMP#{timestamp}",
        "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
        "GSI2SK": f"ACTION#AI_FEEDBACK_SUBMITTED#TIMESTAMP#{timestamp}",
        "audit_id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "user_id": user_id,
        "user_email": user_email,
        "event_type": "AI_Feedback",
        "action": "Submitted",
        "resource_type": "AI_Recommendation",
        "resource_id": recommendation_id,
        "ip_address": ip_address or "unknown",
        "timestamp": timestamp,
        "metadata": {
            "recommendation_type": recommendation_type,
            "rating": rating,
            "was_accepted": was_accepted,
        },
        "is_immutable": True,
    }
    
    audit_helper.put_item(tenant_id, audit_entry)
    
    return feedback


def log_ai_recommendation_decision(
    audit_helper: DynamoDBHelper,
    tenant_id: str,
    user_id: str,
    user_email: str,
    recommendation_id: str,
    recommendation_type: str,
    decision: str,  # "accepted" or "rejected"
    reason: str = None,
    ip_address: str = None,
) -> Dict[str, Any]:
    """
    Log AI recommendation acceptance or rejection to audit log
    
    Args:
        audit_helper: DynamoDB helper for audit table
        tenant_id: Tenant identifier
        user_id: User identifier
        user_email: User email address
        recommendation_id: ID of the recommendation
        recommendation_type: Type of recommendation
        decision: "accepted" or "rejected"
        reason: Optional reason for decision
        ip_address: User IP address
        
    Returns:
        Audit entry
    """
    if decision not in ["accepted", "rejected"]:
        raise ValueError("Decision must be 'accepted' or 'rejected'")
    
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    audit_entry = {
        "PK": f"TENANT#{tenant_id}#AUDIT#{datetime.utcnow().strftime('%Y-%m')}",
        "SK": f"TIMESTAMP#{timestamp}#{str(uuid.uuid4())}",
        "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
        "GSI1SK": f"USER#{user_id}#TIMESTAMP#{timestamp}",
        "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
        "GSI2SK": f"ACTION#AI_RECOMMENDATION_{decision.upper()}#TIMESTAMP#{timestamp}",
        "audit_id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "user_id": user_id,
        "user_email": user_email,
        "event_type": "AI_Recommendation",
        "action": decision.capitalize(),
        "resource_type": "AI_Recommendation",
        "resource_id": recommendation_id,
        "ip_address": ip_address or "unknown",
        "timestamp": timestamp,
        "metadata": {
            "recommendation_type": recommendation_type,
            "decision": decision,
            "reason": reason or "",
        },
        "is_immutable": True,
    }
    
    audit_helper.put_item(tenant_id, audit_entry)
    
    return audit_entry


def get_ai_feedback_metrics(
    db_helper: DynamoDBHelper,
    tenant_id: str,
    recommendation_type: str = None,
    start_date: str = None,
    end_date: str = None,
) -> Dict[str, Any]:
    """
    Get AI recommendation quality metrics
    
    Args:
        db_helper: DynamoDB helper
        tenant_id: Tenant identifier
        recommendation_type: Optional filter by recommendation type
        start_date: Optional start date (ISO format)
        end_date: Optional end date (ISO format)
        
    Returns:
        Metrics including average rating, acceptance rate, etc.
    """
    # Query all feedback records
    gsi1pk = f"TENANT#{tenant_id}#AI_FEEDBACK"
    
    if recommendation_type:
        gsi1sk_prefix = f"TYPE#{recommendation_type}#"
    else:
        gsi1sk_prefix = None
    
    feedback_records = db_helper.query_gsi1(
        tenant_id=tenant_id,
        gsi1pk=gsi1pk,
        gsi1sk_begins_with=gsi1sk_prefix,
    )
    
    # Filter by date range if provided
    if start_date or end_date:
        filtered_records = []
        for record in feedback_records:
            submitted_at = record.get("submitted_at", "")
            if start_date and submitted_at < start_date:
                continue
            if end_date and submitted_at > end_date:
                continue
            filtered_records.append(record)
        feedback_records = filtered_records
    
    if not feedback_records:
        return {
            "total_feedback": 0,
            "average_rating": 0,
            "acceptance_rate": 0,
            "rating_distribution": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
        }
    
    # Calculate metrics
    total_feedback = len(feedback_records)
    total_rating = sum(record.get("rating", 0) for record in feedback_records)
    average_rating = total_rating / total_feedback if total_feedback > 0 else 0
    
    # Calculate acceptance rate
    decisions = [r for r in feedback_records if r.get("was_accepted") is not None]
    accepted = sum(1 for r in decisions if r.get("was_accepted") is True)
    acceptance_rate = (accepted / len(decisions) * 100) if decisions else 0
    
    # Rating distribution
    rating_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for record in feedback_records:
        rating = record.get("rating", 0)
        if 1 <= rating <= 5:
            rating_distribution[rating] += 1
    
    return {
        "total_feedback": total_feedback,
        "average_rating": round(average_rating, 2),
        "acceptance_rate": round(acceptance_rate, 2),
        "rating_distribution": rating_distribution,
        "recommendation_type": recommendation_type,
        "date_range": {
            "start": start_date,
            "end": end_date,
        },
    }


def add_ai_generated_badge(content: Dict[str, Any]) -> Dict[str, Any]:
    """
    Add AI-generated content badge to response
    
    Args:
        content: Content dictionary to badge
        
    Returns:
        Content with AI badge added
    """
    content["ai_generated"] = True
    content["ai_badge"] = {
        "text": "AI Generated",
        "disclaimer": (
            "This content was generated by AI and requires human review. "
            "AI provides operational recommendations only, not medical diagnosis."
        ),
        "requires_approval": True,
    }
    
    return content
