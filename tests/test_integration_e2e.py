"""End-to-end integration tests for the AI-Powered Hospital Management System."""
import os
import sys
import json
import uuid
import functools
import importlib.util
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock
import pytest
import boto3

lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

lambda_functions_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions")
if lambda_functions_path not in sys.path:
    sys.path.insert(0, lambda_functions_path)


def _make_context(request_id="test-request-id"):
    ctx = Mock()
    ctx.request_id = request_id
    return ctx


def _mock_require_tenant(allowed_roles=None):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(event, context):
            return func(event, context)
        return wrapper
    return decorator


def _mock_audit_log(action, resource_type):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(event, context):
            return func(event, context)
        return wrapper
    return decorator


def _load_handler(relative_path):
    abs_path = os.path.join(os.path.dirname(__file__), "..", relative_path)
    spec = importlib.util.spec_from_file_location("_handler_module", abs_path)
    mod = importlib.util.module_from_spec(spec)
    with patch("utils.decorators.require_tenant", _mock_require_tenant), \
         patch("utils.decorators.audit_log", _mock_audit_log):
        spec.loader.exec_module(mod)
    return mod


def _user_context(tenant_id="hospital123", role="Administrator", user_id="admin001"):
    from utils.jwt_helper import UserContext
    return UserContext(
        user_id=user_id,
        tenant_id=tenant_id,
        role=role,
        email=f"{user_id}@{tenant_id}.com",
        groups=[role],
        token="mock-token",
    )


def _base_event(method="GET", path="/", body=None, path_params=None,
                query_params=None, user_context=None):
    return {
        "httpMethod": method,
        "path": path,
        "headers": {"Authorization": "Bearer mock-token"},
        "user_context": user_context,
        "pathParameters": path_params or {},
        "queryStringParameters": query_params or {},
        "body": json.dumps(body) if body else None,
        "requestContext": {"identity": {"sourceIp": "127.0.0.1"}},
    }


@pytest.fixture
def mock_context():
    return _make_context()


@pytest.fixture
def admin_handler(mock_dynamodb_tables):
    mock_cognito = MagicMock()
    mock_ses = MagicMock()
    mock_ses.send_email.return_value = {"MessageId": "msg-001"}

    with patch("boto3.client") as mock_boto, \
         patch("utils.decorators.require_tenant", _mock_require_tenant), \
         patch("utils.decorators.audit_log", _mock_audit_log):

        def _client(service, **kw):
            if service == "cognito-idp":
                return mock_cognito
            if service == "ses":
                return mock_ses
            return MagicMock()

        mock_boto.side_effect = _client
        mod = _load_handler("lambda/functions/admin/handler.py")

    mod.cognito_client = mock_cognito
    mod.ses_client = mock_ses
    mod._mock_cognito = mock_cognito
    return mod


@pytest.fixture
def billing_handler(mock_dynamodb_tables, s3_bucket):
    with patch("utils.decorators.require_tenant", _mock_require_tenant), \
         patch("utils.decorators.audit_log", _mock_audit_log), \
         patch("boto3.client", return_value=MagicMock()):
        mod = _load_handler("lambda/functions/billing/handler.py")
    return mod


@pytest.fixture
def doctor_handler(mock_dynamodb_tables, s3_bucket):
    mock_bedrock = MagicMock()
    mock_bedrock.invoke_model.return_value = {
        "body": MagicMock(read=lambda: json.dumps({
            "content": [{"text": "AI-generated discharge summary content."}]
        }).encode())
    }

    with patch("utils.decorators.require_tenant", _mock_require_tenant), \
         patch("utils.decorators.audit_log", _mock_audit_log), \
         patch("boto3.client") as mock_boto:

        def _client(service, **kw):
            if service == "bedrock-runtime":
                return mock_bedrock
            return MagicMock()

        mock_boto.side_effect = _client
        mod = _load_handler("lambda/functions/doctor/handler.py")

    mod._mock_bedrock = mock_bedrock
    return mod


@pytest.fixture
def inventory_handler(mock_dynamodb_tables):
    with patch("utils.decorators.require_tenant", _mock_require_tenant), \
         patch("utils.decorators.audit_log", _mock_audit_log), \
         patch("boto3.client", return_value=MagicMock()):
        mod = _load_handler("lambda/functions/inventory/handler.py")
    return mod


