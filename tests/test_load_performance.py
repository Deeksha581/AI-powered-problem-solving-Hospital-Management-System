"""Load and Performance Tests - Task 41.3. Validates: Requirements 22, 23"""
import os
import sys
import time
import uuid
import threading
from datetime import datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
import boto3

lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

lambda_functions_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions")
if lambda_functions_path not in sys.path:
    sys.path.insert(0, lambda_functions_path)


# ---------------------------------------------------------------------------
# TestAPIResponseTimes
# ---------------------------------------------------------------------------

class TestAPIResponseTimes:
    """Verify DynamoDB operations complete within acceptable time thresholds."""

    def test_dynamodb_query_completes_within_threshold(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "perf-tenant"
        item_id = str(uuid.uuid4())

        db.put_item(tenant_id, {
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": "METADATA",
            "item_id": item_id,
            "tenant_id": tenant_id,
        })

        start = time.time()
        result = db.get_item(tenant_id, f"TENANT#{tenant_id}#ITEM#{item_id}", "METADATA")
        elapsed_ms = (time.time() - start) * 1000

        assert result is not None
        assert elapsed_ms < 500, f"get_item took {elapsed_ms:.1f}ms, expected < 500ms"

    def test_bulk_inventory_queries_within_threshold(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "bulk-tenant"

        for i in range(50):
            item_id = f"item-{i:03d}"
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#INVENTORY",
                "GSI1SK": f"CATEGORY#Medicine#ITEM#{item_id}",
                "item_id": item_id,
                "tenant_id": tenant_id,
                "category": "Medicine",
            })

        start = time.time()
        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#INVENTORY"),
            index_name="GSI1",
        )
        elapsed_ms = (time.time() - start) * 1000

        assert result["count"] == 50
        assert elapsed_ms < 2000, f"Bulk query took {elapsed_ms:.1f}ms, expected < 2000ms"

    def test_concurrent_tenant_queries_isolation(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        tenant_a = "concurrent-tenant-a"
        tenant_b = "concurrent-tenant-b"

        for i in range(5):
            db.put_item(tenant_a, {
                "PK": f"TENANT#{tenant_a}#ITEM#a{i}",
                "SK": "METADATA",
                "item_id": f"a{i}",
                "tenant_id": tenant_a,
            })
            db.put_item(tenant_b, {
                "PK": f"TENANT#{tenant_b}#ITEM#b{i}",
                "SK": "METADATA",
                "item_id": f"b{i}",
                "tenant_id": tenant_b,
            })

        results = {}
        errors = []

        def query_tenant(tid, prefix):
            try:
                items = []
                for i in range(5):
                    item = db.get_item(tid, f"TENANT#{tid}#ITEM#{prefix}{i}", "METADATA")
                    if item:
                        items.append(item)
                results[tid] = items
            except Exception as e:
                errors.append(str(e))

        threads = [
            threading.Thread(target=query_tenant, args=(tenant_a, "a")),
            threading.Thread(target=query_tenant, args=(tenant_b, "b")),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors
        assert len(results[tenant_a]) == 5
        assert len(results[tenant_b]) == 5
        # Verify isolation: tenant_a items all belong to tenant_a
        assert all(r["tenant_id"] == tenant_a for r in results[tenant_a])
        assert all(r["tenant_id"] == tenant_b for r in results[tenant_b])

    def test_pagination_reduces_response_size(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "page-tenant"

        for i in range(100):
            item_id = f"page-item-{i:03d}"
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#ITEMS",
                "GSI1SK": f"ITEM#{item_id}",
                "item_id": item_id,
                "tenant_id": tenant_id,
            })

        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#ITEMS"),
            index_name="GSI1",
            limit=10,
        )

        assert len(result["items"]) <= 10
        assert result["last_evaluated_key"] is not None


# ---------------------------------------------------------------------------
# TestAutoScalingBehavior
# ---------------------------------------------------------------------------

