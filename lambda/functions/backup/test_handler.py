"""
Backup Testing and Validation Lambda Function
Performs quarterly backup restoration tests and validates backup integrity
"""
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import boto3
from botocore.exceptions import ClientError

# Environment variables
TABLE_NAME = os.environ.get('TABLE_NAME', 'HospitalManagement-dev')
AUDIT_TABLE_NAME = os.environ.get('AUDIT_TABLE_NAME', 'HospitalManagement-AuditLog-dev')
TEST_TABLE_PREFIX = os.environ.get('TEST_TABLE_PREFIX', 'BackupTest')
LOG_GROUP_NAME = os.environ.get('LOG_GROUP_NAME', '/aws/lambda/backup-test')

# Initialize AWS clients lazily
_dynamodb = None
_s3 = None
_cloudwatch = None

def get_dynamodb_client():
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.client('dynamodb')
    return _dynamodb

def get_s3_client():
    global _s3
    if _s3 is None:
        _s3 = boto3.client('s3')
    return _s3

def get_cloudwatch_client():
    global _cloudwatch
    if _cloudwatch is None:
        _cloudwatch = boto3.client('logs')
    return _cloudwatch

# For backward compatibility
dynamodb = property(lambda self: get_dynamodb_client())
s3 = property(lambda self: get_s3_client())
cloudwatch = property(lambda self: get_cloudwatch_client())


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main handler for backup testing
    Triggered quarterly by EventBridge
    """
    test_id = f"test-{datetime.utcnow().strftime('%Y-%m-%d-%H-%M-%S')}"
    
    try:
        # Get most recent backups
        main_backup = get_latest_backup(TABLE_NAME)
        audit_backup = get_latest_backup(AUDIT_TABLE_NAME)
        
        if not main_backup or not audit_backup:
            raise Exception("No backups found for testing")
        
        # Test main table backup
        main_test_result = test_backup_restoration(
            backup_arn=main_backup['BackupArn'],
            backup_name=main_backup['BackupName'],
            test_id=test_id,
            table_type='main'
        )
        
        # Test audit table backup
        audit_test_result = test_backup_restoration(
            backup_arn=audit_backup['BackupArn'],
            backup_name=audit_backup['BackupName'],
            test_id=test_id,
            table_type='audit'
        )
        
        # Verify backup integrity
        integrity_results = verify_backup_integrity(
            main_test_result['restored_table_name'],
            audit_test_result['restored_table_name']
        )
        
        # Cleanup test tables
        cleanup_test_tables(
            main_test_result['restored_table_name'],
            audit_test_result['restored_table_name']
        )
        
        # Compile test results
        test_results = {
            'test_id': test_id,
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'SUCCESS',
            'main_table_test': main_test_result,
            'audit_table_test': audit_test_result,
            'integrity_check': integrity_results
        }
        
        # Log results to CloudWatch
        log_test_results(test_results)
        
        # Log success metric
        log_metric('BackupTestSuccess', 1)
        
        return {
            'statusCode': 200,
            'body': json.dumps(test_results)
        }
        
    except Exception as e:
        error_message = str(e)
        print(f"Error in backup testing: {error_message}")
        
        # Log failure
        test_results = {
            'test_id': test_id,
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'FAILED',
            'error': error_message
        }
        log_test_results(test_results)
        log_metric('BackupTestFailure', 1)
        
        return {
            'statusCode': 500,
            'body': json.dumps(test_results)
        }


def get_latest_backup(table_name: str) -> Optional[Dict[str, Any]]:
    """
    Get the most recent backup for a table
    
    Args:
        table_name: Name of the DynamoDB table
        
    Returns:
        Backup details or None if no backups found
    """
    try:
        dynamodb_client = get_dynamodb_client()
        response = dynamodb_client.list_backups(
            TableName=table_name,
            Limit=50
        )
        
        backups = response.get('BackupSummaries', [])
        
        if not backups:
            return None
        
        # Sort by creation time and get the most recent
        backups.sort(key=lambda x: x['BackupCreationDateTime'], reverse=True)
        
        return backups[0]
        
    except ClientError as e:
        print(f"Error listing backups for {table_name}: {str(e)}")
        return None


def test_backup_restoration(backup_arn: str, backup_name: str, 
                           test_id: str, table_type: str) -> Dict[str, Any]:
    """
    Test restoring a backup to a temporary table
    
    Args:
        backup_arn: ARN of the backup to restore
        backup_name: Name of the backup
        test_id: Unique test identifier
        table_type: Type of table (main or audit)
        
    Returns:
        Test results including restored table name and metrics
    """
    restored_table_name = f"{TEST_TABLE_PREFIX}-{table_type}-{test_id}"
    start_time = datetime.utcnow()
    
    try:
        dynamodb_client = get_dynamodb_client()
        # Restore backup to temporary table
        response = dynamodb_client.restore_table_from_backup(
            TargetTableName=restored_table_name,
            BackupArn=backup_arn
        )
        
        # Wait for table to become active
        waiter = dynamodb_client.get_waiter('table_exists')
        waiter.wait(
            TableName=restored_table_name,
            WaiterConfig={'Delay': 20, 'MaxAttempts': 30}
        )
        
        # Get table description
        table_info = dynamodb_client.describe_table(TableName=restored_table_name)
        table_status = table_info['Table']['TableStatus']
        item_count = table_info['Table'].get('ItemCount', 0)
        table_size = table_info['Table'].get('TableSizeBytes', 0)
        
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        return {
            'backup_name': backup_name,
            'backup_arn': backup_arn,
            'restored_table_name': restored_table_name,
            'table_status': table_status,
            'item_count': item_count,
            'table_size_bytes': table_size,
            'restoration_duration_seconds': duration,
            'success': True
        }
        
    except ClientError as e:
        print(f"Error restoring backup {backup_name}: {str(e)}")
        return {
            'backup_name': backup_name,
            'backup_arn': backup_arn,
            'restored_table_name': restored_table_name,
            'success': False,
            'error': str(e)
        }


def verify_backup_integrity(main_table_name: str, audit_table_name: str) -> Dict[str, Any]:
    """
    Verify the integrity and completeness of restored backups
    
    Args:
        main_table_name: Name of restored main table
        audit_table_name: Name of restored audit table
        
    Returns:
        Integrity check results
    """
    results = {
        'main_table': {},
        'audit_table': {},
        'overall_status': 'PASSED'
    }
    
    try:
        # Check main table
        main_checks = perform_table_checks(main_table_name)
        results['main_table'] = main_checks
        
        # Check audit table
        audit_checks = perform_table_checks(audit_table_name)
        results['audit_table'] = audit_checks
        
        # Determine overall status
        if not main_checks['passed'] or not audit_checks['passed']:
            results['overall_status'] = 'FAILED'
        
        return results
        
    except Exception as e:
        print(f"Error verifying backup integrity: {str(e)}")
        results['overall_status'] = 'ERROR'
        results['error'] = str(e)
        return results


def perform_table_checks(table_name: str) -> Dict[str, Any]:
    """
    Perform integrity checks on a restored table
    
    Args:
        table_name: Name of the table to check
        
    Returns:
        Check results
    """
    checks = {
        'table_accessible': False,
        'has_items': False,
        'schema_valid': False,
        'passed': False
    }
    
    try:
        dynamodb_client = get_dynamodb_client()
        # Check if table is accessible
        table_info = dynamodb_client.describe_table(TableName=table_name)
        checks['table_accessible'] = True
        
        # Check if table has items
        item_count = table_info['Table'].get('ItemCount', 0)
        checks['has_items'] = item_count > 0
        checks['item_count'] = item_count
        
        # Verify schema (PK and SK exist)
        key_schema = table_info['Table']['KeySchema']
        has_pk = any(key['AttributeName'] == 'PK' and key['KeyType'] == 'HASH' for key in key_schema)
        has_sk = any(key['AttributeName'] == 'SK' and key['KeyType'] == 'RANGE' for key in key_schema)
        checks['schema_valid'] = has_pk and has_sk
        
        # Sample a few items to verify data integrity
        scan_response = dynamodb_client.scan(
            TableName=table_name,
            Limit=10
        )
        sample_items = scan_response.get('Items', [])
        checks['sample_items_retrieved'] = len(sample_items)
        
        # All checks passed
        checks['passed'] = (
            checks['table_accessible'] and 
            checks['schema_valid'] and 
            checks['sample_items_retrieved'] > 0
        )
        
        return checks
        
    except ClientError as e:
        print(f"Error checking table {table_name}: {str(e)}")
        checks['error'] = str(e)
        return checks


def cleanup_test_tables(main_table_name: str, audit_table_name: str) -> None:
    """
    Delete temporary test tables after testing
    
    Args:
        main_table_name: Name of main test table
        audit_table_name: Name of audit test table
    """
    dynamodb_client = get_dynamodb_client()
    for table_name in [main_table_name, audit_table_name]:
        try:
            dynamodb_client.delete_table(TableName=table_name)
            print(f"Deleted test table: {table_name}")
        except ClientError as e:
            print(f"Error deleting test table {table_name}: {str(e)}")


def log_test_results(results: Dict[str, Any]) -> None:
    """
    Log test results to CloudWatch Logs
    
    Args:
        results: Test results dictionary
    """
    try:
        cloudwatch_client = get_cloudwatch_client()
        log_stream_name = f"backup-test-{datetime.utcnow().strftime('%Y-%m-%d')}"
        
        # Create log stream if it doesn't exist
        try:
            cloudwatch_client.create_log_stream(
                logGroupName=LOG_GROUP_NAME,
                logStreamName=log_stream_name
            )
        except cloudwatch_client.exceptions.ResourceAlreadyExistsException:
            pass
        
        # Put log events
        cloudwatch_client.put_log_events(
            logGroupName=LOG_GROUP_NAME,
            logStreamName=log_stream_name,
            logEvents=[
                {
                    'timestamp': int(datetime.utcnow().timestamp() * 1000),
                    'message': json.dumps(results, indent=2)
                }
            ]
        )
        
        print(f"Logged test results to CloudWatch: {LOG_GROUP_NAME}/{log_stream_name}")
        
    except Exception as e:
        print(f"Error logging test results to CloudWatch: {str(e)}")


def log_metric(metric_name: str, value: float) -> None:
    """
    Log metrics to CloudWatch
    
    Args:
        metric_name: Name of the metric
        value: Metric value
    """
    try:
        cloudwatch_metrics = boto3.client('cloudwatch')
        cloudwatch_metrics.put_metric_data(
            Namespace='HospitalManagement/BackupTest',
            MetricData=[
                {
                    'MetricName': metric_name,
                    'Value': value,
                    'Unit': 'Count',
                    'Timestamp': datetime.utcnow()
                }
            ]
        )
    except Exception as e:
        print(f"Error logging metric {metric_name}: {str(e)}")
