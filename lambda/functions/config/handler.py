"""Configuration Management Lambda function handler"""
import os
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
import boto3
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.dynamodb_helper import DynamoDBHelper
from utils.s3_helper import S3Helper

# Initialize environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
BUCKET_NAME = os.environ.get("BUCKET_NAME")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME) if TABLE_NAME else None
audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME) if AUDIT_TABLE_NAME else None
s3_helper = S3Helper(bucket_name=BUCKET_NAME) if BUCKET_NAME else None


# Configuration schema for validation
CONFIG_SCHEMA = {
    "hospital_name": {"type": str, "required": True, "min_length": 1, "max_length": 200},
    "bed_count": {"type": int, "required": True, "min": 1, "max": 10000},
    "departments": {"type": list, "required": True, "min_items": 1},
    "subscription_tier": {"type": str, "required": True, "allowed_values": ["Basic", "Standard", "Premium", "Enterprise"]},
    "features_enabled": {"type": dict, "required": False},
    "notification_settings": {"type": dict, "required": False},
    "ai_settings": {"type": dict, "required": False},
}


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for configuration management endpoints"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/config/parse" in path:
        if http_method == "POST":
            return handle_parse_configuration(event, context)
    elif "/config/validate" in path:
        if http_method == "POST":
            return handle_validate_configuration(event, context)
    elif "/config/format" in path:
        if http_method == "POST":
            return handle_format_configuration(event, context)
    elif "/config" in path:
        if http_method == "GET":
            return handle_get_configuration(event, context)
        elif http_method == "PUT":
            return handle_update_configuration(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_parse_configuration(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Parse configuration file into Configuration object
    
    Requirements: 30.1
    """
    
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
    
    # Get configuration file content
    config_content = body.get("config_content")
    
    if not config_content:
        return ResponseFormatter.validation_error(
            message="config_content is required",
            request_id=request_id,
        )
    
    try:
        # Parse configuration content
        config_obj = parse_configuration(config_content)
        
        return ResponseFormatter.success(
            data={
                "configuration": config_obj,
                "parsed_at": datetime.utcnow().isoformat() + "Z",
            },
            request_id=request_id,
        )
        
    except ValueError as e:
        return ResponseFormatter.validation_error(
            message=f"Configuration parsing error: {str(e)}",
            request_id=request_id,
        )
    except Exception as e:
        print(f"Configuration parsing error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to parse configuration",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_validate_configuration(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Validate configuration values against schemas
    
    Requirements: 30.3
    """
    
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
    
    # Get configuration object
    config_obj = body.get("configuration")
    
    if not config_obj:
        return ResponseFormatter.validation_error(
            message="configuration is required",
            request_id=request_id,
        )
    
    try:
        # Validate configuration
        validation_result = validate_configuration(config_obj)
        
        if validation_result["is_valid"]:
            return ResponseFormatter.success(
                data={
                    "is_valid": True,
                    "message": "Configuration is valid",
                },
                request_id=request_id,
            )
        else:
            return ResponseFormatter.validation_error(
                message="Configuration validation failed",
                details=validation_result["errors"],
                request_id=request_id,
            )
        
    except Exception as e:
        print(f"Configuration validation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to validate configuration",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_format_configuration(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Format Configuration object back to file format
    
    Requirements: 30.4
    """
    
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
    
    # Get configuration object
    config_obj = body.get("configuration")
    
    if not config_obj:
        return ResponseFormatter.validation_error(
            message="configuration is required",
            request_id=request_id,
        )
    
    try:
        # Format configuration
        config_content = format_configuration(config_obj)
        
        return ResponseFormatter.success(
            data={
                "config_content": config_content,
                "formatted_at": datetime.utcnow().isoformat() + "Z",
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Configuration formatting error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to format configuration",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_configuration(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Get current tenant configuration"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get current configuration from DynamoDB
        pk = f"TENANT#{tenant_id}#CONFIG"
        sk = "CURRENT"
        
        config_item = db_helper.get_item(tenant_id, pk, sk)
        
        if not config_item:
            return ResponseFormatter.not_found(
                message="Configuration not found",
                request_id=request_id,
            )
        
        # Format response
        config_data = {
            "tenant_id": config_item.get("tenant_id"),
            "version": config_item.get("version"),
            "hospital_name": config_item.get("hospital_name"),
            "bed_count": config_item.get("bed_count"),
            "departments": config_item.get("departments", []),
            "subscription_tier": config_item.get("subscription_tier"),
            "features_enabled": config_item.get("features_enabled", {}),
            "notification_settings": config_item.get("notification_settings", {}),
            "ai_settings": config_item.get("ai_settings", {}),
            "updated_at": config_item.get("updated_at"),
            "updated_by": config_item.get("updated_by"),
        }
        
        return ResponseFormatter.success(
            data=config_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Configuration retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve configuration",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
@audit_log(action="Update", resource_type="Configuration")
def handle_update_configuration(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Update tenant configuration
    
    Requirements: 21.5, 30.6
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
    
    # Get configuration updates
    config_updates = body.get("configuration")
    
    if not config_updates:
        return ResponseFormatter.validation_error(
            message="configuration is required",
            request_id=request_id,
        )
    
    try:
        # Validate configuration
        validation_result = validate_configuration(config_updates)
        
        if not validation_result["is_valid"]:
            return ResponseFormatter.validation_error(
                message="Configuration validation failed",
                details=validation_result["errors"],
                request_id=request_id,
            )
        
        # Get current configuration
        pk = f"TENANT#{tenant_id}#CONFIG"
        sk = "CURRENT"
        
        current_config = db_helper.get_item(tenant_id, pk, sk)
        current_version = current_config.get("version", 0) if current_config else 0
        new_version = current_version + 1
        
        # Create new configuration record
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        config_item = {
            "PK": pk,
            "SK": "CURRENT",
            "GSI1PK": f"TENANT#{tenant_id}#CONFIGS",
            "GSI1SK": f"TIMESTAMP#{timestamp}",
            "tenant_id": tenant_id,
            "version": new_version,
            "hospital_name": config_updates.get("hospital_name"),
            "bed_count": config_updates.get("bed_count"),
            "departments": config_updates.get("departments", []),
            "subscription_tier": config_updates.get("subscription_tier"),
            "features_enabled": config_updates.get("features_enabled", {}),
            "notification_settings": config_updates.get("notification_settings", {}),
            "ai_settings": config_updates.get("ai_settings", {}),
            "updated_at": timestamp,
            "updated_by": user_id,
        }
        
        db_helper.put_item(tenant_id, config_item)
        
        # Store versioned configuration
        versioned_config = config_item.copy()
        versioned_config["SK"] = f"VERSION#{new_version}"
        db_helper.put_item(tenant_id, versioned_config)
        
        # Store configuration in S3
        config_content = format_configuration(config_updates)
        s3_key = f"configurations/config-{new_version}.json"
        
        s3_helper.upload_file(
            tenant_id=tenant_id,
            file_content=config_content.encode("utf-8"),
            key=s3_key,
            content_type="application/json",
            metadata={
                "version": str(new_version),
                "updated_by": user_id,
                "updated_at": timestamp,
            },
        )
        
        # Log configuration change to audit table (Requirement 30.6)
        _log_configuration_change(
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_context.email,
            old_version=current_version,
            new_version=new_version,
            changes=config_updates,
            event=event,
        )
        
        return ResponseFormatter.success(
            data={
                "tenant_id": tenant_id,
                "version": new_version,
                "configuration": config_updates,
                "s3_key": s3_key,
                "updated_at": timestamp,
                "updated_by": user_id,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Configuration update error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to update configuration",
            request_id=request_id,
        )


def parse_configuration(config_content: str) -> Dict[str, Any]:
    """
    Parse configuration file content into Configuration object
    
    Requirements: 30.1, 30.2
    
    Args:
        config_content: Configuration file content (JSON or YAML format)
        
    Returns:
        Configuration object as dictionary
        
    Raises:
        ValueError: If configuration content is invalid
    """
    try:
        # Try parsing as JSON first
        config_obj = json.loads(config_content)
        return config_obj
    except json.JSONDecodeError as e:
        # If JSON parsing fails, try YAML (if needed in future)
        raise ValueError(f"Invalid configuration format at line {e.lineno}: {e.msg}")


def validate_configuration(config_obj: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate configuration object against schema
    
    Requirements: 30.3
    
    Args:
        config_obj: Configuration object to validate
        
    Returns:
        Dictionary with validation result: {"is_valid": bool, "errors": list}
    """
    errors = []
    
    # Validate each field against schema
    for field_name, field_schema in CONFIG_SCHEMA.items():
        field_value = config_obj.get(field_name)
        
        # Check required fields
        if field_schema.get("required") and field_value is None:
            errors.append(f"Required field '{field_name}' is missing")
            continue
        
        # Skip validation if field is optional and not provided
        if field_value is None:
            continue
        
        # Check type
        expected_type = field_schema["type"]
        if not isinstance(field_value, expected_type):
            errors.append(f"Field '{field_name}' must be of type {expected_type.__name__}")
            continue
        
        # Type-specific validations
        if expected_type == str:
            min_length = field_schema.get("min_length")
            max_length = field_schema.get("max_length")
            
            if min_length and len(field_value) < min_length:
                errors.append(f"Field '{field_name}' must be at least {min_length} characters")
            
            if max_length and len(field_value) > max_length:
                errors.append(f"Field '{field_name}' must be at most {max_length} characters")
            
            allowed_values = field_schema.get("allowed_values")
            if allowed_values and field_value not in allowed_values:
                errors.append(f"Field '{field_name}' must be one of: {', '.join(allowed_values)}")
        
        elif expected_type == int:
            min_value = field_schema.get("min")
            max_value = field_schema.get("max")
            
            if min_value is not None and field_value < min_value:
                errors.append(f"Field '{field_name}' must be at least {min_value}")
            
            if max_value is not None and field_value > max_value:
                errors.append(f"Field '{field_name}' must be at most {max_value}")
        
        elif expected_type == list:
            min_items = field_schema.get("min_items")
            
            if min_items and len(field_value) < min_items:
                errors.append(f"Field '{field_name}' must have at least {min_items} items")
    
    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
    }


def format_configuration(config_obj: Dict[str, Any]) -> str:
    """
    Format Configuration object back to file content
    
    Requirements: 30.4
    
    Args:
        config_obj: Configuration object to format
        
    Returns:
        Configuration file content as JSON string
    """
    # Format as pretty-printed JSON
    config_content = json.dumps(config_obj, indent=2, sort_keys=True)
    return config_content


def _log_configuration_change(
    tenant_id: str,
    user_id: str,
    user_email: str,
    old_version: int,
    new_version: int,
    changes: Dict[str, Any],
    event: Dict[str, Any],
) -> None:
    """
    Log configuration change to audit table
    
    Requirements: 30.6
    """
    try:
        audit_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        year_month = datetime.utcnow().strftime("%Y-%m")
        
        audit_entry = {
            "PK": f"TENANT#{tenant_id}#AUDIT#{year_month}",
            "SK": f"TIMESTAMP#{timestamp}#{audit_id}",
            "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI1SK": f"USER#{user_id}#TIMESTAMP#{timestamp}",
            "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI2SK": f"ACTION#ConfigurationUpdate#TIMESTAMP#{timestamp}",
            "audit_id": audit_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "user_email": user_email,
            "event_type": "Configuration",
            "action": "ConfigurationUpdate",
            "resource_type": "Configuration",
            "resource_id": tenant_id,
            "ip_address": event.get("requestContext", {}).get("identity", {}).get("sourceIp", "unknown"),
            "user_agent": event.get("headers", {}).get("User-Agent", "unknown"),
            "timestamp": timestamp,
            "metadata": {
                "old_version": old_version,
                "new_version": new_version,
                "changes": changes,
            },
            "is_immutable": True,
        }
        
        audit_helper.put_item(tenant_id, audit_entry)
        print(f"Configuration change logged to audit table")
        
    except Exception as e:
        print(f"Failed to log configuration change: {str(e)}")
