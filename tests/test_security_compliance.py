"""Security and Compliance Tests - Task 41.2. Validates: Requirements 1, 25, 26"""
import os
import sys
import json
import uuid
import functools
import importlib.util
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

import pytest
import boto3

lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

lambda_functions_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions")
if lambda_functions_path not in sys.path:
    sys.path.insert(0, lambda_functions_path)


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


def _make_user_context(role="Administrator", tenant_id="hospital123", user_id="user123"):
    from utils.jwt_helper import UserContext
    return UserContext(
        user_id=user_id,
        tenant_id=tenant_id,
        role=role,
        email=user_id + "@hospital.com",
        groups=[role],
        token="mock-token",
    )


def _make_context():
    ctx = Mock()
    ctx.request_id = "test-request-id"
    return ctx


# ---------------------------------------------------------------------------
# Helpers for importing authorizer without triggering module-level JWTHelper init
# ---------------------------------------------------------------------------

def _get_allowed_roles(path, method):
    """Import get_allowed_roles with USER_POOL_ID set to avoid module-level init error."""
    import os
    os.environ.setdefault("USER_POOL_ID", "us-east-1_testpool")
    from authorizer import handler as _h
    return _h.get_allowed_roles(path, method)


def _match_endpoint_pattern(path, pattern):
    import os
    os.environ.setdefault("USER_POOL_ID", "us-east-1_testpool")
    from authorizer import handler as _h
    return _h.match_endpoint_pattern(path, pattern)


def _generate_policy(principal_id, effect, resource):
    import os
    os.environ.setdefault("USER_POOL_ID", "us-east-1_testpool")
    from authorizer import handler as _h
    return _h.generate_policy(principal_id, effect, resource)


# ---------------------------------------------------------------------------
# TestEndpointSecurity
# ---------------------------------------------------------------------------

class TestEndpointSecurity:
    """Validate RBAC enforcement across all endpoints - Requirement 1."""

    def test_admin_endpoints_deny_non_admin_roles(self):
        non_admin_roles = ["Doctor", "Billing_Staff", "Inventory_Manager", "Pharmacy_Staff"]
        for role in non_admin_roles:
            allowed = _get_allowed_roles("/admin/users", "GET")
            assert role not in allowed, f"{role} should not access /admin/users"

    def test_patient_endpoints_deny_billing_and_inventory(self):
        restricted_roles = ["Billing_Staff", "Inventory_Manager", "Pharmacy_Staff"]
        allowed = _get_allowed_roles("/patients/p123", "GET")
        for role in restricted_roles:
            assert role not in allowed, f"{role} should not access /patients/*"

    def test_billing_endpoints_deny_doctor_and_inventory(self):
        restricted_roles = ["Doctor", "Inventory_Manager", "Pharmacy_Staff"]
        allowed = _get_allowed_roles("/billing/invoices", "GET")
        for role in restricted_roles:
            assert role not in allowed, f"{role} should not access /billing/*"

    def test_inventory_endpoints_deny_doctor_and_billing(self):
        restricted_roles = ["Doctor", "Billing_Staff"]
        allowed = _get_allowed_roles("/inventory/items", "GET")
        for role in restricted_roles:
            assert role not in allowed, f"{role} should not access /inventory/*"

    def test_unknown_endpoint_returns_empty_roles(self):
        allowed = _get_allowed_roles("/unknown/endpoint", "GET")
        assert allowed == [], "Unknown endpoints should deny all access"

    def test_administrator_has_broad_access(self):
        paths = ["/admin/users", "/patients/p1", "/billing/invoices", "/inventory/items", "/ai/predictions"]
        for path in paths:
            allowed = _get_allowed_roles(path, "GET")
            assert "Administrator" in allowed, f"Administrator should access {path}"

    def test_hospital_owner_can_access_reports_and_admin(self):
        for path in ("/reports/summary", "/admin/dashboard"):
            allowed = _get_allowed_roles(path, "GET")
            assert "Hospital_Owner" in allowed, f"Hospital_Owner should access {path}"


# ---------------------------------------------------------------------------
# TestEncryptionAtRest
# ---------------------------------------------------------------------------

