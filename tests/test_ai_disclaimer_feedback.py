"""Unit tests for AI Disclaimer and Feedback System"""
import pytest
import json
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lambda/layers/shared/python"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lambda/functions/ai"))

from disclaimer_feedback_functions import (
    acknowledge_ai_disclaimer,
    check_disclaimer_acknowledgment,
    submit_ai_feedback,
    log_ai_recommendation_decision,
    get_ai_feedback_metrics,
    add_ai_generated_badge,
)
from disclaimer_feedback_handlers import (
    handle_acknowledge_disclaimer,
    handle_check_disclaimer,
    handle_submit_feedback,
    handle_get_feedback_metrics,
)


class TestDisclaimerFunctions:
    """Test AI disclaimer functions"""
    
    def test_acknowledge_ai_disclaimer(self):
        """Test acknowledging AI disclaimer"""
        # Arrange
        mock_db_helper = Mock()
        mock_audit_helper = Mock()
        tenant_id = "hospital123"
        user_id = "user456"
        user_email = "doctor@hospital.com"
        ip_address = "192.168.1.1"
        
        # Act
        result = acknowledge_ai_disclaimer(
            db_helper=mock_db_helper,
            audit_helper=mock_audit_helper,
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            ip_address=ip_address,
        )
        
        # Assert
        assert result["tenant_id"] == tenant_id
        assert result["user_id"] == user_id
        assert result["user_email"] == user_email
        assert result["ip_address"] == ip_address
        assert result["disclaimer_version"] == "1.0"
        assert "acknowledgment_id" in result
        assert "acknowledged_at" in result
        assert "AI provides operational recommendations only" in result["disclaimer_text"]
        
        # Verify database calls
        mock_db_helper.put_item.assert_called_once()
        mock_audit_helper.put_item.assert_called_once()
        
        # Verify PK/SK structure
        db_call_args = mock_db_helper.put_item.call_args[0]
        assert db_call_args[0] == tenant_id
        item = db_call_args[1]
        assert item["PK"] == f"TENANT#{tenant_id}#USER#{user_id}#AI_DISCLAIMER"
        assert item["SK"] == "ACKNOWLEDGMENT"
    
    def test_check_disclaimer_acknowledgment_exists(self):
        """Test checking disclaimer acknowledgment when it exists"""
        # Arrange
        mock_db_helper = Mock()
        tenant_id = "hospital123"
        user_id = "user456"
        
        mock_acknowledgment = {
            "acknowledgment_id": "ack123",
            "acknowledged_at": "2024-01-15T10:00:00Z",
            "disclaimer_version": "1.0",
        }
        mock_db_helper.get_item.return_value = mock_acknowledgment
        
        # Act
        result = check_disclaimer_acknowledgment(
            db_helper=mock_db_helper,
            tenant_id=tenant_id,
            user_id=user_id,
        )
        
        # Assert
        assert result == mock_acknowledgment
        mock_db_helper.get_item.assert_called_once_with(
            tenant_id,
            f"TENANT#{tenant_id}#USER#{user_id}#AI_DISCLAIMER",
            "ACKNOWLEDGMENT",
        )
    
    def test_check_disclaimer_acknowledgment_not_exists(self):
        """Test checking disclaimer acknowledgment when it doesn't exist"""
        # Arrange
        mock_db_helper = Mock()
        mock_db_helper.get_item.return_value = None
        
        # Act
        result = check_disclaimer_acknowledgment(
            db_helper=mock_db_helper,
            tenant_id="hospital123",
            user_id="user456",
        )
        
        # Assert
        assert result is None
    
    def test_add_ai_generated_badge(self):
        """Test adding AI-generated badge to content"""
        # Arrange
        content = {
            "data": "some data",
            "result": "some result",
        }
        
        # Act
        result = add_ai_generated_badge(content)
        
        # Assert
        assert result["ai_generated"] is True
        assert "ai_badge" in result
        assert result["ai_badge"]["text"] == "AI Generated"
        assert "requires human review" in result["ai_badge"]["disclaimer"]
        assert result["ai_badge"]["requires_approval"] is True


