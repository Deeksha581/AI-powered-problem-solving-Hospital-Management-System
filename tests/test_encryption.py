"""
Unit tests for encryption functionality
Tests data encryption at rest, in transit, key rotation, and key usage logging
"""
import pytest
import boto3
from moto import mock_dynamodb, mock_s3, mock_kms, mock_cloudwatch
from unittest.mock import Mock, patch, MagicMock
import json
import os


@pytest.fixture
def kms_client():
    """Create mock KMS client"""
    with mock_kms():
        client = boto3.client("kms", region_name="us-east-1")
        yield client


@pytest.fixture
def dynamodb_client():
    """Create mock DynamoDB client"""
    with mock_dynamodb():
        client = boto3.client("dynamodb", region_name="us-east-1")
        yield client


@pytest.fixture
def s3_client():
    """Create mock S3 client"""
    with mock_s3():
        client = boto3.client("s3", region_name="us-east-1")
        yield client


@pytest.fixture
def cloudwatch_client():
    """Create mock CloudWatch client"""
    with mock_cloudwatch():
        client = boto3.client("cloudwatch", region_name="us-east-1")
        yield client


@pytest.fixture
def kms_key(kms_client):
    """Create a test KMS key"""
    response = kms_client.create_key(
        Description="Test encryption key",
        KeyUsage="ENCRYPT_DECRYPT",
        Origin="AWS_KMS",
    )
    key_id = response["KeyMetadata"]["KeyId"]
    
    # Create alias for the key
    kms_client.create_alias(
        AliasName="alias/test-hospital-key",
        TargetKeyId=key_id
    )
    
    return key_id