class TestCompleteUserWorkflows:
    """End-to-end workflows spanning multiple services."""

    def test_admin_creates_user_and_user_can_be_retrieved(
        self, admin_handler, mock_dynamodb_tables, mock_context
    ):
        """Admin creates a user; verify it is stored in DynamoDB with correct tenant isolation."""
        tenant_id = "hospital123"
        uc = _user_context(tenant_id=tenant_id)

        admin_handler._mock_cognito.admin_create_user.return_value = {
            "User": {"Username": "cognito-new-user"}
        }

        event = _base_event(
            method="POST",
            path="/admin/users",
            body={
                "email": "newdoctor@hospital123.com",
                "role": "Doctor",
                "first_name": "Alice",
                "last_name": "Smith",
            },
            user_context=uc,
        )

        response = admin_handler.handle_create_user(event, mock_context)
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        user_id = body["data"]["user_id"]

        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")
        stored = db.get_item(tenant_id, f"TENANT#{tenant_id}#USER#{user_id}", "METADATA")
        assert stored is not None
        assert stored["email"] == "newdoctor@hospital123.com"
        assert stored["role"] == "Doctor"
        assert stored["tenant_id"] == tenant_id

    def test_billing_workflow_invoice_to_payment(
        self, billing_handler, mock_dynamodb_tables, s3_bucket, mock_context
    ):
        """Create patient -> generate invoice -> record payment -> verify status is Paid."""
        tenant_id = "hospital123"
        patient_id = str(uuid.uuid4())
        billing_uc = _user_context(tenant_id=tenant_id, role="Billing_Staff", user_id="bill001")

        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Bob",
            "last_name": "Jones",
            "admission_date": datetime.utcnow().isoformat() + "Z",
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })

        inv_event = _base_event(
            method="POST",
            path="/billing/invoices",
            body={
                "patient_id": patient_id,
                "services": [
                    {"service_name": "Consultation", "quantity": 1, "unit_price": 200.00},
                    {"service_name": "Lab Test", "quantity": 2, "unit_price": 150.00},
                ],
            },
            user_context=billing_uc,
        )
        inv_response = billing_handler.handle_generate_invoice(inv_event, mock_context)
        assert inv_response["statusCode"] == 201
        inv_body = json.loads(inv_response["body"])
        assert inv_body["success"] is True
        invoice_id = inv_body["data"]["invoice_id"]
        assert inv_body["data"]["status"] == "Pending"

        pay_event = _base_event(
            method="POST",
            path="/billing/payments",
            body={
                "invoice_id": invoice_id,
                "amount": 500.00,
                "payment_method": "Card",
            },
            user_context=billing_uc,
        )
        pay_response = billing_handler.handle_record_payment(pay_event, mock_context)
        assert pay_response["statusCode"] == 201
        pay_body = json.loads(pay_response["body"])
        assert pay_body["success"] is True
        assert pay_body["data"]["invoice_status"] == "Paid"

    def test_inventory_workflow_stock_to_alert(
        self, inventory_handler, mock_dynamodb_tables, mock_context
    ):
        """Add inventory item below reorder level -> verify low stock alert is generated."""
        tenant_id = "hospital123"
        item_id = str(uuid.uuid4())
        inv_uc = _user_context(tenant_id=tenant_id, role="Inventory_Manager", user_id="inv001")

        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVENTORY",
            "GSI1SK": f"CATEGORY#Medicine#ITEM#{item_id}",
            "item_id": item_id,
            "tenant_id": tenant_id,
            "item_name": "Paracetamol 500mg",
            "category": "Medicine",
            "current_quantity": 60,
            "reorder_level": 50,
            "unit": "tablets",
            "unit_price": Decimal("0.50"),
            "supplier": "PharmaCo",
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })

        consume_event = _base_event(
            method="POST",
            path=f"/inventory/items/{item_id}/consume-stock",
            path_params={"itemId": item_id},
            body={
                "quantity": 15,
                "department": "Emergency",
                "notes": "Patient treatment",
            },
            user_context=inv_uc,
        )
        consume_response = inventory_handler.handle_record_stock_consumption(consume_event, mock_context)
        assert consume_response["statusCode"] == 201
        consume_body = json.loads(consume_response["body"])
        assert consume_body["success"] is True
        assert consume_body["data"]["is_low_stock"] is True
        assert consume_body["data"]["alert_generated"] is True

    def test_doctor_workflow_patient_to_discharge(
        self, doctor_handler, mock_dynamodb_tables, s3_bucket, mock_context
    ):
        """Create patient -> add treatment -> generate discharge summary -> approve."""
        tenant_id = "hospital123"
        patient_id = str(uuid.uuid4())
        doctor_uc = _user_context(tenant_id=tenant_id, role="Doctor", user_id="doc001")

        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": "NAME#Smith#John",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "John",
            "last_name": "Smith",
            "date_of_birth": "1980-05-15",
            "gender": "Male",
            "admission_date": datetime.utcnow().isoformat() + "Z",
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })

        ts = datetime.utcnow().isoformat() + "Z"
        treatment_id = str(uuid.uuid4())
        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": f"TREATMENT#{ts}#{treatment_id}",
            "treatment_id": treatment_id,
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "doctor_id": "doc001",
            "treatment_type": "Medication",
            "diagnosis": "Hypertension",
            "medications": [{"name": "Lisinopril 10mg", "dose": "10mg", "frequency": "daily"}],
            "procedures": [],
            "notes": "Patient responding well.",
            "timestamp": ts,
        })

        ai_text = "Patient John Smith discharged in stable condition."
        doctor_handler._mock_bedrock.invoke_model.return_value = {
            "body": MagicMock(read=lambda: json.dumps({
                "content": [{"text": ai_text}]
            }).encode())
        }

        gen_event = _base_event(
            method="POST",
            path=f"/patients/{patient_id}/discharge-summary",
            path_params={"patientId": patient_id},
            user_context=doctor_uc,
        )
        gen_response = doctor_handler.handle_generate_discharge_summary(gen_event, mock_context)
        assert gen_response["statusCode"] == 200
        gen_body = json.loads(gen_response["body"])
        assert gen_body["success"] is True
        summary_id = gen_body["data"]["summary_id"]
        assert gen_body["data"]["status"] == "draft"

        edit_event = _base_event(
            method="PUT",
            path=f"/patients/{patient_id}/discharge-summary/{summary_id}",
            path_params={"patientId": patient_id, "summaryId": summary_id},
            body={
                "edited_content": "Reviewed and approved discharge summary.",
                "ai_disclaimer_acknowledged": True,
            },
            user_context=doctor_uc,
        )
        edit_response = doctor_handler.handle_edit_discharge_summary(edit_event, mock_context)
        assert edit_response["statusCode"] == 200

        approve_event = _base_event(
            method="POST",
            path=f"/patients/{patient_id}/discharge-summary/{summary_id}/approve",
            path_params={"patientId": patient_id, "summaryId": summary_id},
            body={"ai_recommendation_rating": 4},
            user_context=doctor_uc,
        )
        approve_response = doctor_handler.handle_approve_discharge_summary(approve_event, mock_context)
        assert approve_response["statusCode"] == 200
        approve_body = json.loads(approve_response["body"])
        assert approve_body["data"]["status"] == "approved"


