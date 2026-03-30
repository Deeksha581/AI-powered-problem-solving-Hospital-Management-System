"""Unit tests for EventBridge and asynchronous event processing (Task 38)."""
import json
import os
import sys
from unittest.mock import MagicMock, patch
import pytest

LAMBDA_FUNCTIONS_PATH = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions")
LAMBDA_LAYERS_PATH = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
for p in (LAMBDA_FUNCTIONS_PATH, LAMBDA_LAYERS_PATH):
    if p not in sys.path:
        sys.path.insert(0, p)


def _sqs_record(detail_type, detail, source="hospital.test"):
    body = {"source": source, "detail-type": detail_type, "detail": detail}
    return {"messageId": f"msg-{detail_type.replace('.', '-')}", "body": json.dumps(body), "eventSource": "aws:sqs"}


def _event(records):
    return {"Records": records}


import pytest
from unittest.mock import MagicMock, patch


@pytest.fixture(autouse=True)
def mock_cloudwatch():
    with patch("boto3.client") as mock_boto:
        cw = MagicMock()
        mock_boto.return_value = cw
        yield cw


@pytest.fixture()
def handler():
    import importlib
    import event_consumer.handler as mod
    importlib.reload(mod)
    return mod


class TestEventRouting:
    def test_user_created_event(self, handler):
        r = _sqs_record("user.created", {"tenant_id": "t1", "user_id": "u1", "role": "Doctor"}, "hospital.admin")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_user_role_updated_event(self, handler):
        r = _sqs_record("user.role.updated", {"tenant_id": "t1", "user_id": "u1"}, "hospital.admin")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_user_deactivated_event(self, handler):
        r = _sqs_record("user.deactivated", {"tenant_id": "t1", "user_id": "u1"}, "hospital.admin")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_patient_record_accessed_event(self, handler):
        r = _sqs_record("patient.record.accessed", {"tenant_id": "t1", "patient_id": "p1"}, "hospital.doctor")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_patient_record_updated_event(self, handler):
        r = _sqs_record("patient.record.updated", {"tenant_id": "t1", "patient_id": "p1"}, "hospital.doctor")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_patient_discharged_event(self, handler):
        r = _sqs_record("patient.discharged", {"tenant_id": "t1", "patient_id": "p1"}, "hospital.doctor")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_invoice_generated_event(self, handler):
        r = _sqs_record("invoice.generated", {"tenant_id": "t1", "invoice_id": "inv1"}, "hospital.billing")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_payment_received_event(self, handler):
        r = _sqs_record("payment.received", {"tenant_id": "t1", "invoice_id": "inv1", "amount": 500}, "hospital.billing")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_claim_status_changed_event(self, handler):
        r = _sqs_record("claim.status.changed", {"tenant_id": "t1", "claim_id": "c1", "new_status": "Approved"}, "hospital.billing")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_stock_low_event(self, handler):
        r = _sqs_record("stock.low", {"tenant_id": "t1", "item_id": "i1", "item_name": "Aspirin", "current_quantity": 5, "reorder_level": 20}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_stock_added_event(self, handler):
        r = _sqs_record("stock.added", {"tenant_id": "t1", "item_id": "i1"}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_stock_consumed_event(self, handler):
        r = _sqs_record("stock.consumed", {"tenant_id": "t1", "item_id": "i1"}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_medicine_expiring_warning(self, handler):
        r = _sqs_record("medicine.expiring", {"tenant_id": "t1", "item_id": "i1", "days_until_expiry": 20}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_medicine_expiring_critical(self, handler):
        r = _sqs_record("medicine.expiring", {"tenant_id": "t1", "item_id": "i1", "days_until_expiry": 3}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_purchase_order_created_event(self, handler):
        r = _sqs_record("purchase.order.created", {"tenant_id": "t1", "po_id": "po1"}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_anomaly_detected_event(self, handler):
        r = _sqs_record("anomaly.detected", {"tenant_id": "t1", "anomaly_type": "waiting_time", "severity": "High"}, "hospital.ai")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_prediction_updated_event(self, handler):
        r = _sqs_record("prediction.updated", {"tenant_id": "t1", "prediction_type": "patient_inflow"}, "hospital.ai")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_recommendation_generated_event(self, handler):
        r = _sqs_record("recommendation.generated", {"tenant_id": "t1", "recommendation_type": "staffing"}, "hospital.ai")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_report_generated_event(self, handler):
        r = _sqs_record("report.generated", {"tenant_id": "t1", "report_type": "weekly"}, "hospital.system")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_backup_completed_event(self, handler):
        r = _sqs_record("backup.completed", {"backup_type": "daily", "status": "success"}, "hospital.system")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_alert_triggered_event(self, handler):
        r = _sqs_record("alert.triggered", {"tenant_id": "t1", "alert_type": "capacity_warning"}, "hospital.system")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_unknown_event_type_does_not_fail(self, handler):
        r = _sqs_record("unknown.event.type", {"tenant_id": "t1"}, "hospital.unknown")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []


class TestScheduledJobPayloads:
    def test_empty_records_for_scheduled_trigger(self, handler):
        result = handler.lambda_handler({"Records": []}, MagicMock())
        assert result["batchItemFailures"] == []

    def test_expiry_check_payload(self, handler):
        r = _sqs_record("medicine.expiring", {"tenant_id": "t1", "item_id": "i1", "days_until_expiry": 5}, "hospital.inventory")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_weekly_report_payload(self, handler):
        r = _sqs_record("report.generated", {"tenant_id": "t1", "report_type": "weekly"}, "hospital.system")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_monthly_report_payload(self, handler):
        r = _sqs_record("report.generated", {"tenant_id": "t1", "report_type": "monthly"}, "hospital.system")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_daily_backup_payload(self, handler):
        r = _sqs_record("backup.completed", {"backup_type": "daily", "status": "success"}, "hospital.system")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []


class TestErrorHandlingAndRetries:
    def test_non_json_body_is_skipped_gracefully(self, handler):
        bad_record = {"messageId": "bad-msg", "body": "not json", "eventSource": "aws:sqs"}
        assert handler.lambda_handler(_event([bad_record]), MagicMock())["batchItemFailures"] == []

    def test_empty_records_returns_no_failures(self, handler):
        assert handler.lambda_handler({"Records": []}, MagicMock())["batchItemFailures"] == []

    def test_batch_partial_failure_isolates_bad_message(self, handler):
        good = _sqs_record("user.created", {"tenant_id": "t1", "user_id": "u1", "role": "Doctor"}, "hospital.admin")
        bad = {"messageId": "bad-msg-id", "body": json.dumps({"source": "hospital.admin", "detail-type": "user.created", "detail": {}}), "eventSource": "aws:sqs"}
        original = handler._handle_user_created
        call_count = {"n": 0}

        def patched(detail):
            call_count["n"] += 1
            if call_count["n"] == 2:
                raise RuntimeError("Simulated failure")
            return original(detail)

        with patch.object(handler, "_handle_user_created", side_effect=patched):
            result = handler.lambda_handler(_event([good, bad]), MagicMock())

        assert result["batchItemFailures"] == [{"itemIdentifier": "bad-msg-id"}]

    def test_cloudwatch_failure_does_not_crash_handler(self, handler, mock_cloudwatch):
        mock_cloudwatch.put_metric_data.side_effect = Exception("CW unavailable")
        r = _sqs_record("user.created", {"tenant_id": "t1", "user_id": "u1", "role": "Doctor"}, "hospital.admin")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_multiple_records_all_succeed(self, handler):
        records = [
            _sqs_record("user.created", {"tenant_id": "t1", "user_id": "u1", "role": "Doctor"}, "hospital.admin"),
            _sqs_record("invoice.generated", {"tenant_id": "t1", "invoice_id": "inv1"}, "hospital.billing"),
            _sqs_record("stock.low", {"tenant_id": "t1", "item_id": "i1", "item_name": "X", "current_quantity": 2, "reorder_level": 10}, "hospital.inventory"),
        ]
        assert handler.lambda_handler(_event(records), MagicMock())["batchItemFailures"] == []

    def test_missing_detail_fields_handled_gracefully(self, handler):
        r = _sqs_record("anomaly.detected", {}, "hospital.ai")
        assert handler.lambda_handler(_event([r]), MagicMock())["batchItemFailures"] == []

    def test_cloudwatch_metrics_published_for_success(self, handler, mock_cloudwatch):
        r = _sqs_record("user.created", {"tenant_id": "t1", "user_id": "u1", "role": "Doctor"}, "hospital.admin")
        handler.lambda_handler(_event([r]), MagicMock())
        assert mock_cloudwatch.put_metric_data.called

    def test_cloudwatch_error_metric_on_failure(self, handler, mock_cloudwatch):
        bad = {"messageId": "fail-msg", "body": json.dumps({"source": "hospital.admin", "detail-type": "user.created", "detail": {}}), "eventSource": "aws:sqs"}
        with patch.object(handler, "_handle_user_created", side_effect=RuntimeError("boom")):
            handler.lambda_handler(_event([bad]), MagicMock())
        metric_names = [
            c[1]["MetricData"][0]["MetricName"]
            for c in mock_cloudwatch.put_metric_data.call_args_list
            if c[1].get("MetricData")
        ]
        assert "EventProcessingError" in metric_names
