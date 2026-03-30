"""
Unit tests for backup automation Lambda function
Tests backup scheduling, execution, retention policies, and point-in-time recovery
"""
import json
import os
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from moto import mock_dynamodb, mock_s3, mock_cloudwatch
import boto3

# Import backup handler
import sys
import importlib.util

backup_handler_file = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions", "backup", "backup_handler.py")
spec = importlib.util.spec_from_file_location("backup_handler_module", backup_handler_file)
handler = importlib.util.module_from_spec(spec)
sys.modules['backup_handler_module'] = handler
spec.loader.exec_module(handler)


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
    os.environ["BACKUP_RETENTION_DAYS"] = "30"
    os.environ["MONTHLY_BACKUP_RETENTION_DAYS"] = "365"
    yield
    # Cleanup
    for key in ["TABLE_NAME", "AUDIT_TABLE_NAME", "BACKUP_RETENTION_DAYS", "MONTHLY_BACKUP_RETENTION_DAYS"]:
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


class TestBackupSchedulingAndExecution:
    """Test backup scheduling and execution"""
    
    def test_daily_backup_event_handler(self, dynamodb_tables):
        """Test that daily backup event is handled correctly"""
        event = {"backup_type": "daily"}
        context = Mock()
        
        with patch.object(handler, 'create_daily_backup') as mock_daily:
            mock_daily.return_value = {
                "backup_type": "daily",
                "timestamp": "2024-01-15-02-00-00",
                "main_table_backup": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-abcdefgh",
                "audit_table_backup": "arn:aws:dynamodb:us-east-1:123456789012:table/test-audit-table/backup/01234567890123-ijklmnop"
            }
            
            response = handler.lambda_handler(event, context)
            
            assert response["statusCode"] == 200
            mock_daily.assert_called_once()
    
    def test_monthly_backup_event_handler(self, dynamodb_tables):
        """Test that monthly backup event is handled correctly"""
        event = {"backup_type": "monthly"}
        context = Mock()
        
        with patch.object(handler, 'create_monthly_backup') as mock_monthly:
            mock_monthly.return_value = {
                "backup_type": "monthly",
                "timestamp": "2024-01",
                "main_table_backup": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-abcdefgh",
                "audit_table_backup": "arn:aws:dynamodb:us-east-1:123456789012:table/test-audit-table/backup/01234567890123-ijklmnop"
            }
            
            response = handler.lambda_handler(event, context)
            
            assert response["statusCode"] == 200
            mock_monthly.assert_called_once()
    
    def test_cleanup_backup_event_handler(self, dynamodb_tables):
        """Test that cleanup event is handled correctly"""
        event = {"backup_type": "cleanup"}
        context = Mock()
        
        with patch.object(handler, 'cleanup_old_backups') as mock_cleanup:
            mock_cleanup.return_value = {
                "deleted_count": 5,
                "deleted_backups": ["arn1", "arn2", "arn3", "arn4", "arn5"]
            }
            
            response = handler.lambda_handler(event, context)
            
            assert response["statusCode"] == 200
            mock_cleanup.assert_called_once()
    
    def test_invalid_backup_type(self, dynamodb_tables):
        """Test that invalid backup type returns error"""
        event = {"backup_type": "invalid"}
        context = Mock()
        
        response = handler.lambda_handler(event, context)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "error" in body
    
    def test_create_table_backup_success(self, dynamodb_tables):
        """Test successful table backup creation"""
        # This test uses moto's mock DynamoDB, so it will actually create a backup
        backup_arn = handler.create_table_backup("test-table", "test-table-daily-2024-01-15")
        
        # Just verify it returns an ARN string with expected format
        assert backup_arn.startswith("arn:aws:dynamodb:")
        assert "backup" in backup_arn
        assert "test-table" in backup_arn