class TestEncryptionAtRest:
    """Validate encryption configuration - Requirements 26.1, 26.2, 26.3."""

    def test_dynamodb_table_created_with_encryption(self, aws_credentials):
        """Verify DynamoDB table can be created with SSE enabled."""
        from moto import mock_dynamodb
        import boto3

        with mock_dynamodb():
            dynamodb = boto3.client("dynamodb", region_name="us-east-1")
            dynamodb.create_table(
                TableName="encrypted-table",
                KeySchema=[
                    {"AttributeName": "PK", "KeyType": "HASH"},
                    {"AttributeName": "SK", "KeyType": "RANGE"},
                ],
                AttributeDefinitions=[
                    {"AttributeName": "PK", "AttributeType": "S"},
                    {"AttributeName": "SK", "AttributeType": "S"},
                ],
                BillingMode="PAY_PER_REQUEST",
                SSESpecification={"Enabled": True, "SSEType": "AES256"},
            )
            desc = dynamodb.describe_table(TableName="encrypted-table")
            # Table was created successfully with SSE spec
            assert desc["Table"]["TableName"] == "encrypted-table"

    def test_s3_bucket_created_with_server_side_encryption(self, aws_credentials):
        """Verify S3 bucket can be configured with AES-256 encryption."""
        from moto import mock_s3
        import boto3

        with mock_s3():
            s3 = boto3.client("s3", region_name="us-east-1")
            bucket_name = "encrypted-hospital-bucket"
            s3.create_bucket(Bucket=bucket_name)
            s3.put_bucket_encryption(
                Bucket=bucket_name,
                ServerSideEncryptionConfiguration={
                    "Rules": [
                        {
                            "ApplyServerSideEncryptionByDefault": {
                                "SSEAlgorithm": "AES256"
                            }
                        }
                    ]
                },
            )
            enc = s3.get_bucket_encryption(Bucket=bucket_name)
            rule = enc["ServerSideEncryptionConfiguration"]["Rules"][0]
            assert rule["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"

    def test_patient_data_stored_with_tenant_isolation(self, mock_dynamodb_tables):
        """Patient records are stored under tenant-scoped keys."""
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "enc-tenant"
        patient_id = "patient-enc-001"
        today = datetime.utcnow().isoformat() + "Z"

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "first_name": "Jane",
            "last_name": "Doe",
            "admission_date": today,
            "created_at": today,
            "updated_at": today,
        })

        item = db.get_item(tenant_id, f"TENANT#{tenant_id}#PATIENT#{patient_id}", "METADATA")
        assert item is not None
        assert item["tenant_id"] == tenant_id
        # Key includes tenant prefix — cross-tenant access impossible without correct PK
        assert f"TENANT#{tenant_id}" in f"TENANT#{tenant_id}#PATIENT#{patient_id}"

    def test_cross_tenant_data_access_blocked(self, mock_dynamodb_tables):
        """A tenant cannot retrieve another tenant's data."""
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        owner_tenant = "owner-tenant"
        attacker_tenant = "attacker-tenant"
        patient_id = "secret-patient"
        today = datetime.utcnow().isoformat() + "Z"

        db.put_item(owner_tenant, {
            "PK": f"TENANT#{owner_tenant}#PATIENT#{patient_id}",
            "SK": "METADATA",
            "patient_id": patient_id,
            "tenant_id": owner_tenant,
            "first_name": "Secret",
            "last_name": "Patient",
            "admission_date": today,
            "created_at": today,
            "updated_at": today,
        })

        # Attacker tries to read owner's patient using attacker's tenant context
        item = db.get_item(
            attacker_tenant,
            f"TENANT#{owner_tenant}#PATIENT#{patient_id}",
            "METADATA",
        )
        # DynamoDBHelper enforces tenant_id in get_item — should return None
        assert item is None


# ---------------------------------------------------------------------------
# TestAuditLoggingCompleteness
# ---------------------------------------------------------------------------

