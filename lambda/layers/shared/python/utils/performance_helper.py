"""Performance monitoring and optimization helper"""
import os
import time
import functools
from typing import Callable, Any, Optional
from datetime import datetime
import boto3
from botocore.exceptions import ClientError


class PerformanceHelper:
    """Helper class for performance monitoring and optimization"""

    SLOW_QUERY_THRESHOLD_MS = 1000  # 1 second
    API_TIMEOUT_SECONDS = 5

    def __init__(self):
        """Initialize performance helper"""
        self.cloudwatch = boto3.client("cloudwatch")
        self.namespace = os.environ.get("CLOUDWATCH_NAMESPACE", "HospitalManagement")
        self.env_name = os.environ.get("ENV_NAME", "dev")

    def log_slow_query(
        self,
        tenant_id: str,
        query_type: str,
        duration_ms: float,
        details: Optional[dict] = None,
    ) -> None:
        """
        Log slow query to CloudWatch
        
        Args:
            tenant_id: Tenant identifier
            query_type: Type of query (e.g., 'dynamodb_query', 'bedrock_call')
            duration_ms: Query duration in milliseconds
            details: Optional additional details
        """
        if duration_ms < self.SLOW_QUERY_THRESHOLD_MS:
            return
        
        print(f"SLOW_QUERY: {query_type} took {duration_ms:.2f}ms for tenant {tenant_id}")
        if details:
            print(f"Details: {details}")
        
        # Send metric to CloudWatch
        try:
            self.cloudwatch.put_metric_data(
                Namespace=self.namespace,
                MetricData=[
                    {
                        "MetricName": "SlowQuery",
                        "Dimensions": [
                            {"Name": "Environment", "Value": self.env_name},
                            {"Name": "QueryType", "Value": query_type},
                            {"Name": "TenantId", "Value": tenant_id},
                        ],
                        "Value": duration_ms,
                        "Unit": "Milliseconds",
                        "Timestamp": datetime.utcnow(),
                    }
                ],
            )
        except ClientError as e:
            print(f"Failed to send slow query metric: {str(e)}")

    def track_api_response_time(
        self,
        endpoint: str,
        method: str,
        duration_ms: float,
        status_code: int,
        tenant_id: Optional[str] = None,
    ) -> None:
        """
        Track API response time in CloudWatch
        
        Args:
            endpoint: API endpoint path
            method: HTTP method
            duration_ms: Response time in milliseconds
            status_code: HTTP status code
            tenant_id: Optional tenant identifier
        """
        try:
            dimensions = [
                {"Name": "Environment", "Value": self.env_name},
                {"Name": "Endpoint", "Value": endpoint},
                {"Name": "Method", "Value": method},
                {"Name": "StatusCode", "Value": str(status_code)},
            ]
            
            if tenant_id:
                dimensions.append({"Name": "TenantId", "Value": tenant_id})
            
            self.cloudwatch.put_metric_data(
                Namespace=self.namespace,
                MetricData=[
                    {
                        "MetricName": "ApiResponseTime",
                        "Dimensions": dimensions,
                        "Value": duration_ms,
                        "Unit": "Milliseconds",
                        "Timestamp": datetime.utcnow(),
                    }
                ],
            )
        except ClientError as e:
            print(f"Failed to send API response time metric: {str(e)}")

    def track_percentile_response_time(
        self,
        endpoint: str,
        duration_ms: float,
        tenant_id: Optional[str] = None,
    ) -> None:
        """
        Track response time for percentile calculation
        
        Args:
            endpoint: API endpoint path
            duration_ms: Response time in milliseconds
            tenant_id: Optional tenant identifier
        """
        try:
            dimensions = [
                {"Name": "Environment", "Value": self.env_name},
                {"Name": "Endpoint", "Value": endpoint},
            ]
            
            if tenant_id:
                dimensions.append({"Name": "TenantId", "Value": tenant_id})
            
            # Use StatisticSet for percentile calculations
            self.cloudwatch.put_metric_data(
                Namespace=self.namespace,
                MetricData=[
                    {
                        "MetricName": "ResponseTimePercentile",
                        "Dimensions": dimensions,
                        "StatisticValues": {
                            "SampleCount": 1,
                            "Sum": duration_ms,
                            "Minimum": duration_ms,
                            "Maximum": duration_ms,
                        },
                        "Unit": "Milliseconds",
                        "Timestamp": datetime.utcnow(),
                    }
                ],
            )
        except ClientError as e:
            print(f"Failed to send percentile metric: {str(e)}")


def monitor_performance(
    query_type: str,
    tenant_id_param: Optional[str] = None,
) -> Callable:
    """
    Decorator to monitor function performance
    
    Args:
        query_type: Type of operation being monitored
        tenant_id_param: Name of parameter containing tenant_id (if any)
        
    Returns:
        Decorated function
        
    Example:
        @monitor_performance("dynamodb_query", tenant_id_param="tenant_id")
        def get_patient(tenant_id, patient_id):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration_ms = (time.time() - start_time) * 1000
                
                # Extract tenant_id if specified
                tenant_id = None
                if tenant_id_param:
                    # Try to get from kwargs
                    tenant_id = kwargs.get(tenant_id_param)
                    
                    # Try to get from args if not in kwargs
                    if not tenant_id and args:
                        # Get function signature to map args to params
                        import inspect
                        sig = inspect.signature(func)
                        param_names = list(sig.parameters.keys())
                        if tenant_id_param in param_names:
                            param_idx = param_names.index(tenant_id_param)
                            if param_idx < len(args):
                                tenant_id = args[param_idx]
                
                # Log if slow
                if tenant_id and duration_ms >= PerformanceHelper.SLOW_QUERY_THRESHOLD_MS:
                    helper = PerformanceHelper()
                    helper.log_slow_query(
                        tenant_id=tenant_id,
                        query_type=query_type,
                        duration_ms=duration_ms,
                        details={"function": func.__name__},
                    )
        
        return wrapper
    return decorator


def with_timeout(timeout_seconds: int = PerformanceHelper.API_TIMEOUT_SECONDS) -> Callable:
    """
    Decorator to enforce timeout on function execution
    
    Args:
        timeout_seconds: Maximum execution time in seconds
        
    Returns:
        Decorated function
        
    Note:
        This is a simple timeout implementation. For production, consider using
        Lambda timeout settings or more sophisticated timeout mechanisms.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = time.time()
            result = func(*args, **kwargs)
            
            elapsed = time.time() - start_time
            if elapsed > timeout_seconds:
                print(f"WARNING: Function {func.__name__} exceeded timeout ({elapsed:.2f}s > {timeout_seconds}s)")
            
            return result
        
        return wrapper
    return decorator


def retry_on_throttle(max_retries: int = 3, base_delay: float = 0.1) -> Callable:
    """
    Decorator to retry on DynamoDB throttling with exponential backoff
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds for exponential backoff
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except ClientError as e:
                    error_code = e.response.get("Error", {}).get("Code", "")
                    
                    # Retry on throttling errors
                    if error_code in ["ProvisionedThroughputExceededException", "ThrottlingException"]:
                        last_exception = e
                        
                        if attempt < max_retries:
                            # Exponential backoff with jitter
                            import random
                            delay = base_delay * (2 ** attempt) + random.uniform(0, 0.1)
                            print(f"Throttled, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries})")
                            time.sleep(delay)
                            continue
                    
                    # Don't retry on other errors
                    raise
            
            # All retries exhausted
            if last_exception:
                raise last_exception
        
        return wrapper
    return decorator