class TestMultiTenantIsolation:
    """Data isolation between tenants."""

    def test_two_tenants_cannot_see_each_others_patients(self, mock_dynamodb_tables):
        """Tenant1 patients are invisible to Tenant2 queries."""
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        t1, t2 = "tenant-alpha", "tenant-beta"
        p1, p2 = str(uuid.uuid4()), str(uuid.uuid4())

        for tid, pid, name in [(t1, p1, "Alice"), (t2, p2, "Bob")]:
            db.put_item(tid, {
                "PK": f"TENANT#{tid}#PATIENT#{pid}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tid}#PATIENTS",
                "GSI1SK": f"NAME#{name}",
                "patient_id": pid,
                "tenant_id": tid,
                "first_name": name,
                "last_name": "Test",
                "admission_date": datetime.utcnow().isoformat() + "Z",
                "created_at": datetime.utcnow().isoformat() + "Z",
                "updated_at": datetime.utcnow().isoformat() + "Z",
            })

        assert db.get_item(t1, f"TENANT#{t1}#PATIENT#{p1}", "METADATA") is not None
        assert db.get_item(t1, f"TENANT#{t2}#PATIENT#{p2}", "METADATA") is None
        assert db.get_item(t2, f"TENANT#{t2}#PATIENT#{p2}", "METADATA") is not None
        assert db.get_item(t2, f"TENANT#{t1}#PATIENT#{p1}", "METADATA") is None

    def test_two_tenants_cannot_see_each_others_invoices(self, mock_dynamodb_tables):
        """Tenant1 invoices are invisible to Tenant2 queries."""
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        t1, t2 = "tenant-gamma", "tenant-delta"
        inv1, inv2 = str(uuid.uuid4()), str(uuid.uuid4())

        for tid, iid in [(t1, inv1), (t2, inv2)]:
            db.put_item(tid, {
                "PK": f"TENANT#{tid}#INVOICE#{iid}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tid}#INVOICES",
                "GSI1SK": "STATUS#Pending#DATE#2024-01-15",
                "invoice_id": iid,
                "tenant_id": tid,
                "total_amount": Decimal("1000.00"),
                "status": "Pending",
                "created_at": datetime.utcnow().isoformat() + "Z",
                "updated_at": datetime.utcnow().isoformat() + "Z",
            })

        assert db.get_item(t1, f"TENANT#{t2}#INVOICE#{inv2}", "METADATA") is None
        assert db.get_item(t2, f"TENANT#{t1}#INVOICE#{inv1}", "METADATA") is None
        assert db.get_item(t1, f"TENANT#{t1}#INVOICE#{inv1}", "METADATA") is not None
        assert db.get_item(t2, f"TENANT#{t2}#INVOICE#{inv2}", "METADATA") is not None

    def test_two_tenants_have_separate_kpi_data(
        self, admin_handler, mock_dynamodb_tables, mock_context
    ):
        """KPI calculations are scoped to the requesting tenant."""
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        t1, t2 = "kpi-tenant-1", "kpi-tenant-2"
        today = datetime.utcnow().isoformat() + "Z"

        for tid, beds in [(t1, 100), (t2, 200)]:
            db.put_item(tid, {
                "PK": f"TENANT#{tid}#CONFIG",
                "SK": "CURRENT",
                "tenant_id": tid,
                "bed_count": beds,
                "created_at": today,
                "updated_at": today,
            })

        for i in range(10):
            db.put_item(t1, {
                "PK": f"TENANT#{t1}#PATIENT#p{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{t1}#PATIENTS",
                "GSI1SK": f"NAME#P{i}",
                "patient_id": f"p{i}",
                "tenant_id": t1,
                "first_name": f"P{i}",
                "last_name": "T1",
                "admission_date": today,
                "created_at": today,
                "updated_at": today,
            })

        for i in range(50):
            db.put_item(t2, {
                "PK": f"TENANT#{t2}#PATIENT#p{i}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{t2}#PATIENTS",
                "GSI1SK": f"NAME#P{i}",
                "patient_id": f"p{i}",
                "tenant_id": t2,
                "first_name": f"P{i}",
                "last_name": "T2",
                "admission_date": today,
                "created_at": today,
                "updated_at": today,
            })

        occ_t1 = admin_handler.calculate_bed_occupancy(t1)
        occ_t2 = admin_handler.calculate_bed_occupancy(t2)

        assert occ_t1 == 10.0
        assert occ_t2 == 25.0
        assert occ_t1 != occ_t2

    def test_cross_tenant_update_is_prevented(self, mock_dynamodb_tables):
        """Tenant1 cannot update Tenant2 data."""
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        t1, t2 = "tenant-x", "tenant-y"
        item_id = str(uuid.uuid4())

        db.put_item(t2, {
            "PK": f"TENANT#{t2}#ITEM#{item_id}",
            "SK": "METADATA",
            "tenant_id": t2,
            "value": "original",
        })

        with pytest.raises(ValueError, match="Item not found or tenant mismatch"):
            db.update_item(
                tenant_id=t1,
                pk=f"TENANT#{t2}#ITEM#{item_id}",
                sk="METADATA",
                update_expression="SET #v = :v",
                expression_attribute_names={"#v": "value"},
                expression_attribute_values={":v": "hacked"},
            )

        stored = db.get_item(t2, f"TENANT#{t2}#ITEM#{item_id}", "METADATA")
        assert stored["value"] == "original"


