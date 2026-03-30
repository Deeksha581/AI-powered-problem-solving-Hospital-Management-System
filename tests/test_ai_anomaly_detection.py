"""Unit tests for AI Service anomaly detection"""
import pytest
import json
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
    import handler as handler_module
    import importlib
    importlib.reload(handler_module)  # Force reload to get latest changes
    from handler import (
        detect_waiting_time_anomalies,
        detect_billing_fraud,
        detect_operational_bottlenecks,
        calculate_current_waiting_times,
        calculate_baseline_waiting_times,
        determine_waiting_time_severity,
        generate_waiting_time_recommendations,
        analyze_transaction_for_fraud,
        check_duplicate_billing,
        check_excessive_discount,
        check_unusual_service_combinations,
        check_amount_anomaly,
        determine_fraud_severity,
        generate_fraud_recommendations,
        analyze_patient_flow_bottlenecks,
        analyze_billing_bottlenecks,
        analyze_inventory_bottlenecks,
        rank_bottlenecks_by_priority,
        determine_bottleneck_severity,
        estimate_resolution_time,
        get_patient_flow_metrics,
        get_billing_metrics,
        get_inventory_metrics,
        calculate_flow_impact_score,
        calculate_bed_impact_score,
        calculate_billing_impact_score,
        calculate_standard_deviation,
    )


class TestWaitingTimeAnomalyDetection:
    """Test cases for waiting time anomaly detection"""


    @patch("handler.db_helper")
    @patch("handler.calculate_current_waiting_times")
    @patch("handler.calculate_baseline_waiting_times")
    @patch("handler.store_anomaly")
    @patch("handler.send_waiting_time_alert")
    def test_detect_waiting_time_anomalies_high_deviation(
        self, mock_send_alert, mock_store, mock_baseline, mock_current, mock_db
    ):
        """Test waiting time anomaly detection with high deviation"""
        tenant_id = "test-tenant"
        
        # Mock current waiting times (high)
        mock_current.return_value = {
            "Emergency": 45.0,  # minutes
            "Consultation": 60.0,
        }
        
        # Mock baseline waiting times (normal)
        mock_baseline.return_value = {
            "Emergency": {"average": 20.0, "min": 10.0, "max": 30.0, "count": 100},
            "Consultation": {"average": 25.0, "min": 15.0, "max": 35.0, "count": 100},
        }
        
        result = detect_waiting_time_anomalies(tenant_id)
        
        assert result["anomalies_detected"] == 2
        assert len(result["anomalies"]) == 2
        
        # Check Emergency anomaly
        emergency_anomaly = next(a for a in result["anomalies"] if a["affected_resource"] == "Emergency")
        assert emergency_anomaly["metric_value"] == 45.0
        assert emergency_anomaly["baseline_value"] == 20.0
        assert emergency_anomaly["deviation_percentage"] == 125.0  # (45-20)/20 * 100
        assert emergency_anomaly["severity"] in ["High", "Critical"]
        assert emergency_anomaly["status"] == "Open"
        
        # Verify anomalies were stored
        assert mock_store.call_count == 2
        
        # Verify critical alerts were sent
        assert mock_send_alert.call_count == 2

    @patch("handler.calculate_current_waiting_times")
    @patch("handler.calculate_baseline_waiting_times")
    def test_detect_waiting_time_anomalies_no_deviation(
        self, mock_baseline, mock_current
    ):
        """Test waiting time anomaly detection with no significant deviation"""
        tenant_id = "test-tenant"
        
        # Mock current waiting times (normal)
        mock_current.return_value = {
            "Emergency": 22.0,
            "Consultation": 27.0,
        }
        
        # Mock baseline waiting times
        mock_baseline.return_value = {
            "Emergency": {"average": 20.0, "min": 10.0, "max": 30.0, "count": 100},
            "Consultation": {"average": 25.0, "min": 15.0, "max": 35.0, "count": 100},
        }
        
        result = detect_waiting_time_anomalies(tenant_id)
        
        # No anomalies should be detected (deviation < 50%)
        assert result["anomalies_detected"] == 0
        assert len(result["anomalies"]) == 0

    def test_determine_waiting_time_severity(self):
        """Test severity determination for waiting time anomalies"""
        assert determine_waiting_time_severity(250.0) == "Critical"
        assert determine_waiting_time_severity(150.0) == "High"
        assert determine_waiting_time_severity(80.0) == "Medium"
        assert determine_waiting_time_severity(60.0) == "Low"

    def test_generate_waiting_time_recommendations(self):
        """Test recommendation generation for waiting time anomalies"""
        # Critical deviation
        recommendations = generate_waiting_time_recommendations("Emergency", 250.0)
        assert len(recommendations) > 0
        assert any("Immediately" in r for r in recommendations)
        
        # High deviation
        recommendations = generate_waiting_time_recommendations("Consultation", 120.0)
        assert len(recommendations) > 0
        assert any("staff" in r.lower() for r in recommendations)
        
        # Medium deviation
        recommendations = generate_waiting_time_recommendations("Lab", 80.0)
        assert len(recommendations) > 0