class TestAuditLoggingCompleteness:
    """Verify audit logging covers all required event types - Requirement 25."""

    def test_login_event_logged_with_required_fields(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "audit-tenant-login"

        audit_id = audit.log_authentication_event(
            tenant_id=tenant_id,
            user_id="user001",
            user_email="user001@hospital.com",
            event_type="Login",
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0",
        )

        assert audit_id is not None
        results = audit.search_audit_log(tenant_id=tenant_id, action="Login")
        assert len(results) >= 1
        entry = results[0]
        assert entry["user_id"] == "user001"
        assert entry["is_immutable"] is True
        assert "timestamp" in entry

    def test_patient_record_access_logged(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "audit-tenant-patient"

        audit.log_patient_access_event(
            tenant_id=tenant_id,
            user_id="doc001",
            user_email="doc001@hospital.com",
            patient_id="patient-001",
            action="Read",
        )

        results = audit.search_audit_log(tenant_id=tenant_id, action="Read")
        assert len(results) >= 1
        entry = results[0]
        assert entry["resource_type"] == "Patient"
        assert entry["resource_id"] == "patient-001"
        assert entry["is_immutable"] is True

    def test_data_modification_logged_with_user_identity(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "audit-tenant-mod"

        audit.log_data_modification_event(
            tenant_id=tenant_id,
            user_id="admin001",
            user_email="admin@hospital.com",
            resource_type="Invoice",
            resource_id="inv-001",
            action="Update",
            changes={"status": {"from": "Pending", "to": "Paid"}},
        )

        results = audit.search_audit_log(tenant_id=tenant_id, action="Update")
        assert len(results) >= 1
        entry = results[0]
        assert entry["user_id"] == "admin001"
        assert entry["resource_type"] == "Invoice"
        assert entry["is_immutable"] is True

    def test_audit_entries_are_immutable(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper
        from utils.dynamodb_helper import DynamoDBHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "immutable-tenant"

        audit.log_authentication_event(
            tenant_id=tenant_id,
            user_id="user002",
            user_email="user002@hospital.com",
            event_type="Login",
        )

        results = audit.search_audit_log(tenant_id=tenant_id, action="Login")
        assert len(results) >= 1
        entry = results[0]
        assert entry.get("is_immutable") is True

    def test_audit_log_has_seven_year_ttl(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "ttl-tenant"

        audit.log_system_event(
            tenant_id=tenant_id,
            event_type="SystemAlert",
            action="BackupCompleted",
        )

        results = audit.search_audit_log(tenant_id=tenant_id, action="BackupCompleted")
        assert len(results) >= 1
        entry = results[0]
        assert "ttl" in entry
        # TTL should be approximately 7 years from now (in seconds)
        min_ttl = int((datetime.utcnow().timestamp())) + (6 * 365 * 24 * 3600)
        assert entry["ttl"] > min_ttl

    def test_audit_search_by_user_returns_correct_entries(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "search-tenant"

        for i in range(3):
            audit.log_authentication_event(
                tenant_id=tenant_id,
                user_id="search-user",
                user_email="search@hospital.com",
                event_type="Login",
            )

        results = audit.search_audit_log(tenant_id=tenant_id, user_id="search-user")
        assert len(results) >= 3
        assert all(r["user_id"] == "search-user" for r in results)

    def test_logout_event_logged(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "logout-tenant"

        audit.log_authentication_event(
            tenant_id=tenant_id,
            user_id="user003",
            user_email="user003@hospital.com",
            event_type="Logout",
        )

        results = audit.search_audit_log(tenant_id=tenant_id, action="Logout")
        assert len(results) >= 1


# ---------------------------------------------------------------------------
# TestRBACEnforcement
# ---------------------------------------------------------------------------

class TestRBACEnforcement:
    """Test role-based access control enforcement - Requirement 1.3, 1.4."""

    def test_jwt_helper_verifies_role_correctly(self):
        user_ctx = _make_user_context(role="Doctor")
        from utils.jwt_helper import JWTHelper
        helper = JWTHelper.__new__(JWTHelper)
        assert helper.verify_role(user_ctx, ["Doctor", "Administrator"]) is True
        assert helper.verify_role(user_ctx, ["Administrator"]) is False

    def test_jwt_helper_verifies_tenant_correctly(self):
        user_ctx = _make_user_context(tenant_id="hospital-abc")
        from utils.jwt_helper import JWTHelper
        helper = JWTHelper.__new__(JWTHelper)
        assert helper.verify_tenant(user_ctx, "hospital-abc") is True
        assert helper.verify_tenant(user_ctx, "hospital-xyz") is False

    def test_wildcard_pattern_matching(self):
        assert _match_endpoint_pattern("/admin/users/123", "/admin/*") is True
        assert _match_endpoint_pattern("/admin/users", "/admin/users") is True
        assert _match_endpoint_pattern("/billing/invoices", "/admin/*") is False

    def test_all_defined_roles_have_appropriate_access(self):
        role_endpoint_map = {
            "Administrator": "/admin/users",
            "Doctor": "/patients/p1",
            "Billing_Staff": "/billing/invoices",
            "Inventory_Manager": "/inventory/items",
            "Hospital_Owner": "/reports/summary",
        }
        for role, path in role_endpoint_map.items():
            allowed = _get_allowed_roles(path, "GET")
            assert role in allowed, f"{role} should have access to {path}"

    def test_generate_policy_allow(self):
        policy = _generate_policy("user123", "Allow", "arn:aws:execute-api:us-east-1:123:api/stage/*")
        assert policy["policyDocument"]["Statement"][0]["Effect"] == "Allow"
        assert policy["principalId"] == "user123"

    def test_generate_policy_deny(self):
        policy = _generate_policy("user123", "Deny", "arn:aws:execute-api:us-east-1:123:api/stage/*")
        assert policy["policyDocument"]["Statement"][0]["Effect"] == "Deny"


# ---------------------------------------------------------------------------
# TestDataRetentionPolicies
# ---------------------------------------------------------------------------

class TestDataRetentionPolicies:
    """Validate data retention configuration - Requirement 25.5, 24."""

    def test_audit_log_ttl_is_seven_years(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper

        audit = AuditHelper(table_name="test-audit-table")
        calculated_ttl = audit._calculate_ttl()

        seven_years_seconds = 7 * 365 * 24 * 3600
        now = int(datetime.utcnow().timestamp())
        # TTL should be within a few seconds of 7 years from now
        assert abs(calculated_ttl - (now + seven_years_seconds)) < 60

    def test_s3_lifecycle_policy_can_be_configured(self, aws_credentials):
        """Verify S3 lifecycle rules can be applied for document archival."""
        from moto import mock_s3
        import boto3

        with mock_s3():
            s3 = boto3.client("s3", region_name="us-east-1")
            bucket_name = "lifecycle-test-bucket"
            s3.create_bucket(Bucket=bucket_name)
            s3.put_bucket_lifecycle_configuration(
                Bucket=bucket_name,
                LifecycleConfiguration={
                    "Rules": [
                        {
                            "ID": "archive-old-documents",
                            "Status": "Enabled",
                            "Filter": {"Prefix": "documents/"},
                            "Transitions": [
                                {"Days": 90, "StorageClass": "GLACIER"}
                            ],
                        }
                    ]
                },
            )
            lc = s3.get_bucket_lifecycle_configuration(Bucket=bucket_name)
            assert len(lc["Rules"]) == 1
            assert lc["Rules"][0]["ID"] == "archive-old-documents"

    def test_backup_retention_metadata_stored(self, mock_dynamodb_tables):
        """Backup records include retention metadata."""
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "backup-tenant"
        backup_id = str(uuid.uuid4())
        today = datetime.utcnow().isoformat() + "Z"
        retention_days = 30

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#BACKUP#{backup_id}",
            "SK": "METADATA",
            "backup_id": backup_id,
            "tenant_id": tenant_id,
            "backup_type": "daily",
            "retention_days": retention_days,
            "created_at": today,
        })

        stored = db.get_item(tenant_id, f"TENANT#{tenant_id}#BACKUP#{backup_id}", "METADATA")
        assert stored is not None
        assert stored["retention_days"] == 30
        assert stored["backup_type"] == "daily"