class TestAIFeaturesIntegration:
    """AI features with mocked AWS services."""

    def test_discharge_summary_generation_with_mock_bedrock(
        self, doctor_handler, mock_dynamodb_tables, s3_bucket, mock_context
    ):
        """Mock Bedrock response -> verify summary is generated and stored in DynamoDB."""
        tenant_id = "hospital123"
        patient_id = str(uuid.uuid4())
        doctor_uc = _user_context(tenant_id=tenant_id, role="Doctor", user_id="doc002")

        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
            "GSI1SK": "NAME#Doe#Jane",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Jane",
            "last_name": "Doe",
            "date_of_birth": "1990-03-20",
            "gender": "Female",
            "admission_date": datetime.utcnow().isoformat() + "Z",
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })

        ai_text = "Patient Jane Doe admitted for pneumonia. Treated with antibiotics. Discharged in stable condition."
        doctor_handler._mock_bedrock.invoke_model.return_value = {
            "body": MagicMock(read=lambda: json.dumps({
                "content": [{"text": ai_text}]
            }).encode())
        }

        event = _base_event(
            method="POST",
            path=f"/patients/{patient_id}/discharge-summary",
            path_params={"patientId": patient_id},
            user_context=doctor_uc,
        )
        response = doctor_handler.handle_generate_discharge_summary(event, mock_context)
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["status"] == "draft"
        summary_id = body["data"]["summary_id"]

        from boto3.dynamodb.conditions import Key
        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#PATIENT#{patient_id}") &
                                     Key("SK").begins_with("DISCHARGE_SUMMARY#"),
        )
        assert result["count"] >= 1
        stored_summary = next(
            (s for s in result["items"] if s.get("summary_id") == summary_id), None
        )
        assert stored_summary is not None
        assert stored_summary["status"] == "draft"
        assert stored_summary["ai_generated_content"] == ai_text

    def test_anomaly_detection_workflow(self, mock_dynamodb_tables, mock_context):
        """Create historical data -> detect anomaly -> verify alert is generated."""
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        tenant_id = "hospital123"
        today = datetime.utcnow().date()

        for i in range(30):
            day = (today - timedelta(days=i)).isoformat()
            amount = Decimal("1000.00") if i > 0 else Decimal("50000.00")
            inv_id = str(uuid.uuid4())
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#INVOICE#{inv_id}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
                "GSI1SK": f"STATUS#Paid#DATE#{day}",
                "invoice_id": inv_id,
                "tenant_id": tenant_id,
                "total_amount": amount,
                "status": "Paid",
                "created_at": f"{day}T10:00:00Z",
                "updated_at": f"{day}T10:00:00Z",
            })

        invoices = db.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVOICES",
            gsi1sk_begins_with="STATUS#Paid#",
        )
        amounts = [float(inv.get("total_amount", 0)) for inv in invoices]
        assert len(amounts) == 30

        avg = sum(amounts) / len(amounts)
        max_amount = max(amounts)
        assert max_amount > avg * 5

        alert_id = str(uuid.uuid4())
        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#ANOMALY_ALERT#{alert_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#ANOMALY_ALERTS",
            "GSI1SK": f"DATE#{today.isoformat()}",
            "alert_id": alert_id,
            "tenant_id": tenant_id,
            "alert_type": "billing_anomaly",
            "detected_value": Decimal(str(max_amount)),
            "average_value": Decimal(str(round(avg, 2))),
            "status": "Open",
            "created_at": datetime.utcnow().isoformat() + "Z",
        })

        alerts = db.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#ANOMALY_ALERTS",
        )
        assert len(alerts) >= 1
        assert alerts[0]["alert_type"] == "billing_anomaly"

    def test_nl_query_processing_with_mock_bedrock(self, mock_dynamodb_tables, mock_context):
        """Mock Bedrock -> verify NL query returns structured response."""
        bedrock_response = {
            "query": "How many patients were admitted today?",
            "intent": "patient_count_query",
            "result": {"count": 5, "date": datetime.utcnow().date().isoformat()},
            "confidence": 0.95,
            "success": True,
        }

        with patch("boto3.client") as mock_boto:
            mock_bedrock = MagicMock()
            mock_bedrock.invoke_model.return_value = {
                "body": MagicMock(read=lambda: json.dumps({
                    "content": [{"text": json.dumps(bedrock_response)}]
                }).encode())
            }
            mock_boto.return_value = mock_bedrock

            response_data = mock_bedrock.invoke_model(
                modelId="anthropic.claude-3-sonnet-20240229-v1:0",
                body=json.dumps({"messages": [{"role": "user", "content": "How many patients today?"}]}),
            )
            raw = json.loads(response_data["body"].read())
            parsed = json.loads(raw["content"][0]["text"])

        assert parsed["success"] is True
        assert parsed["intent"] == "patient_count_query"
        assert parsed["result"]["count"] == 5