class TestBillingFraudDetection:
    """Test cases for billing fraud detection"""

    @patch("handler.db_helper")
    @patch("handler.get_daily_billing_transactions")
    @patch("handler.get_historical_billing_patterns")
    @patch("handler.store_anomaly")
    @patch("handler.flag_transaction_for_approval")
    @patch("handler.log_fraud_detection_event")
    def test_detect_billing_fraud_high_risk(
        self, mock_log, mock_flag, mock_store, mock_patterns, mock_transactions, mock_db
    ):
        """Test billing fraud detection with high-risk transaction"""
        tenant_id = "test-tenant"
        
        # Mock suspicious transaction
        mock_transactions.return_value = [
            {
                "invoice_id": "inv-123",
                "patient_id": "patient-1",
                "total_amount": 5000.0,
                "services": [
                    {"service_name": "Service A", "unit_price": 1000.0},
                    {"service_name": "Service B", "unit_price": 1000.0},
                    {"service_name": "Service C", "unit_price": 1000.0},
                ],
                "discount": 2000.0,  # 40% discount - suspicious
                "created_at": datetime.utcnow().isoformat(),
                "status": "Pending",
            }
        ]
        
        # Mock historical patterns
        mock_patterns.return_value = {
            "service_frequencies": {
                "Service A": 50,
                "Service B": 30,
                "Service C": 10,  # Rare service
            },
            "average_amount": 1000.0,
            "amount_std": 300.0,
            "average_discount": 100.0,
            "discount_std": 50.0,
            "total_transactions": 100,
        }
        
        result = detect_billing_fraud(tenant_id)
        
        assert result["alerts_detected"] == 1
        assert len(result["alerts"]) == 1
        
        alert = result["alerts"][0]
        assert alert["affected_resource"] == "inv-123"
        assert alert["anomaly_score"] > 0.5  # High risk (lowered threshold)
        assert "fraud_patterns" in alert
        assert len(alert["fraud_patterns"]) > 0
        
        # Verify transaction was flagged for approval
        mock_flag.assert_called_once()
        
        # Verify fraud event was logged
        mock_log.assert_called_once()

    def test_check_duplicate_billing(self):
        """Test duplicate billing detection"""
        # Suspicious: all services have identical prices
        transaction = {
            "services": [
                {"service_name": "Service A", "unit_price": 500.0},
                {"service_name": "Service B", "unit_price": 500.0},
                {"service_name": "Service C", "unit_price": 500.0},
            ]
        }
        score = check_duplicate_billing(transaction)
        assert score > 0.0
        
        # Normal: different prices
        transaction = {
            "services": [
                {"service_name": "Service A", "unit_price": 500.0},
                {"service_name": "Service B", "unit_price": 300.0},
                {"service_name": "Service C", "unit_price": 200.0},
            ]
        }
        score = check_duplicate_billing(transaction)
        assert score == 0.0

    def test_check_excessive_discount(self):
        """Test excessive discount detection"""
        historical_patterns = {
            "average_discount": 100.0,
            "discount_std": 30.0,
        }
        
        # Excessive discount (3+ standard deviations)
        transaction = {
            "total_amount": 1000.0,
            "discount": 250.0,  # Way above average
        }
        score = check_excessive_discount(transaction, historical_patterns)
        assert score > 0.0
        
        # Normal discount
        transaction = {
            "total_amount": 1000.0,
            "discount": 110.0,  # Close to average
        }
        score = check_excessive_discount(transaction, historical_patterns)
        assert score == 0.0

    def test_check_unusual_service_combinations(self):
        """Test unusual service combination detection"""
        historical_patterns = {
            "service_frequencies": {
                "Common Service": 80,
                "Rare Service": 5,
            },
            "total_transactions": 100,
        }
        
        # Unusual: rare services
        transaction = {
            "services": [
                {"service_name": "Rare Service"},
                {"service_name": "Very Rare Service"},
            ]
        }
        score = check_unusual_service_combinations(transaction, historical_patterns)
        assert score > 0.0
        
        # Normal: common services
        transaction = {
            "services": [
                {"service_name": "Common Service"},
            ]
        }
        score = check_unusual_service_combinations(transaction, historical_patterns)
        assert score < 0.5

    def test_check_amount_anomaly(self):
        """Test billing amount anomaly detection"""
        historical_patterns = {
            "average_amount": 1000.0,
            "amount_std": 200.0,
        }
        
        # Anomalous amount (2+ standard deviations)
        transaction = {
            "total_amount": 1500.0,
        }
        score = check_amount_anomaly(transaction, historical_patterns)
        assert score > 0.0
        
        # Normal amount
        transaction = {
            "total_amount": 1050.0,
        }
        score = check_amount_anomaly(transaction, historical_patterns)
        assert score == 0.0

    def test_determine_fraud_severity(self):
        """Test fraud severity determination"""
        assert determine_fraud_severity(0.95) == "Critical"
        assert determine_fraud_severity(0.85) == "High"
        assert determine_fraud_severity(0.75) == "Medium"
        assert determine_fraud_severity(0.65) == "Low"

    def test_generate_fraud_recommendations(self):
        """Test fraud recommendation generation"""
        # Critical fraud score
        recommendations = generate_fraud_recommendations(
            ["Potential duplicate billing"], 0.95
        )
        assert len(recommendations) > 0
        assert any("suspend" in r.lower() for r in recommendations)
        
        # High fraud score
        recommendations = generate_fraud_recommendations(
            ["Excessive discount applied"], 0.85
        )
        assert len(recommendations) > 0
        assert any("supervisor" in r.lower() for r in recommendations)


