"""JWT validation and user context extraction utilities"""
import os
from typing import Optional, Dict, Any
from dataclasses import dataclass
import json
import requests
from jose import jwt, JWTError
from jose.exceptions import ExpiredSignatureError, JWTClaimsError


@dataclass
class UserContext:
    """User context extracted from JWT token"""
    user_id: str
    tenant_id: str
    role: str
    email: str
    groups: list
    token: str


class JWTHelper:
    """Helper class for JWT validation and user context extraction"""

    def __init__(self, user_pool_id: Optional[str] = None, region: Optional[str] = None):
        """
        Initialize JWT helper
        
        Args:
            user_pool_id: Cognito user pool ID (defaults to env var USER_POOL_ID)
            region: AWS region (defaults to env var AWS_REGION)
        """
        self.user_pool_id = user_pool_id or os.environ.get("USER_POOL_ID")
        self.region = region or os.environ.get("AWS_REGION", "us-east-1")
        
        if not self.user_pool_id:
            raise ValueError("USER_POOL_ID must be provided or set in environment")
        
        self.jwks_url = (
            f"https://cognito-idp.{self.region}.amazonaws.com/"
            f"{self.user_pool_id}/.well-known/jwks.json"
        )
        self._jwks = None

    def _get_jwks(self) -> Dict[str, Any]:
        """Fetch JWKS from Cognito (cached)"""
        if self._jwks is None:
            try:
                response = requests.get(self.jwks_url, timeout=5)
                response.raise_for_status()
                self._jwks = response.json()
            except requests.RequestException as e:
                raise RuntimeError(f"Failed to fetch JWKS: {str(e)}") from e
        return self._jwks

    def _get_signing_key(self, token: str) -> str:
        """Get signing key from JWKS for token"""
        try:
            # Decode header without verification to get kid
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            
            if not kid:
                raise ValueError("Token missing kid in header")
            
            # Find matching key in JWKS
            jwks = self._get_jwks()
            for key in jwks.get("keys", []):
                if key.get("kid") == kid:
                    return key
            
            raise ValueError(f"No matching key found for kid: {kid}")
        except JWTError as e:
            raise ValueError(f"Invalid token header: {str(e)}") from e

    def validate_token(self, token: str) -> Dict[str, Any]:
        """
        Validate JWT token and return claims
        
        Args:
            token: JWT token string
            
        Returns:
            Token claims dict
            
        Raises:
            ValueError: If token is invalid or expired
        """
        if not token:
            raise ValueError("Token is required")
        
        # Remove 'Bearer ' prefix if present
        if token.startswith("Bearer "):
            token = token[7:]
        
        try:
            # Get signing key
            signing_key = self._get_signing_key(token)
            
            # Verify and decode token
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                audience=None,  # Cognito doesn't use aud claim
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True,
                },
            )
            
            return claims
        except ExpiredSignatureError as e:
            raise ValueError("Token has expired") from e
        except JWTClaimsError as e:
            raise ValueError(f"Invalid token claims: {str(e)}") from e
        except JWTError as e:
            raise ValueError(f"Invalid token: {str(e)}") from e

    def extract_user_context(self, token: str) -> UserContext:
        """
        Extract user context from JWT token
        
        Args:
            token: JWT token string
            
        Returns:
            UserContext object with user information
            
        Raises:
            ValueError: If token is invalid or missing required claims
        """
        claims = self.validate_token(token)
        
        # Extract required claims
        user_id = claims.get("sub")
        if not user_id:
            raise ValueError("Token missing 'sub' claim")
        
        email = claims.get("email")
        if not email:
            raise ValueError("Token missing 'email' claim")
        
        # Extract custom attributes
        tenant_id = claims.get("custom:tenant_id")
        if not tenant_id:
            raise ValueError("Token missing 'custom:tenant_id' claim")
        
        role = claims.get("custom:role")
        if not role:
            raise ValueError("Token missing 'custom:role' claim")
        
        # Extract groups
        groups = claims.get("cognito:groups", [])
        
        return UserContext(
            user_id=user_id,
            tenant_id=tenant_id,
            role=role,
            email=email,
            groups=groups,
            token=token,
        )

    def extract_from_event(self, event: Dict[str, Any]) -> UserContext:
        """
        Extract user context from API Gateway event
        
        Args:
            event: API Gateway event dict
            
        Returns:
            UserContext object
            
        Raises:
            ValueError: If authorization header missing or invalid
        """
        # Try to get token from Authorization header
        headers = event.get("headers", {})
        auth_header = headers.get("Authorization") or headers.get("authorization")
        
        if not auth_header:
            raise ValueError("Missing Authorization header")
        
        return self.extract_user_context(auth_header)

    def verify_role(self, user_context: UserContext, allowed_roles: list) -> bool:
        """
        Verify user has one of the allowed roles
        
        Args:
            user_context: User context object
            allowed_roles: List of allowed role names
            
        Returns:
            True if user has allowed role
        """
        return user_context.role in allowed_roles

    def verify_tenant(self, user_context: UserContext, tenant_id: str) -> bool:
        """
        Verify user belongs to specified tenant
        
        Args:
            user_context: User context object
            tenant_id: Tenant ID to verify
            
        Returns:
            True if user belongs to tenant
        """
        return user_context.tenant_id == tenant_id
