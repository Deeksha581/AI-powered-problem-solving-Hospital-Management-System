"""Standard API response formatter"""
from typing import Any, Optional, Dict
from datetime import datetime
from dataclasses import dataclass, asdict
import json
import uuid


@dataclass
class APIResponse:
    """Standard API response structure"""
    success: bool
    data: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class ResponseFormatter:
    """Helper class for formatting API responses"""

    @staticmethod
    def success(
        data: Any,
        status_code: int = 200,
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Format successful API response
        
        Args:
            data: Response data
            status_code: HTTP status code
            request_id: Optional request ID
            
        Returns:
            API Gateway response dict
        """
        response = APIResponse(
            success=True,
            data=data,
            metadata={
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "requestId": request_id or str(uuid.uuid4()),
            },
        )
        
        return {
            "statusCode": status_code,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Tenant-ID",
                "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
            },
            "body": json.dumps(asdict(response), default=str),
        }

    @staticmethod
    def error(
        error_code: str,
        message: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Format error API response
        
        Args:
            error_code: Error code (e.g., UNAUTHORIZED, VALIDATION_ERROR)
            message: Human-readable error message
            status_code: HTTP status code
            details: Optional additional error details
            request_id: Optional request ID
            
        Returns:
            API Gateway response dict
        """
        response = APIResponse(
            success=False,
            error={
                "code": error_code,
                "message": message,
                "details": details or {},
            },
            metadata={
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "requestId": request_id or str(uuid.uuid4()),
            },
        )
        
        return {
            "statusCode": status_code,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Tenant-ID",
                "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
            },
            "body": json.dumps(asdict(response), default=str),
        }

    @staticmethod
    def unauthorized(
        message: str = "Unauthorized access",
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format 401 Unauthorized response"""
        return ResponseFormatter.error(
            error_code="UNAUTHORIZED",
            message=message,
            status_code=401,
            request_id=request_id,
        )

    @staticmethod
    def forbidden(
        message: str = "Access forbidden",
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format 403 Forbidden response"""
        return ResponseFormatter.error(
            error_code="FORBIDDEN",
            message=message,
            status_code=403,
            request_id=request_id,
        )

    @staticmethod
    def not_found(
        message: str = "Resource not found",
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format 404 Not Found response"""
        return ResponseFormatter.error(
            error_code="NOT_FOUND",
            message=message,
            status_code=404,
            request_id=request_id,
        )

    @staticmethod
    def validation_error(
        message: str,
        details: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format 400 Validation Error response"""
        return ResponseFormatter.error(
            error_code="VALIDATION_ERROR",
            message=message,
            status_code=400,
            details=details,
            request_id=request_id,
        )

    @staticmethod
    def internal_error(
        message: str = "Internal server error",
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format 500 Internal Server Error response"""
        return ResponseFormatter.error(
            error_code="INTERNAL_ERROR",
            message=message,
            status_code=500,
            request_id=request_id,
        )

    @staticmethod
    def timeout_error(
        message: str = "Request timeout",
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format 504 Gateway Timeout response"""
        return ResponseFormatter.error(
            error_code="TIMEOUT",
            message=message,
            status_code=504,
            request_id=request_id,
        )