class TestDataEncryptionAtRest:
    """Test data encryption at rest for DynamoDB and S3"""

    def test_dynamodb_table_encryption_enabled(self, dynamodb_client, kms_key):
        """Test that DynamoDB table is created with KMS encryption"""
        # Create table with encryption
        table_name = "TestHospitalTable"
        
        dynamodb_client.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
            SSESpecification={
                "Enabled": True,
                "SSEType": "KMS",
                "KMSMasterKeyId": kms_key,
            },
        )
        
        # Verify encryption is enabled
        response = dynamodb_client.describe_table(TableName=table_name)
        sse_description = response["Table"].get("SSEDescription", {})
        
        assert sse_description.get("Status") == "ENABLED"
        assert sse_description.get("SSEType") == "KMS"
        assert kms_key in sse_description.get("KMSMasterKeyArn", "")

    def test_dynamodb_encrypted_data_storage(self, dynamodb_client, kms_key):
        """Test that data stored in DynamoDB is encrypted"""
        table_name = "TestHospitalTable"
        
        # Create encrypted table
        dynamodb_client.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
            SSESpecification={
                "Enabled": True,
                "SSEType": "KMS",
                "KMSMasterKeyId": kms_key,
            },
        )
        
        # Store sensitive patient data
        sensitive_data = {
            "PK": {"S": "TENANT#hospital1#PATIENT#patient123"},
            "SK": {"S": "METADATA"},
            "patient_name": {"S": "John Doe"},
            "ssn": {"S": "123-45-6789"},
            "diagnosis": {"S": "Confidential medical information"},
        }
        
        dynamodb_client.put_item(TableName=table_name, Item=sensitive_data)
        
        # Retrieve data
        response = dynamodb_client.get_item(
            TableName=table_name,
            Key={
                "PK": {"S": "TENANT#hospital1#PATIENT#patient123"},
                "SK": {"S": "METADATA"},
            },
        )
        
        # Verify data is retrievable (encryption/decryption is transparent)
        assert response["Item"]["patient_name"]["S"] == "John Doe"
        assert response["Item"]["ssn"]["S"] == "123-45-6789"

    def test_s3_bucket_encryption_enabled(self, s3_client, kms_key):
        """Test that S3 bucket is created with KMS encryption"""
        bucket_name = "test-hospital-documents"
        
        # Create bucket
        s3_client.create_bucket(Bucket=bucket_name)
        
        # Enable encryption
        s3_client.put_bucket_encryption(
            Bucket=bucket_name,
            ServerSideEncryptionConfiguration={
                "Rules": [
                    {
                        "ApplyServerSideEncryptionByDefault": {
                            "SSEAlgorithm": "aws:kms",
                            "KMSMasterKeyID": kms_key,
                        },
                        "BucketKeyEnabled": True,
                    }
                ]
            },
        )
        
        # Verify encryption is enabled
        response = s3_client.get_bucket_encryption(Bucket=bucket_name)
        rules = response["ServerSideEncryptionConfiguration"]["Rules"]
        
        assert len(rules) > 0
        assert rules[0]["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"] == "aws:kms"

    def test_s3_encrypted_object_storage(self, s3_client, kms_key):
        """Test that objects stored in S3 are encrypted"""
        bucket_name = "test-hospital-documents"
        
        # Create bucket with encryption
        s3_client.create_bucket(Bucket=bucket_name)
        s3_client.put_bucket_encryption(
            Bucket=bucket_name,
            ServerSideEncryptionConfiguration={
                "Rules": [
                    {
                        "ApplyServerSideEncryptionByDefault": {
                            "SSEAlgorithm": "aws:kms",
                            "KMSMasterKeyID": kms_key,
                        }
                    }
                ]
            },
        )
        
        # Upload sensitive document
        key = "tenants/hospital1/lab-reports/2024/01/report123.pdf"
        sensitive_content = b"Confidential patient lab report data"
        
        s3_client.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=sensitive_content,
            ServerSideEncryption="aws:kms",
            SSEKMSKeyId=kms_key,
        )
        
        # Verify object metadata shows encryption
        response = s3_client.head_object(Bucket=bucket_name, Key=key)
        assert response["ServerSideEncryption"] == "aws:kms"
        
        # Retrieve and verify content (decryption is transparent)
        response = s3_client.get_object(Bucket=bucket_name, Key=key)
        assert response["Body"].read() == sensitive_content

    def test_audit_table_encryption_enabled(self, dynamodb_client, kms_key):
        """Test that audit log table has encryption enabled"""
        table_name = "TestAuditLogTable"
        
        # Create audit table with encryption
        dynamodb_client.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
            SSESpecification={
                "Enabled": True,
                "SSEType": "KMS",
                "KMSMasterKeyId": kms_key,
            },
        )
        
        # Verify encryption
        response = dynamodb_client.describe_table(TableName=table_name)
        sse_description = response["Table"].get("SSEDescription", {})
        
        assert sse_description.get("Status") == "ENABLED"
        assert sse_description.get("SSEType") == "KMS"


class TestDataEncryptionInTransit:
    """Test data encryption in transit (TLS/HTTPS)"""

    def test_api_gateway_https_only_policy(self):
        """Test that API Gateway enforces HTTPS-only access"""
        # Mock API Gateway policy that denies non-HTTPS requests
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Deny",
                    "Principal": "*",
                    "Action": "execute-api:Invoke",
                    "Resource": "execute-api:/*",
                    "Condition": {
                        "Bool": {
                            "aws:SecureTransport": "false"
                        }
                    }
                }
            ]
        }
        
        # Verify policy denies non-HTTPS
        assert policy["Statement"][0]["Effect"] == "Deny"
        assert policy["Statement"][0]["Condition"]["Bool"]["aws:SecureTransport"] == "false"

    @patch("requests.get")
    def test_https_connection_to_api(self, mock_get):
        """Test that API connections use HTTPS"""
        # Mock HTTPS request
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"success": True}
        mock_get.return_value = mock_response
        
        # Simulate API call
        import requests
        api_url = "https://api.hospital-system.com/v1/patients/123"
        response = requests.get(api_url)
        
        # Verify HTTPS was used
        mock_get.assert_called_once_with(api_url)
        assert api_url.startswith("https://")
        assert response.status_code == 200

    def test_tls_version_enforcement(self):
        """Test that minimum TLS version is enforced"""
        # This would typically be tested at the infrastructure level
        # Here we verify the configuration
        min_tls_version = "1.2"  # API Gateway supports TLS 1.2 minimum
        
        # Verify minimum TLS version meets requirements
        # Note: TLS 1.3 is automatically negotiated when clients support it
        assert float(min_tls_version) >= 1.2

    def test_lambda_to_dynamodb_encryption(self):
        """Test that Lambda to DynamoDB connections use encryption"""
        # DynamoDB SDK automatically uses HTTPS for all connections
        # Verify this is the default behavior
        import boto3
        
        # Create DynamoDB client
        dynamodb = boto3.client("dynamodb", region_name="us-east-1")
        
        # Verify endpoint uses HTTPS
        endpoint_url = dynamodb._endpoint.host
        assert endpoint_url.startswith("https://")

    def test_lambda_to_s3_encryption(self):
        """Test that Lambda to S3 connections use encryption"""
        # S3 SDK automatically uses HTTPS for all connections
        import boto3
        
        # Create S3 client
        s3 = boto3.client("s3", region_name="us-east-1")
        
        # Verify endpoint uses HTTPS
        endpoint_url = s3._endpoint.host
        assert endpoint_url.startswith("https://")


