"""
Backup Automation Lambda Function
Handles DynamoDB backups, S3 cross-region replication, and point-in-time recovery
"""
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List
import boto3
from botocore.exceptions import ClientError

# Environment variables
TABLE_NAME = os.environ.get('TABLE_NAME', 'HospitalManagement-dev')
AUDIT_TABLE_NAME = os.environ.get('AUDIT_TABLE_NAME', 'HospitalManagement-AuditLog-dev')
BACKUP_RETENTION_DAYS = int(os.environ.get('BACKUP_RETENTION_DAYS', '30'))
MONTHLY_BACKUP_RETENTION_DAYS = int(os.environ.get('MONTHLY_BACKUP_RETENTION_DAYS', '365'))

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
        _cloudwatch = boto3.client('cloudwatch')
    return _cloudwatch

# For backward compatibility
dynamodb = property(lambda self: get_dynamodb_client())
s3 = property(lambda self: get_s3_client())
cloudwatch = property(lambda self: get_cloudwatch_client())


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main handler for backup automation
    Triggered by EventBridge on schedule
    """
    try:
        backup_type = event.get('backup_type', 'daily')
        
        if backup_type == 'daily':
            result = create_daily_backup()
        elif backup_type == 'monthly':
            result = create_monthly_backup()
        elif backup_type == 'cleanup':
            result = cleanup_old_backups()
        else:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': f'Invalid backup type: {backup_type}'})
            }
        
        # Log success metric to CloudWatch
        log_backup_metric('BackupSuccess', 1, backup_type)
        
        return {
            'statusCode': 200,
            'body': json.dumps(result)
        }
        
    except Exception as e:
        print(f"Error in backup automation: {str(e)}")
        log_backup_metric('BackupFailure', 1, event.get('backup_type', 'unknown'))
        
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def create_daily_backup() -> Dict[str, Any]:
    """
    Create daily DynamoDB backups
    Retention: 30 days
    """
    timestamp = datetime.utcnow().strftime('%Y-%m-%d-%H-%M-%S')
    
    # Backup main table
    main_backup_arn = create_table_backup(
        table_name=TABLE_NAME,
        backup_name=f"{TABLE_NAME}-daily-{timestamp}"
    )
    
    # Backup audit table
    audit_backup_arn = create_table_backup(
        table_name=AUDIT_TABLE_NAME,
        backup_name=f"{AUDIT_TABLE_NAME}-daily-{timestamp}"
    )
    
    # Verify point-in-time recovery is enabled
    pitr_status = verify_point_in_time_recovery(TABLE_NAME)
    audit_pitr_status = verify_point_in_time_recovery(AUDIT_TABLE_NAME)
    
    return {
        'backup_type': 'daily',
        'timestamp': timestamp,
        'main_table_backup': main_backup_arn,
        'audit_table_backup': audit_backup_arn,
        'point_in_time_recovery': {
            'main_table': pitr_status,
            'audit_table': audit_pitr_status
        },
        'retention_days': BACKUP_RETENTION_DAYS
    }


def create_monthly_backup() -> Dict[str, Any]:
    """
    Create monthly DynamoDB backups
    Retention: 1 year (365 days)
    """
    timestamp = datetime.utcnow().strftime('%Y-%m')
    
    # Backup main table
    main_backup_arn = create_table_backup(
        table_name=TABLE_NAME,
        backup_name=f"{TABLE_NAME}-monthly-{timestamp}"
    )
    
    # Backup audit table
    audit_backup_arn = create_table_backup(
        table_name=AUDIT_TABLE_NAME,
        backup_name=f"{AUDIT_TABLE_NAME}-monthly-{timestamp}"
    )
    
    return {
        'backup_type': 'monthly',
        'timestamp': timestamp,
        'main_table_backup': main_backup_arn,
        'audit_table_backup': audit_backup_arn,
        'retention_days': MONTHLY_BACKUP_RETENTION_DAYS
    }


def create_table_backup(table_name: str, backup_name: str) -> str:
    """
    Create a backup for a specific DynamoDB table
    
    Args:
        table_name: Name of the DynamoDB table
        backup_name: Name for the backup
        
    Returns:
        Backup ARN
    """
    try:
        dynamodb_client = get_dynamodb_client()
        response = dynamodb_client.create_backup(
            TableName=table_name,
            BackupName=backup_name
        )
        
        backup_arn = response['BackupDetails']['BackupArn']
        print(f"Created backup {backup_name} for table {table_name}: {backup_arn}")
        
        return backup_arn
        
    except ClientError as e:
        print(f"Error creating backup for {table_name}: {str(e)}")
        raise


def verify_point_in_time_recovery(table_name: str) -> Dict[str, Any]:
    """
    Verify that point-in-time recovery is enabled for a table
    
    Args:
        table_name: Name of the DynamoDB table
        
    Returns:
        PITR status information
    """
    try:
        dynamodb_client = get_dynamodb_client()
        response = dynamodb_client.describe_continuous_backups(
            TableName=table_name
        )
        
        pitr_description = response['ContinuousBackupsDescription']
        pitr_status = pitr_description['PointInTimeRecoveryDescription']['PointInTimeRecoveryStatus']
        
        result = {
            'enabled': pitr_status == 'ENABLED',
            'status': pitr_status
        }
        
        if pitr_status == 'ENABLED':
            earliest_time = pitr_description['PointInTimeRecoveryDescription'].get('EarliestRestorableDateTime')
            latest_time = pitr_description['PointInTimeRecoveryDescription'].get('LatestRestorableDateTime')
            
            result['earliest_restorable_time'] = earliest_time.isoformat() if earliest_time else None
            result['latest_restorable_time'] = latest_time.isoformat() if latest_time else None
        
        return result
        
    except ClientError as e:
        print(f"Error checking PITR for {table_name}: {str(e)}")
        return {'enabled': False, 'error': str(e)}


def cleanup_old_backups() -> Dict[str, Any]:
    """
    Clean up old backups based on retention policies
    - Daily backups: 30 days
    - Monthly backups: 365 days
    """
    deleted_backups = []
    
    try:
        # List all backups for main table
        main_table_backups = list_table_backups(TABLE_NAME)
        deleted_backups.extend(delete_expired_backups(main_table_backups))
        
        # List all backups for audit table
        audit_table_backups = list_table_backups(AUDIT_TABLE_NAME)
        deleted_backups.extend(delete_expired_backups(audit_table_backups))
        
        return {
            'deleted_count': len(deleted_backups),
            'deleted_backups': deleted_backups
        }
        
    except Exception as e:
        print(f"Error cleaning up backups: {str(e)}")
        raise


def list_table_backups(table_name: str) -> List[Dict[str, Any]]:
    """
    List all backups for a specific table
    
    Args:
        table_name: Name of the DynamoDB table
        
    Returns:
        List of backup details
    """
    backups = []
    
    try:
        dynamodb_client = get_dynamodb_client()
        paginator = dynamodb_client.get_paginator('list_backups')
        page_iterator = paginator.paginate(TableName=table_name)
        
        for page in page_iterator:
            backups.extend(page.get('BackupSummaries', []))
        
        return backups
        
    except ClientError as e:
        print(f"Error listing backups for {table_name}: {str(e)}")
        return []


def delete_expired_backups(backups: List[Dict[str, Any]]) -> List[str]:
    """
    Delete backups that have exceeded their retention period
    
    Args:
        backups: List of backup summaries
        
    Returns:
        List of deleted backup ARNs
    """
    deleted = []
    now = datetime.utcnow()
    dynamodb_client = get_dynamodb_client()
    
    for backup in backups:
        backup_name = backup['BackupName']
        backup_arn = backup['BackupArn']
        creation_time = backup['BackupCreationDateTime']
        
        # Determine retention period based on backup type
        if '-monthly-' in backup_name:
            retention_days = MONTHLY_BACKUP_RETENTION_DAYS
        elif '-daily-' in backup_name:
            retention_days = BACKUP_RETENTION_DAYS
        else:
            # Unknown backup type, skip
            continue
        
        # Calculate age
        age_days = (now - creation_time.replace(tzinfo=None)).days
        
        # Delete if expired
        if age_days > retention_days:
            try:
                dynamodb_client.delete_backup(BackupArn=backup_arn)
                print(f"Deleted expired backup: {backup_name} (age: {age_days} days)")
                deleted.append(backup_arn)
            except ClientError as e:
                print(f"Error deleting backup {backup_name}: {str(e)}")
    
    return deleted


def log_backup_metric(metric_name: str, value: float, backup_type: str) -> None:
    """
    Log backup metrics to CloudWatch
    
    Args:
        metric_name: Name of the metric
        value: Metric value
        backup_type: Type of backup (daily, monthly, cleanup)
    """
    try:
        cloudwatch_client = get_cloudwatch_client()
        cloudwatch_client.put_metric_data(
            Namespace='HospitalManagement/Backup',
            MetricData=[
                {
                    'MetricName': metric_name,
                    'Value': value,
                    'Unit': 'Count',
                    'Timestamp': datetime.utcnow(),
                    'Dimensions': [
                        {
                            'Name': 'BackupType',
                            'Value': backup_type
                        }
                    ]
                }
            ]
        )
    except Exception as e:
        print(f"Error logging metric {metric_name}: {str(e)}")


def enable_cross_region_replication(source_bucket: str, destination_bucket: str, 
                                    destination_region: str) -> Dict[str, Any]:
    """
    Enable S3 cross-region replication
    Note: This is typically configured via CDK/CloudFormation, but can be verified here
    
    Args:
        source_bucket: Source S3 bucket name
        destination_bucket: Destination S3 bucket name
        destination_region: AWS region for destination bucket
        
    Returns:
        Replication configuration status
    """
    try:
        s3_client = get_s3_client()
        response = s3_client.get_bucket_replication(Bucket=source_bucket)
        
        return {
            'enabled': True,
            'rules': response.get('ReplicationConfiguration', {}).get('Rules', [])
        }
        
    except ClientError as e:
        if e.response['Error']['Code'] == 'ReplicationConfigurationNotFoundError':
            return {'enabled': False, 'message': 'Replication not configured'}
        else:
            print(f"Error checking replication for {source_bucket}: {str(e)}")
            return {'enabled': False, 'error': str(e)}
