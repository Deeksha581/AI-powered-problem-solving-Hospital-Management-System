"""Authentication Lambda function handler"""
import os
import json
import boto3
from datetime import datetime
from typing import Dict, Any
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution
from utils.dynamodb_helper import DynamoDBHelper
from utils.audit_helper import AuditHelper

# Initialize AWS clients
cognito_client = boto3.client("cognito-idp")
USER_POOL_ID = os.environ.get("USER_POOL_ID")
CLIENT_ID = os.environ.get("CLIENT_ID")
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)
audit_helper = AuditHelper(table_name=AUDIT_TABLE_NAME)


def log_auth_event(
    tenant_id: str,
    user_id: str,
    email: str,
    action: str,
    success: bool,
    ip_address: str = None,
    user_agent: str = None,
    error_message: str = None,
):
    """Log authentication event using comprehensive audit helper - Requirement 25.1"""
    try:
        metadata = {
            "success": success,
            "error_message": error_message
        }
        
        if success:
            audit_helper.log_authentication_event(
                tenant_id=tenant_id,
                user_id=user_id,
                user_email=email,
                event_type=action,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata=metadata
            )
        else:
            # For failed attempts, still log but with failure metadata
            audit_helper.log_authentication_event(
                tenant_id=tenant_id or "unknown",
                user_id=user_id or "unknown",
                user_email=email,
                event_type=f"{action}Failed",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata=metadata
            )
    except Exception as e:
        print(f"Failed to log auth event: {str(e)}")


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for authentication endpoints"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Get IP and user agent for audit logging
    ip_address = event.get("requestContext", {}).get("identity", {}).get("sourceIp")
    user_agent = event.get("headers", {}).get("User-Agent")
    
    # Route to appropriate handler
    if http_method == "POST":
        if path.endswith("/login"):
            return handle_login(event, request_id, ip_address, user_agent)
        elif path.endswith("/refresh"):
            return handle_refresh(event, request_id, ip_address, user_agent)
        elif path.endswith("/logout"):
            return handle_logout(event, request_id, ip_address, user_agent)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


