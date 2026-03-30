"""Unit tests for Natural Language Query Interface"""
import pytest
import json
import time
import sys
import os
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock

# Add lambda functions and utils to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambda', 'functions', 'ai'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambda', 'layers', 'shared', 'python'))

from nl_query_functions import (
    process_natural_language_query,
    interpret_query_with_bedrock,
    interpret_query_rule_based,
    get_default_date_range,
    retrieve_data_for_intent,
    get_patient_statistics,
    get_revenue_metrics,
    get_inventory_status,
    get_operational_metrics,
    generate_response_with_bedrock,
    generate_response_template,
    log_query_audit,
    set_db_helper,
)


@pytest.fixture
def mock_db_helper():
    """Create a mock DynamoDB helper"""
    helper = Mock()
    set_db_helper(helper)
    return helper


@pytest.fixture
def sample_patients():
    """Sample patient data"""
    today = datetime.utcnow().date()
    return [
        {
            "patient_id": "patient1",
            "admission_date": today.isoformat() + "T10:00:00Z",
            "discharge_date": None,
            "gender": "Male",
        },
        {
            "patient_id": "patient2",
            "admission_date": (today - timedelta(days=5)).isoformat() + "T10:00:00Z",
            "discharge_date": today.isoformat() + "T15:00:00Z",
            "gender": "Female",
        },
        {
            "patient_id": "patient3",
            "admission_date": (today - timedelta(days=2)).isoformat() + "T10:00:00Z",
            "discharge_date": None,
            "gender": "Male",
        },
    ]


@pytest.fixture
def sample_payments():
    """Sample payment data"""
    today = datetime.utcnow().date()
    return [
        {
            "payment_id": "pay1",
            "amount": Decimal("1000.00"),
            "payment_method": "Cash",
            "timestamp": today.isoformat() + "T10:00:00Z",
        },
        {
            "payment_id": "pay2",
            "amount": Decimal("2500.00"),
            "payment_method": "Card",
            "timestamp": today.isoformat() + "T11:00:00Z",
        },
        {
            "payment_id": "pay3",
            "amount": Decimal("1500.00"),
            "payment_method": "Insurance",
            "timestamp": (today - timedelta(days=1)).isoformat() + "T10:00:00Z",
        },
    ]


@pytest.fixture
def sample_inventory():
    """Sample inventory data"""
    return [
        {
            "item_id": "item1",
            "item_name": "Paracetamol",
            "category": "Medicine",
            "current_quantity": 50,
            "reorder_level": 100,
        },
        {
            "item_id": "item2",
            "item_name": "Bandages",
            "category": "Supply",
            "current_quantity": 200,
            "reorder_level": 50,
        },
        {
            "item_id": "item3",
            "item_name": "Syringes",
            "category": "Supply",
            "current_quantity": 30,
            "reorder_level": 100,
        },
    ]


class TestQueryInterpretation:
    """Test query interpretation functionality"""
    
    def test_interpret_patient_query(self):
        """Test interpretation of patient-related queries"""
        query = "How many patients were admitted this week?"
        result = interpret_query_rule_based(query)
        
        assert result["success"] is True
        assert result["intent"] == "patient_statistics"
        assert "date_range" in result["parameters"]
    
    def test_interpret_revenue_query(self):
        """Test interpretation of revenue-related queries"""
        query = "What is the total revenue for this month?"
        result = interpret_query_rule_based(query)
        
        assert result["success"] is True
        assert result["intent"] == "revenue_metrics"
        assert "date_range" in result["parameters"]
    
    def test_interpret_inventory_query(self):
        """Test interpretation of inventory-related queries"""
        query = "Show me the current stock levels"
        result = interpret_query_rule_based(query)
        
        assert result["success"] is True
        assert result["intent"] == "inventory_status"
    
    def test_interpret_operational_query(self):
        """Test interpretation of operational metrics queries"""
        query = "What is the bed occupancy rate?"
        result = interpret_query_rule_based(query)
        
        assert result["success"] is True
        assert result["intent"] == "operational_metrics"
    
    def test_interpret_ambiguous_query(self):
        """Test interpretation of ambiguous queries"""
        query = "Tell me about the hospital"
        result = interpret_query_rule_based(query)
        
        assert result["success"] is False
        assert result["needs_clarification"] is True
        assert len(result["clarification_questions"]) > 0
    
    def test_get_default_date_range_today(self):
        """Test date range extraction for 'today'"""
        query = "patients admitted today"
        date_range = get_default_date_range(query)
        
        today = datetime.utcnow().date().isoformat()
        assert date_range["start"] == today
        assert date_range["end"] == today
    
    def test_get_default_date_range_week(self):
        """Test date range extraction for 'week'"""
        query = "revenue this week"
        date_range = get_default_date_range(query)
        
        today = datetime.utcnow().date()
        expected_start = (today - timedelta(days=7)).isoformat()
        
        assert date_range["start"] == expected_start
        assert date_range["end"] == today.isoformat()
    
    def test_get_default_date_range_month(self):
        """Test date range extraction for 'month'"""
        query = "billing for the past month"
        date_range = get_default_date_range(query)
        
        today = datetime.utcnow().date()
        expected_start = (today - timedelta(days=30)).isoformat()
        
        assert date_range["start"] == expected_start
        assert date_range["end"] == today.isoformat()