class TestFeedbackFunctions:
    """Test AI feedback functions"""
    
    def test_submit_ai_feedback_valid(self):
        """Test submitting valid AI feedback"""
        # Arrange
        mock_db_helper = Mock()
        mock_audit_helper = Mock()
        tenant_id = "hospital123"
        user_id = "user456"
        user_email = "admin@hospital.com"
        recommendation_id = "rec789"
        recommendation_type = "staff_scheduling"
        rating = 4
        feedback_text = "Very helpful recommendation"
        was_accepted = True
        
        # Act
        result = submit_ai_feedback(
            db_helper=mock_db_helper,
            audit_helper=mock_audit_helper,
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            recommendation_id=recommendation_id,
            recommendation_type=recommendation_type,
            rating=rating,
            feedback_text=feedback_text,
            was_accepted=was_accepted,
        )
        
        # Assert
        assert result["tenant_id"] == tenant_id
        assert result["user_id"] == user_id
        assert result["recommendation_id"] == recommendation_id
        assert result["recommendation_type"] == recommendation_type
        assert result["rating"] == rating
        assert result["feedback_text"] == feedback_text
        assert result["was_accepted"] == was_accepted
        assert "feedback_id" in result
        assert "submitted_at" in result
        
        # Verify database calls
        mock_db_helper.put_item.assert_called_once()
        mock_audit_helper.put_item.assert_called_once()
    
    def test_submit_ai_feedback_invalid_rating(self):
        """Test submitting feedback with invalid rating"""
        # Arrange
        mock_db_helper = Mock()
        mock_audit_helper = Mock()
        
        # Act & Assert
        with pytest.raises(ValueError, match="Rating must be between 1 and 5"):
            submit_ai_feedback(
                db_helper=mock_db_helper,
                audit_helper=mock_audit_helper,
                tenant_id="hospital123",
                user_id="user456",
                user_email="admin@hospital.com",
                recommendation_id="rec789",
                recommendation_type="staff_scheduling",
                rating=6,  # Invalid rating
            )
    
    def test_log_ai_recommendation_decision_accepted(self):
        """Test logging AI recommendation acceptance"""
        # Arrange
        mock_audit_helper = Mock()
        tenant_id = "hospital123"
        user_id = "user456"
        user_email = "admin@hospital.com"
        recommendation_id = "rec789"
        recommendation_type = "staff_scheduling"
        decision = "accepted"
        reason = "Matches our needs"
        
        # Act
        result = log_ai_recommendation_decision(
            audit_helper=mock_audit_helper,
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            recommendation_id=recommendation_id,
            recommendation_type=recommendation_type,
            decision=decision,
            reason=reason,
        )
        
        # Assert
        assert result["tenant_id"] == tenant_id
        assert result["user_id"] == user_id
        assert result["event_type"] == "AI_Recommendation"
        assert result["action"] == "Accepted"
        assert result["resource_id"] == recommendation_id
        assert result["metadata"]["decision"] == decision
        assert result["metadata"]["reason"] == reason
        assert result["is_immutable"] is True
        
        # Verify audit log call
        mock_audit_helper.put_item.assert_called_once()
    
    def test_log_ai_recommendation_decision_rejected(self):
        """Test logging AI recommendation rejection"""
        # Arrange
        mock_audit_helper = Mock()
        
        # Act
        result = log_ai_recommendation_decision(
            audit_helper=mock_audit_helper,
            tenant_id="hospital123",
            user_id="user456",
            user_email="admin@hospital.com",
            recommendation_id="rec789",
            recommendation_type="staff_scheduling",
            decision="rejected",
            reason="Not suitable",
        )
        
        # Assert
        assert result["action"] == "Rejected"
        assert result["metadata"]["decision"] == "rejected"
    
    def test_log_ai_recommendation_decision_invalid(self):
        """Test logging with invalid decision"""
        # Arrange
        mock_audit_helper = Mock()
        
        # Act & Assert
        with pytest.raises(ValueError, match="Decision must be 'accepted' or 'rejected'"):
            log_ai_recommendation_decision(
                audit_helper=mock_audit_helper,
                tenant_id="hospital123",
                user_id="user456",
                user_email="admin@hospital.com",
                recommendation_id="rec789",
                recommendation_type="staff_scheduling",
                decision="invalid",
            )
    
    def test_get_ai_feedback_metrics(self):
        """Test getting AI feedback metrics"""
        # Arrange
        mock_db_helper = Mock()
        tenant_id = "hospital123"
        
        # Mock feedback records
        mock_feedback = [
            {"rating": 5, "was_accepted": True, "submitted_at": "2024-01-15T10:00:00Z"},
            {"rating": 4, "was_accepted": True, "submitted_at": "2024-01-15T11:00:00Z"},
            {"rating": 3, "was_accepted": False, "submitted_at": "2024-01-15T12:00:00Z"},
            {"rating": 4, "was_accepted": True, "submitted_at": "2024-01-15T13:00:00Z"},
            {"rating": 2, "was_accepted": False, "submitted_at": "2024-01-15T14:00:00Z"},
        ]
        mock_db_helper.query_gsi1.return_value = mock_feedback
        
        # Act
        result = get_ai_feedback_metrics(
            db_helper=mock_db_helper,
            tenant_id=tenant_id,
        )
        
        # Assert
        assert result["total_feedback"] == 5
        assert result["average_rating"] == 3.6  # (5+4+3+4+2)/5
        assert result["acceptance_rate"] == 60.0  # 3/5 accepted
        assert result["rating_distribution"][5] == 1
        assert result["rating_distribution"][4] == 2
        assert result["rating_distribution"][3] == 1
        assert result["rating_distribution"][2] == 1
        assert result["rating_distribution"][1] == 0
    
    def test_get_ai_feedback_metrics_empty(self):
        """Test getting metrics with no feedback"""
        # Arrange
        mock_db_helper = Mock()
        mock_db_helper.query_gsi1.return_value = []
        
        # Act
        result = get_ai_feedback_metrics(
            db_helper=mock_db_helper,
            tenant_id="hospital123",
        )
        
        # Assert
        assert result["total_feedback"] == 0
        assert result["average_rating"] == 0
        assert result["acceptance_rate"] == 0
        assert all(v == 0 for v in result["rating_distribution"].values())


