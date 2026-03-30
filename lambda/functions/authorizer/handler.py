"""API Gateway Custom Authorizer Lambda function"""
import os
import json
from typing import Dict, Any, List
from utils.jwt_helper import JWTHelper, UserContext

# Initialize JWT helper
jwt_helper = JWTHelper()

# RBAC configuration - maps endpoints to allowed roles
RBAC_RULES = {
    # Admin endpoints
    "/admin/*": ["Administrator", "Hospital_Owner"],
    "/admin/users": ["Administrator"],
    "/admin/users/*": ["Administrator"],
    
    # Doctor endpoints
    "/patients/*": ["Administrator", "Doctor"],
    
    # Billing endpoints
    "/billing/*": ["Administrator", "Billing_Staff", "Hospital_Owner"],
    
    # Inventory endpoints
    "/inventory/*": ["Administrator", "Inventory_Manager", "Pharmacy_Staff"],
    "/inventory/alerts/expiry": ["Administrator", "Pharmacy_Staff"],
    
    # AI endpoints
    "/ai/*": ["Administrator", "Doctor", "Hospital_Owner"],
    
    # Report endpoints
    "/reports": ["Administrator", "Hospital_Owner"],
    "/reports/*": ["Administrator", "Hospital_Owner"],
}


def match_endpoint_pattern(path: str, pattern: str) -> bool:
    """Check if path matches endpoint pattern with wildcard support"""
    if pattern == path:
        return True
    
    if pattern.endswith("/*"):
        prefix = pattern[:-2]
        return path.startswith(prefix)
    
    return False


def get_allowed_roles(path: str, method: str) -> List[str]:
    """Get allowed roles for a given endpoint path and method"""
    # Find matching RBAC rule
    for pattern, roles in RBAC_RULES.items():
        if match_endpoint_pattern(path, pattern):
            return roles
    
    # Default: no access (empty list means deny)
    return []


def generate_policy(
    principal_id: str,
    effect: str,
    resource: str,
    context: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    Generate IAM policy for API Gateway
    
    Args:
        principal_id: User identifier
        effect: "Allow" or "Deny"
        resource: API Gateway resource ARN
        context: Additional context to pass to Lambda
        
    Returns:
        IAM policy document
    """
    policy = {
        "principalId": principal_id,
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Action": "execute-api:Invoke",
                    "Effect": effect,
                    "Resource": resource,
                }
            ],
        },
    }
    
    if context:
        # Context values must be strings, numbers, or booleans
        policy["context"] = {
            k: str(v) if not isinstance(v, (str, int, float, bool)) else v
            for k, v in context.items()
        }
    
    return policy


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Custom authorizer Lambda handler
    
    Validates JWT token and enforces RBAC based on endpoint and user role
    """
    
    try:
        # Extract token from Authorization header
        token = event.get("authorizationToken", "")
        if not token:
            raise ValueError("Missing authorization token")
        
        # Remove 'Bearer ' prefix if present
        if token.startswith("Bearer "):
            token = token[7:]
        
        # Validate token and extract user context
        user_context = jwt_helper.extract_user_context(token)
        
        # Get method ARN for policy generation
        method_arn = event.get("methodArn", "")
        
        # Extract path and method from method ARN
        # Format: arn:aws:execute-api:region:account:api-id/stage/method/resource
        arn_parts = method_arn.split(":")
        if len(arn_parts) >= 6:
            api_gateway_arn_parts = arn_parts[5].split("/")
            if len(api_gateway_arn_parts) >= 3:
                method = api_gateway_arn_parts[2]
                path = "/" + "/".join(api_gateway_arn_parts[3:]) if len(api_gateway_arn_parts) > 3 else "/"
            else:
                path = "/"
                method = "GET"
        else:
            path = "/"
            method = "GET"
        
        # Check RBAC - get allowed roles for this endpoint
        allowed_roles = get_allowed_roles(path, method)
        
        # If no specific rules, deny by default
        if not allowed_roles:
            print(f"No RBAC rule found for path: {path}, denying access")
            return generate_policy(
                principal_id=user_context.user_id,
                effect="Deny",
                resource=method_arn,
            )
        
        # Check if user's role is in allowed roles
        if user_context.role not in allowed_roles:
            print(
                f"User {user_context.user_id} with role {user_context.role} "
                f"denied access to {path}. Allowed roles: {allowed_roles}"
            )
            return generate_policy(
                principal_id=user_context.user_id,
                effect="Deny",
                resource=method_arn,
            )
        
        # User is authorized - generate Allow policy
        print(
            f"User {user_context.user_id} with role {user_context.role} "
            f"authorized for {path}"
        )
        
        # Create wildcard resource to allow all methods on this API
        # This allows the policy to be cached for subsequent requests
        resource_parts = method_arn.split("/")
        wildcard_resource = "/".join(resource_parts[:2]) + "/*"
        
        return generate_policy(
            principal_id=user_context.user_id,
            effect="Allow",
            resource=wildcard_resource,
            context={
                "user_id": user_context.user_id,
                "tenant_id": user_context.tenant_id,
                "role": user_context.role,
                "email": user_context.email,
            },
        )
        
    except ValueError as e:
        # Invalid token or missing claims
        print(f"Authorization failed: {str(e)}")
        raise Exception("Unauthorized")  # API Gateway expects "Unauthorized" exception
    except Exception as e:
        # Unexpected error
        print(f"Authorizer error: {str(e)}")
        raise Exception("Unauthorized")
