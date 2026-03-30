"""Report generation Lambda function handler"""
import os
import json
from typing import Dict, Any
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution
from report_handlers import (
    handle_generate_report,
    handle_get_reports,
    handle_get_report_download_url,
    handle_scheduled_report_generation,
)


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for report generation endpoints"""
    
    # Check if this is an EventBridge scheduled event
    if event.get("source") == "aws.events":
        return handle_scheduled_report_generation(event, context)
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/reports/generate" in path:
        if http_method == "POST":
            return handle_generate_report(event, context)
    elif "/reports/" in path and "download" in path:
        if http_method == "GET":
            return handle_get_report_download_url(event, context)
    elif "/reports" in path:
        if http_method == "GET":
            return handle_get_reports(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )
