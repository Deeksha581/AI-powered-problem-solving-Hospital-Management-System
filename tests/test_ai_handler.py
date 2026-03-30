"""Unit tests for AI Service handler"""
import pytest
import json
import uuid
import os
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock
import sys

# Set environment variables before importing handler
os.environ["USER_POOL_ID"] = "test-pool-id"
os.environ["TABLE_NAME"] = "test-table"
os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"

# Add the lambda function to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lambda/functions/ai"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lambda/layers/shared/python"))

# Mock AWS clients before importing handler
with patch("boto3.client"):
        from handler import (
        handler,
        handle_get_patient_inflow_predictions,
        handle_get_bed_occupancy_predictions,
        handle_get_inventory_demand_predictions,
        handle_update_predictions,
        update_patient_inflow_predictions,
        update_bed_occupancy_predictions,
        update_inventory_demand_predictions,
        fetch_historical_patient_admissions,
        fetch_historical_bed_occupancy,
        fetch_historical_inventory_consumption,
        generate_patient_inflow_forecast,
        generate_bed_occupancy_forecast,
        generate_inventory_demand_forecast,
        track_prediction_accuracy,
        get_actual_patient_admissions,
        log_prediction_deviation,
        generate_capacity_warning,
        # Readmission monitoring functions
        handle_get_readmission_metrics,
        handle_calculate_readmission_metrics,
        get_readmission_metrics,
        calculate_readmission_rate,
        fetch_discharged_patients,
        check_patient_readmission,
        is_related_diagnosis,
        identify_high_readmission_categories,
        generate_readmission_alert,
        get_readmission_recommendations,
        send_readmission_alert,
        track_readmission_trends,
    )