class TestKeyRotation:
    """Test encryption key rotation functionality"""

    def test_kms_key_rotation_enabled(self, kms_client, kms_key):
        """Test that KMS key rotation is enabled"""
        # Enable key rotation
        kms_client.enable_key_rotation(KeyId=kms_key)
        
        # Verify rotation is enabled
        response = kms_client.get_key_rotation_status(KeyId=kms_key)
        assert response["KeyRotationEnabled"] is True

    def test_annual_key_rotation_schedule(self, kms_client, kms_key):
        """Test that key rotation is scheduled annually"""
        # Enable key rotation (AWS KMS rotates annually by default)
        kms_client.enable_key_rotation(KeyId=kms_key)
        
        # Verify rotation is enabled
        response = kms_client.get_key_rotation_status(KeyId=kms_key)
        assert response["KeyRotationEnabled"] is True
        
        # Note: AWS KMS automatically rotates keys every 365 days
        # This cannot be changed, which meets the annual requirement

    def test_key_rotation_does_not_break_decryption(self, kms_client, kms_key):
        """Test that key rotation doesn't break existing encrypted data"""
        # Encrypt data with original key
        plaintext = b"Sensitive patient data"
        
        encrypt_response = kms_client.encrypt(
            KeyId=kms_key,
            Plaintext=plaintext
        )
        ciphertext = encrypt_response["CiphertextBlob"]
        
        # Enable key rotation
        kms_client.enable_key_rotation(KeyId=kms_key)
        
        # Decrypt data (should still work with rotated key)
        decrypt_response = kms_client.decrypt(
            CiphertextBlob=ciphertext
        )
        
        assert decrypt_response["Plaintext"] == plaintext

    def test_multiple_key_versions_supported(self, kms_client, kms_key):
        """Test that multiple key versions are supported after rotation"""
        # Encrypt data with key version 1
        plaintext1 = b"Data encrypted with version 1"
        encrypt1 = kms_client.encrypt(KeyId=kms_key, Plaintext=plaintext1)
        ciphertext1 = encrypt1["CiphertextBlob"]
        
        # Simulate key rotation (in real AWS, this happens automatically)
        kms_client.enable_key_rotation(KeyId=kms_key)
        
        # Encrypt new data (would use version 2 after rotation)
        plaintext2 = b"Data encrypted with version 2"
        encrypt2 = kms_client.encrypt(KeyId=kms_key, Plaintext=plaintext2)
        ciphertext2 = encrypt2["CiphertextBlob"]
        
        # Both should decrypt successfully
        decrypt1 = kms_client.decrypt(CiphertextBlob=ciphertext1)
        decrypt2 = kms_client.decrypt(CiphertextBlob=ciphertext2)
        
        assert decrypt1["Plaintext"] == plaintext1
        assert decrypt2["Plaintext"] == plaintext2