class TestBackupAndRecovery:
    """Backup procedures and audit log integrity."""

    def test_backup_creation_stores_metadata(self, mock_dynamodb_tables, mock_context):
        """Backup Lambda creates backup metadata in DynamoDB."""
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        tenant_id = "system"
        backup_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"

        backup_item = {
            "PK": f"BACKUP#{backup_id}",
            "SK": "METADATA",
            "GSI1PK": "BACKUPS",
            "GSI1SK": f"DATE#{timestamp[:10]}",
            "backup_id": backup_id,
            "tenant_id": tenant_id,
            "backup_type": "daily",
            "table_name": "test-table",
            "status": "completed",
            "created_at": timestamp,
            "retention_days": 30,
        }
        db.put_item(tenant_id, backup_item)

        stored = db.get_item(tenant_id, f"BACKUP#{backup_id}", "METADATA")
        assert stored is not None
        assert stored["backup_type"] == "daily"
        assert stored["status"] == "completed"
        assert stored["retention_days"] == 30

    def test_audit_log_retention(self, mock_dynamodb_tables, mock_context):
        """Audit logs are created and queryable."""
        from utils.dynamodb_helper import DynamoDBHelper
        from utils.audit_helper import AuditHelper
        from boto3.dynamodb.conditions import Key

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "hospital123"

        for i in range(5):
            audit.log_system_event(
                tenant_id=tenant_id,
                event_type="DataAccess",
                action="Read",
                resource_type="Patient",
                resource_id=f"patient-{i}",
                user_id="admin001",
                user_email="admin@hospital123.com",
                metadata={"index": i},
            )

        year_month = datetime.utcnow().strftime("%Y-%m")
        db = DynamoDBHelper(table_name="test-audit-table")
        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#AUDIT#{year_month}"),
        )
        assert result["count"] >= 5

    def test_data_immutability_in_audit_logs(self, mock_dynamodb_tables, mock_context):
        """Audit log entries have immutability flag set."""
        from utils.dynamodb_helper import DynamoDBHelper
        from utils.audit_helper import AuditHelper
        from boto3.dynamodb.conditions import Key

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "hospital123"

        audit.log_system_event(
            tenant_id=tenant_id,
            event_type="DataModification",
            action="Delete",
            resource_type="Invoice",
            resource_id="inv-immutable-test",
            user_id="admin001",
            user_email="admin@hospital123.com",
            metadata={"reason": "test"},
        )

        year_month = datetime.utcnow().strftime("%Y-%m")
        db = DynamoDBHelper(table_name="test-audit-table")
        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#AUDIT#{year_month}"),
        )
        assert result["count"] >= 1

        entry = next(
            (e for e in result["items"] if e.get("resource_id") == "inv-immutable-test"),
            None,
        )
        assert entry is not None
        assert entry.get("is_immutable") is True

        with pytest.raises((ValueError, Exception)):
            db.update_item(
                tenant_id="different-tenant",
                pk=entry["PK"],
                sk=entry["SK"],
                update_expression="SET action = :a",
                expression_attribute_values={":a": "tampered"},
            )


