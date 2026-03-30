"""Unit tests for subscription management handler"""
import os
import sys
import json
import pytest
import functools
import importlib.util
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock

# Set environment variables before importing handler
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
os.environ["EVENT_BUS_NAME"] = "test-event-bus"
os.environ["SES_SENDER_EMAIL"] = "test@example.com"
os.environ["USER_POOL_ID"] = "test-user-pool"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

# Add lambda layers to path first
lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)


@pytest.fixture
def mock_context():
    """Mock Lambda context"""
    context = Mock()
    context.request_id = "test-request-id"
    return context


@pytest.fixture
def mock_user_context():
    """Mock user context"""
    from utils.jwt_helper import UserContext
    return UserContext(
        user_id="test-user-456",
        tenant_id="test-tenant-123",
        role="Hospital_Owner",
        email="owner@hospital.com",
        groups=["Hospital_Owner"],
        token="mock-token",
    )


@pytest.fixture
def subscription_handler():
    """Import subscription handler module with mocked decorators"""
    
    # Create a mock require_tenant that just passes through
    def mock_require_tenant(allowed_roles=None):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                return func(event, context)
            return wrapper
        return decorator
    
    # Create a mock audit_log that just passes through
    def mock_audit_log(action, resource_type):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(event, context):
                return func(event, context)
            return wrapper
        return decorator
    
    # Import subscription handler with patched decorators
    subscription_handler_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "subscription", "handler.py")
    
    with patch("utils.decorators.require_tenant", mock_require_tenant), \
         patch("utils.decorators.audit_log", mock_audit_log):
        
        spec = importlib.util.spec_from_file_location("subscription_handler_module", subscription_handler_path)
        subscription_handler_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(subscription_handler_module)
    
    yield subscription_handler_module


@pytest.fixture
def mock_subscription():
    """Mock subscription data"""
    return {
        "PK": "TENANT#test-tenant-123#SUBSCRIPTION",
        "SK": "VERSION#2024-01-15T10:00:00Z",
        "subscription_id": "sub-123",
        "tenant_id": "test-tenant-123",
        "tier_id": "standard",
        "tier_name": "Standard",
        "billing_type": "bed_count",
        "bed_count": 100,
        "user_count": None,
        "features_enabled": ["patient_management", "billing", "inventory", "ai_predictions", "reports"],
        "status": "Active",
        "start_date": "2024-01-15T10:00:00Z",
        "expiration_date": (datetime.utcnow() + timedelta(days=15)).isoformat() + "Z",
        "created_at": "2024-01-15T10:00:00Z",
        "created_by": "test-user-456",
        "is_current": True,
    }


class TestSubscriptionPlans:
    """Test subscription plan management - Requirements 28.1"""
    
    def test_get_subscription_plans_success(self, subscription_handler, mock_context, mock_user_context):
        """Test successful subscription plans retrieval"""
        event = {
            "httpMethod": "GET",
            "path": "/subscription/plans",
            "user_context": mock_user_context,
        }
        
        response = subscription_handler.handle_get_subscription_plans(event, mock_context)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert "plans" in body["data"]
        assert len(body["data"]["plans"]) == 3  # basic, standard, premium


class TestSubscriptionEnforcement:
    """Test subscription plan enforcement - Requirements 28.2"""
    
    def test_create_subscription_enforces_tier_limits(self, subscription_handler, mock_context, mock_user_context):
        """Test subscription creation enforces tier limits"""
        with patch.object(subscription_handler.db_helper, 'put_item', Mock()), \
             patch.object(subscription_handler, '_deactivate_previous_subscriptions', Mock()):
            
            event = {
                "httpMethod": "POST",
                "path": "/subscription/plans",
                "user_context": mock_user_context,
                "body": json.dumps({
                    "tier_id": "basic",
                    "billing_type": "bed_count",
                    "bed_count": 100,  # Exceeds basic tier limit of 50
                }),
            }
            
            response = subscription_handler.handle_create_subscription(event, mock_context)
            
            assert response["statusCode"] == 400
            body = json.loads(response["body"])
            assert body["success"] is False
            assert "exceeds tier limit" in body["error"]["message"]