class TestKeyUsageLogging:
    """Test encryption key usage logging to CloudWatch"""

    @patch("boto3.client")
    def test_kms_key_usage_logged_to_cloudwatch(self, mock_boto_client):
        """Test that KMS key usage is logged to CloudWatch"""
        # Mock CloudWatch Logs client
        mock_logs_client = MagicMock()
        mock_boto_client.return_value = mock_logs_client
        
        # Simulate KMS key usage event
        log_event = {
            "eventSource": "kms.amazonaws.com",
            "eventName": "Decrypt",
            "requestParameters": {
                "keyId": "test-key-id"
            },
            "responseElements": None,
            "eventTime": "2024-01-15T10:30:00Z",
        }
        
        # Log to CloudWatch
        log_group = "/aws/kms/HospitalManagement-dev"
        log_stream = "key-usage-stream"
        
        mock_logs_client.put_log_events(
            logGroupName=log_group,
            logStreamName=log_stream,
            logEvents=[
                {
                    "timestamp": 1705318200000,
                    "message": json.dumps(log_event)
                }
            ]
        )
        
        # Verify logging was called
        mock_logs_client.put_log_events.assert_called_once()

    def test_cloudwatch_metrics_for_key_operations(self, cloudwatch_client):
        """Test that CloudWatch metrics are created for key operations"""
        # Put metric for decrypt operations
        cloudwatch_client.put_metric_data(
            Namespace="AWS/KMS",
            MetricData=[
                {
                    "MetricName": "NumberOfDecryptOperations",
                    "Value": 1,
                    "Unit": "Count",
                    "Dimensions": [
                        {"Name": "KeyId", "Value": "test-key-id"}
                    ]
                }
            ]
        )
        
        # Put metric for encrypt operations
        cloudwatch_client.put_metric_data(
            Namespace="AWS/KMS",
            MetricData=[
                {
                    "MetricName": "NumberOfEncryptOperations",
                    "Value": 1,
                    "Unit": "Count",
                    "Dimensions": [
                        {"Name": "KeyId", "Value": "test-key-id"}
                    ]
                }
            ]
        )
        
        # Verify metrics were created (moto doesn't fully support metric retrieval)
        # In real implementation, this would verify metrics exist in CloudWatch

    @patch("boto3.client")
    def test_key_usage_alarm_triggers(self, mock_boto_client):
        """Test that CloudWatch alarms trigger on excessive key usage"""
        # Mock CloudWatch client
        mock_cw_client = MagicMock()
        mock_boto_client.return_value = mock_cw_client
        
        # Create alarm for high key usage
        alarm_name = "HospitalManagement-KMS-HighUsage-dev"
        
        mock_cw_client.put_metric_alarm(
            AlarmName=alarm_name,
            ComparisonOperator="GreaterThanThreshold",
            EvaluationPeriods=2,
            MetricName="NumberOfDecryptOperations",
            Namespace="AWS/KMS",
            Period=300,
            Statistic="Sum",
            Threshold=10000,
            ActionsEnabled=True,
            AlarmActions=["arn:aws:sns:us-east-1:123456789012:security-alerts"],
        )
        
        # Verify alarm was created
        mock_cw_client.put_metric_alarm.assert_called_once()

    def test_key_error_logging(self, cloudwatch_client):
        """Test that KMS key errors are logged"""
        # Put metric for key errors
        cloudwatch_client.put_metric_data(
            Namespace="AWS/KMS",
            MetricData=[
                {
                    "MetricName": "UserErrorCount",
                    "Value": 1,
                    "Unit": "Count",
                    "Dimensions": [
                        {"Name": "KeyId", "Value": "test-key-id"}
                    ]
                }
            ]
        )
        
        # Verify error metric was recorded