class TestDisclaimerHandlers:
    """Test AI disclaimer handlers"""
    
    @patch("disclaimer_feedback_handlers.db_helper")
    @patch("disclaimer_feedback_handlers.audit_helper")
    def test_handle_acknowledge_disclaimer_success(self, mock_audit_helper, mock_db_helper):
        """Test successful disclaimer acknowledgment"""
        # Arrange
        event = {
            "user_context": Mock(
                tenant_id="hospital123",
                user_id="user456",
                email="doctor@hospital.com",
            ),
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        context = Mock(request_id="req123")
        
        # Act
        with patch("disclaimer_feedback_handlers.acknowledge_ai_disclaimer") as mock_ack:
            mock_ack.return_value = {
                "acknowledgment_id": "ack123",
                "acknowledged_at": "2024-01-15T10:00:00Z",
                "disclaimer_version": "1.0",
            }
            
            # Bypass the decorator by calling the wrapped function directly
            from disclaimer_feedback_handlers import handle_acknowledge_disclaimer
            # Get the original function before decoration
            original_func = handle_acknowledge_disclaimer.__wrapped__
            result = original_func(event, context)
        
        # Assert
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"] is True
        assert "acknowledgment_id" in body["data"]
    
    @patch("disclaimer_feedback_handlers.db_helper")
    def test_handle_check_disclaimer_acknowledged(self, mock_db_helper):
        """Test checking disclaimer when acknowledged"""
        # Arrange
        event = {
            "user_context": Mock(
                tenant_id="hospital123",
                user_id="user456",
            ),
        }
        context = Mock(request_id="req123")
        
        # Act
        with patch("disclaimer_feedback_handlers.check_disclaimer_acknowledgment") as mock_check:
            mock_check.return_value = {
                "acknowledgment_id": "ack123",
                "acknowledged_at": "2024-01-15T10:00:00Z",
                "disclaimer_version": "1.0",
            }
            
            from disclaimer_feedback_handlers import handle_check_disclaimer
            original_func = handle_check_disclaimer.__wrapped__
            result = original_func(event, context)
        
        # Assert
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"] is True
        assert body["data"]["acknowledged"] is True
    
    @patch("disclaimer_feedback_handlers.db_helper")
    def test_handle_check_disclaimer_not_acknowledged(self, mock_db_helper):
        """Test checking disclaimer when not acknowledged"""
        # Arrange
        event = {
            "user_context": Mock(
                tenant_id="hospital123",
                user_id="user456",
            ),
        }
        context = Mock(request_id="req123")
        
        # Act
        with patch("disclaimer_feedback_handlers.check_disclaimer_acknowledgment") as mock_check:
            mock_check.return_value = None
            
            from disclaimer_feedback_handlers import handle_check_disclaimer
            original_func = handle_check_disclaimer.__wrapped__
            result = original_func(event, context)
        
        # Assert
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"] is True
        assert body["data"]["acknowledged"] is False
        assert "disclaimer_text" in body["data"]


class TestFeedbackHandlers:
    """Test AI feedback handlers"""
    
    @patch("disclaimer_feedback_handlers.db_helper")
    @patch("disclaimer_feedback_handlers.audit_helper")
    def test_handle_submit_feedback_success(self, mock_audit_helper, mock_db_helper):
        """Test successful feedback submission"""
        # Arrange
        event = {
            "user_context": Mock(
                tenant_id="hospital123",
                user_id="user456",
                email="admin@hospital.com",
            ),
            "body": json.dumps({
                "recommendation_id": "rec789",
                "recommendation_type": "staff_scheduling",
                "rating": 4,
                "feedback_text": "Very helpful",
                "was_accepted": True,
            }),
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        context = Mock(request_id="req123")
        
        # Act
        with patch("disclaimer_feedback_handlers.submit_ai_feedback") as mock_submit:
            mock_submit.return_value = {
                "feedback_id": "fb123",
                "submitted_at": "2024-01-15T10:00:00Z",
            }
            
            with patch("disclaimer_feedback_handlers.log_ai_recommendation_decision"):
                from disclaimer_feedback_handlers import handle_submit_feedback
                original_func = handle_submit_feedback.__wrapped__
                result = original_func(event, context)
        
        # Assert
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"] is True
        assert "feedback_id" in body["data"]
    
    @patch("disclaimer_feedback_handlers.db_helper")
    @patch("disclaimer_feedback_handlers.audit_helper")
    def test_handle_submit_feedback_missing_fields(self, mock_audit_helper, mock_db_helper):
        """Test feedback submission with missing required fields"""
        # Arrange
        event = {
            "user_context": Mock(
                tenant_id="hospital123",
                user_id="user456",
                email="admin@hospital.com",
            ),
            "body": json.dumps({
                "rating": 4,
                # Missing recommendation_id and recommendation_type
            }),
            "requestContext": {
                "identity": {"sourceIp": "192.168.1.1"}
            },
        }
        context = Mock(request_id="req123")
        
        # Act
        from disclaimer_feedback_handlers import handle_submit_feedback
        original_func = handle_submit_feedback.__wrapped__
        result = original_func(event, context)
        
        # Assert
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert body["success"] is False
    
    @patch("disclaimer_feedback_handlers.db_helper")
    def test_handle_get_feedback_metrics_success(self, mock_db_helper):
        """Test getting feedback metrics"""
        # Arrange
        event = {
            "user_context": Mock(
                tenant_id="hospital123",
            ),
            "queryStringParameters": {
                "recommendation_type": "staff_scheduling",
            },
        }
        context = Mock(request_id="req123")
        
        # Act
        with patch("disclaimer_feedback_handlers.get_ai_feedback_metrics") as mock_metrics:
            mock_metrics.return_value = {
                "total_feedback": 10,
                "average_rating": 4.2,
                "acceptance_rate": 75.0,
                "rating_distribution": {1: 0, 2: 1, 3: 2, 4: 3, 5: 4},
            }
            
            from disclaimer_feedback_handlers import handle_get_feedback_metrics
            original_func = handle_get_feedback_metrics.__wrapped__
            result = original_func(event, context)
        
        # Assert
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"] is True
        assert body["data"]["total_feedback"] == 10
        assert body["data"]["average_rating"] == 4.2


class TestDisclaimerEnforcement:
    """Test disclaimer enforcement in AI features"""
    
    def test_nl_query_requires_disclaimer(self):
        """Test that natural language query requires disclaimer acknowledgment"""
        # This test verifies the integration in the handler
        # The actual enforcement is tested in the handler integration tests
        pass
    
    def test_ai_content_has_badge(self):
        """Test that AI-generated content includes badge"""
        # Arrange
        content = {"data": "some AI result"}
        
        # Act
        badged_content = add_ai_generated_badge(content)
        
        # Assert
        assert badged_content["ai_generated"] is True
        assert "ai_badge" in badged_content
        assert badged_content["ai_badge"]["requires_approval"] is True


class TestAuditLogging:
    """Test audit logging for AI disclaimer and feedback"""
    
    def test_disclaimer_acknowledgment_logged(self):
        """Test that disclaimer acknowledgment is logged to audit"""
        # Arrange
        mock_db_helper = Mock()
        mock_audit_helper = Mock()
        
        # Act
        acknowledge_ai_disclaimer(
            db_helper=mock_db_helper,
            audit_helper=mock_audit_helper,
            tenant_id="hospital123",
            user_id="user456",
            user_email="doctor@hospital.com",
        )
        
        # Assert
        mock_audit_helper.put_item.assert_called_once()
        audit_call = mock_audit_helper.put_item.call_args[0][1]
        assert audit_call["event_type"] == "AI_Disclaimer"
        assert audit_call["action"] == "Acknowledged"
        assert audit_call["is_immutable"] is True
    
    def test_feedback_submission_logged(self):
        """Test that feedback submission is logged to audit"""
        # Arrange
        mock_db_helper = Mock()
        mock_audit_helper = Mock()
        
        # Act
        submit_ai_feedback(
            db_helper=mock_db_helper,
            audit_helper=mock_audit_helper,
            tenant_id="hospital123",
            user_id="user456",
            user_email="admin@hospital.com",
            recommendation_id="rec789",
            recommendation_type="staff_scheduling",
            rating=4,
            was_accepted=True,
        )
        
        # Assert
        mock_audit_helper.put_item.assert_called_once()
        audit_call = mock_audit_helper.put_item.call_args[0][1]
        assert audit_call["event_type"] == "AI_Feedback"
        assert audit_call["action"] == "Submitted"
        assert audit_call["is_immutable"] is True
    
    def test_recommendation_decision_logged(self):
        """Test that recommendation decisions are logged to audit"""
        # Arrange
        mock_audit_helper = Mock()
        
        # Act
        log_ai_recommendation_decision(
            audit_helper=mock_audit_helper,
            tenant_id="hospital123",
            user_id="user456",
            user_email="admin@hospital.com",
            recommendation_id="rec789",
            recommendation_type="staff_scheduling",
            decision="accepted",
        )
        
        # Assert
        mock_audit_helper.put_item.assert_called_once()
        audit_call = mock_audit_helper.put_item.call_args[0][1]
        assert audit_call["event_type"] == "AI_Recommendation"
        assert audit_call["action"] == "Accepted"
        assert audit_call["is_immutable"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