def handle_login(event: Dict[str, Any], request_id: str, ip_address: str, user_agent: str) -> Dict[str, Any]:
    """Handle user login with Cognito authentication"""
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    username = body.get("username")
    password = body.get("password")
    
    if not username or not password:
        return ResponseFormatter.validation_error(
            message="Username and password are required",
            request_id=request_id,
        )
    
    try:
        # Authenticate with Cognito
        response = cognito_client.initiate_auth(
            ClientId=CLIENT_ID,
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={
                "USERNAME": username,
                "PASSWORD": password,
            },
        )
        
        # Get authentication result
        auth_result = response.get("AuthenticationResult")
        if not auth_result:
            return ResponseFormatter.error(
                error_code="AUTHENTICATION_FAILED",
                message="Authentication failed",
                status_code=401,
                request_id=request_id,
            )
        
        # Get user attributes to extract tenant_id and role
        user_response = cognito_client.get_user(
            AccessToken=auth_result["AccessToken"]
        )
        
        # Extract user attributes
        user_attributes = {attr["Name"]: attr["Value"] for attr in user_response["UserAttributes"]}
        user_id = user_attributes.get("sub")
        email = user_attributes.get("email")
        tenant_id = user_attributes.get("custom:tenant_id")
        role = user_attributes.get("custom:role")
        
        if not tenant_id or not role:
            return ResponseFormatter.error(
                error_code="INVALID_USER_ATTRIBUTES",
                message="User missing required attributes (tenant_id or role)",
                status_code=400,
                request_id=request_id,
            )
        
        # Log successful login
        log_auth_event(
            tenant_id=tenant_id,
            user_id=user_id,
            email=email,
            action="Login",
            success=True,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        
        # Return tokens and user info
        return ResponseFormatter.success(
            data={
                "access_token": auth_result["AccessToken"],
                "id_token": auth_result["IdToken"],
                "refresh_token": auth_result["RefreshToken"],
                "expires_in": auth_result["ExpiresIn"],
                "token_type": auth_result["TokenType"],
                "user": {
                    "user_id": user_id,
                    "email": email,
                    "tenant_id": tenant_id,
                    "role": role,
                },
            },
            request_id=request_id,
        )
        
    except cognito_client.exceptions.NotAuthorizedException as e:
        # Log failed login attempt
        try:
            # Try to get user info for failed login
            user_response = cognito_client.admin_get_user(
                UserPoolId=USER_POOL_ID,
                Username=username,
            )
            user_attributes = {attr["Name"]: attr["Value"] for attr in user_response["UserAttributes"]}
            tenant_id = user_attributes.get("custom:tenant_id", "unknown")
            user_id = user_attributes.get("sub", "unknown")
            email = user_attributes.get("email", username)
        except:
            tenant_id = "unknown"
            user_id = "unknown"
            email = username
        
        log_auth_event(
            tenant_id=tenant_id,
            user_id=user_id,
            email=email,
            action="Login",
            success=False,
            ip_address=ip_address,
            user_agent=user_agent,
            error_message="Invalid credentials",
        )
        
        return ResponseFormatter.unauthorized(
            message="Invalid username or password",
            request_id=request_id,
        )
    except cognito_client.exceptions.UserNotFoundException:
        # Log failed login attempt with unknown user
        log_auth_event(
            tenant_id="unknown",
            user_id="unknown",
            email=username,
            action="Login",
            success=False,
            ip_address=ip_address,
            user_agent=user_agent,
            error_message="User not found",
        )
        
        return ResponseFormatter.unauthorized(
            message="Invalid username or password",
            request_id=request_id,
        )
    except Exception as e:
        print(f"Login error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Login failed",
            request_id=request_id,
        )


def handle_refresh(event: Dict[str, Any], request_id: str, ip_address: str, user_agent: str) -> Dict[str, Any]:
    """Handle token refresh"""
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    refresh_token = body.get("refresh_token")
    
    if not refresh_token:
        return ResponseFormatter.validation_error(
            message="Refresh token is required",
            request_id=request_id,
        )
    
    try:
        # Refresh token with Cognito
        response = cognito_client.initiate_auth(
            ClientId=CLIENT_ID,
            AuthFlow="REFRESH_TOKEN_AUTH",
            AuthParameters={
                "REFRESH_TOKEN": refresh_token,
            },
        )
        
        # Get authentication result
        auth_result = response.get("AuthenticationResult")
        if not auth_result:
            return ResponseFormatter.error(
                error_code="TOKEN_REFRESH_FAILED",
                message="Token refresh failed",
                status_code=401,
                request_id=request_id,
            )
        
        # Get user info from new access token
        user_response = cognito_client.get_user(
            AccessToken=auth_result["AccessToken"]
        )
        
        user_attributes = {attr["Name"]: attr["Value"] for attr in user_response["UserAttributes"]}
        user_id = user_attributes.get("sub")
        email = user_attributes.get("email")
        tenant_id = user_attributes.get("custom:tenant_id")
        
        # Log token refresh
        log_auth_event(
            tenant_id=tenant_id,
            user_id=user_id,
            email=email,
            action="TokenRefresh",
            success=True,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        
        # Return new tokens
        return ResponseFormatter.success(
            data={
                "access_token": auth_result["AccessToken"],
                "id_token": auth_result["IdToken"],
                "expires_in": auth_result["ExpiresIn"],
                "token_type": auth_result["TokenType"],
            },
            request_id=request_id,
        )
        
    except cognito_client.exceptions.NotAuthorizedException:
        return ResponseFormatter.unauthorized(
            message="Invalid or expired refresh token",
            request_id=request_id,
        )
    except Exception as e:
        print(f"Token refresh error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Token refresh failed",
            request_id=request_id,
        )


def handle_logout(event: Dict[str, Any], request_id: str, ip_address: str, user_agent: str) -> Dict[str, Any]:
    """Handle user logout"""
    
    # Get access token from Authorization header
    headers = event.get("headers", {})
    auth_header = headers.get("Authorization") or headers.get("authorization")
    
    if not auth_header:
        return ResponseFormatter.validation_error(
            message="Authorization header is required",
            request_id=request_id,
        )
    
    # Remove 'Bearer ' prefix if present
    access_token = auth_header.replace("Bearer ", "").strip()
    
    try:
        # Get user info before logout
        user_response = cognito_client.get_user(
            AccessToken=access_token
        )
        
        user_attributes = {attr["Name"]: attr["Value"] for attr in user_response["UserAttributes"]}
        user_id = user_attributes.get("sub")
        email = user_attributes.get("email")
        tenant_id = user_attributes.get("custom:tenant_id")
        
        # Sign out user globally (invalidates all tokens)
        cognito_client.global_sign_out(
            AccessToken=access_token
        )
        
        # Log logout
        log_auth_event(
            tenant_id=tenant_id,
            user_id=user_id,
            email=email,
            action="Logout",
            success=True,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        
        return ResponseFormatter.success(
            data={"message": "Logout successful"},
            request_id=request_id,
        )
        
    except cognito_client.exceptions.NotAuthorizedException:
        return ResponseFormatter.unauthorized(
            message="Invalid or expired access token",
            request_id=request_id,
        )
    except Exception as e:
        print(f"Logout error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Logout failed",
            request_id=request_id,
        )