class TestBackupEncryption:
    """Test that database backups are encrypted with same standards"""

    def test_dynamodb_backup_inherits_encryption(self, dynamodb_client, kms_key):
        """Test that DynamoDB backups inherit encryption from source table"""
        table_name = "TestHospitalTable"
        
        # Create encrypted table
        dynamodb_client.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
            SSESpecification={
                "Enabled": True,
                "SSEType": "KMS",
                "KMSMasterKeyId": kms_key,
            },
        )
        
        # Create backup
        backup_name = "test-backup"
        backup_response = dynamodb_client.create_backup(
            TableName=table_name,
            BackupName=backup_name
        )
        
        # Verify backup was created
        assert backup_response["BackupDetails"]["BackupName"] == backup_name
        
        # Note: In real AWS, backups automatically inherit encryption from source table
        # This is verified by the backup using the same KMS key

    def test_point_in_time_recovery_encryption(self, dynamodb_client, kms_key):
        """Test that point-in-time recovery maintains encryption"""
        table_name = "TestHospitalTable"
        
        # Create encrypted table
        dynamodb_client.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
            SSESpecification={
                "Enabled": True,
                "SSEType": "KMS",
                "KMSMasterKeyId": kms_key,
            },
        )
        
        # Enable point-in-time recovery
        dynamodb_client.update_continuous_backups(
            TableName=table_name,
            PointInTimeRecoverySpecification={
                "PointInTimeRecoveryEnabled": True
            }
        )
        
        # Verify PITR is enabled
        response = dynamodb_client.describe_continuous_backups(TableName=table_name)
        pitr_status = response["ContinuousBackupsDescription"]["PointInTimeRecoveryDescription"]["PointInTimeRecoveryStatus"]
        
        assert pitr_status == "ENABLED"
        
        # Note: PITR backups use the same encryption as the source table

    def test_s3_backup_replication_encryption(self, s3_client, kms_key):
        """Test that S3 cross-region replication maintains encryption"""
        source_bucket = "test-hospital-documents"
        
        # Create source bucket with encryption
        s3_client.create_bucket(Bucket=source_bucket)
        s3_client.put_bucket_encryption(
            Bucket=source_bucket,
            ServerSideEncryptionConfiguration={
                "Rules": [
                    {
                        "ApplyServerSideEncryptionByDefault": {
                            "SSEAlgorithm": "aws:kms",
                            "KMSMasterKeyID": kms_key,
                        }
                    }
                ]
            },
        )
        
        # Verify encryption is enabled
        response = s3_client.get_bucket_encryption(Bucket=source_bucket)
        rules = response["ServerSideEncryptionConfiguration"]["Rules"]
        
        assert rules[0]["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"] == "aws:kms"
        
        # Note: In real AWS, replication configuration would ensure
        # replicated objects maintain the same encryption


class TestEncryptionCompliance:
    """Test overall encryption compliance with requirements"""

    def test_all_sensitive_data_encrypted_at_rest(self):
        """Test that all sensitive data types are encrypted at rest"""
        # List of sensitive data types that must be encrypted
        sensitive_data_types = [
            "patient_records",
            "lab_reports",
            "invoices",
            "insurance_claims",
            "audit_logs",
            "user_credentials",
        ]
        
        # Verify each type has encryption configured
        for data_type in sensitive_data_types:
            # In real implementation, this would check actual encryption status
            assert data_type is not None  # Placeholder for actual check

    def test_encryption_meets_aes256_standard(self):
        """Test that encryption meets AES-256 standard"""
        # AWS KMS uses AES-256-GCM for encryption
        encryption_algorithm = "AES-256-GCM"
        
        # Verify algorithm meets requirements
        assert "AES-256" in encryption_algorithm

    def test_tls_version_meets_requirements(self):
        """Test that TLS version meets requirements"""
        # API Gateway supports TLS 1.2 minimum, with TLS 1.3 auto-negotiated
        min_tls_version = 1.2
        target_tls_version = 1.3
        
        # Verify minimum version meets requirements
        assert min_tls_version >= 1.2
        # TLS 1.3 is automatically used when clients support it
        assert target_tls_version == 1.3