class TestFeatureAccess:
    """Test feature access based on subscription - Requirements 28.2, 28.3"""
    
    def test_feature_access_allowed_in_tier(self, subscription_handler, mock_context, mock_user_context, mock_subscription):
        """Test feature access when feature is enabled in tier"""
        with patch.object(subscription_handler, '_get_current_subscription', return_value=mock_subscription):
            event = {
                "httpMethod": "GET",
                "path": "/subscription/features",
                "user_context": mock_user_context,
                "queryStringParameters": {"feature": "ai_predictions"},
            }
            
            response = subscription_handler.handle_check_feature_access(event, mock_context)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["success"] is True
            assert body["data"]["has_access"] is True
    
    def test_read_only_mode_when_expired(self, subscription_handler, mock_context, mock_user_context, mock_subscription):
        """Test read-only mode when subscription expires - Requirement 28.3"""
        # Set expiration date in the past
        mock_subscription["expiration_date"] = (datetime.utcnow() - timedelta(days=1)).isoformat() + "Z"
        
        with patch.object(subscription_handler, '_get_current_subscription', return_value=mock_subscription):
            # Test read access - should be allowed
            event = {
                "httpMethod": "GET",
                "path": "/subscription/features",
                "user_context": mock_user_context,
                "queryStringParameters": {"feature": "patient_management_read"},
            }
            
            response = subscription_handler.handle_check_feature_access(event, mock_context)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["success"] is True
            assert body["data"]["has_access"] is True
            assert "Read-only" in body["data"]["reason"]


class TestSubscriptionUpgradeDowngrade:
    """Test subscription plan changes - Requirements 28.4"""
    
    def test_upgrade_subscription(self, subscription_handler, mock_context, mock_user_context, mock_subscription):
        """Test subscription upgrade"""
        mock_subscription["tier_id"] = "basic"
        
        with patch.object(subscription_handler, '_get_current_subscription', return_value=mock_subscription), \
             patch.object(subscription_handler.db_helper, 'put_item', Mock()), \
             patch.object(subscription_handler, '_deactivate_previous_subscriptions', Mock()):
            
            event = {
                "httpMethod": "PUT",
                "path": "/subscription/plans",
                "user_context": mock_user_context,
                "body": json.dumps({"tier_id": "standard"}),
            }
            
            response = subscription_handler.handle_update_subscription(event, mock_context)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["success"] is True
            assert body["data"]["change_type"] == "upgrade"


class TestBillingCalculation:
    """Test billing calculations - Requirements 28.5"""
    
    def test_calculate_billing_based_on_usage(self, subscription_handler, mock_context, mock_user_context, mock_subscription):
        """Test billing calculation based on actual usage"""
        with patch.object(subscription_handler, '_get_current_subscription', return_value=mock_subscription), \
             patch.object(subscription_handler, '_get_actual_bed_usage', return_value=100):
            
            event = {
                "httpMethod": "GET",
                "path": "/subscription/billing",
                "user_context": mock_user_context,
                "queryStringParameters": {"month": "2024-01"},
            }
            
            response = subscription_handler.handle_calculate_billing(event, mock_context)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["success"] is True
            assert body["data"]["quantity"] == 100
            assert "monthly_charge" in body["data"]
            assert "total_amount" in body["data"]


class TestRenewalReminders:
    """Test renewal reminders - Requirements 28.6"""
    
    def test_send_renewal_reminders_7_days_before(self, subscription_handler, mock_context):
        """Test renewal reminders sent 7 days before expiration"""
        # Mock DynamoDB scan response
        mock_table = MagicMock()
        
        # Create subscription expiring in 7 days
        seven_days_from_now = datetime.utcnow() + timedelta(days=7)
        expiration_date = seven_days_from_now.strftime("%Y-%m-%d") + "T10:00:00Z"
        
        mock_subscription = {
            "tenant_id": "test-tenant-123",
            "subscription_id": "sub-123",
            "status": "Active",
            "is_current": True,
            "expiration_date": expiration_date,
        }
        
        mock_table.scan.return_value = {"Items": [mock_subscription]}
        
        with patch("boto3.resource") as mock_boto_resource, \
             patch.object(subscription_handler, '_send_renewal_reminder', return_value=True) as mock_send_reminder:
            
            mock_boto_resource.return_value.Table.return_value = mock_table
            
            event = {
                "source": "aws.events",
                "detail-type": "Scheduled Event",
            }
            
            response = subscription_handler.handle_scheduled_renewal_reminders(event, mock_context)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["reminders_sent"] == 1
            mock_send_reminder.assert_called_once()