class TestDataRetrieval:
    """Test data retrieval for different intents"""
    
    def test_get_patient_statistics(self, mock_db_helper, sample_patients):
        """Test patient statistics retrieval"""
        mock_db_helper.query_gsi1.return_value = sample_patients
        
        parameters = {
            "date_range": {
                "start": (datetime.utcnow().date() - timedelta(days=7)).isoformat(),
                "end": datetime.utcnow().date().isoformat(),
            }
        }
        
        result = get_patient_statistics("tenant1", parameters)
        
        assert result["success"] is True
        assert "data" in result
        assert result["data"]["total_patients"] == 3
        assert result["data"]["admitted_patients"] == 2
        assert result["data"]["discharged_patients"] == 1
        assert "gender_distribution" in result["data"]
        assert result["data"]["gender_distribution"]["Male"] == 2
        assert result["data"]["gender_distribution"]["Female"] == 1
        assert len(result["visualizations"]) > 0
    
    def test_get_revenue_metrics(self, mock_db_helper, sample_payments):
        """Test revenue metrics retrieval"""
        mock_db_helper.query_gsi2.return_value = sample_payments
        
        parameters = {
            "date_range": {
                "start": (datetime.utcnow().date() - timedelta(days=7)).isoformat(),
                "end": datetime.utcnow().date().isoformat(),
            }
        }
        
        result = get_revenue_metrics("tenant1", parameters)
        
        assert result["success"] is True
        assert "data" in result
        assert result["data"]["total_revenue"] == 5000.0
        assert result["data"]["total_transactions"] == 3
        assert "payment_methods" in result["data"]
        assert result["data"]["payment_methods"]["Cash"] == 1000.0
        assert result["data"]["payment_methods"]["Card"] == 2500.0
        assert len(result["visualizations"]) > 0
    
    def test_get_inventory_status(self, mock_db_helper, sample_inventory):
        """Test inventory status retrieval"""
        mock_db_helper.query_gsi1.return_value = sample_inventory
        
        parameters = {}
        
        result = get_inventory_status("tenant1", parameters)
        
        assert result["success"] is True
        assert "data" in result
        assert result["data"]["total_items"] == 3
        assert result["data"]["low_stock_count"] == 2  # Paracetamol and Syringes
        assert len(result["data"]["low_stock_items"]) == 2
        assert "categories" in result["data"]
        assert result["data"]["categories"]["Medicine"] == 1
        assert result["data"]["categories"]["Supply"] == 2
        assert len(result["visualizations"]) > 0
    
    def test_get_operational_metrics(self, mock_db_helper, sample_patients):
        """Test operational metrics retrieval"""
        mock_db_helper.get_item.return_value = {"bed_count": 100}
        mock_db_helper.query_gsi1.return_value = sample_patients
        
        parameters = {}
        
        result = get_operational_metrics("tenant1", parameters)
        
        assert result["success"] is True
        assert "data" in result
        assert "bed_occupancy" in result["data"]
        assert result["data"]["bed_occupancy"]["total_beds"] == 100
        assert result["data"]["bed_occupancy"]["occupied_beds"] == 2
        assert result["data"]["bed_occupancy"]["occupancy_percentage"] == 2.0
        assert len(result["visualizations"]) > 0
    
    def test_retrieve_data_for_unknown_intent(self, mock_db_helper):
        """Test data retrieval for unknown intent"""
        result = retrieve_data_for_intent("tenant1", "unknown_intent", {})
        
        assert result["success"] is False
        assert "error" in result