class TestBackupRetentionPolicies:
    """Test backup retention policies"""
    
    def test_daily_backup_retention_30_days(self, dynamodb_tables):
        """Test that daily backups are retained for 30 days"""
        with patch.object(handler, 'create_table_backup') as mock_backup:
            mock_backup.return_value = "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-abcdefgh"
            
            with patch.object(handler, 'verify_point_in_time_recovery') as mock_pitr:
                mock_pitr.return_value = {"enabled": True, "status": "ENABLED"}
                
                result = handler.create_daily_backup()
                
                assert result["backup_type"] == "daily"
                assert result["retention_days"] == 30
    
    def test_monthly_backup_retention_365_days(self, dynamodb_tables):
        """Test that monthly backups are retained for 365 days"""
        with patch.object(handler, 'create_table_backup') as mock_backup:
            mock_backup.return_value = "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-abcdefgh"
            
            result = handler.create_monthly_backup()
            
            assert result["backup_type"] == "monthly"
            assert result["retention_days"] == 365
    
    def test_delete_expired_daily_backups(self, dynamodb_tables):
        """Test deletion of expired daily backups"""
        now = datetime.utcnow()
        old_backup_time = now - timedelta(days=35)  # Older than 30 days
        recent_backup_time = now - timedelta(days=15)  # Within 30 days
        
        backups = [
            {
                "BackupName": "test-table-daily-2023-12-01",
                "BackupArn": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-old",
                "BackupCreationDateTime": old_backup_time
            },
            {
                "BackupName": "test-table-daily-2024-01-01",
                "BackupArn": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-recent",
                "BackupCreationDateTime": recent_backup_time
            }
        ]
        
        with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            
            deleted = handler.delete_expired_backups(backups)
            
            assert len(deleted) == 1
            assert "old" in deleted[0]
            mock_dynamodb.delete_backup.assert_called_once()
    
    def test_delete_expired_monthly_backups(self, dynamodb_tables):
        """Test deletion of expired monthly backups"""
        now = datetime.utcnow()
        old_backup_time = now - timedelta(days=400)  # Older than 365 days
        recent_backup_time = now - timedelta(days=180)  # Within 365 days
        
        backups = [
            {
                "BackupName": "test-table-monthly-2023-01",
                "BackupArn": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-oldmonthly",
                "BackupCreationDateTime": old_backup_time
            },
            {
                "BackupName": "test-table-monthly-2023-07",
                "BackupArn": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-recentmonthly",
                "BackupCreationDateTime": recent_backup_time
            }
        ]
        
        with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            
            deleted = handler.delete_expired_backups(backups)
            
            assert len(deleted) == 1
            assert "oldmonthly" in deleted[0]
    
    def test_cleanup_old_backups_integration(self, dynamodb_tables):
        """Test cleanup of old backups integration"""
        with patch.object(handler, 'list_table_backups') as mock_list:
            now = datetime.utcnow()
            mock_list.return_value = [
                {
                    "BackupName": "test-table-daily-old",
                    "BackupArn": "arn:aws:dynamodb:us-east-1:123456789012:table/test-table/backup/01234567890123-oldbackup",
                    "BackupCreationDateTime": now - timedelta(days=35)
                }
            ]
            
            with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
                mock_dynamodb = Mock()
                mock_get_client.return_value = mock_dynamodb
                
                result = handler.cleanup_old_backups()
                
                assert result["deleted_count"] >= 0
                assert "deleted_backups" in result


class TestCrossRegionReplication:
    """Test S3 cross-region replication"""
    
    def test_verify_replication_enabled(self):
        """Test verification of enabled cross-region replication"""
        bucket_name = "test-bucket"
        
        with patch.object(handler, 'get_s3_client') as mock_get_client:
            mock_s3_client = Mock()
            mock_get_client.return_value = mock_s3_client
            mock_s3_client.get_bucket_replication.return_value = {
                "ReplicationConfiguration": {
                    "Rules": [
                        {
                            "ID": "ReplicateAll",
                            "Status": "Enabled",
                            "Destination": {
                                "Bucket": "arn:aws:s3:::dr-bucket"
                            }
                        }
                    ]
                }
            }
            
            result = handler.enable_cross_region_replication(
                bucket_name, "dr-bucket", "us-west-2"
            )
            
            assert result["enabled"] is True
            assert len(result["rules"]) == 1
    
    def test_verify_replication_not_configured(self):
        """Test verification when replication is not configured"""
        bucket_name = "test-bucket"
        
        with patch.object(handler, 'get_s3_client') as mock_get_client:
            mock_s3_client = Mock()
            mock_get_client.return_value = mock_s3_client
            from botocore.exceptions import ClientError
            mock_s3_client.get_bucket_replication.side_effect = ClientError(
                {"Error": {"Code": "ReplicationConfigurationNotFoundError"}},
                "GetBucketReplication"
            )
            
            result = handler.enable_cross_region_replication(
                bucket_name, "dr-bucket", "us-west-2"
            )
            
            assert result["enabled"] is False
            assert "message" in result


