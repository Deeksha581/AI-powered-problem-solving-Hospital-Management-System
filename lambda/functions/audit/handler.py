"""
Audit Log Management Lambda Function

Provides search and export functionality for audit logs to support compliance requirements.
Implements Requirements 25.5, 25.6
"""
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any

import sys
import os
sys.path.append('/opt/python')

from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.audit_helper import AuditHelper
from utils.s3_helper import S3Helper

# Environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
S3_BUCKET = os.environ.get("S3_BUCKET")

# Initialize helpers
try:
    audit_helper = AuditHelper(table_name=AUDIT_TABLE_NAME)
    s3_helper = S3Helper()
except Exception:
    audit_helper = None
    s3_helper = None


@error_handler
@log_execution
@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
@audit_log("Read", "AuditLog")
def lambda_handler(event: dict, context: Any) -> dict:
    """
    Main Lambda handler for audit log operations
    
    Supports:
    - GET /audit/search - Search audit logs with filters
    - POST /audit/export - Export audit logs to S3
    """
    if not audit_helper:
        return ResponseFormatter.internal_error("Audit service not available")
    
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    user_context = event.get("user_context")
    
    if "/audit/search" in path and http_method == "GET":
        return handle_search_audit_log(event, context, audit_helper, user_context)
    elif "/audit/export" in path and http_method == "POST":
        return handle_export_audit_log(event, context, audit_helper, s3_helper, user_context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404
    )


def handle_search_audit_log(
    event: dict,
    context: Any,
    audit_helper: AuditHelper,
    user_context: Any
) -> dict:
    """
    Search audit log entries with filters - Requirement 25.6
    
    Query Parameters:
    - start_date: Start date (ISO 8601)
    - end_date: End date (ISO 8601)
    - user_id: Filter by user ID
    - action: Filter by action type
    - resource_type: Filter by resource type
    - limit: Maximum results (default 100, max 1000)
    """
    try:
        query_params = event.get("queryStringParameters") or {}
        
        # Extract search parameters
        start_date = query_params.get("start_date")
        end_date = query_params.get("end_date")
        user_id = query_params.get("user_id")
        action = query_params.get("action")
        resource_type = query_params.get("resource_type")
        limit = min(int(query_params.get("limit", 100)), 1000)
        
        # Validate date format if provided
        if start_date:
            try:
                datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            except ValueError:
                return ResponseFormatter.validation_error(
                    "start_date must be in ISO 8601 format"
                )
        
        if end_date:
            try:
                datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            except ValueError:
                return ResponseFormatter.validation_error(
                    "end_date must be in ISO 8601 format"
                )
        
        # Search audit log
        audit_entries = audit_helper.search_audit_log(
            tenant_id=user_context.tenant_id,
            start_date=start_date,
            end_date=end_date,
            user_id=user_id,
            action=action,
            limit=limit
        )
        
        # Filter by resource_type if specified (post-query filter)
        if resource_type:
            audit_entries = [
                entry for entry in audit_entries
                if entry.get("resource_type") == resource_type
            ]
        
        # Format response
        response_data = {
            "audit_entries": audit_entries,
            "total_count": len(audit_entries),
            "message": f"Found {len(audit_entries)} audit entries",
            "filters_applied": {
                "start_date": start_date,
                "end_date": end_date,
                "user_id": user_id,
                "action": action,
                "resource_type": resource_type,
                "limit": limit
            }
        }
        
        return ResponseFormatter.success(data=response_data)
        
    except Exception as e:
        return ResponseFormatter.internal_error(f"Failed to search audit log: {str(e)}")


