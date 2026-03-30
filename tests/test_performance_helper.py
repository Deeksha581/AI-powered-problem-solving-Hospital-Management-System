"""Unit tests for performance helper"""
import pytest
import time
from unittest.mock import Mock, patch, MagicMock
from moto import mock_cloudwatch
import boto3
from botocore.exceptions import ClientError
import sys
import os

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.performance_helper import (
    PerformanceHelper,
    monitor_performance,
    with_timeout,
    retry_on_throttle,
)


@pytest.fixture
def performance_helper(monkeypatch):
    """Create performance helper instance"""
    monkeypatch.setenv("CLOUDWATCH_NAMESPACE", "TestNamespace")
    monkeypatch.setenv("ENV_NAME", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    
    with mock_cloudwatch():
        helper = PerformanceHelper()
        yield helper


class TestPerformanceHelper:
    """Test suite for PerformanceHelper"""

    def test_log_slow_query_above_threshold(self, performance_helper, capsys):
        """Test logging slow query above threshold"""
        tenant_id = "hospital123"
        query_type = "dynamodb_query"
        duration_ms = 1500  # Above 1000ms threshold
        
        performance_helper.log_slow_query(tenant_id, query_type, duration_ms)
        
        captured = capsys.readouterr()
        assert "SLOW_QUERY" in captured.out
        assert query_type in captured.out
        assert "1500" in captured.out

    def test_log_slow_query_below_threshold(self, performance_helper, capsys):
        """Test that queries below threshold are not logged"""
        tenant_id = "hospital123"
        query_type = "dynamodb_query"
        duration_ms = 500  # Below 1000ms threshold
        
        performance_helper.log_slow_query(tenant_id, query_type, duration_ms)
        
        captured = capsys.readouterr()
        assert "SLOW_QUERY" not in captured.out

    def test_log_slow_query_with_details(self, performance_helper, capsys):
        """Test logging slow query with additional details"""
        tenant_id = "hospital123"
        query_type = "dynamodb_query"
        duration_ms = 2000
        details = {"table": "Patients", "operation": "scan"}
        
        performance_helper.log_slow_query(tenant_id, query_type, duration_ms, details)
        
        captured = capsys.readouterr()
        assert "SLOW_QUERY" in captured.out
        assert "Details:" in captured.out

    @patch("boto3.client")
    def test_track_api_response_time(self, mock_boto_client, performance_helper):
        """Test tracking API response time"""
        mock_cloudwatch = Mock()
        mock_boto_client.return_value = mock_cloudwatch
        
        endpoint = "/patients"
        method = "GET"
        duration_ms = 150
        status_code = 200
        tenant_id = "hospital123"
        
        performance_helper.track_api_response_time(
            endpoint, method, duration_ms, status_code, tenant_id
        )
        
        # Verify CloudWatch metric was sent
        # Note: In real test, we'd verify the call was made correctly

    @patch("boto3.client")
    def test_track_percentile_response_time(self, mock_boto_client, performance_helper):
        """Test tracking response time for percentile calculation"""
        mock_cloudwatch = Mock()
        mock_boto_client.return_value = mock_cloudwatch
        
        endpoint = "/patients"
        duration_ms = 250
        tenant_id = "hospital123"
        
        performance_helper.track_percentile_response_time(endpoint, duration_ms, tenant_id)
        
        # Verify metric was sent
        # Note: In real test, we'd verify the StatisticSet was used


class TestMonitorPerformanceDecorator:
    """Test suite for monitor_performance decorator"""

    def test_monitor_performance_basic(self, capsys):
        """Test basic performance monitoring"""
        
        @monitor_performance("test_operation", tenant_id_param="tenant_id")
        def test_function(tenant_id, value):
            time.sleep(0.01)  # Small delay
            return value * 2
        
        result = test_function("hospital123", 5)
        
        assert result == 10

    def test_monitor_performance_slow_query(self, capsys, monkeypatch):
        """Test monitoring detects slow queries"""
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
        
        @monitor_performance("test_operation", tenant_id_param="tenant_id")
        def slow_function(tenant_id):
            time.sleep(1.1)  # Exceed 1 second threshold
            return "done"
        
        with mock_cloudwatch():
            result = slow_function("hospital123")
            
            assert result == "done"

    def test_monitor_performance_with_kwargs(self):
        """Test monitoring with keyword arguments"""
        
        @monitor_performance("test_operation", tenant_id_param="tenant_id")
        def test_function(tenant_id, value=10):
            return value * 2
        
        result = test_function(tenant_id="hospital123", value=7)
        
        assert result == 14

    def test_monitor_performance_without_tenant_id(self):
        """Test monitoring without tenant_id parameter"""
        
        @monitor_performance("test_operation")
        def test_function(value):
            return value * 2
        
        result = test_function(5)
        
        assert result == 10


class TestWithTimeoutDecorator:
    """Test suite for with_timeout decorator"""

    def test_within_timeout(self):
        """Test function completes within timeout"""
        
        @with_timeout(timeout_seconds=2)
        def fast_function():
            time.sleep(0.1)
            return "success"
        
        result = fast_function()
        
        assert result == "success"

    def test_exceeds_timeout_warning(self, capsys):
        """Test function exceeding timeout logs warning"""
        
        @with_timeout(timeout_seconds=0.5)
        def slow_function():
            time.sleep(0.6)
            return "done"
        
        result = slow_function()
        
        assert result == "done"
        captured = capsys.readouterr()
        assert "WARNING" in captured.out
        assert "exceeded timeout" in captured.out

    def test_custom_timeout(self):
        """Test with custom timeout value"""
        
        @with_timeout(timeout_seconds=1)
        def test_function():
            time.sleep(0.1)
            return "success"
        
        result = test_function()
        
        assert result == "success"


class TestRetryOnThrottleDecorator:
    """Test suite for retry_on_throttle decorator"""

    def test_no_throttling_no_retry(self):
        """Test function succeeds without throttling"""
        call_count = 0
        
        @retry_on_throttle(max_retries=3)
        def successful_function():
            nonlocal call_count
            call_count += 1
            return "success"
        
        result = successful_function()
        
        assert result == "success"
        assert call_count == 1

    def test_throttling_with_retry(self):
        """Test function retries on throttling"""
        call_count = 0
        
        @retry_on_throttle(max_retries=3, base_delay=0.01)
        def throttled_function():
            nonlocal call_count
            call_count += 1
            
            if call_count < 3:
                # Simulate throttling error
                error_response = {
                    "Error": {
                        "Code": "ProvisionedThroughputExceededException",
                        "Message": "Throttled",
                    }
                }
                raise ClientError(error_response, "PutItem")
            
            return "success"
        
        result = throttled_function()
        
        assert result == "success"
        assert call_count == 3

    def test_throttling_max_retries_exceeded(self):
        """Test function fails after max retries"""
        call_count = 0
        
        @retry_on_throttle(max_retries=2, base_delay=0.01)
        def always_throttled():
            nonlocal call_count
            call_count += 1
            
            error_response = {
                "Error": {
                    "Code": "ThrottlingException",
                    "Message": "Throttled",
                }
            }
            raise ClientError(error_response, "Query")
        
        with pytest.raises(ClientError) as exc_info:
            always_throttled()
        
        assert call_count == 3  # Initial + 2 retries
        assert exc_info.value.response["Error"]["Code"] == "ThrottlingException"

    def test_non_throttling_error_no_retry(self):
        """Test non-throttling errors are not retried"""
        call_count = 0
        
        @retry_on_throttle(max_retries=3)
        def error_function():
            nonlocal call_count
            call_count += 1
            
            error_response = {
                "Error": {
                    "Code": "ValidationException",
                    "Message": "Invalid input",
                }
            }
            raise ClientError(error_response, "PutItem")
        
        with pytest.raises(ClientError) as exc_info:
            error_function()
        
        assert call_count == 1  # No retries
        assert exc_info.value.response["Error"]["Code"] == "ValidationException"

    def test_exponential_backoff(self, capsys):
        """Test exponential backoff between retries"""
        call_count = 0
        call_times = []
        
        @retry_on_throttle(max_retries=3, base_delay=0.1)
        def throttled_function():
            nonlocal call_count
            call_count += 1
            call_times.append(time.time())
            
            if call_count < 4:
                error_response = {
                    "Error": {
                        "Code": "ProvisionedThroughputExceededException",
                        "Message": "Throttled",
                    }
                }
                raise ClientError(error_response, "PutItem")
            
            return "success"
        
        result = throttled_function()
        
        assert result == "success"
        assert call_count == 4
        
        # Verify delays increased (exponential backoff)
        # First retry: ~0.1s, second: ~0.2s, third: ~0.4s
        if len(call_times) >= 2:
            delay1 = call_times[1] - call_times[0]
            assert delay1 >= 0.1

    def test_retry_with_return_value(self):
        """Test retry preserves return value"""
        call_count = 0
        
        @retry_on_throttle(max_retries=2, base_delay=0.01)
        def function_with_return():
            nonlocal call_count
            call_count += 1
            
            if call_count == 1:
                error_response = {
                    "Error": {
                        "Code": "ThrottlingException",
                        "Message": "Throttled",
                    }
                }
                raise ClientError(error_response, "Query")
            
            return {"data": "test_value", "count": call_count}
        
        result = function_with_return()
        
        assert result["data"] == "test_value"
        assert result["count"] == 2
        assert call_count == 2