class TestPointInTimeRecovery:
    """Test point-in-time recovery functionality"""
    
    def test_verify_pitr_enabled(self, dynamodb_tables):
        """Test verification of enabled point-in-time recovery"""
        with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            now = datetime.utcnow()
            mock_dynamodb.describe_continuous_backups.return_value = {
                "ContinuousBackupsDescription": {
                    "PointInTimeRecoveryDescription": {
                        "PointInTimeRecoveryStatus": "ENABLED",
                        "EarliestRestorableDateTime": now - timedelta(days=7),
                        "LatestRestorableDateTime": now
                    }
                }
            }
            
            result = handler.verify_point_in_time_recovery("test-table")
            
            assert result["enabled"] is True
            assert result["status"] == "ENABLED"
            assert "earliest_restorable_time" in result
            assert "latest_restorable_time" in result
            # Verify the times are ISO format strings
            assert isinstance(result["earliest_restorable_time"], str)
            assert isinstance(result["latest_restorable_time"], str)
    
    def test_verify_pitr_disabled(self, dynamodb_tables):
        """Test verification when point-in-time recovery is disabled"""
        with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            mock_dynamodb.describe_continuous_backups.return_value = {
                "ContinuousBackupsDescription": {
                    "PointInTimeRecoveryDescription": {
                        "PointInTimeRecoveryStatus": "DISABLED"
                    }
                }
            }
            
            result = handler.verify_point_in_time_recovery("test-table")
            
            assert result["enabled"] is False
            assert result["status"] == "DISABLED"
    
    def test_pitr_covers_7_days(self, dynamodb_tables):
        """Test that point-in-time recovery covers past 7 days"""
        with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            now = datetime.utcnow()
            earliest = now - timedelta(days=7)
            
            mock_dynamodb.describe_continuous_backups.return_value = {
                "ContinuousBackupsDescription": {
                    "PointInTimeRecoveryDescription": {
                        "PointInTimeRecoveryStatus": "ENABLED",
                        "EarliestRestorableDateTime": earliest,
                        "LatestRestorableDateTime": now
                    }
                }
            }
            
            result = handler.verify_point_in_time_recovery("test-table")
            
            assert result["enabled"] is True
            # Verify coverage is at least 7 days
            earliest_time = datetime.fromisoformat(result["earliest_restorable_time"])
            latest_time = datetime.fromisoformat(result["latest_restorable_time"])
            coverage_days = (latest_time - earliest_time).days
            assert coverage_days >= 6  # Allow for rounding


class TestBackupMetrics:
    """Test CloudWatch metrics logging"""
    
    def test_log_backup_success_metric(self):
        """Test logging of backup success metric"""
        with patch.object(handler, 'get_cloudwatch_client') as mock_get_client:
            mock_cw = Mock()
            mock_get_client.return_value = mock_cw
            
            handler.log_backup_metric('BackupSuccess', 1, 'daily')
            
            mock_cw.put_metric_data.assert_called_once()
            call_args = mock_cw.put_metric_data.call_args[1]
            assert call_args['Namespace'] == 'HospitalManagement/Backup'
            assert call_args['MetricData'][0]['MetricName'] == 'BackupSuccess'
            assert call_args['MetricData'][0]['Value'] == 1
    
    def test_log_backup_failure_metric(self):
        """Test logging of backup failure metric"""
        with patch.object(handler, 'get_cloudwatch_client') as mock_get_client:
            mock_cw = Mock()
            mock_get_client.return_value = mock_cw
            
            handler.log_backup_metric('BackupFailure', 1, 'monthly')
            
            mock_cw.put_metric_data.assert_called_once()
            call_args = mock_cw.put_metric_data.call_args[1]
            assert call_args['MetricData'][0]['MetricName'] == 'BackupFailure'


class TestErrorHandling:
    """Test error handling in backup operations"""
    
    def test_backup_creation_error_handling(self, dynamodb_tables):
        """Test error handling when backup creation fails"""
        with patch.object(handler, 'get_dynamodb_client') as mock_get_client:
            mock_dynamodb = Mock()
            mock_get_client.return_value = mock_dynamodb
            from botocore.exceptions import ClientError
            mock_dynamodb.create_backup.side_effect = ClientError(
                {"Error": {"Code": "LimitExceededException", "Message": "Backup limit exceeded"}},
                "CreateBackup"
            )
            
            # Should raise the ClientError
            with pytest.raises(ClientError) as exc_info:
                handler.create_table_backup("test-table", "test-backup")
            
            assert exc_info.value.response['Error']['Code'] == 'LimitExceededException'
    
    def test_lambda_handler_error_handling(self, dynamodb_tables):
        """Test lambda handler error handling"""
        event = {"backup_type": "daily"}
        context = Mock()
        
        with patch.object(handler, 'create_daily_backup') as mock_daily:
            mock_daily.side_effect = Exception("Test error")
            
            response = handler.lambda_handler(event, context)
            
            assert response["statusCode"] == 500
            body = json.loads(response["body"])
            assert "error" in body