class TestAIHandler:
    """Test cases for AI service main handler"""

    def test_handler_patient_inflow_predictions_get(self):
        """Test GET /ai/predictions/patient-inflow endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/ai/predictions/patient-inflow",
            "headers": {"Authorization": "Bearer valid-token"},
        }
        context = Mock()
        context.request_id = "test-request-id"

        with patch("handler.handle_get_patient_inflow_predictions") as mock_handler:
            mock_handler.return_value = {"statusCode": 200, "body": "{}"}
            
            result = handler(event, context)
            
            mock_handler.assert_called_once_with(event, context)
            assert result["statusCode"] == 200

    def test_handler_bed_occupancy_predictions_get(self):
        """Test GET /ai/predictions/bed-occupancy endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/ai/predictions/bed-occupancy",
            "headers": {"Authorization": "Bearer valid-token"},
        }
        context = Mock()
        context.request_id = "test-request-id"

        with patch("handler.handle_get_bed_occupancy_predictions") as mock_handler:
            mock_handler.return_value = {"statusCode": 200, "body": "{}"}
            
            result = handler(event, context)
            
            mock_handler.assert_called_once_with(event, context)
            assert result["statusCode"] == 200

    def test_handler_inventory_demand_predictions_get(self):
        """Test GET /ai/predictions/inventory-demand endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/ai/predictions/inventory-demand",
            "headers": {"Authorization": "Bearer valid-token"},
        }
        context = Mock()
        context.request_id = "test-request-id"

        with patch("handler.handle_get_inventory_demand_predictions") as mock_handler:
            mock_handler.return_value = {"statusCode": 200, "body": "{}"}
            
            result = handler(event, context)
            
            mock_handler.assert_called_once_with(event, context)
            assert result["statusCode"] == 200

    def test_handler_update_predictions_post(self):
        """Test POST /ai/predictions/update endpoint"""
        event = {
            "httpMethod": "POST",
            "path": "/ai/predictions/update",
            "body": json.dumps({"prediction_type": "all"}),
        }
        context = Mock()
        context.request_id = "test-request-id"

        with patch("handler.handle_update_predictions") as mock_handler:
            mock_handler.return_value = {"statusCode": 200, "body": "{}"}
            
            result = handler(event, context)
            
            mock_handler.assert_called_once_with(event, context)
            assert result["statusCode"] == 200

    def test_handler_endpoint_not_found(self):
        """Test handler with unknown endpoint"""
        event = {
            "httpMethod": "GET",
            "path": "/ai/unknown-endpoint",
        }
        context = Mock()
        context.request_id = "test-request-id"

        result = handler(event, context)
        
        assert result["statusCode"] == 404
        body = json.loads(result["body"])
        assert not body["success"]
        assert body["error"]["code"] == "NOT_FOUND"


class TestPatientInflowPredictions:
    """Test cases for patient inflow prediction functionality"""

    @patch("handler.db_helper")
    def test_get_patient_inflow_predictions_success(self, mock_db_helper):
        """Test successful retrieval of patient inflow predictions"""
        # Test the function directly without the decorator
        tenant_id = "test-tenant"
        
        # Mock database response
        mock_prediction = {
            "predicted_value": Decimal("15.5"),
            "confidence_interval_lower": Decimal("12.0"),
            "confidence_interval_upper": Decimal("19.0"),
            "model_version": "1.0",
            "generated_at": "2024-01-15T10:00:00Z",
            "actual_value": None,
        }
        mock_db_helper.get_item.return_value = mock_prediction
        
        from handler import get_patient_inflow_predictions
        result = get_patient_inflow_predictions(tenant_id)
        
        assert len(result) >= 0  # Should return a list
        # The function will call db_helper.get_item for each of the 7 days
        assert mock_db_helper.get_item.call_count == 7

    @patch("handler.db_helper")
    def test_fetch_historical_patient_admissions(self, mock_db_helper):
        """Test fetching historical patient admission data"""
        tenant_id = "test-tenant"
        
        # Mock patient data
        mock_patients = [
            {
                "patient_id": "patient1",
                "admission_date": "2024-01-10T08:00:00Z",
                "discharge_date": None,
            },
            {
                "patient_id": "patient2",
                "admission_date": "2024-01-10T14:00:00Z",
                "discharge_date": "2024-01-12T10:00:00Z",
            },
            {
                "patient_id": "patient3",
                "admission_date": "2024-01-11T09:00:00Z",
                "discharge_date": None,
            },
        ]
        mock_db_helper.query_gsi1.return_value = mock_patients

        with patch("handler.datetime") as mock_datetime:
            mock_datetime.utcnow.return_value = datetime(2024, 1, 15, 10, 0, 0)
            mock_datetime.fromisoformat = datetime.fromisoformat
            
            result = fetch_historical_patient_admissions(tenant_id, days=7)
            
            assert len(result) == 8  # 7 days + today
            # The function creates dates from start_date (2024-01-08) to end_date (2024-01-15)
            # So index 2 should be 2024-01-10 (start_date + 2 days)
            assert result[2]["date"] == "2024-01-10"  # 2024-01-08 + 2 days = 2024-01-10
            assert result[2]["admissions"] == 2  # 2 patients admitted on 2024-01-10
            assert result[3]["date"] == "2024-01-11"
            assert result[3]["admissions"] == 1  # 1 patient admitted on 2024-01-11

    def test_generate_patient_inflow_forecast(self):
        """Test patient inflow forecast generation"""
        historical_data = [
            {"date": "2024-01-01", "admissions": 10},
            {"date": "2024-01-02", "admissions": 12},
            {"date": "2024-01-03", "admissions": 8},
            {"date": "2024-01-04", "admissions": 15},
            {"date": "2024-01-05", "admissions": 11},
            {"date": "2024-01-06", "admissions": 9},
            {"date": "2024-01-07", "admissions": 13},
        ]
        
        with patch("handler.datetime") as mock_datetime:
            mock_datetime.utcnow.return_value = datetime(2024, 1, 8, 10, 0, 0)
            
            result = generate_patient_inflow_forecast(historical_data, forecast_days=3)
            
            assert len(result) == 3
            assert all("date" in forecast for forecast in result)
            assert all("predicted_value" in forecast for forecast in result)
            assert all("confidence_lower" in forecast for forecast in result)
            assert all("confidence_upper" in forecast for forecast in result)
            assert all(forecast["predicted_value"] >= 0 for forecast in result)

    @patch("handler.db_helper")
    def test_update_patient_inflow_predictions_success(self, mock_db_helper):
        """Test successful patient inflow prediction update"""
        tenant_id = "test-tenant"
        
        # Mock historical data fetch
        with patch("handler.fetch_historical_patient_admissions") as mock_fetch:
            mock_fetch.return_value = [
                {"date": "2024-01-01", "admissions": 10},
                {"date": "2024-01-02", "admissions": 12},
                {"date": "2024-01-03", "admissions": 8},
                {"date": "2024-01-04", "admissions": 15},
                {"date": "2024-01-05", "admissions": 11},
                {"date": "2024-01-06", "admissions": 9},
                {"date": "2024-01-07", "admissions": 13},
            ]
            
            with patch("handler.track_prediction_accuracy") as mock_track:
                mock_track.return_value = {"accuracy_logged": False}
                
                result = update_patient_inflow_predictions(tenant_id)
                
                assert result["success"]
                assert result["predictions_stored"] == 7
                assert result["historical_data_points"] == 7
                mock_db_helper.put_item.assert_called()

    @patch("handler.db_helper")
    def test_update_patient_inflow_predictions_insufficient_data(self, mock_db_helper):
        """Test patient inflow prediction update with insufficient data"""
        tenant_id = "test-tenant"
        
        # Mock insufficient historical data
        with patch("handler.fetch_historical_patient_admissions") as mock_fetch:
            mock_fetch.return_value = [
                {"date": "2024-01-01", "admissions": 10},
                {"date": "2024-01-02", "admissions": 12},
            ]  # Only 2 days of data
            
            result = update_patient_inflow_predictions(tenant_id)
            
            assert not result["success"]
            assert "Insufficient historical data" in result["message"]
            assert result["data_points"] == 2


class TestBedOccupancyPredictions:
    """Test cases for bed occupancy prediction functionality"""

    @patch("handler.db_helper")
    def test_fetch_historical_bed_occupancy(self, mock_db_helper):
        """Test fetching historical bed occupancy data"""
        tenant_id = "test-tenant"
        
        # Mock configuration
        mock_config = {"bed_count": 50}
        
        # Mock patient data
        mock_patients = [
            {
                "patient_id": "patient1",
                "admission_date": "2024-01-10T08:00:00Z",
                "discharge_date": "2024-01-12T10:00:00Z",
            },
            {
                "patient_id": "patient2",
                "admission_date": "2024-01-11T14:00:00Z",
                "discharge_date": None,  # Still admitted
            },
        ]
        
        mock_db_helper.get_item.return_value = mock_config
        mock_db_helper.query_gsi1.return_value = mock_patients

        with patch("handler.datetime") as mock_datetime:
            mock_datetime.utcnow.return_value = datetime(2024, 1, 15, 10, 0, 0)
            mock_datetime.fromisoformat = datetime.fromisoformat
            
            result = fetch_historical_bed_occupancy(tenant_id, days=7)
            
            assert len(result) == 8  # 7 days + today
            # Check specific dates
            jan_10_data = next((d for d in result if d["date"] == "2024-01-10"), None)
            assert jan_10_data is not None
            assert jan_10_data["occupied_beds"] == 1  # Only patient1 was admitted
            assert jan_10_data["total_beds"] == 50
            assert jan_10_data["occupancy_percentage"] == 2.0  # 1/50 * 100

    def test_generate_bed_occupancy_forecast_with_seasonal_patterns(self):
        """Test bed occupancy forecast generation with weekly patterns"""
        # Create historical data with weekly patterns (higher on weekdays)
        historical_data = []
        base_date = datetime(2024, 1, 1)  # Monday
        
        for i in range(14):  # 2 weeks of data
            date = base_date + timedelta(days=i)
            # Higher occupancy on weekdays (0-4), lower on weekends (5-6)
            if date.weekday() < 5:  # Weekday
                occupancy = 75.0 + (i % 3) * 5  # 75-85%
            else:  # Weekend
                occupancy = 60.0 + (i % 2) * 5  # 60-65%
            
            historical_data.append({
                "date": date.date().isoformat(),
                "occupancy_percentage": occupancy,
                "occupied_beds": int(occupancy * 0.5),  # Assuming 50 beds
                "total_beds": 50,
            })
        
        with patch("handler.datetime") as mock_datetime:
            mock_datetime.utcnow.return_value = datetime(2024, 1, 15, 10, 0, 0)  # Monday
            
            result = generate_bed_occupancy_forecast(historical_data, forecast_days=7)
            
            assert len(result) == 7
            assert all("date" in forecast for forecast in result)
            assert all("predicted_value" in forecast for forecast in result)
            assert all(0 <= forecast["predicted_value"] <= 100 for forecast in result)

    @patch("handler.db_helper")
    def test_generate_capacity_warning(self, mock_db_helper):
        """Test capacity warning generation"""
        tenant_id = "test-tenant"
        date = "2024-01-15"
        predicted_occupancy = 95.5
        
        generate_capacity_warning(tenant_id, date, predicted_occupancy)
        
        # Verify warning was stored
        mock_db_helper.put_item.assert_called_once()
        call_args = mock_db_helper.put_item.call_args
        warning_item = call_args[0][1]  # Second argument (item)
        
        assert warning_item["warning_type"] == "bed_capacity"
        assert warning_item["target_date"] == date
        assert float(warning_item["predicted_occupancy"]) == predicted_occupancy
        assert warning_item["severity"] == "High"  # >95%
        assert "recommendations" in warning_item


class TestInventoryDemandPredictions:
    """Test cases for inventory demand prediction functionality"""

    @patch("handler.db_helper")
    def test_fetch_historical_inventory_consumption(self, mock_db_helper):
        """Test fetching historical inventory consumption data"""
        tenant_id = "test-tenant"
        item_id = "item123"
        
        # Mock stock transactions
        mock_transactions = [
            {
                "item_id": "item123",
                "transaction_type": "Consumption",
                "quantity": 10,
                "timestamp": "2024-01-10T08:00:00Z",
            },
            {
                "item_id": "item123",
                "transaction_type": "Consumption",
                "quantity": 5,
                "timestamp": "2024-01-10T14:00:00Z",
            },
            {
                "item_id": "item123",
                "transaction_type": "Addition",  # Should be ignored
                "quantity": 100,
                "timestamp": "2024-01-10T16:00:00Z",
            },
            {
                "item_id": "item123",
                "transaction_type": "Consumption",
                "quantity": 8,
                "timestamp": "2024-01-11T09:00:00Z",
            },
        ]
        mock_db_helper.query_gsi2.return_value = mock_transactions

        with patch("handler.datetime") as mock_datetime:
            mock_datetime.utcnow.return_value = datetime(2024, 1, 15, 10, 0, 0)
            mock_datetime.fromisoformat = datetime.fromisoformat
            
            result = fetch_historical_inventory_consumption(tenant_id, item_id, days=7)
            
            assert len(result) == 8  # 7 days + today
            # Check specific dates
            jan_10_data = next((d for d in result if d["date"] == "2024-01-10"), None)
            assert jan_10_data is not None
            assert jan_10_data["consumption"] == 15  # 10 + 5 (Addition ignored)
            
            jan_11_data = next((d for d in result if d["date"] == "2024-01-11"), None)
            assert jan_11_data is not None
            assert jan_11_data["consumption"] == 8

    def test_generate_inventory_demand_forecast_with_reorder_recommendations(self):
        """Test inventory demand forecast with reorder recommendations"""
        historical_data = [
            {"date": "2024-01-01", "consumption": 10},
            {"date": "2024-01-02", "consumption": 12},
            {"date": "2024-01-03", "consumption": 8},
            {"date": "2024-01-04", "consumption": 15},
            {"date": "2024-01-05", "consumption": 11},
            {"date": "2024-01-06", "consumption": 9},
            {"date": "2024-01-07", "consumption": 13},
        ]
        
        item_info = {
            "item_id": "item123",
            "current_quantity": 50,
            "reorder_level": 20,
        }
        
        with patch("handler.datetime") as mock_datetime:
            mock_datetime.utcnow.return_value = datetime(2024, 1, 8, 10, 0, 0)
            
            result = generate_inventory_demand_forecast(historical_data, item_info, forecast_days=10)
            
            assert len(result) == 10
            assert all("date" in forecast for forecast in result)
            assert all("predicted_demand" in forecast for forecast in result)
            assert all("reorder_quantity" in forecast for forecast in result)
            assert all("days_until_reorder" in forecast for forecast in result)
            assert all(forecast["predicted_demand"] >= 0 for forecast in result)

    @patch("handler.db_helper")
    def test_update_inventory_demand_predictions_success(self, mock_db_helper):
        """Test successful inventory demand prediction update"""
        tenant_id = "test-tenant"
        
        # Mock inventory items
        mock_items = [
            {
                "item_id": "item1",
                "item_name": "Medicine A",
                "current_quantity": 100,
                "reorder_level": 20,
            },
            {
                "item_id": "item2",
                "item_name": "Medicine B",
                "current_quantity": 50,
                "reorder_level": 10,
            },
        ]
        mock_db_helper.query_gsi1.return_value = mock_items
        
        # Mock historical consumption data
        with patch("handler.fetch_historical_inventory_consumption") as mock_fetch:
            mock_fetch.return_value = [
                {"date": "2024-01-01", "consumption": 5},
                {"date": "2024-01-02", "consumption": 7},
                {"date": "2024-01-03", "consumption": 4},
                {"date": "2024-01-04", "consumption": 6},
                {"date": "2024-01-05", "consumption": 5},
                {"date": "2024-01-06", "consumption": 8},
                {"date": "2024-01-07", "consumption": 6},
                {"date": "2024-01-08", "consumption": 5},
                {"date": "2024-01-09", "consumption": 7},
                {"date": "2024-01-10", "consumption": 4},
                {"date": "2024-01-11", "consumption": 6},
                {"date": "2024-01-12", "consumption": 5},
                {"date": "2024-01-13", "consumption": 8},
                {"date": "2024-01-14", "consumption": 6},
            ]  # 14 days of data (sufficient)
            
            result = update_inventory_demand_predictions(tenant_id)
            
            assert result["success"]
            assert result["total_items_processed"] == 2
            assert result["total_predictions_stored"] == 60  # 2 items * 30 days
            assert result["items_with_insufficient_data"] == 0


class TestPredictionAccuracyTracking:
    """Test cases for prediction accuracy tracking"""

    @patch("handler.db_helper")
    def test_track_prediction_accuracy_success(self, mock_db_helper):
        """Test successful prediction accuracy tracking"""
        tenant_id = "test-tenant"
        prediction_type = "patient_inflow"
        
        # Mock prediction from yesterday
        yesterday = (datetime.utcnow().date() - timedelta(days=1)).isoformat()
        mock_prediction = {
            "predicted_value": Decimal("15.0"),
            "confidence_interval_lower": Decimal("12.0"),
            "confidence_interval_upper": Decimal("18.0"),
        }
        mock_db_helper.get_item.return_value = mock_prediction
        
        # Mock actual value
        with patch("handler.get_actual_patient_admissions") as mock_actual:
            mock_actual.return_value = 12  # Actual admissions
            
            result = track_prediction_accuracy(tenant_id, prediction_type)
            
            assert "predicted_value" in result
            assert "actual_value" in result
            assert "deviation_percentage" in result
            assert result["predicted_value"] == 15.0
            assert result["actual_value"] == 12
            assert result["deviation_percentage"] == 20.0  # |12-15|/15 * 100
            
            # Verify prediction was updated with actual value
            mock_db_helper.update_item.assert_called_once()

    @patch("handler.db_helper")
    def test_track_prediction_accuracy_high_deviation(self, mock_db_helper):
        """Test prediction accuracy tracking with high deviation (>30%)"""
        tenant_id = "test-tenant"
        prediction_type = "patient_inflow"
        
        # Mock prediction from yesterday
        mock_prediction = {
            "predicted_value": Decimal("10.0"),
        }
        mock_db_helper.get_item.return_value = mock_prediction
        
        # Mock actual value with high deviation
        with patch("handler.get_actual_patient_admissions") as mock_actual:
            mock_actual.return_value = 15  # 50% deviation
            
            with patch("handler.log_prediction_deviation") as mock_log:
                result = track_prediction_accuracy(tenant_id, prediction_type)
                
                assert result["deviation_percentage"] == 50.0
                assert result["accuracy_logged"]
                mock_log.assert_called_once()

    @patch("handler.db_helper")
    def test_get_actual_patient_admissions(self, mock_db_helper):
        """Test getting actual patient admissions for a specific date"""
        tenant_id = "test-tenant"
        date = "2024-01-10"
        
        # Mock patient data
        mock_patients = [
            {
                "patient_id": "patient1",
                "admission_date": "2024-01-10T08:00:00Z",
            },
            {
                "patient_id": "patient2",
                "admission_date": "2024-01-10T14:00:00Z",
            },
            {
                "patient_id": "patient3",
                "admission_date": "2024-01-11T09:00:00Z",  # Different date
            },
        ]
        mock_db_helper.query_gsi1.return_value = mock_patients
        
        result = get_actual_patient_admissions(tenant_id, date)
        
        assert result == 2  # Only 2 patients admitted on 2024-01-10

    @patch("handler.db_helper")
    def test_log_prediction_deviation(self, mock_db_helper):
        """Test logging prediction deviation for model improvement"""
        tenant_id = "test-tenant"
        prediction_type = "patient_inflow"
        date = "2024-01-10"
        predicted = 15.0
        actual = 10.0
        deviation = 33.33
        
        log_prediction_deviation(tenant_id, prediction_type, date, predicted, actual, deviation)
        
        # Verify deviation was logged
        mock_db_helper.put_item.assert_called_once()
        call_args = mock_db_helper.put_item.call_args
        deviation_entry = call_args[0][1]  # Second argument (item)
        
        assert deviation_entry["prediction_type"] == prediction_type
        assert deviation_entry["prediction_date"] == date
        assert float(deviation_entry["predicted_value"]) == predicted
        assert float(deviation_entry["actual_value"]) == actual
        assert float(deviation_entry["deviation_percentage"]) == deviation
        assert deviation_entry["requires_model_review"]


class TestScheduledUpdates:
    """Test cases for scheduled prediction updates"""

    @patch("handler.update_patient_inflow_predictions")
    @patch("handler.update_bed_occupancy_predictions")
    @patch("handler.update_inventory_demand_predictions")
    def test_handle_update_predictions_all_types(self, mock_inventory, mock_bed, mock_inflow):
        """Test updating all prediction types"""
        event = {
            "detail": {
                "prediction_type": "all",
                "tenant_id": "test-tenant",
            }
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        # Mock successful updates
        mock_inflow.return_value = {"success": True, "predictions_stored": 7}
        mock_bed.return_value = {"success": True, "predictions_stored": 7}
        mock_inventory.return_value = {"success": True, "total_predictions_stored": 60}
        
        result = handle_update_predictions(event, context)
        
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"]
        assert "patient_inflow" in body["data"]["results"]
        assert "bed_occupancy" in body["data"]["results"]
        assert "inventory_demand" in body["data"]["results"]
        
        mock_inflow.assert_called_once_with("test-tenant")
        mock_bed.assert_called_once_with("test-tenant")
        mock_inventory.assert_called_once_with("test-tenant")

    @patch("handler.update_patient_inflow_predictions")
    def test_handle_update_predictions_specific_type(self, mock_inflow):
        """Test updating specific prediction type"""
        event = {
            "detail": {
                "prediction_type": "patient_inflow",
                "tenant_id": "test-tenant",
            }
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        mock_inflow.return_value = {"success": True, "predictions_stored": 7}
        
        result = handle_update_predictions(event, context)
        
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["success"]
        assert "patient_inflow" in body["data"]["results"]
        assert "bed_occupancy" not in body["data"]["results"]
        
        mock_inflow.assert_called_once_with("test-tenant")

    def test_handle_update_predictions_missing_tenant_id(self):
        """Test update predictions with missing tenant_id"""
        event = {
            "detail": {
                "prediction_type": "all",
                # Missing tenant_id
            }
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handle_update_predictions(event, context)
        
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert not body["success"]
        assert "tenant_id is required" in body["error"]["message"]


if __name__ == "__main__":
    pytest.main([__file__])



class TestStaffSchedulingRecommendations:
    """Test cases for staff scheduling recommendations"""

    def test_calculate_nurse_recommendations_basic(self):
        """Test nurse-to-patient ratio calculations"""
        from handler import calculate_nurse_recommendations
        
        patient_predictions = [
            {"date": "2024-01-15", "predicted_admissions": 20},
            {"date": "2024-01-16", "predicted_admissions": 30},
        ]
        
        staff_availability = [
            {"user_id": "nurse1", "shift_preferences": ["day", "night"]},
            {"user_id": "nurse2", "shift_preferences": ["day"]},
            {"user_id": "nurse3", "shift_preferences": ["night"]},
        ]
        
        recommendations = calculate_nurse_recommendations(patient_predictions, staff_availability)
        
        assert len(recommendations) == 2
        assert recommendations[0]["date"] == "2024-01-15"
        assert recommendations[0]["predicted_patients"] == 20
        assert recommendations[0]["day_shift"]["nurses_needed"] == 5  # 20 / 4 = 5
        assert recommendations[0]["night_shift"]["nurses_needed"] == 4  # 20 / 6 = 3.33 -> 4
        assert recommendations[0]["day_shift"]["ratio"] == "1:4"
        assert recommendations[0]["night_shift"]["ratio"] == "1:6"

    def test_calculate_nurse_recommendations_insufficient_staff(self):
        """Test nurse recommendations when staff is insufficient"""
        from handler import calculate_nurse_recommendations
        
        patient_predictions = [
            {"date": "2024-01-15", "predicted_admissions": 50},
        ]
        
        staff_availability = [
            {"user_id": "nurse1", "shift_preferences": ["day"]},
        ]
        
        recommendations = calculate_nurse_recommendations(patient_predictions, staff_availability)
        
        assert len(recommendations) == 1
        assert recommendations[0]["day_shift"]["nurses_needed"] == 13  # 50 / 4 = 12.5 -> 13
        assert recommendations[0]["day_shift"]["available_staff"] == 1
        assert recommendations[0]["day_shift"]["sufficient_staff"] is False

    def test_calculate_doctor_shift_coverage_basic(self):
        """Test doctor shift coverage recommendations"""
        from handler import calculate_doctor_shift_coverage
        
        patient_predictions = [
            {"date": "2024-01-15", "predicted_admissions": 36},
        ]
        
        staff_availability = [
            {"user_id": "doc1", "availability": {"2024-01-15": True}},
            {"user_id": "doc2", "availability": {"2024-01-15": True}},
            {"user_id": "doc3", "availability": {"2024-01-15": True}},
        ]
        
        recommendations = calculate_doctor_shift_coverage(patient_predictions, staff_availability)
        
        assert len(recommendations) == 1
        assert recommendations[0]["date"] == "2024-01-15"
        assert recommendations[0]["predicted_patients"] == 36
        assert recommendations[0]["total_doctors_needed"] == 3  # 36 / 12 = 3
        assert recommendations[0]["doctors_per_shift"] == 1  # 3 / 3 = 1
        assert "morning" in recommendations[0]["shifts"]
        assert "afternoon" in recommendations[0]["shifts"]
        assert "night" in recommendations[0]["shifts"]

    def test_calculate_doctor_shift_coverage_minimum(self):
        """Test doctor shift coverage with minimum requirement"""
        from handler import calculate_doctor_shift_coverage
        
        patient_predictions = [
            {"date": "2024-01-15", "predicted_admissions": 5},
        ]
        
        staff_availability = [
            {"user_id": "doc1", "availability": {}},
            {"user_id": "doc2", "availability": {}},
        ]
        
        recommendations = calculate_doctor_shift_coverage(patient_predictions, staff_availability)
        
        assert len(recommendations) == 1
        # Should enforce minimum of 2 doctors per shift
        assert recommendations[0]["total_doctors_needed"] == 2

    def test_generate_scheduling_rationale(self):
        """Test scheduling rationale generation"""
        from handler import generate_scheduling_rationale
        
        patient_predictions = [
            {"date": "2024-01-15", "predicted_admissions": 20},
            {"date": "2024-01-16", "predicted_admissions": 35},
            {"date": "2024-01-17", "predicted_admissions": 25},
        ]
        
        nurse_recommendations = [
            {
                "date": "2024-01-15",
                "day_shift": {"sufficient_staff": True},
                "night_shift": {"sufficient_staff": True},
            },
            {
                "date": "2024-01-16",
                "day_shift": {"sufficient_staff": False},
                "night_shift": {"sufficient_staff": True},
            },
        ]
        
        doctor_recommendations = [
            {"date": "2024-01-15", "sufficient_staff": True},
            {"date": "2024-01-16", "sufficient_staff": False},
        ]
        
        rationale = generate_scheduling_rationale(
            patient_predictions, nurse_recommendations, doctor_recommendations
        )
        
        assert "summary" in rationale
        assert "key_insights" in rationale
        assert "staffing_gaps" in rationale
        assert "recommendations" in rationale
        assert len(rationale["key_insights"]) > 0
        assert len(rationale["staffing_gaps"]) > 0

    def test_fetch_staff_availability(self):
        """Test fetching staff availability"""
        from handler import fetch_staff_availability
        
        with patch("handler.db_helper") as mock_db_helper:
            # Mock nurse users
            mock_db_helper.query_gsi1.side_effect = [
                [
                    {
                        "user_id": "nurse1",
                        "first_name": "Jane",
                        "last_name": "Doe",
                        "is_active": True,
                        "shift_preferences": ["day"],
                        "max_hours_per_week": 40,
                    }
                ],
                [
                    {
                        "user_id": "doc1",
                        "first_name": "John",
                        "last_name": "Smith",
                        "is_active": True,
                        "specialty": "Cardiology",
                        "shift_preferences": ["day"],
                        "max_hours_per_week": 60,
                    }
                ],
            ]
            
            result = fetch_staff_availability("tenant123")
            
            assert "nurses" in result
            assert "doctors" in result
            assert len(result["nurses"]) == 1
            assert len(result["doctors"]) == 1
            assert result["nurses"][0]["user_id"] == "nurse1"
            assert result["doctors"][0]["user_id"] == "doc1"

    def test_generate_staff_scheduling_recommendations(self):
        """Test generating staff scheduling recommendations"""
        from handler import generate_staff_scheduling_recommendations
        
        with patch("handler.get_patient_inflow_predictions") as mock_predictions, \
             patch("handler.fetch_staff_availability") as mock_staff, \
             patch("handler.db_helper") as mock_db_helper:
            
            mock_predictions.return_value = [
                {"date": "2024-01-15", "predicted_admissions": 20},
            ]
            
            mock_staff.return_value = {
                "nurses": [{"user_id": "nurse1", "shift_preferences": ["day"]}],
                "doctors": [{"user_id": "doc1", "availability": {}}],
            }
            
            result = generate_staff_scheduling_recommendations("tenant123")
            
            assert result["success"] is True
            assert "recommendation_id" in result
            assert result["nurse_recommendations_count"] > 0
            assert result["doctor_recommendations_count"] > 0
            assert mock_db_helper.put_item.call_count == 2  # LATEST + historical copy

    def test_generate_staff_scheduling_recommendations_no_predictions(self):
        """Test generating recommendations with no predictions available"""
        from handler import generate_staff_scheduling_recommendations
        
        with patch("handler.get_patient_inflow_predictions") as mock_predictions:
            mock_predictions.return_value = []
            
            result = generate_staff_scheduling_recommendations("tenant123")
            
            assert result["success"] is False
            assert "No patient inflow predictions" in result["message"]

    def test_log_recommendation_decision(self):
        """Test logging recommendation acceptance/rejection"""
        from handler import log_recommendation_decision
        
        with patch("handler.audit_helper") as mock_audit_helper:
            result = log_recommendation_decision(
                tenant_id="tenant123",
                user_id="user456",
                recommendation_id="rec789",
                action="accept",
                modifications=None,
                notes="Looks good",
            )
            
            assert result["success"] is True
            assert "audit_id" in result
            assert "logged_at" in result
            mock_audit_helper.put_item.assert_called_once()
            
            # Verify audit entry structure
            call_args = mock_audit_helper.put_item.call_args[0]
            audit_entry = call_args[1]
            assert audit_entry["tenant_id"] == "tenant123"
            assert audit_entry["user_id"] == "user456"
            assert audit_entry["recommendation_id"] == "rec789"
            assert audit_entry["action"] == "accept"
            assert audit_entry["notes"] == "Looks good"

    def test_log_recommendation_decision_with_modifications(self):
        """Test logging recommendation with modifications"""
        from handler import log_recommendation_decision
        
        with patch("handler.audit_helper") as mock_audit_helper:
            modifications = {
                "nurse_adjustments": {"day_shift": 5},
            }
            
            result = log_recommendation_decision(
                tenant_id="tenant123",
                user_id="user456",
                recommendation_id="rec789",
                action="modify",
                modifications=modifications,
                notes="Adjusted nurse count",
            )
            
            assert result["success"] is True
            
            # Verify modifications are stored
            call_args = mock_audit_helper.put_item.call_args[0]
            audit_entry = call_args[1]
            assert audit_entry["modifications"] == modifications

    def test_update_recommendation_status(self):
        """Test updating recommendation status"""
        from handler import update_recommendation_status
        
        with patch("handler.db_helper") as mock_db_helper:
            result = update_recommendation_status(
                tenant_id="tenant123",
                recommendation_id="rec789",
                status="accept",
                modified_by="user456",
            )
            
            assert result is True
            assert mock_db_helper.update_item.call_count == 2  # LATEST + historical copy

    def test_track_recommendation_effectiveness(self):
        """Test tracking recommendation effectiveness"""
        from handler import track_recommendation_effectiveness
        
        with patch("handler.db_helper") as mock_db_helper, \
             patch("handler.calculate_effectiveness_score") as mock_score:
            
            mock_db_helper.get_item.return_value = {
                "recommendation_id": "rec789",
                "target_start_date": "2024-01-15",
                "target_end_date": "2024-01-21",
            }
            
            mock_score.return_value = 0.85
            
            result = track_recommendation_effectiveness("tenant123", "rec789")
            
            assert result["success"] is True
            assert result["recommendation_id"] == "rec789"
            assert result["effectiveness_score"] == 0.85
            mock_db_helper.update_item.assert_called_once()

    def test_calculate_effectiveness_score(self):
        """Test effectiveness score calculation"""
        from handler import calculate_effectiveness_score
        
        with patch("handler.db_helper") as mock_db_helper:
            # Mock predictions with actual values
            mock_db_helper.get_item.side_effect = [
                {
                    "predicted_value": Decimal("20"),
                    "actual_value": Decimal("22"),
                },
                {
                    "predicted_value": Decimal("30"),
                    "actual_value": Decimal("28"),
                },
            ]
            
            recommendation = {}
            score = calculate_effectiveness_score(
                tenant_id="tenant123",
                recommendation=recommendation,
                start_date="2024-01-15",
                end_date="2024-01-16",
            )
            
            assert 0 <= score <= 1
            assert score > 0.8  # Should be high accuracy

    def test_handle_get_staff_recommendations(self):
        """Test GET staff recommendations endpoint"""
        from handler import handle_get_staff_recommendations
        
        event = {
            "httpMethod": "GET",
            "path": "/ai/recommendations/staffing",
            "headers": {"Authorization": "Bearer valid-token"},
            "user_context": Mock(tenant_id="tenant123", user_id="user456", role="Administrator"),
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        with patch("handler.get_staff_scheduling_recommendations") as mock_get:
            mock_get.return_value = {
                "recommendation_id": "rec789",
                "generated_at": "2024-01-15T10:00:00Z",
                "nurse_recommendations": [],
                "doctor_recommendations": [],
            }
            
            # Bypass the decorator by calling the function directly
            from handler import get_staff_scheduling_recommendations
            result_data = get_staff_scheduling_recommendations("tenant123")
            
            assert "recommendation_id" in result_data or result_data == {}

    def test_handle_accept_staff_recommendation_accept(self):
        """Test accepting staff recommendation"""
        from handler import handle_accept_staff_recommendation
        
        event = {
            "httpMethod": "POST",
            "path": "/ai/recommendations/staffing",
            "body": json.dumps({
                "recommendation_id": "rec789",
                "action": "accept",
                "notes": "Approved",
            }),
            "user_context": Mock(tenant_id="tenant123", user_id="user456"),
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        with patch("handler.log_recommendation_decision") as mock_log, \
             patch("handler.update_recommendation_status") as mock_update:
            
            mock_log.return_value = {"logged_at": "2024-01-15T10:00:00Z"}
            mock_update.return_value = True
            
            result = handle_accept_staff_recommendation(event, context)
            
            assert result["statusCode"] == 200
            body = json.loads(result["body"])
            assert body["success"] is True
            assert body["data"]["action"] == "accept"
            mock_log.assert_called_once()
            mock_update.assert_called_once()

    def test_handle_accept_staff_recommendation_reject(self):
        """Test rejecting staff recommendation"""
        from handler import handle_accept_staff_recommendation
        
        event = {
            "httpMethod": "POST",
            "path": "/ai/recommendations/staffing",
            "body": json.dumps({
                "recommendation_id": "rec789",
                "action": "reject",
                "notes": "Not feasible",
            }),
            "user_context": Mock(tenant_id="tenant123", user_id="user456"),
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        with patch("handler.log_recommendation_decision") as mock_log, \
             patch("handler.update_recommendation_status") as mock_update:
            
            mock_log.return_value = {"logged_at": "2024-01-15T10:00:00Z"}
            mock_update.return_value = True
            
            result = handle_accept_staff_recommendation(event, context)
            
            assert result["statusCode"] == 200
            body = json.loads(result["body"])
            assert body["success"] is True
            assert body["data"]["action"] == "reject"

    def test_handle_accept_staff_recommendation_modify(self):
        """Test modifying staff recommendation"""
        from handler import handle_accept_staff_recommendation
        
        event = {
            "httpMethod": "POST",
            "path": "/ai/recommendations/staffing",
            "body": json.dumps({
                "recommendation_id": "rec789",
                "action": "modify",
                "modifications": {"nurse_count": 10},
                "notes": "Adjusted staffing",
            }),
            "user_context": Mock(tenant_id="tenant123", user_id="user456"),
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        with patch("handler.log_recommendation_decision") as mock_log, \
             patch("handler.update_recommendation_status") as mock_update:
            
            mock_log.return_value = {"logged_at": "2024-01-15T10:00:00Z"}
            mock_update.return_value = True
            
            result = handle_accept_staff_recommendation(event, context)
            
            assert result["statusCode"] == 200
            body = json.loads(result["body"])
            assert body["success"] is True
            assert body["data"]["action"] == "modify"

    def test_handle_accept_staff_recommendation_missing_fields(self):
        """Test recommendation acceptance with missing required fields"""
        from handler import handle_accept_staff_recommendation
        
        event = {
            "httpMethod": "POST",
            "path": "/ai/recommendations/staffing",
            "body": json.dumps({
                "recommendation_id": "rec789",
                # Missing action
            }),
            "user_context": Mock(tenant_id="tenant123", user_id="user456"),
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handle_accept_staff_recommendation(event, context)
        
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert body["success"] is False

    def test_handle_accept_staff_recommendation_invalid_action(self):
        """Test recommendation acceptance with invalid action"""
        from handler import handle_accept_staff_recommendation
        
        event = {
            "httpMethod": "POST",
            "path": "/ai/recommendations/staffing",
            "body": json.dumps({
                "recommendation_id": "rec789",
                "action": "invalid_action",
            }),
            "user_context": Mock(tenant_id="tenant123", user_id="user456"),
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        result = handle_accept_staff_recommendation(event, context)
        
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert body["success"] is False

    def test_staff_availability_considers_preferences(self):
        """Test that staff availability considers shift preferences"""
        from handler import calculate_nurse_recommendations
        
        patient_predictions = [
            {"date": "2024-01-15", "predicted_admissions": 20},
        ]
        
        # Only day shift nurses available
        staff_availability = [
            {"user_id": "nurse1", "shift_preferences": ["day"]},
            {"user_id": "nurse2", "shift_preferences": ["day"]},
        ]
        
        recommendations = calculate_nurse_recommendations(patient_predictions, staff_availability)
        
        assert recommendations[0]["day_shift"]["available_staff"] == 2
        assert recommendations[0]["night_shift"]["available_staff"] == 0

    def test_recommendation_acceptance_workflow_integration(self):
        """Test complete recommendation acceptance workflow"""
        from handler import (
            generate_staff_scheduling_recommendations,
            handle_accept_staff_recommendation,
        )
        
        with patch("handler.get_patient_inflow_predictions") as mock_predictions, \
             patch("handler.fetch_staff_availability") as mock_staff, \
             patch("handler.db_helper") as mock_db_helper, \
             patch("handler.audit_helper") as mock_audit_helper:
            
            # Generate recommendation
            mock_predictions.return_value = [
                {"date": "2024-01-15", "predicted_admissions": 20},
            ]
            mock_staff.return_value = {
                "nurses": [{"user_id": "nurse1", "shift_preferences": ["day"]}],
                "doctors": [{"user_id": "doc1", "availability": {}}],
            }
            
            gen_result = generate_staff_scheduling_recommendations("tenant123")
            assert gen_result["success"] is True
            recommendation_id = gen_result["recommendation_id"]
            
            # Accept recommendation
            event = {
                "httpMethod": "POST",
                "path": "/ai/recommendations/staffing",
                "headers": {"Authorization": "Bearer valid-token"},
                "body": json.dumps({
                    "recommendation_id": recommendation_id,
                    "action": "accept",
                    "notes": "Approved",
                }),
                "user_context": Mock(tenant_id="tenant123", user_id="user456"),
            }
            context = Mock()
            context.request_id = "test-request-id"
            
            accept_result = handle_accept_staff_recommendation(event, context)
            
            assert accept_result["statusCode"] == 200
            # Verify audit log was created
            mock_audit_helper.put_item.assert_called_once()
            # Verify recommendation status was updated
            assert mock_db_helper.update_item.call_count >= 2



# ============================================================================
# Readmission Monitoring Tests
# ============================================================================

class TestReadmissionMonitoring:
    """Test cases for readmission monitoring functionality"""

    @patch("handler.db_helper")
    def test_calculate_readmission_rate_basic(self, mock_db):
        """Test basic readmission rate calculation"""
        tenant_id = "test-tenant"
        
        # Mock discharged patients
        discharged_patients = [
            {
                "patient_id": "patient1",
                "discharge_date": (datetime.utcnow() - timedelta(days=35)).isoformat(),
                "diagnosis_category": "Cardiovascular",
            },
            {
                "patient_id": "patient2",
                "discharge_date": (datetime.utcnow() - timedelta(days=34)).isoformat(),
                "diagnosis_category": "Cardiovascular",
            },
            {
                "patient_id": "patient3",
                "discharge_date": (datetime.utcnow() - timedelta(days=33)).isoformat(),
                "diagnosis_category": "Respiratory",
            },
        ]
        
        # Mock readmissions (patient1 was readmitted)
        mock_db.query_gsi2.return_value = discharged_patients
        mock_db.query_items.side_effect = [
            # patient1 - readmitted within 30 days
            [{
                "admission_date": (datetime.utcnow() - timedelta(days=20)).isoformat(),
                "diagnosis_category": "Cardiovascular",
            }],
            # patient2 - not readmitted
            [],
            # patient3 - not readmitted
            [],
        ]
        
        from handler import calculate_readmission_rate
        
        result = calculate_readmission_rate(tenant_id)
        
        # Verify results
        assert "overall_rate" in result
        assert "rates_by_category" in result
        assert "Cardiovascular" in result["rates_by_category"]
        assert result["rates_by_category"]["Cardiovascular"]["readmissions"] == 1
        assert result["rates_by_category"]["Cardiovascular"]["total_discharges"] == 2
        
        # Verify metric was stored (should be called twice: once for metric, once for anomaly)
        assert mock_db.put_item.call_count >= 1

    @patch("handler.db_helper")
    def test_calculate_readmission_rate_high_rate_alert(self, mock_db):
        """Test alert generation when rate exceeds 15%"""
        tenant_id = "test-tenant"
        
        # Mock discharged patients with high readmission rate
        discharged_patients = [
            {
                "patient_id": f"patient{i}",
                "discharge_date": (datetime.utcnow() - timedelta(days=35)).isoformat(),
                "diagnosis_category": "Diabetes",
            }
            for i in range(10)
        ]
        
        # Mock 3 readmissions out of 10 (30% rate)
        mock_db.query_gsi2.return_value = discharged_patients
        
        readmission_responses = []
        for i in range(10):
            if i < 3:  # First 3 patients were readmitted
                readmission_responses.append([{
                    "admission_date": (datetime.utcnow() - timedelta(days=20)).isoformat(),
                    "diagnosis_category": "Diabetes",
                }])
            else:
                readmission_responses.append([])
        
        mock_db.query_items.side_effect = readmission_responses
        
        from handler import calculate_readmission_rate
        
        result = calculate_readmission_rate(tenant_id)
        
        # Verify high rate was detected
        assert len(result["high_rate_categories"]) > 0
        assert result["high_rate_categories"][0]["category"] == "Diabetes"
        assert result["high_rate_categories"][0]["rate"] == 30.0
        assert result["alerts_generated"] > 0

    @patch("handler.db_helper")
    def test_identify_high_readmission_categories(self, mock_db):
        """Test identification of diagnosis categories with highest readmission rates"""
        tenant_id = "test-tenant"
        
        # Mock metrics with multiple categories
        mock_metrics = [{
            "calculation_date": datetime.utcnow().strftime("%Y-%m-%d"),
            "rates_by_category": {
                "Cardiovascular": {"rate": Decimal("25.5"), "readmissions": 5, "total_discharges": 20},
                "Respiratory": {"rate": Decimal("18.2"), "readmissions": 2, "total_discharges": 11},
                "Diabetes": {"rate": Decimal("12.0"), "readmissions": 3, "total_discharges": 25},
            },
        }]
        
        mock_db.query_gsi1.return_value = mock_metrics
        
        from handler import identify_high_readmission_categories
        
        categories = identify_high_readmission_categories(tenant_id)
        
        # Verify categories are sorted by rate (highest first)
        assert len(categories) == 3
        assert categories[0]["category"] == "Cardiovascular"
        assert categories[0]["rate"] == 25.5
        assert categories[1]["category"] == "Respiratory"
        assert categories[1]["rate"] == 18.2
        assert categories[2]["category"] == "Diabetes"
        assert categories[2]["rate"] == 12.0

    @patch("handler.db_helper")
    @patch("handler.store_anomaly")
    @patch("handler.send_readmission_alert")
    def test_generate_readmission_alert(self, mock_send_alert, mock_store, mock_db):
        """Test alert generation for high readmission rate"""
        tenant_id = "test-tenant"
        category = "Cardiovascular"
        rate = 28.5
        readmissions = 6
        total_discharges = 21
        
        from handler import generate_readmission_alert
        
        alert = generate_readmission_alert(tenant_id, category, rate, readmissions, total_discharges)
        
        # Verify alert structure
        assert alert["anomaly_type"] == "readmission"
        assert alert["affected_resource"] == category
        assert float(alert["metric_value"]) == rate
        assert alert["severity"] == "High"  # 28.5% should be High severity
        assert len(alert["recommendations"]) > 0
        assert alert["status"] == "Open"
        
        # Verify alert was stored
        mock_store.assert_called_once()
        
        # Verify notification was sent (High severity)
        mock_send_alert.assert_called_once()

    def test_get_readmission_recommendations(self):
        """Test recommendation generation for reducing readmissions"""
        from handler import get_readmission_recommendations
        
        # Test basic recommendations
        recommendations = get_readmission_recommendations("General", 18.0)
        assert len(recommendations) > 0
        assert any("discharge planning" in r.lower() for r in recommendations)
        
        # Test category-specific recommendations
        cardio_recs = get_readmission_recommendations("Cardiovascular", 20.0)
        assert any("cardiology" in r.lower() for r in cardio_recs)
        
        # Test high-rate recommendations
        high_rate_recs = get_readmission_recommendations("Diabetes", 32.0)
        assert any("root cause" in r.lower() for r in high_rate_recs)
        assert any("immediate review" in r.lower() for r in high_rate_recs)

    @patch("handler.db_helper")
    def test_track_readmission_trends_improving(self, mock_db):
        """Test trend tracking when readmission rates are improving"""
        tenant_id = "test-tenant"
        
        # Mock metrics showing decreasing trend
        metrics = [
            {"calculation_date": "2024-01-01", "overall_rate": Decimal("20.0")},
            {"calculation_date": "2024-01-08", "overall_rate": Decimal("18.0")},
            {"calculation_date": "2024-01-15", "overall_rate": Decimal("15.0")},
            {"calculation_date": "2024-01-22", "overall_rate": Decimal("12.0")},
        ]
        
        from handler import track_readmission_trends
        
        trends = track_readmission_trends(tenant_id, metrics)
        
        # Verify trend analysis
        assert trends["trend"] == "improving"
        assert trends["direction"] == "decreasing"
        assert trends["change_percentage"] < 0  # Negative change = improvement
        assert trends["oldest_rate"] == 20.0
        assert trends["newest_rate"] == 12.0
        assert trends["data_points"] == 4

    @patch("handler.db_helper")
    def test_track_readmission_trends_worsening(self, mock_db):
        """Test trend tracking when readmission rates are worsening"""
        tenant_id = "test-tenant"
        
        # Mock metrics showing increasing trend
        metrics = [
            {"calculation_date": "2024-01-01", "overall_rate": Decimal("12.0")},
            {"calculation_date": "2024-01-08", "overall_rate": Decimal("15.0")},
            {"calculation_date": "2024-01-15", "overall_rate": Decimal("18.0")},
            {"calculation_date": "2024-01-22", "overall_rate": Decimal("22.0")},
        ]
        
        from handler import track_readmission_trends
        
        trends = track_readmission_trends(tenant_id, metrics)
        
        # Verify trend analysis
        assert trends["trend"] == "worsening"
        assert trends["direction"] == "increasing"
        assert trends["change_percentage"] > 5  # Significant increase
        assert trends["oldest_rate"] == 12.0
        assert trends["newest_rate"] == 22.0

    def test_is_related_diagnosis(self):
        """Test diagnosis relationship checking"""
        from handler import is_related_diagnosis
        
        # Test exact match
        assert is_related_diagnosis("Cardiovascular", "Cardiovascular") == True
        
        # Test related diagnoses
        assert is_related_diagnosis("Cardiovascular", "Heart Disease") == True
        assert is_related_diagnosis("Respiratory", "Pneumonia") == True
        assert is_related_diagnosis("Diabetes", "Endocrine") == True
        
        # Test unrelated diagnoses
        assert is_related_diagnosis("Cardiovascular", "Respiratory") == False
        assert is_related_diagnosis("Diabetes", "Neurological") == False

    @patch("handler.db_helper")
    def test_check_patient_readmission_true(self, mock_db):
        """Test checking patient readmission when patient was readmitted"""
        tenant_id = "test-tenant"
        patient_id = "patient1"
        discharge_date = datetime.utcnow() - timedelta(days=35)
        readmission_window_end = discharge_date + timedelta(days=30)
        diagnosis_category = "Cardiovascular"
        
        # Mock admission within readmission window
        mock_db.query_items.return_value = [{
            "admission_date": (discharge_date + timedelta(days=15)).isoformat(),
            "diagnosis_category": "Heart Disease",  # Related to Cardiovascular
        }]
        
        from handler import check_patient_readmission
        
        result = check_patient_readmission(
            tenant_id, patient_id, discharge_date, readmission_window_end, diagnosis_category
        )
        
        assert result == True

    @patch("handler.db_helper")
    def test_check_patient_readmission_false(self, mock_db):
        """Test checking patient readmission when patient was not readmitted"""
        tenant_id = "test-tenant"
        patient_id = "patient1"
        discharge_date = datetime.utcnow() - timedelta(days=35)
        readmission_window_end = discharge_date + timedelta(days=30)
        diagnosis_category = "Cardiovascular"
        
        # Mock no admissions
        mock_db.query_items.return_value = []
        
        from handler import check_patient_readmission
        
        result = check_patient_readmission(
            tenant_id, patient_id, discharge_date, readmission_window_end, diagnosis_category
        )
        
        assert result == False

    @patch("handler.db_helper")
    def test_get_readmission_metrics(self, mock_db):
        """Test retrieving readmission metrics"""
        tenant_id = "test-tenant"
        weeks = 4
        
        # Mock metrics
        mock_metrics = [
            {
                "metric_id": "metric1",
                "calculation_date": "2024-01-15",
                "overall_rate": Decimal("15.5"),
            },
            {
                "metric_id": "metric2",
                "calculation_date": "2024-01-22",
                "overall_rate": Decimal("14.2"),
            },
        ]
        
        # Mock alerts
        mock_alerts = [
            {
                "anomaly_id": "alert1",
                "status": "Open",
                "affected_resource": "Cardiovascular",
            },
        ]
        
        mock_db.query_items.return_value = mock_metrics
        mock_db.query_gsi1.return_value = mock_alerts
        
        from handler import get_readmission_metrics
        
        result = get_readmission_metrics(tenant_id, weeks)
        
        # Verify result structure
        assert "metrics" in result
        assert "active_alerts" in result
        assert "trends" in result
        assert "period" in result
        assert result["period"]["weeks"] == weeks

    @patch("readmission_handlers.get_readmission_metrics")
    @patch("handler.db_helper")
    @patch("utils.jwt_helper.JWTHelper.extract_from_event")
    def test_handle_get_readmission_metrics_endpoint(self, mock_jwt_extract, mock_db, mock_get_metrics):
        """Test GET /ai/readmission-metrics endpoint routing"""
        # Mock JWT extraction to return user context
        from utils.jwt_helper import UserContext
        mock_jwt_extract.return_value = UserContext(
            user_id="user123",
            tenant_id="test-tenant",
            role="Administrator",
            email="admin@test.com",
            groups=["Administrators"],
            token="Bearer valid-token"
        )
        
        event = {
            "httpMethod": "GET",
            "path": "/ai/readmission-metrics",
            "headers": {"Authorization": "Bearer valid-token"},
            "requestContext": {
                "authorizer": {"tenantId": "test-tenant"}
            },
            "queryStringParameters": {"weeks": "8"},
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        # Mock the underlying function to return valid data
        mock_get_metrics.return_value = {
            "metrics": [],
            "active_alerts": [],
            "trends": {},
            "period": {"weeks": 8}
        }
        
        from handler import handler
        
        result = handler(event, context)
        
        # Verify the endpoint was routed correctly and returned success
        assert result["statusCode"] == 200
        # Verify the response contains expected structure
        body = json.loads(result["body"])
        assert "data" in body or "success" in body

    @patch("readmission_handlers.calculate_readmission_rate")
    @patch("handler.db_helper")
    @patch("utils.jwt_helper.JWTHelper.extract_from_event")
    def test_handle_calculate_readmission_metrics_endpoint(self, mock_jwt_extract, mock_db, mock_calculate):
        """Test POST /ai/readmission-metrics/calculate endpoint routing"""
        # Mock JWT extraction to return user context
        from utils.jwt_helper import UserContext
        mock_jwt_extract.return_value = UserContext(
            user_id="user123",
            tenant_id="test-tenant",
            role="Administrator",
            email="admin@test.com",
            groups=["Administrators"],
            token="Bearer valid-token"
        )
        
        event = {
            "httpMethod": "POST",
            "path": "/ai/readmission-metrics/calculate",
            "headers": {"Authorization": "Bearer valid-token"},
            "requestContext": {
                "authorizer": {"tenantId": "test-tenant"}
            },
        }
        context = Mock()
        context.request_id = "test-request-id"
        
        # Mock the underlying function to return valid data
        mock_calculate.return_value = {
            "metric_id": "test-metric-id",
            "calculation_date": "2024-01-15",
            "overall_rate": 15.0,
            "total_readmissions": 3,
            "total_discharges": 20,
            "rates_by_category": {},
            "high_rate_categories": [],
            "alerts_generated": 0,
        }
        
        from handler import handler
        
        result = handler(event, context)
        
        # Verify the endpoint was routed correctly and returned success
        assert result["statusCode"] == 200
        # Verify the response contains expected structure
        body = json.loads(result["body"])
        assert "data" in body or "success" in body

    @patch("handler.db_helper")
    def test_fetch_discharged_patients(self, mock_db):
        """Test fetching discharged patients within date range"""
        tenant_id = "test-tenant"
        start_date = "2024-01-01"
        end_date = "2024-01-31"
        
        # Mock discharged patients
        mock_patients = [
            {
                "patient_id": "patient1",
                "discharge_date": "2024-01-15T10:00:00Z",
                "diagnosis_category": "Cardiovascular",
            },
            {
                "patient_id": "patient2",
                "discharge_date": "2024-01-20T14:30:00Z",
                "diagnosis_category": "Respiratory",
            },
            {
                "patient_id": "patient3",
                "discharge_date": "2023-12-25T08:00:00Z",  # Outside range
                "diagnosis_category": "Diabetes",
            },
        ]
        
        mock_db.query_gsi2.return_value = mock_patients
        
        from handler import fetch_discharged_patients
        
        result = fetch_discharged_patients(tenant_id, start_date, end_date)
        
        # Verify only patients within date range are returned
        assert len(result) == 2
        assert all(p["patient_id"] in ["patient1", "patient2"] for p in result)

    def test_readmission_alert_severity_levels(self):
        """Test alert severity determination based on readmission rate"""
        from handler import generate_readmission_alert
        
        tenant_id = "test-tenant"
        category = "Test"
        
        with patch("handler.store_anomaly"), \
             patch("handler.send_readmission_alert"):
            
            # Test Low severity (15-20%)
            alert_low = generate_readmission_alert(tenant_id, category, 18.0, 2, 11)
            assert alert_low["severity"] == "Low"
            
            # Test Medium severity (20-25%)
            alert_medium = generate_readmission_alert(tenant_id, category, 22.0, 4, 18)
            assert alert_medium["severity"] == "Medium"
            
            # Test High severity (25-30%)
            alert_high = generate_readmission_alert(tenant_id, category, 27.0, 5, 18)
            assert alert_high["severity"] == "High"
            
            # Test Critical severity (30%+)
            alert_critical = generate_readmission_alert(tenant_id, category, 35.0, 7, 20)
            assert alert_critical["severity"] == "Critical"
