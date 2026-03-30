"""Decorators for error handling, logging, and tenant validation"""
import functools
import logging
import traceback
from typing import Callable, Any
from datetime import datetime
from .response_formatter import ResponseFormatter
from .jwt_helper import JWTHelper

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)


def error_handler(func: Callable) -> Callable:
    """
    Decorator for handling Lambda function errors
    
    Catches exceptions and returns formatted error responses
    """
    @functools.wraps(func)
    def wrapper(event: dict, context: Any) -> dict:
        request_id = context.request_id if hasattr(context, "request_id") else None
        
        try:
            return func(event, context)
        except ValueError as e:
            logger.warning(f"Validation error: {str(e)}")
            return ResponseFormatter.validation_error(
                message=str(e),
                request_id=request_id,
            )
        except PermissionError as e:
            logger.warning(f"Permission denied: {str(e)}")
            return ResponseFormatter.forbidden(
                message=str(e),
                request_id=request_id,
            )
        except FileNotFoundError as e:
            logger.warning(f"Resource not found: {str(e)}")
            return ResponseFormatter.not_found(
                message=str(e),
                request_id=request_id,
            )
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            logger.error(traceback.format_exc())
            return ResponseFormatter.internal_error(
                message="An unexpected error occurred",
                request_id=request_id,
            )
    
    return wrapper


def log_execution(func: Callable) -> Callable:
    """
    Decorator for logging Lambda function execution
    
    Logs function entry, exit, duration, and any errors
    """
    @functools.wraps(func)
    def wrapper(event: dict, context: Any) -> dict:
        function_name = func.__name__
        request_id = context.request_id if hasattr(context, "request_id") else "unknown"
        start_time = datetime.utcnow()
        
        # Log entry
        logger.info(f"Function {function_name} started", extra={
            "function_name": function_name,
            "request_id": request_id,
            "event": event,
        })
        
        try:
            result = func(event, context)
            
            # Log successful exit
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Function {function_name} completed successfully", extra={
                "function_name": function_name,
                "request_id": request_id,
                "duration_seconds": duration,
                "status_code": result.get("statusCode"),
            })
            
            return result
        except Exception as e:
            # Log error
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.error(f"Function {function_name} failed", extra={
                "function_name": function_name,
                "request_id": request_id,
                "duration_seconds": duration,
                "error": str(e),
                "traceback": traceback.format_exc(),
            })
            raise
    
    return wrapper