def handle_export_audit_log(
    event: dict,
    context: Any,
    audit_helper: AuditHelper,
    s3_helper: S3Helper,
    user_context: Any
) -> dict:
    """
    Export audit log entries to S3 - Requirement 25.6
    
    Request Body:
    {
        "start_date": "2024-01-01T00:00:00Z",
        "end_date": "2024-01-31T23:59:59Z",
        "format": "json"  // Currently only JSON supported
    }
    """
    try:
        if not s3_helper:
            return ResponseFormatter.internal_error("S3 service not available")
        
        # Parse request body
        try:
            body = json.loads(event.get("body", "{}"))
        except json.JSONDecodeError:
            return ResponseFormatter.validation_error("Invalid JSON in request body")
        
        # Extract parameters
        start_date = body.get("start_date")
        end_date = body.get("end_date")
        export_format = body.get("format", "json")
        
        # Validate required parameters
        if not start_date or not end_date:
            return ResponseFormatter.validation_error(
                "start_date and end_date are required"
            )
        
        # Validate date format
        try:
            start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        except ValueError:
            return ResponseFormatter.validation_error(
                "Dates must be in ISO 8601 format"
            )
        
        # Validate date range (max 1 year)
        if (end_dt - start_dt).days > 365:
            return ResponseFormatter.validation_error(
                "Export date range cannot exceed 1 year"
            )
        
        # Validate format
        if export_format not in ["json"]:
            return ResponseFormatter.validation_error(
                "Only 'json' format is currently supported"
            )
        
        # Generate S3 key
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        s3_key = f"tenants/{user_context.tenant_id}/audit-exports/{timestamp}_audit_export.json"
        
        # Export audit log
        s3_url = audit_helper.export_audit_log(
            tenant_id=user_context.tenant_id,
            start_date=start_date,
            end_date=end_date,
            s3_bucket=S3_BUCKET,
            s3_key=s3_key
        )
        
        # Log the export action
        audit_helper.log_system_event(
            tenant_id=user_context.tenant_id,
            event_type="AuditExport",
            action="Export",
            resource_type="AuditLog",
            resource_id=s3_key,
            user_id=user_context.user_id,
            user_email=user_context.email,
            metadata={
                "date_range": {
                    "start": start_date,
                    "end": end_date
                },
                "export_format": export_format,
                "s3_location": s3_url
            }
        )
        
        response_data = {
            "export_id": timestamp,
            "s3_url": s3_url,
            "s3_key": s3_key,
            "message": "Audit log export completed successfully",
            "date_range": {
                "start": start_date,
                "end": end_date
            },
            "format": export_format,
            "exported_at": datetime.utcnow().isoformat() + "Z"
        }
        
        return ResponseFormatter.success(data=response_data)
        
    except Exception as e:
        return ResponseFormatter.internal_error(f"Failed to export audit log: {str(e)}")


def handle_get_audit_statistics(
    event: dict,
    context: Any,
    audit_helper: AuditHelper,
    user_context: Any
) -> dict:
    """
    Get audit log statistics for dashboard display
    """
    try:
        # Get statistics for the last 30 days
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=30)
        
        start_date_str = start_date.isoformat() + "Z"
        end_date_str = end_date.isoformat() + "Z"
        
        # Get recent audit entries
        recent_entries = audit_helper.search_audit_log(
            tenant_id=user_context.tenant_id,
            start_date=start_date_str,
            end_date=end_date_str,
            limit=1000
        )
        
        # Calculate statistics
        stats = {
            "total_entries_30_days": len(recent_entries),
            "authentication_events": len([e for e in recent_entries if e.get("event_type") == "Authentication"]),
            "data_access_events": len([e for e in recent_entries if e.get("event_type") == "DataAccess"]),
            "data_modification_events": len([e for e in recent_entries if e.get("event_type") == "DataModification"]),
            "unique_users": len(set(e.get("user_id") for e in recent_entries if e.get("user_id"))),
            "most_active_users": [],
            "most_common_actions": []
        }
        
        # Calculate most active users
        user_counts = {}
        action_counts = {}
        
        for entry in recent_entries:
            user_id = entry.get("user_id")
            action = entry.get("action")
            
            if user_id:
                user_counts[user_id] = user_counts.get(user_id, 0) + 1
            if action:
                action_counts[action] = action_counts.get(action, 0) + 1
        
        # Top 5 most active users
        stats["most_active_users"] = [
            {"user_id": user_id, "activity_count": count}
            for user_id, count in sorted(user_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        ]
        
        # Top 5 most common actions
        stats["most_common_actions"] = [
            {"action": action, "count": count}
            for action, count in sorted(action_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        ]
        
        return ResponseFormatter.success(
            data={**stats, "message": "Audit statistics retrieved successfully"}
        )
        
    except Exception as e:
        return ResponseFormatter.internal_error(f"Failed to get audit statistics: {str(e)}")