class TestResponseGeneration:
    """Test response generation functionality"""
    
    def test_generate_response_template_patient_statistics(self):
        """Test template response for patient statistics"""
        query = "How many patients?"
        intent = "patient_statistics"
        data = {
            "data": {
                "total_patients": 50,
                "admitted_patients": 30,
                "discharged_patients": 20,
            }
        }
        
        response = generate_response_template(query, intent, data)
        
        assert "50" in response
        assert "30" in response
        assert "20" in response
        assert "patient" in response.lower()
    
    def test_generate_response_template_revenue_metrics(self):
        """Test template response for revenue metrics"""
        query = "What is the revenue?"
        intent = "revenue_metrics"
        data = {
            "data": {
                "total_revenue": 10000.50,
                "total_transactions": 25,
            }
        }
        
        response = generate_response_template(query, intent, data)
        
        assert "10,000.50" in response
        assert "25" in response
        assert "revenue" in response.lower()
    
    def test_generate_response_template_inventory_status(self):
        """Test template response for inventory status"""
        query = "Show inventory"
        intent = "inventory_status"
        data = {
            "data": {
                "total_items": 100,
                "low_stock_count": 15,
            }
        }
        
        response = generate_response_template(query, intent, data)
        
        assert "100" in response
        assert "15" in response
        assert "inventory" in response.lower()
    
    def test_generate_response_template_operational_metrics(self):
        """Test template response for operational metrics"""
        query = "Bed occupancy?"
        intent = "operational_metrics"
        data = {
            "data": {
                "bed_occupancy": {
                    "occupancy_percentage": 75.5,
                    "occupied_beds": 75,
                    "total_beds": 100,
                }
            }
        }
        
        response = generate_response_template(query, intent, data)
        
        assert "75.5" in response
        assert "75" in response
        assert "100" in response
        assert "bed" in response.lower()


class TestEndToEndQueryProcessing:
    """Test end-to-end query processing"""
    
    @patch('nl_query_functions.bedrock_runtime', None)
    def test_process_patient_query_success(self, mock_db_helper, sample_patients):
        """Test successful processing of patient query"""
        mock_db_helper.query_gsi1.return_value = sample_patients
        mock_db_helper.put_item.return_value = None
        
        query = "How many patients were admitted this week?"
        result = process_natural_language_query("tenant1", query, "user1")
        
        assert result["success"] is True
        assert result["query"] == query
        assert result["intent"] == "patient_statistics"
        assert "response" in result
        assert "data" in result
        assert "processing_time" in result
        assert result["processing_time"] < 5.0  # Should be within 5 seconds
    
    @patch('nl_query_functions.bedrock_runtime', None)
    def test_process_revenue_query_success(self, mock_db_helper, sample_payments):
        """Test successful processing of revenue query"""
        mock_db_helper.query_gsi2.return_value = sample_payments
        mock_db_helper.put_item.return_value = None
        
        query = "What is the total revenue for this month?"
        result = process_natural_language_query("tenant1", query, "user1")
        
        assert result["success"] is True
        assert result["intent"] == "revenue_metrics"
        assert "response" in result
        assert result["data"]["total_revenue"] == 5000.0
    
    @patch('nl_query_functions.bedrock_runtime', None)
    def test_process_ambiguous_query_needs_clarification(self, mock_db_helper):
        """Test processing of ambiguous query requiring clarification"""
        query = "Tell me about the hospital"
        result = process_natural_language_query("tenant1", query, "user1")
        
        assert result["success"] is False
        assert result["needs_clarification"] is True
        assert len(result["clarification_questions"]) > 0
    
    @patch('nl_query_functions.bedrock_runtime', None)
    def test_process_query_performance(self, mock_db_helper, sample_patients):
        """Test query processing performance (should be under 5 seconds)"""
        mock_db_helper.query_gsi1.return_value = sample_patients
        mock_db_helper.put_item.return_value = None
        
        query = "How many patients are currently admitted?"
        start_time = time.time()
        result = process_natural_language_query("tenant1", query, "user1")
        processing_time = time.time() - start_time
        
        assert result["success"] is True
        assert processing_time < 5.0
        assert result["processing_time"] < 5.0