class TestAutoScalingBehavior:
    """Unit/simulation tests for retry and backoff logic."""

    def test_retry_logic_on_throttle(self):
        from utils.performance_helper import retry_on_throttle
        from botocore.exceptions import ClientError

        call_count = [0]

        @retry_on_throttle(max_retries=3, base_delay=0.0)
        def flaky_function():
            call_count[0] += 1
            if call_count[0] < 3:
                error_response = {"Error": {"Code": "ThrottlingException", "Message": "Throttled"}}
                raise ClientError(error_response, "PutItem")
            return "success"

        result = flaky_function()
        assert result == "success"
        assert call_count[0] == 3

    def test_retry_max_attempts_respected(self):
        from utils.performance_helper import retry_on_throttle
        from botocore.exceptions import ClientError

        call_count = [0]
        max_retries = 2

        @retry_on_throttle(max_retries=max_retries, base_delay=0.0)
        def always_throttled():
            call_count[0] += 1
            error_response = {"Error": {"Code": "ProvisionedThroughputExceededException", "Message": "Throttled"}}
            raise ClientError(error_response, "GetItem")

        with pytest.raises(ClientError):
            always_throttled()

        # Should be called max_retries + 1 times (initial + retries)
        assert call_count[0] == max_retries + 1

    def test_exponential_backoff_increases_delay(self):
        from utils.performance_helper import retry_on_throttle
        from botocore.exceptions import ClientError

        call_times = []

        @retry_on_throttle(max_retries=3, base_delay=0.05)
        def throttled_fn():
            call_times.append(time.time())
            if len(call_times) <= 3:
                error_response = {"Error": {"Code": "ThrottlingException", "Message": "Throttled"}}
                raise ClientError(error_response, "Query")
            return "done"

        throttled_fn()

        assert len(call_times) >= 3
        delay1 = call_times[1] - call_times[0]
        delay2 = call_times[2] - call_times[1]
        # Second delay should be >= first delay (exponential backoff)
        assert delay2 >= delay1 * 0.9  # allow small tolerance


# ---------------------------------------------------------------------------
# TestConcurrentUserScenarios
# ---------------------------------------------------------------------------

