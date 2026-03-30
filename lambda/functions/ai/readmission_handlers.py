"""
Readmission Monitoring Endpoint Handlers for AI Service

These handlers should be integrated into handler.py
"""
from typing import Dict, Any
from utils.response_formatter import ResponseFormatter
from utils.decorators import require_tenant

# Import readmission monitoring functions
from readmission_functions import (
    get_readmission_metrics,
    calculate_readmission_rate,
)


@require_tenant(allowed_roles=["Administrator", "Doctor", "Hospital_Owner"])
def handle_get_readmission_metrics(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle readmission metrics retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get weeks parameter from query string
        query_params = event.get("queryStringParameters") or {}
        weeks = int(query_params.get("weeks", 4))
        
        # Get readmission metrics
        metrics_data = get_readmission_metrics(tenant_id, weeks)
        
        return ResponseFormatter.success(
            data={
                "metrics": metrics_data.get("metrics", []),
                "active_alerts": metrics_data.get("active_alerts", []),
                "trends": metrics_data.get("trends", {}),
                "period": metrics_data.get("period", {}),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Readmission metrics retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve readmission metrics",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_calculate_readmission_metrics(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle readmission rate calculation (HTTP POST or EventBridge)"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    try:
        # Support both HTTP POST and EventBridge formats
        if "requestContext" in event:
            # HTTP POST request
            user_context = event.get("user_context")
            tenant_id = user_context.tenant_id if user_context else None
        else:
            # EventBridge event
            detail = event.get("detail", {})
            tenant_id = detail.get("tenant_id")
        
        if not tenant_id:
            return ResponseFormatter.validation_error(
                message="tenant_id is required for readmission calculation",
                request_id=request_id,
            )
        
        # Calculate readmission rate
        result = calculate_readmission_rate(tenant_id)
        
        return ResponseFormatter.success(
            data={
                "message": "Readmission metrics calculated successfully",
                "tenant_id": tenant_id,
                "metric_id": result.get("metric_id"),
                "calculation_date": result.get("calculation_date"),
                "overall_rate": result.get("overall_rate"),
                "total_readmissions": result.get("total_readmissions"),
                "total_discharges": result.get("total_discharges"),
                "high_rate_categories": result.get("high_rate_categories", []),
                "alerts_generated": result.get("alerts_generated", 0),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Readmission calculation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to calculate readmission metrics",
            request_id=request_id,
        )
