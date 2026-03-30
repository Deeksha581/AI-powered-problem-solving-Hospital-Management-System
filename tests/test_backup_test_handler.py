"""
Unit tests for backup testing and validation Lambda function
Tests backup restoration, integrity validation, and quarterly testing
"""
import json
import os
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_logs
import boto3

# Add lambda function to path
import sys
lambda_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "backup")
if lambda_path not in sys.path:
    sys.path.insert(0, lambda_path)

import test_handler


@pytest.fixture
def aws_credentials():
    """Mock AWS credentials"""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"


@pytest.fixture
def mock_env_vars():
    """Set environment variables for testing"""
    os.environ["TABLE_NAME"] = "test-table"
    os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
    os.environ["TEST_TABLE_PREFIX"] = "BackupTest"
    os.environ["LOG_GROUP_NAME"] = "/aws/lambda/backup-test"
    yield
    # Cleanup
    for key in ["TABLE_NAME", "AUDIT_TABLE_NAME", "TEST_TABLE_PREFIX", "LOG_GROUP_NAME"]:
        os.environ.pop(key, None)


@pytest.fixture
def dynamodb_tables(aws_credentials, mock_env_vars):
    """Create mock DynamoDB tables"""
    with mock_dynamodb():
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        
        # Create main table
        main_table = dynamodb.create_table(
            TableName="test-table",
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        
        # Add some test data
        main_table.put_item(Item={"PK": "TEST#1", "SK": "DATA", "value": "test1"})
        main_table.put_item(Item={"PK": "TEST#2", "SK": "DATA", "value": "test2"})
        
        # Create audit table
        audit_table = dynamodb.create_table(
            TableName="test-audit-table",
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        
        yield {"main": main_table, "audit": audit_table}


class TestBackupRestoration:
    """Test backup restoration functionality"""
    
    def test_get_latest_backup_success(self, dynamodb_tables):
        """Test getting the most recent backup"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            now = datetime.utcnow()
            mock_dynamodb.list_backups.return_value = {
                "BackupSummaries": [
                    {
                        "BackupName": "test-table-daily-2024-01-15",
                        "BackupArn": "arn:backup-2",
                        "BackupCreationDateTime": now - timedelta(hours=1)
                    },
                    {
                        "BackupName": "test-table-daily-2024-01-14",
                        "BackupArn": "arn:backup-1",
                        "BackupCreationDateTime": now - timedelta(days=1)
                    }
                ]
            }
            
            backup = test_handler.get_latest_backup("test-table")
            
            assert backup is not None
            assert backup["BackupArn"] == "arn:backup-2"
            assert backup["BackupName"] == "test-table-daily-2024-01-15"
    
    def test_get_latest_backup_no_backups(self, dynamodb_tables):
        """Test getting latest backup when no backups exist"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            mock_dynamodb.list_backups.return_value = {"BackupSummaries": []}
            
            backup = test_handler.get_latest_backup("test-table")
            
            assert backup is None
    
    def test_backup_restoration_success(self, dynamodb_tables):
        """Test successful backup restoration"""
        test_id = "test-123"
        backup_arn = "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-abcdefgh"
        
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            mock_dynamodb.restore_table_from_backup.return_value = {
                "TableDescription": {
                    "TableName": "BackupTest-main-test-123",
                    "TableStatus": "CREATING"
                }
            }
            
            waiter_mock = Mock()
            mock_dynamodb.get_waiter.return_value = waiter_mock
            
            mock_dynamodb.describe_table.return_value = {
                "Table": {
                    "TableStatus": "ACTIVE",
                    "ItemCount": 100,
                    "TableSizeBytes": 1024
                }
            }
            
            result = test_handler.test_backup_restoration(
                backup_arn=backup_arn,
                backup_name="test-table-daily-2024-01-15",
                test_id=test_id,
                table_type="main"
            )
            
            assert result["success"] is True
            assert result["table_status"] == "ACTIVE"
            assert result["item_count"] == 100
            assert "restoration_duration_seconds" in result
    
    def test_backup_restoration_failure(self, dynamodb_tables):
        """Test backup restoration failure handling"""
        test_id = "test-123"
        backup_arn = "arn:invalid"
        
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            from botocore.exceptions import ClientError
            mock_dynamodb.restore_table_from_backup.side_effect = ClientError(
                {"Error": {"Code": "BackupNotFoundException", "Message": "Backup not found"}},
                "RestoreTableFromBackup"
            )
            
            result = test_handler.test_backup_restoration(
                backup_arn=backup_arn,
                backup_name="test-backup",
                test_id=test_id,
                table_type="main"
            )
            
            assert result["success"] is False
            assert "error" in result


class TestBackupIntegrityValidation:
    """Test backup integrity and completeness validation"""
    
    def test_verify_backup_integrity_success(self, dynamodb_tables):
        """Test successful backup integrity verification"""
        with patch.object(test_handler, 'perform_table_checks') as mock_checks:
            mock_checks.return_value = {
                "table_accessible": True,
                "has_items": True,
                "schema_valid": True,
                "item_count": 100,
                "sample_items_retrieved": 10,
                "passed": True
            }
            
            result = test_handler.verify_backup_integrity(
                "BackupTest-main-test-123",
                "BackupTest-audit-test-123"
            )
            
            assert result["overall_status"] == "PASSED"
            assert result["main_table"]["passed"] is True
            assert result["audit_table"]["passed"] is True
    
    def test_verify_backup_integrity_failure(self, dynamodb_tables):
        """Test backup integrity verification failure"""
        with patch.object(test_handler, 'perform_table_checks') as mock_checks:
            mock_checks.side_effect = [
                {"table_accessible": True, "has_items": True, "schema_valid": True, "passed": True},
                {"table_accessible": False, "has_items": False, "schema_valid": False, "passed": False}
            ]
            
            result = test_handler.verify_backup_integrity(
                "BackupTest-main-test-123",
                "BackupTest-audit-test-123"
            )
            
            assert result["overall_status"] == "FAILED"
    
    def test_perform_table_checks_valid_table(self, dynamodb_tables):
        """Test table checks on a valid restored table"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            mock_dynamodb.describe_table.return_value = {
                "Table": {
                    "TableStatus": "ACTIVE",
                    "ItemCount": 50,
                    "KeySchema": [
                        {"AttributeName": "PK", "KeyType": "HASH"},
                        {"AttributeName": "SK", "KeyType": "RANGE"}
                    ]
                }
            }
            
            mock_dynamodb.scan.return_value = {
                "Items": [
                    {"PK": {"S": "TEST#1"}, "SK": {"S": "DATA"}},
                    {"PK": {"S": "TEST#2"}, "SK": {"S": "DATA"}}
                ]
            }
            
            result = test_handler.perform_table_checks("test-table")
            
            assert result["table_accessible"] is True
            assert result["has_items"] is True
            assert result["schema_valid"] is True
            assert result["passed"] is True
            assert result["sample_items_retrieved"] == 2
    
    def test_perform_table_checks_empty_table(self, dynamodb_tables):
        """Test table checks on an empty restored table"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            mock_dynamodb.describe_table.return_value = {
                "Table": {
                    "TableStatus": "ACTIVE",
                    "ItemCount": 0,
                    "KeySchema": [
                        {"AttributeName": "PK", "KeyType": "HASH"},
                        {"AttributeName": "SK", "KeyType": "RANGE"}
                    ]
                }
            }
            
            mock_dynamodb.scan.return_value = {"Items": []}
            
            result = test_handler.perform_table_checks("test-table")
            
            assert result["table_accessible"] is True
            assert result["has_items"] is False
            assert result["passed"] is False
    
    def test_perform_table_checks_invalid_schema(self, dynamodb_tables):
        """Test table checks with invalid schema"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            mock_dynamodb.describe_table.return_value = {
                "Table": {
                    "TableStatus": "ACTIVE",
                    "ItemCount": 10,
                    "KeySchema": [
                        {"AttributeName": "ID", "KeyType": "HASH"}  # Wrong schema
                    ]
                }
            }
            
            mock_dynamodb.scan.return_value = {"Items": [{"ID": {"S": "1"}}]}
            
            result = test_handler.perform_table_checks("test-table")
            
            assert result["schema_valid"] is False
            assert result["passed"] is False


class TestBackupTestCleanup:
    """Test cleanup of test tables after testing"""
    
    def test_cleanup_test_tables_success(self, dynamodb_tables):
        """Test successful cleanup of test tables"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            
            test_handler.cleanup_test_tables(
                "BackupTest-main-test-123",
                "BackupTest-audit-test-123"
            )
            
            assert mock_dynamodb.delete_table.call_count == 2
    
    def test_cleanup_test_tables_error_handling(self, dynamodb_tables):
        """Test cleanup error handling"""
        with patch.object(test_handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            from botocore.exceptions import ClientError
            mock_dynamodb.delete_table.side_effect = ClientError(
                {"Error": {"Code": "ResourceNotFoundException"}},
                "DeleteTable"
            )
            
            # Should not raise exception
            test_handler.cleanup_test_tables(
                "BackupTest-main-test-123",
                "BackupTest-audit-test-123"
            )


class TestQuarterlyBackupTesting:
    """Test quarterly backup testing workflow"""
    
    def test_quarterly_backup_test_full_workflow(self, dynamodb_tables):
        """Test complete quarterly backup test workflow"""
        event = {}
        context = Mock()
        
        with patch.object(test_handler, 'get_latest_backup') as mock_get_backup:
            mock_get_backup.side_effect = [
                {"BackupArn": "arn:main-backup", "BackupName": "main-backup"},
                {"BackupArn": "arn:audit-backup", "BackupName": "audit-backup"}
            ]
            
            with patch.object(test_handler, 'test_backup_restoration') as mock_restore:
                mock_restore.side_effect = [
                    {"restored_table_name": "BackupTest-main-test-123", "success": True},
                    {"restored_table_name": "BackupTest-audit-test-123", "success": True}
                ]
                
                with patch.object(test_handler, 'verify_backup_integrity') as mock_verify:
                    mock_verify.return_value = {"overall_status": "PASSED"}
                    
                    with patch.object(test_handler, 'cleanup_test_tables') as mock_cleanup:
                        with patch.object(test_handler, 'log_test_results') as mock_log:
                            response = test_handler.lambda_handler(event, context)
                            
                            assert response["statusCode"] == 200
                            body = json.loads(response["body"])
                            assert body["status"] == "SUCCESS"
                            assert "test_id" in body
                            mock_cleanup.assert_called_once()
                            mock_log.assert_called_once()
    
    def test_quarterly_backup_test_no_backups(self, dynamodb_tables):
        """Test quarterly test when no backups are available"""
        event = {}
        context = Mock()
        
        with patch.object(test_handler, 'get_latest_backup') as mock_get_backup:
            mock_get_backup.return_value = None
            
            with patch.object(test_handler, 'log_test_results') as mock_log:
                response = test_handler.lambda_handler(event, context)
                
                assert response["statusCode"] == 500
                body = json.loads(response["body"])
                assert body["status"] == "FAILED"
                mock_log.assert_called_once()


class TestCloudWatchLogging:
    """Test CloudWatch logging of test results"""
    
    def test_log_test_results_success(self):
        """Test logging test results to CloudWatch"""
        test_results = {
            "test_id": "test-123",
            "timestamp": "2024-01-15T10:00:00Z",
            "status": "SUCCESS"
        }
        
        with mock_logs():
            with patch.object(test_handler, 'get_cloudwatch_client') as mock_get_client:
                mock_cloudwatch = Mock()
                mock_get_client.return_value = mock_cloudwatch
                
                test_handler.log_test_results(test_results)
                
                mock_cloudwatch.put_log_events.assert_called_once()
                call_args = mock_cloudwatch.put_log_events.call_args[1]
                assert call_args['logGroupName'] == "/aws/lambda/backup-test"
                assert len(call_args['logEvents']) == 1
    
    def test_log_test_results_stream_exists(self):
        """Test logging when log stream already exists"""
        test_results = {"test_id": "test-123", "status": "SUCCESS"}
        
        with mock_logs():
            with patch.object(test_handler, 'get_cloudwatch_client') as mock_get_client:
                mock_cloudwatch = Mock()
                mock_get_client.return_value = mock_cloudwatch
                
                # Create a mock exception class
                class ResourceAlreadyExistsException(Exception):
                    pass
                
                mock_cloudwatch.exceptions.ResourceAlreadyExistsException = ResourceAlreadyExistsException
                mock_cloudwatch.create_log_stream.side_effect = ResourceAlreadyExistsException(
                    {"Error": {"Code": "ResourceAlreadyExistsException"}},
                )
                
                # Should not raise exception
                test_handler.log_test_results(test_results)
                mock_cloudwatch.put_log_events.assert_called_once()
    
    def test_log_metric_success(self):
        """Test logging metrics to CloudWatch"""
        with patch('boto3.client') as mock_boto_client:
            mock_cloudwatch = Mock()
            mock_boto_client.return_value = mock_cloudwatch
            
            test_handler.log_metric('BackupTestSuccess', 1)
            
            mock_cloudwatch.put_metric_data.assert_called_once()
            call_args = mock_cloudwatch.put_metric_data.call_args[1]
            assert call_args['Namespace'] == 'HospitalManagement/BackupTest'
            assert call_args['MetricData'][0]['MetricName'] == 'BackupTestSuccess'


class TestErrorHandling:
    """Test error handling in backup testing"""
    
    def test_lambda_handler_error_handling(self, dynamodb_tables):
        """Test lambda handler error handling"""
        event = {}
        context = Mock()
        
        with patch.object(test_handler, 'get_latest_backup') as mock_get:
            mock_get.side_effect = Exception("Test error")
            
            with patch.object(test_handler, 'log_test_results') as mock_log:
                response = test_handler.lambda_handler(event, context)
                
                assert response["statusCode"] == 500
                body = json.loads(response["body"])
                assert body["status"] == "FAILED"
                assert "error" in body
                mock_log.assert_called_once()
    
    def test_integrity_check_error_handling(self, dynamodb_tables):
        """Test error handling in integrity checks"""
        with patch.object(test_handler, 'perform_table_checks') as mock_checks:
            mock_checks.side_effect = Exception("Check failed")
            
            result = test_handler.verify_backup_integrity(
                "BackupTest-main-test-123",
                "BackupTest-audit-test-123"
            )
            
            assert result["overall_status"] == "ERROR"
            assert "error" in result