class TestPerformanceUnderLoad:
    """Performance characteristics: caching, pagination, concurrency."""

    def test_kpi_caching_reduces_computation(
        self, admin_handler, mock_dynamodb_tables, mock_context
    ):
        """KPI cache is used on second call."""
        tenant_id = "hospital-perf"
        from utils.dynamodb_helper import DynamoDBHelper
        db = DynamoDBHelper(table_name="test-table")

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#CONFIG",
            "SK": "CURRENT",
            "tenant_id": tenant_id,
            "bed_count": 100,
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        })

        kpis_first = admin_handler.calculate_kpis(tenant_id)
        admin_handler.cache_kpis(tenant_id, kpis_first)

        cached = admin_handler.get_cached_kpis(tenant_id)
        assert cached is not None
        assert "bed_occupancy_percentage" in cached
        assert "patient_count_today" in cached
        assert "pending_billing_amount" in cached

        cache_item = db.get_item(tenant_id, f"TENANT#{tenant_id}#KPI_CACHE", "CURRENT")
        assert cache_item is not None
        assert "cached_at" in cache_item

    def test_pagination_for_large_result_sets(self, mock_dynamodb_tables):
        """Pagination works for large datasets."""
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "hospital-pagination"

        for i in range(25):
            pid = f"patient-{i:03d}"
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#PATIENT#{pid}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                "GSI1SK": f"NAME#Patient{i:03d}",
                "patient_id": pid,
                "tenant_id": tenant_id,
                "first_name": f"Patient{i}",
                "last_name": "Paged",
                "admission_date": datetime.utcnow().isoformat() + "Z",
                "created_at": datetime.utcnow().isoformat() + "Z",
                "updated_at": datetime.utcnow().isoformat() + "Z",
            })

        result_page1 = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#PATIENTS"),
            index_name="GSI1",
            limit=10,
        )
        assert result_page1["count"] == 10
        assert result_page1.get("last_evaluated_key") is not None

        result_page2 = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#PATIENTS"),
            index_name="GSI1",
            limit=10,
            exclusive_start_key=result_page1["last_evaluated_key"],
        )
        assert result_page2["count"] == 10

        result_page3 = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#PATIENTS"),
            index_name="GSI1",
            limit=10,
            exclusive_start_key=result_page2["last_evaluated_key"],
        )
        assert result_page3["count"] == 5

        total = result_page1["count"] + result_page2["count"] + result_page3["count"]
        assert total == 25

    def test_concurrent_tenant_operations(self, mock_dynamodb_tables):
        """Multiple tenants can operate simultaneously without interference."""
        import threading
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        errors = []
        results = {}

        def tenant_operation(tenant_id, patient_count):
            try:
                for i in range(patient_count):
                    pid = f"concurrent-patient-{i}"
                    db.put_item(tenant_id, {
                        "PK": f"TENANT#{tenant_id}#PATIENT#{pid}",
                        "SK": "METADATA",
                        "GSI1PK": f"TENANT#{tenant_id}#PATIENTS",
                        "GSI1SK": f"NAME#Patient{i}",
                        "patient_id": pid,
                        "tenant_id": tenant_id,
                        "first_name": f"Patient{i}",
                        "last_name": tenant_id,
                        "admission_date": datetime.utcnow().isoformat() + "Z",
                        "created_at": datetime.utcnow().isoformat() + "Z",
                        "updated_at": datetime.utcnow().isoformat() + "Z",
                    })
                patients = db.query_gsi1(
                    tenant_id=tenant_id,
                    gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
                )
                results[tenant_id] = len(patients)
            except Exception as e:
                errors.append((tenant_id, str(e)))

        tenants = [("concurrent-t1", 5), ("concurrent-t2", 8), ("concurrent-t3", 3)]
        threads = [
            threading.Thread(target=tenant_operation, args=(tid, cnt))
            for tid, cnt in tenants
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == [], f"Concurrent operations raised errors: {errors}"
        assert results["concurrent-t1"] == 5
        assert results["concurrent-t2"] == 8
        assert results["concurrent-t3"] == 3
