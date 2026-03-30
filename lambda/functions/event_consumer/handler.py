"""Event Consumer Lambda function - processes SQS messages from EventBridge"""
import os
import json
import logging
import traceback
from typing import Dict, Any, List

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
EVENT_BUS_NAME = os.environ.get("EVENT_BUS_NAME")
CLOUDWATCH_NAMESPACE = os.environ.get("CLOUDWATCH_NAMESPACE", "HospitalManagement")

cloudwatch = boto3.client("cloudwatch")


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main handler for SQS event consumer.
    Processes messages from all SQS queues routed from EventBridge.

    Requirements: All event-driven requirements
    """
    records: List[Dict] = event.get("Records", [])
    logger.info(f"Processing {len(records)} SQS record(s)")

    batch_item_failures = []

    for record in records:
        message_id = record.get("messageId", "unknown")
        try:
            _process_record(record)
            logger.info(f"Successfully processed message {message_id}")
        except Exception as exc:
            logger.error(f"Failed to process message {message_id}: {exc}")
            logger.error(traceback.format_exc())
            # Report to CloudWatch
            _put_metric("EventProcessingError", 1)
            # Add to batch failures so SQS can retry / send to DLQ
            batch_item_failures.append({"itemIdentifier": message_id})

    _put_metric("EventProcessingSuccess", len(records) - len(batch_item_failures))

    # Return partial batch response so only failed messages go back to queue
    return {"batchItemFailures": batch_item_failures}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _process_record(record: Dict[str, Any]) -> None:
    """Dispatch a single SQS record to the appropriate handler."""
    body_raw = record.get("body", "{}")
    try:
        body = json.loads(body_raw)
    except json.JSONDecodeError:
        logger.warning(f"Non-JSON SQS body, skipping: {body_raw[:200]}")
        return

    # EventBridge wraps events; the detail-type lives at the top level
    detail_type = body.get("detail-type", "")
    detail = body.get("detail", {})
    source = body.get("source", "")

    logger.info(f"Processing event: source={source} detail-type={detail_type}")

    # ── User events ──────────────────────────────────────────────────────────
    if detail_type == "user.created":
        _handle_user_created(detail)
    elif detail_type == "user.role.updated":
        _handle_user_role_updated(detail)
    elif detail_type == "user.deactivated":
        _handle_user_deactivated(detail)

    # ── Patient events ───────────────────────────────────────────────────────
    elif detail_type == "patient.record.accessed":
        _handle_patient_record_accessed(detail)
    elif detail_type == "patient.record.updated":
        _handle_patient_record_updated(detail)
    elif detail_type == "patient.discharged":
        _handle_patient_discharged(detail)

    # ── Billing events ───────────────────────────────────────────────────────
    elif detail_type == "invoice.generated":
        _handle_invoice_generated(detail)
    elif detail_type == "payment.received":
        _handle_payment_received(detail)
    elif detail_type == "claim.status.changed":
        _handle_claim_status_changed(detail)

    # ── Inventory events ─────────────────────────────────────────────────────
    elif detail_type == "stock.low":
        _handle_stock_low(detail)
    elif detail_type == "stock.added":
        _handle_stock_added(detail)
    elif detail_type == "stock.consumed":
        _handle_stock_consumed(detail)
    elif detail_type == "medicine.expiring":
        _handle_medicine_expiring(detail)
    elif detail_type == "purchase.order.created":
        _handle_purchase_order_created(detail)

    # ── AI events ────────────────────────────────────────────────────────────
    elif detail_type == "anomaly.detected":
        _handle_anomaly_detected(detail)
    elif detail_type == "prediction.updated":
        _handle_prediction_updated(detail)
    elif detail_type == "recommendation.generated":
        _handle_recommendation_generated(detail)

    # ── System events ────────────────────────────────────────────────────────
    elif detail_type == "report.generated":
        _handle_report_generated(detail)
    elif detail_type == "backup.completed":
        _handle_backup_completed(detail)
    elif detail_type == "alert.triggered":
        _handle_alert_triggered(detail)

    else:
        logger.warning(f"Unhandled event type: {detail_type}")


# ---------------------------------------------------------------------------
# User event handlers
# ---------------------------------------------------------------------------

def _handle_user_created(detail: Dict) -> None:
    """Log user creation event to CloudWatch."""
    tenant_id = detail.get("tenant_id", "unknown")
    user_id = detail.get("user_id", "unknown")
    role = detail.get("role", "unknown")
    logger.info(f"[user.created] tenant={tenant_id} user={user_id} role={role}")
    _put_metric("UserCreated", 1, dimensions={"TenantId": tenant_id})


def _handle_user_role_updated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    user_id = detail.get("user_id", "unknown")
    logger.info(f"[user.role.updated] tenant={tenant_id} user={user_id}")
    _put_metric("UserRoleUpdated", 1, dimensions={"TenantId": tenant_id})


def _handle_user_deactivated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    user_id = detail.get("user_id", "unknown")
    logger.info(f"[user.deactivated] tenant={tenant_id} user={user_id}")
    _put_metric("UserDeactivated", 1, dimensions={"TenantId": tenant_id})


# ---------------------------------------------------------------------------
# Patient event handlers
# ---------------------------------------------------------------------------

def _handle_patient_record_accessed(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    patient_id = detail.get("patient_id", "unknown")
    logger.info(f"[patient.record.accessed] tenant={tenant_id} patient={patient_id}")
    _put_metric("PatientRecordAccessed", 1, dimensions={"TenantId": tenant_id})


def _handle_patient_record_updated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    patient_id = detail.get("patient_id", "unknown")
    logger.info(f"[patient.record.updated] tenant={tenant_id} patient={patient_id}")
    _put_metric("PatientRecordUpdated", 1, dimensions={"TenantId": tenant_id})


def _handle_patient_discharged(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    patient_id = detail.get("patient_id", "unknown")
    logger.info(f"[patient.discharged] tenant={tenant_id} patient={patient_id}")
    _put_metric("PatientDischarged", 1, dimensions={"TenantId": tenant_id})


# ---------------------------------------------------------------------------
# Billing event handlers
# ---------------------------------------------------------------------------

def _handle_invoice_generated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    invoice_id = detail.get("invoice_id", "unknown")
    logger.info(f"[invoice.generated] tenant={tenant_id} invoice={invoice_id}")
    _put_metric("InvoiceGenerated", 1, dimensions={"TenantId": tenant_id})


def _handle_payment_received(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    invoice_id = detail.get("invoice_id", "unknown")
    amount = detail.get("amount", 0)
    logger.info(f"[payment.received] tenant={tenant_id} invoice={invoice_id} amount={amount}")
    _put_metric("PaymentReceived", 1, dimensions={"TenantId": tenant_id})


def _handle_claim_status_changed(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    claim_id = detail.get("claim_id", "unknown")
    new_status = detail.get("new_status", "unknown")
    logger.info(f"[claim.status.changed] tenant={tenant_id} claim={claim_id} status={new_status}")
    _put_metric("ClaimStatusChanged", 1, dimensions={"TenantId": tenant_id})


# ---------------------------------------------------------------------------
# Inventory event handlers
# ---------------------------------------------------------------------------

def _handle_stock_low(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    item_id = detail.get("item_id", "unknown")
    item_name = detail.get("item_name", "unknown")
    current_qty = detail.get("current_quantity", 0)
    reorder_level = detail.get("reorder_level", 0)
    logger.warning(
        f"[stock.low] tenant={tenant_id} item={item_name}({item_id}) "
        f"qty={current_qty} reorder_level={reorder_level}"
    )
    _put_metric("StockLowAlert", 1, dimensions={"TenantId": tenant_id})


def _handle_stock_added(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    item_id = detail.get("item_id", "unknown")
    logger.info(f"[stock.added] tenant={tenant_id} item={item_id}")
    _put_metric("StockAdded", 1, dimensions={"TenantId": tenant_id})


def _handle_stock_consumed(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    item_id = detail.get("item_id", "unknown")
    logger.info(f"[stock.consumed] tenant={tenant_id} item={item_id}")
    _put_metric("StockConsumed", 1, dimensions={"TenantId": tenant_id})


def _handle_medicine_expiring(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    item_id = detail.get("item_id", "unknown")
    days_until_expiry = detail.get("days_until_expiry", 0)
    severity = "CRITICAL" if days_until_expiry <= 7 else "WARNING"
    logger.warning(
        f"[medicine.expiring] {severity} tenant={tenant_id} item={item_id} "
        f"days_until_expiry={days_until_expiry}"
    )
    _put_metric("MedicineExpiryAlert", 1, dimensions={"TenantId": tenant_id})


def _handle_purchase_order_created(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    po_id = detail.get("po_id", "unknown")
    logger.info(f"[purchase.order.created] tenant={tenant_id} po={po_id}")
    _put_metric("PurchaseOrderCreated", 1, dimensions={"TenantId": tenant_id})


# ---------------------------------------------------------------------------
# AI event handlers
# ---------------------------------------------------------------------------

def _handle_anomaly_detected(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    anomaly_type = detail.get("anomaly_type", "unknown")
    severity = detail.get("severity", "unknown")
    logger.warning(
        f"[anomaly.detected] tenant={tenant_id} type={anomaly_type} severity={severity}"
    )
    _put_metric("AnomalyDetected", 1, dimensions={"TenantId": tenant_id, "AnomalyType": anomaly_type})


def _handle_prediction_updated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    prediction_type = detail.get("prediction_type", "unknown")
    logger.info(f"[prediction.updated] tenant={tenant_id} type={prediction_type}")
    _put_metric("PredictionUpdated", 1, dimensions={"TenantId": tenant_id})


def _handle_recommendation_generated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    recommendation_type = detail.get("recommendation_type", "unknown")
    logger.info(f"[recommendation.generated] tenant={tenant_id} type={recommendation_type}")
    _put_metric("RecommendationGenerated", 1, dimensions={"TenantId": tenant_id})


# ---------------------------------------------------------------------------
# System event handlers
# ---------------------------------------------------------------------------

def _handle_report_generated(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    report_type = detail.get("report_type", "unknown")
    logger.info(f"[report.generated] tenant={tenant_id} type={report_type}")
    _put_metric("ReportGenerated", 1, dimensions={"TenantId": tenant_id})


def _handle_backup_completed(detail: Dict) -> None:
    backup_type = detail.get("backup_type", "unknown")
    status = detail.get("status", "unknown")
    logger.info(f"[backup.completed] type={backup_type} status={status}")
    _put_metric("BackupCompleted", 1)


def _handle_alert_triggered(detail: Dict) -> None:
    tenant_id = detail.get("tenant_id", "unknown")
    alert_type = detail.get("alert_type", "unknown")
    logger.warning(f"[alert.triggered] tenant={tenant_id} type={alert_type}")
    _put_metric("AlertTriggered", 1, dimensions={"TenantId": tenant_id})


# ---------------------------------------------------------------------------
# CloudWatch helper
# ---------------------------------------------------------------------------

def _put_metric(metric_name: str, value: float, dimensions: Dict[str, str] = None) -> None:
    """Publish a single metric to CloudWatch."""
    try:
        metric_data = {
            "MetricName": metric_name,
            "Value": value,
            "Unit": "Count",
        }
        if dimensions:
            metric_data["Dimensions"] = [
                {"Name": k, "Value": v} for k, v in dimensions.items()
            ]
        cloudwatch.put_metric_data(
            Namespace=CLOUDWATCH_NAMESPACE,
            MetricData=[metric_data],
        )
    except Exception as exc:
        # Never let metric publishing crash the handler
        logger.warning(f"Failed to publish metric {metric_name}: {exc}")