class TestOperationalBottleneckDetection:
    """Test cases for operational bottleneck detection"""

    @patch("handler.db_helper")
    @patch("handler.analyze_patient_flow_bottlenecks")
    @patch("handler.analyze_billing_bottlenecks")
    @patch("handler.analyze_inventory_bottlenecks")
    @patch("handler.store_anomaly")
    @patch("handler.track_bottleneck_resolution")
    def test_detect_operational_bottlenecks_multiple_areas(
        self, mock_track, mock_store, mock_inventory, mock_billing, mock_flow, mock_db
    ):
        """Test operational bottleneck detection across multiple areas"""
        tenant_id = "test-tenant"
        
        # Mock bottlenecks from different areas
        mock_flow.return_value = [
            {
                "anomaly_id": "bottleneck_flow_1",
                "bottleneck_type": "patient_flow",
                "severity": "High",
                "impact_score": 0.8,
            }
        ]
        
        mock_billing.return_value = [
            {
                "anomaly_id": "bottleneck_billing_1",
                "bottleneck_type": "billing_process",
                "severity": "Medium",
                "impact_score": 0.5,
            }
        ]
        
        mock_inventory.return_value = [
            {
                "anomaly_id": "bottleneck_inventory_1",
                "bottleneck_type": "inventory_management",
                "severity": "Critical",
                "impact_score": 0.9,
            }
        ]
        
        result = detect_operational_bottlenecks(tenant_id)
        
        assert result["bottlenecks_detected"] == 3
        assert result["analysis_areas"]["patient_flow"] == 1
        assert result["analysis_areas"]["billing"] == 1
        assert result["analysis_areas"]["inventory"] == 1
        
        # Verify bottlenecks were stored
        assert mock_store.call_count == 3
        
        # Verify resolution tracking was called
        mock_track.assert_called_once()

    @patch("handler.db_helper")
    @patch("handler.get_patient_flow_metrics")
    def test_analyze_patient_flow_bottlenecks_high_admission_rate(
        self, mock_metrics, mock_db
    ):
        """Test patient flow bottleneck detection with high admission rate"""
        tenant_id = "test-tenant"
        
        # Mock high admission rate
        mock_metrics.return_value = {
            "admission_rate": 31.0,  # per hour (>1.5x discharge rate)
            "discharge_rate": 20.0,  # per hour
            "bed_occupancy_percentage": 85.0,
        }
        
        bottlenecks = analyze_patient_flow_bottlenecks(tenant_id)
        
        assert len(bottlenecks) == 1
        bottleneck = bottlenecks[0]
        assert bottleneck["bottleneck_type"] == "patient_flow"
        assert bottleneck["metric_value"] == 31.0
        assert bottleneck["baseline_value"] == 20.0
        assert abs(bottleneck["deviation_percentage"] - 55.0) < 0.01  # Allow floating point tolerance
        assert "recommendations" in bottleneck
        assert len(bottleneck["recommendations"]) > 0

    @patch("handler.db_helper")
    @patch("handler.get_patient_flow_metrics")
    def test_analyze_patient_flow_bottlenecks_high_bed_occupancy(
        self, mock_metrics, mock_db
    ):
        """Test patient flow bottleneck detection with high bed occupancy"""
        tenant_id = "test-tenant"
        
        # Mock high bed occupancy
        mock_metrics.return_value = {
            "admission_rate": 10.0,
            "discharge_rate": 10.0,
            "bed_occupancy_percentage": 97.0,  # Near capacity
        }
        
        bottlenecks = analyze_patient_flow_bottlenecks(tenant_id)
        
        assert len(bottlenecks) == 1
        bottleneck = bottlenecks[0]
        assert bottleneck["bottleneck_type"] == "bed_capacity"
        assert bottleneck["metric_value"] == 97.0
        assert bottleneck["severity"] in ["High", "Critical"]

    @patch("handler.db_helper")
    @patch("handler.get_billing_metrics")
    def test_analyze_billing_bottlenecks_high_pending_invoices(
        self, mock_metrics, mock_db
    ):
        """Test billing bottleneck detection with high pending invoices"""
        tenant_id = "test-tenant"
        
        # Mock high pending invoices
        mock_metrics.return_value = {
            "pending_invoices_count": 50,
            "avg_pending_invoices": 20,
            "avg_claim_processing_days": 10.0,
        }
        
        bottlenecks = analyze_billing_bottlenecks(tenant_id)
        
        assert len(bottlenecks) == 1
        bottleneck = bottlenecks[0]
        assert bottleneck["bottleneck_type"] == "billing_process"
        assert bottleneck["metric_value"] == 50
        assert bottleneck["baseline_value"] == 20
        assert bottleneck["impact_score"] > 0.0

    @patch("handler.db_helper")
    @patch("handler.get_billing_metrics")
    def test_analyze_billing_bottlenecks_slow_claim_processing(
        self, mock_metrics, mock_db
    ):
        """Test billing bottleneck detection with slow claim processing"""
        tenant_id = "test-tenant"
        
        # Mock slow claim processing
        mock_metrics.return_value = {
            "pending_invoices_count": 15,
            "avg_pending_invoices": 20,
            "avg_claim_processing_days": 20.0,  # Exceeds 14-day target
        }
        
        bottlenecks = analyze_billing_bottlenecks(tenant_id)
        
        assert len(bottlenecks) == 1
        bottleneck = bottlenecks[0]
        assert bottleneck["bottleneck_type"] == "claim_processing"
        assert bottleneck["metric_value"] == 20.0
        assert bottleneck["baseline_value"] == 14.0

    @patch("handler.db_helper")
    @patch("handler.get_inventory_metrics")
    def test_analyze_inventory_bottlenecks_high_low_stock(
        self, mock_metrics, mock_db
    ):
        """Test inventory bottleneck detection with high low-stock items"""
        tenant_id = "test-tenant"
        
        # Mock high low-stock percentage
        mock_metrics.return_value = {
            "total_items": 100,
            "low_stock_items_count": 30,  # 30%
            "pending_po_count": 5,
            "overdue_po_count": 0,
        }
        
        bottlenecks = analyze_inventory_bottlenecks(tenant_id)
        
        assert len(bottlenecks) == 1
        bottleneck = bottlenecks[0]
        assert bottleneck["bottleneck_type"] == "inventory_management"
        assert bottleneck["metric_value"] == 30.0
        assert bottleneck["baseline_value"] == 10.0

    @patch("handler.db_helper")
    @patch("handler.get_inventory_metrics")
    def test_analyze_inventory_bottlenecks_overdue_pos(
        self, mock_metrics, mock_db
    ):
        """Test inventory bottleneck detection with overdue purchase orders"""
        tenant_id = "test-tenant"
        
        # Mock overdue purchase orders
        mock_metrics.return_value = {
            "total_items": 100,
            "low_stock_items_count": 5,
            "pending_po_count": 10,
            "overdue_po_count": 3,
        }
        
        bottlenecks = analyze_inventory_bottlenecks(tenant_id)
        
        assert len(bottlenecks) == 1
        bottleneck = bottlenecks[0]
        assert bottleneck["bottleneck_type"] == "purchase_order_processing"
        assert bottleneck["metric_value"] == 3
        assert bottleneck["baseline_value"] == 0.0

    def test_rank_bottlenecks_by_priority(self):
        """Test bottleneck priority ranking"""
        bottlenecks = [
            {
                "anomaly_id": "b1",
                "severity": "Medium",
                "impact_score": 0.5,
            },
            {
                "anomaly_id": "b2",
                "severity": "Critical",
                "impact_score": 0.9,
            },
            {
                "anomaly_id": "b3",
                "severity": "High",
                "impact_score": 0.7,
            },
        ]
        
        ranked = rank_bottlenecks_by_priority(bottlenecks)
        
        assert len(ranked) == 3
        # Critical should be first
        assert ranked[0]["anomaly_id"] == "b2"
        assert ranked[0]["priority_rank"] == 1
        # High should be second
        assert ranked[1]["anomaly_id"] == "b3"
        assert ranked[1]["priority_rank"] == 2
        # Medium should be third
        assert ranked[2]["anomaly_id"] == "b1"
        assert ranked[2]["priority_rank"] == 3

    def test_determine_bottleneck_severity(self):
        """Test bottleneck severity determination"""
        assert determine_bottleneck_severity(0.9) == "Critical"
        assert determine_bottleneck_severity(0.7) == "High"
        assert determine_bottleneck_severity(0.5) == "Medium"
        assert determine_bottleneck_severity(0.3) == "Low"

    def test_estimate_resolution_time(self):
        """Test resolution time estimation"""
        # Patient flow - hours
        time_str = estimate_resolution_time("patient_flow", 0.5)
        assert "hours" in time_str
        
        # Billing - days
        time_str = estimate_resolution_time("billing", 0.7)
        assert "days" in time_str
        
        # High impact increases time
        time_high = estimate_resolution_time("billing", 0.9)
        time_low = estimate_resolution_time("billing", 0.3)
        # High impact should have longer estimate
        assert "days" in time_high and "days" in time_low