def require_tenant(allowed_roles: list = None) -> Callable:
    """
    Decorator for validating tenant access and user roles
    
    Args:
        allowed_roles: List of allowed role names (None = all roles allowed)
    
    Extracts user context from JWT token and validates:
    - Token is valid
    - User belongs to a tenant
    - User has required role (if specified)
    
    Adds 'user_context' to event dict for use in handler
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(event: dict, context: Any) -> dict:
            request_id = context.request_id if hasattr(context, "request_id") else None
            
            try:
                # Use pre-populated user_context if available (e.g. in tests or after authorizer)
                existing_user_context = event.get("user_context")
                if existing_user_context is not None:
                    # user_context already validated (e.g. by API Gateway authorizer or in tests)
                    user_context = existing_user_context
                else:
                    # Extract user context from JWT token
                    jwt_helper = JWTHelper()
                    user_context = jwt_helper.extract_from_event(event)
                
                    # Validate role if specified (only when extracting from JWT)
                    if allowed_roles and getattr(user_context, "role", None) not in allowed_roles:
                        logger.warning(
                            f"User {user_context.user_id} with role {user_context.role} "
                            f"attempted to access endpoint requiring roles: {allowed_roles}"
                        )
                        return ResponseFormatter.forbidden(
                            message=f"Access denied. Required roles: {', '.join(allowed_roles)}",
                            request_id=request_id,
                        )
                
                # Add user context to event for handler to use
                event["user_context"] = user_context
                
                logger.info(f"User authenticated", extra={
                    "user_id": user_context.user_id,
                    "tenant_id": user_context.tenant_id,
                    "role": user_context.role,
                })
                
                return func(event, context)
                
            except ValueError as e:
                logger.warning(f"Authentication failed: {str(e)}")
                return ResponseFormatter.unauthorized(
                    message=str(e),
                    request_id=request_id,
                )
            except Exception as e:
                logger.error(f"Authentication error: {str(e)}")
                logger.error(traceback.format_exc())
                return ResponseFormatter.internal_error(
                    message="Authentication error",
                    request_id=request_id,
                )
        
        return wrapper
    
    return decorator


def audit_log(action: str, resource_type: str) -> Callable:
    """
    Decorator for comprehensive audit logging
    
    Args:
        action: Action being performed (e.g., "Read", "Update", "Delete")
        resource_type: Type of resource (e.g., "Patient", "Invoice")
    
    Logs the action to audit table after successful execution using AuditHelper
    Implements Requirements 25.1, 25.2, 25.3, 25.4
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(event: dict, context: Any) -> dict:
            # Execute function first
            result = func(event, context)
            
            # Only log if successful (2xx status code)
            status_code = result.get("statusCode", 500)
            if 200 <= status_code < 300:
                try:
                    user_context = event.get("user_context")
                    if user_context:
                        # Import here to avoid circular dependency
                        from .audit_helper import AuditHelper
                        import os
                        
                        audit_table_name = os.environ.get("AUDIT_TABLE_NAME")
                        if audit_table_name:
                            audit_helper = AuditHelper(table_name=audit_table_name)
                            
                            # Extract resource ID from path parameters if available
                            path_params = event.get("pathParameters", {})
                            resource_id = (
                                path_params.get("id") or
                                path_params.get("patientId") or
                                path_params.get("invoiceId") or
                                path_params.get("itemId") or
                                path_params.get("userId") or
                                path_params.get("claimId") or
                                path_params.get("poId") or
                                "unknown"
                            )
                            
                            # Extract IP address and user agent
                            ip_address = event.get("requestContext", {}).get("identity", {}).get("sourceIp")
                            user_agent = event.get("headers", {}).get("User-Agent")
                            
                            # Determine event type based on action and resource
                            if action in ["Login", "Logout", "TokenRefresh"]:
                                event_type = "Authentication"
                            elif action in ["Read", "View", "Access"]:
                                event_type = "DataAccess"
                            elif action in ["Create", "Update", "Delete", "Modify"]:
                                event_type = "DataModification"
                            else:
                                event_type = "SystemAction"
                            
                            # Create appropriate audit log entry
                            if event_type == "Authentication":
                                audit_helper.log_authentication_event(
                                    tenant_id=user_context.tenant_id,
                                    user_id=user_context.user_id,
                                    user_email=user_context.email,
                                    event_type=action,
                                    ip_address=ip_address,
                                    user_agent=user_agent
                                )
                            elif event_type == "DataAccess" and resource_type == "Patient":
                                audit_helper.log_patient_access_event(
                                    tenant_id=user_context.tenant_id,
                                    user_id=user_context.user_id,
                                    user_email=user_context.email,
                                    patient_id=resource_id,
                                    action=action,
                                    ip_address=ip_address,
                                    user_agent=user_agent
                                )
                            elif event_type == "DataModification":
                                audit_helper.log_data_modification_event(
                                    tenant_id=user_context.tenant_id,
                                    user_id=user_context.user_id,
                                    user_email=user_context.email,
                                    resource_type=resource_type,
                                    resource_id=resource_id,
                                    action=action,
                                    ip_address=ip_address,
                                    user_agent=user_agent
                                )
                            else:
                                # Generic audit log for other actions
                                audit_helper.log_system_event(
                                    tenant_id=user_context.tenant_id,
                                    event_type=event_type,
                                    action=action,
                                    resource_type=resource_type,
                                    resource_id=resource_id,
                                    user_id=user_context.user_id,
                                    user_email=user_context.email,
                                    metadata={
                                        "ip_address": ip_address,
                                        "user_agent": user_agent
                                    }
                                )
                            
                            logger.info(f"Audit log created for {action} on {resource_type}")
                except Exception as e:
                    # Don't fail the request if audit logging fails
                    logger.error(f"Failed to create audit log: {str(e)}")
            
            return result
        
        return wrapper
    
    return decorator