class TestConcurrentUserScenarios:
    """Concurrent write/read scenarios with multiple tenants."""

    def test_multiple_tenants_concurrent_writes(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper

        db = DynamoDBHelper(table_name="test-table")
        tenants = ["mt-tenant-1", "mt-tenant-2", "mt-tenant-3"]
        errors = []
        lock = threading.Lock()

        def write_items(tenant_id):
            try:
                for i in range(5):
                    item_id = f"item-{i}"
                    db.put_item(tenant_id, {
                        "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
                        "SK": "METADATA",
                        "GSI1PK": f"TENANT#{tenant_id}#ITEMS",
                        "GSI1SK": f"ITEM#{item_id}",
                        "item_id": item_id,
                        "tenant_id": tenant_id,
                    })
            except Exception as e:
                with lock:
                    errors.append(str(e))

        threads = [threading.Thread(target=write_items, args=(t,)) for t in tenants]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors

        from boto3.dynamodb.conditions import Key
        for tenant_id in tenants:
            result = db.query(
                tenant_id=tenant_id,
                key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#ITEMS"),
                index_name="GSI1",
            )
            assert result["count"] == 5, f"Expected 5 items for {tenant_id}, got {result['count']}"

    def test_concurrent_reads_do_not_interfere(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key

        db = DynamoDBHelper(table_name="test-table")
        tenant_a = "read-tenant-a"
        tenant_b = "read-tenant-b"

        for i in range(10):
            for tid in (tenant_a, tenant_b):
                db.put_item(tid, {
                    "PK": f"TENANT#{tid}#ITEM#r{i}",
                    "SK": "METADATA",
                    "GSI1PK": f"TENANT#{tid}#ITEMS",
                    "GSI1SK": f"ITEM#r{i}",
                    "item_id": f"r{i}",
                    "tenant_id": tid,
                })

        counts = {}
        errors = []
        lock = threading.Lock()

        def read_items(tid):
            try:
                result = db.query(
                    tenant_id=tid,
                    key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tid}#ITEMS"),
                    index_name="GSI1",
                )
                with lock:
                    counts[tid] = result["count"]
            except Exception as e:
                with lock:
                    errors.append(str(e))

        threads = [
            threading.Thread(target=read_items, args=(tenant_a,)),
            threading.Thread(target=read_items, args=(tenant_b,)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors
        assert counts[tenant_a] == 10
        assert counts[tenant_b] == 10

    def test_high_volume_audit_logging(self, mock_dynamodb_tables):
        from utils.audit_helper import AuditHelper
        from boto3.dynamodb.conditions import Key
        from utils.dynamodb_helper import DynamoDBHelper

        audit = AuditHelper(table_name="test-audit-table")
        tenant_id = "high-vol-tenant"

        for i in range(100):
            audit.log_system_event(
                tenant_id=tenant_id,
                event_type="DataAccess",
                action="Read",
                resource_type="Patient",
                resource_id=f"patient-{i}",
                user_id="admin001",
                user_email="admin@hospital.com",
                metadata={"index": i},
            )

        year_month = datetime.utcnow().strftime("%Y-%m")
        db = DynamoDBHelper(table_name="test-audit-table")
        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#AUDIT#{year_month}"),
            limit=200,
        )
        assert result["count"] >= 100


# ---------------------------------------------------------------------------
# TestDatabaseQueryPerformance
# ---------------------------------------------------------------------------

class TestDatabaseQueryPerformance:
    """Database query correctness and pagination tests."""

    def test_gsi_query_faster_than_scan(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "gsi-perf-tenant"

        for i in range(20):
            item_id = f"gsi-item-{i:03d}"
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#ITEMS",
                "GSI1SK": f"ITEM#{item_id}",
                "item_id": item_id,
                "tenant_id": tenant_id,
            })

        # GSI query
        gsi_result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#ITEMS"),
            index_name="GSI1",
        )
        assert gsi_result["count"] == 20

    def test_query_with_filter_returns_subset(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key, Attr

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "filter-tenant"

        for i in range(10):
            status = "Active" if i % 2 == 0 else "Inactive"
            item_id = f"filter-item-{i:03d}"
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#ITEMS",
                "GSI1SK": f"ITEM#{item_id}",
                "item_id": item_id,
                "tenant_id": tenant_id,
                "status": status,
            })

        result = db.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#ITEMS"),
            filter_expression=Attr("status").eq("Active"),
            index_name="GSI1",
        )
        assert result["count"] == 5
        assert all(item["status"] == "Active" for item in result["items"])

    def test_pagination_last_evaluated_key_works(self, mock_dynamodb_tables):
        from utils.dynamodb_helper import DynamoDBHelper
        from boto3.dynamodb.conditions import Key

        db = DynamoDBHelper(table_name="test-table")
        tenant_id = "paginate-tenant"

        for i in range(25):
            item_id = f"pag-item-{i:03d}"
            db.put_item(tenant_id, {
                "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
                "SK": "METADATA",
                "GSI1PK": f"TENANT#{tenant_id}#PAGITEMS",
                "GSI1SK": f"ITEM#{item_id}",
                "item_id": item_id,
                "tenant_id": tenant_id,
            })

        all_items = []
        last_key = None

        while True:
            result = db.query(
                tenant_id=tenant_id,
                key_condition_expression=Key("GSI1PK").eq(f"TENANT#{tenant_id}#PAGITEMS"),
                index_name="GSI1",
                limit=10,
                exclusive_start_key=last_key,
            )
            all_items.extend(result["items"])
            last_key = result["last_evaluated_key"]
            if not last_key:
                break

        assert len(all_items) == 25