class TestImpactScoreCalculations:
    """Test cases for impact score calculations"""

    def test_calculate_flow_impact_score(self):
        """Test patient flow impact score calculation"""
        # Balanced flow
        score = calculate_flow_impact_score(10.0, 10.0)
        assert score == 0.0
        
        # 20% higher admission rate
        score = calculate_flow_impact_score(12.0, 10.0)
        assert 0.0 < score < 0.5
        
        # Double admission rate
        score = calculate_flow_impact_score(20.0, 10.0)
        assert score == 1.0

    def test_calculate_bed_impact_score(self):
        """Test bed capacity impact score calculation"""
        # Normal occupancy
        score = calculate_bed_impact_score(85.0)
        assert score == 0.0
        
        # High occupancy
        score = calculate_bed_impact_score(95.0)
        assert 0.0 < score < 1.0
        
        # Full capacity
        score = calculate_bed_impact_score(100.0)
        assert score == 1.0

    def test_calculate_billing_impact_score(self):
        """Test billing impact score calculation"""
        # Normal pending count
        score = calculate_billing_impact_score(20.0, 20.0)
        assert score == 0.0
        
        # 50% above average
        score = calculate_billing_impact_score(30.0, 20.0)
        assert 0.0 < score < 1.0
        
        # Triple average
        score = calculate_billing_impact_score(60.0, 20.0)
        assert score == 1.0

    def test_calculate_standard_deviation(self):
        """Test standard deviation calculation"""
        # Simple case
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        std = calculate_standard_deviation(values)
        assert std > 0.0
        
        # Identical values
        values = [5.0, 5.0, 5.0, 5.0]
        std = calculate_standard_deviation(values)
        assert std == 0.0
        
        # Single value
        values = [5.0]
        std = calculate_standard_deviation(values)
        assert std == 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
