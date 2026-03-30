"""Pytest configuration and fixtures"""
import os
import pytest
from moto import mock_dynamodb, mock_s3, mock_cognitoidp
import boto3


@pytest.fixture
def aws_credentials():
    """Mock AWS credentials for moto"""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"


@pytest.fixture
def mock_dynamodb_tables(aws_credentials):
    """Create both main and audit DynamoDB tables in a single mock context"""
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
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
                {"AttributeName": "GSI2PK", "AttributeType": "S"},
                {"AttributeName": "GSI2SK", "AttributeType": "S"},
                {"AttributeName": "GSI3PK", "AttributeType": "S"},
                {"AttributeName": "GSI3SK", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "GSI2",
                    "KeySchema": [
                        {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "GSI3",
                    "KeySchema": [
                        {"AttributeName": "GSI3PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI3SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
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
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
                {"AttributeName": "GSI2PK", "AttributeType": "S"},
                {"AttributeName": "GSI2SK", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "GSI2",
                    "KeySchema": [
                        {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        
        os.environ["TABLE_NAME"] = "test-table"
        os.environ["AUDIT_TABLE_NAME"] = "test-audit-table"
        
        yield {"main_table": main_table, "audit_table": audit_table}


@pytest.fixture
def dynamodb_table(mock_dynamodb_tables):
    """Get main DynamoDB table from combined fixture"""
    return mock_dynamodb_tables["main_table"]


@pytest.fixture
def audit_table(mock_dynamodb_tables):
    """Get audit DynamoDB table from combined fixture"""
    return mock_dynamodb_tables["audit_table"]


@pytest.fixture
def s3_bucket(aws_credentials):
    """Create mock S3 bucket"""
    with mock_s3():
        s3 = boto3.client("s3", region_name="us-east-1")
        bucket_name = "test-bucket"
        s3.create_bucket(Bucket=bucket_name)
        
        os.environ["BUCKET_NAME"] = bucket_name
        yield bucket_name


@pytest.fixture
def cognito_user_pool(aws_credentials):
    """Create mock Cognito user pool"""
    with mock_cognitoidp():
        client = boto3.client("cognito-idp", region_name="us-east-1")
        
        response = client.create_user_pool(
            PoolName="test-pool",
            Policies={
                "PasswordPolicy": {
                    "MinimumLength": 12,
                    "RequireUppercase": True,
                    "RequireLowercase": True,
                    "RequireNumbers": True,
                    "RequireSymbols": True,
                }
            },
        )
        
        user_pool_id = response["UserPool"]["Id"]
        os.environ["USER_POOL_ID"] = user_pool_id
        
        yield user_pool_id


@pytest.fixture
def sample_tenant_id():
    """Sample tenant ID for testing"""
    return "hospital123"


@pytest.fixture
def sample_user_context():
    """Sample user context for testing"""
    import sys
    import os
    
    # Add lambda layers to path
    lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
    if lambda_layers_path not in sys.path:
        sys.path.insert(0, lambda_layers_path)
    
    from utils.jwt_helper import UserContext
    
    return UserContext(
        user_id="user123",
        tenant_id="hospital123",
        role="Administrator",
        email="admin@hospital.com",
        groups=["Administrator"],
        token="mock-token",
    )