class TestAuditLogging:
    """Test audit logging functionality"""
    
    def test_log_query_audit(self, mock_db_helper):
        """Test query audit logging"""
        mock_db_helper.put_item.return_value = None
        
        log_query_audit(
            tenant_id="tenant1",
            user_id="user1",
            query="How many patients?",
            intent="patient_statistics",
            response="There are 50 patients.",
        )
        
        # Verify put_item was called
        mock_db_helper.put_item.assert_called_once()
        
        # Verify audit entry structure
        call_args = mock_db_helper.put_item.call_args
        audit_entry = call_args[0][1]  # Second argument is the item
        
        assert audit_entry["tenant_id"] == "tenant1"
        assert audit_entry["user_id"] == "user1"
        assert audit_entry["event_type"] == "NaturalLanguageQuery"
        assert audit_entry["action"] == "Query"
        assert audit_entry["is_immutable"] is True
        assert "metadata" in audit_entry
        assert audit_entry["metadata"]["query"] == "How many patients?"
        assert audit_entry["metadata"]["intent"] == "patient_statistics"


class TestVisualizationSuggestions:
    """Test visualization suggestions in responses"""
    
    def test_patient_statistics_visualizations(self, mock_db_helper, sample_patients):
        """Test visualization suggestions for patient statistics"""
        mock_db_helper.query_gsi1.return_value = sample_patients
        
        parameters = {
            "date_range": {
                "start": (datetime.utcnow().date() - timedelta(days=7)).isoformat(),
                "end": datetime.utcnow().date().isoformat(),
            }
        }
        
        result = get_patient_statistics("tenant1", parameters)
        
        assert len(result["visualizations"]) >= 2
        
        # Check for bar chart
        bar_chart = next((v for v in result["visualizations"] if v["type"] == "bar_chart"), None)
        assert bar_chart is not None
        assert "title" in bar_chart
        assert "data" in bar_chart
        
        # Check for pie chart
        pie_chart = next((v for v in result["visualizations"] if v["type"] == "pie_chart"), None)
        assert pie_chart is not None
        assert "title" in pie_chart
        assert "data" in pie_chart
    
    def test_revenue_metrics_visualizations(self, mock_db_helper, sample_payments):
        """Test visualization suggestions for revenue metrics"""
        mock_db_helper.query_gsi2.return_value = sample_payments
        
        parameters = {
            "date_range": {
                "start": (datetime.utcnow().date() - timedelta(days=7)).isoformat(),
                "end": datetime.utcnow().date().isoformat(),
            }
        }
        
        result = get_revenue_metrics("tenant1", parameters)
        
        assert len(result["visualizations"]) >= 2
        
        # Check for line chart
        line_chart = next((v for v in result["visualizations"] if v["type"] == "line_chart"), None)
        assert line_chart is not None
        
        # Check for pie chart
        pie_chart = next((v for v in result["visualizations"] if v["type"] == "pie_chart"), None)
        assert pie_chart is not None
    
    def test_inventory_status_visualizations(self, mock_db_helper, sample_inventory):
        """Test visualization suggestions for inventory status"""
        mock_db_helper.query_gsi1.return_value = sample_inventory
        
        result = get_inventory_status("tenant1", {})
        
        assert len(result["visualizations"]) >= 2
        
        # Check for bar chart
        bar_chart = next((v for v in result["visualizations"] if v["type"] == "bar_chart"), None)
        assert bar_chart is not None
        
        # Check for gauge
        gauge = next((v for v in result["visualizations"] if v["type"] == "gauge"), None)
        assert gauge is not None
        assert "value" in gauge["data"]
        assert "max" in gauge["data"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
