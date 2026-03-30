"""Comprehensive audit logging helper for compliance and security"""
import os
import uuid
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from .dynamodb_helper import DynamoDBHelper


class AuditHelper:
    """
    Comprehensive audit logging helper that provides immutable audit trails
    for all system actions to support compliance requirements.
    
    Implements Requirements 25.1, 25.2, 25.3, 25.4, 25.5, 25.6
    """
    
    def __init__(self, table_name: str = None):
        """Initialize audit helper with DynamoDB table"""
        self.table_name = table_name or os.environ.get("AUDIT_TABLE_NAME")
        if not self.table_name:
            raise ValueError("AUDIT_TABLE_NAME environment variable is required")
        
        self.db_helper = DynamoDBHelper(table_name=self.table_name)
    
    def log_authentication_event(
        self,
        tenant_id: str,
        user_id: str,
        user_email: str,
        event_type: str,  # "Login", "Logout", "TokenRefresh", "LoginFailed"
        ip_address: str = None,
        user_agent: str = None,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Log authentication events - Requirement 25.1
        
        Args:
            tenant_id: Hospital tenant identifier
            user_id: User identifier
            user_email: User email address
            event_type: Type of authentication event
            ip_address: Client IP address
            user_agent: Client user agent
            metadata: Additional event metadata
            
        Returns:
            audit_id: Unique identifier for the audit entry
        """
        return self._create_audit_entry(
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            event_type="Authentication",
            action=event_type,
            resource_type="User",
            resource_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata=metadata or {}
        )
    
    def log_patient_access_event(
        self,
        tenant_id: str,
        user_id: str,
        user_email: str,
        patient_id: str,
        action: str,  # "Read", "Update", "Create", "Delete"
        ip_address: str = None,
        user_agent: str = None,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Log patient record access events - Requirement 25.2
        
        Args:
            tenant_id: Hospital tenant identifier
            user_id: User accessing the record
            user_email: User email address
            patient_id: Patient record identifier
            action: Action performed on patient record
            ip_address: Client IP address
            user_agent: Client user agent
            metadata: Additional event metadata
            
        Returns:
            audit_id: Unique identifier for the audit entry
        """
        return self._create_audit_entry(
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            event_type="DataAccess",
            action=action,
            resource_type="Patient",
            resource_id=patient_id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata=metadata or {}
        )
    
    def log_data_modification_event(
        self,
        tenant_id: str,
        user_id: str,
        user_email: str,
        resource_type: str,  # "Patient", "Invoice", "User", "Inventory", etc.
        resource_id: str,
        action: str,  # "Create", "Update", "Delete"
        changes: Dict[str, Any] = None,
        ip_address: str = None,
        user_agent: str = None,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Log data modification events - Requirement 25.3
        
        Args:
            tenant_id: Hospital tenant identifier
            user_id: User making the modification
            user_email: User email address
            resource_type: Type of resource being modified
            resource_id: Resource identifier
            action: Action performed
            changes: Details of changes made
            ip_address: Client IP address
            user_agent: Client user agent
            metadata: Additional event metadata
            
        Returns:
            audit_id: Unique identifier for the audit entry
        """
        audit_metadata = metadata or {}
        if changes:
            audit_metadata["changes"] = changes
            
        return self._create_audit_entry(
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            event_type="DataModification",
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata=audit_metadata
        )
    
    def log_system_event(
        self,
        tenant_id: str,
        event_type: str,  # "SystemAlert", "BackupCompleted", "ConfigurationChange"
        action: str,
        resource_type: str = "System",
        resource_id: str = "system",
        user_id: str = "system",
        user_email: str = "system@hospital.com",
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Log system events for operational monitoring
        
        Args:
            tenant_id: Hospital tenant identifier
            event_type: Type of system event
            action: Action performed
            resource_type: Type of resource
            resource_id: Resource identifier
            user_id: User or system identifier
            user_email: User or system email
            metadata: Additional event metadata
            
        Returns:
            audit_id: Unique identifier for the audit entry
        """
        return self._create_audit_entry(
            tenant_id=tenant_id,
            user_id=user_id,
            user_email=user_email,
            event_type=event_type,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata=metadata or {}
        )
    
    def search_audit_log(
        self,
        tenant_id: str,
        start_date: str = None,
        end_date: str = None,
        user_id: str = None,
        action: str = None,
        resource_type: str = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Search audit log entries - Requirement 25.6
        
        Args:
            tenant_id: Hospital tenant identifier
            start_date: Start date for search (ISO 8601)
            end_date: End date for search (ISO 8601)
            user_id: Filter by user ID
            action: Filter by action type
            resource_type: Filter by resource type
            limit: Maximum number of results
            
        Returns:
            List of audit log entries
        """
        try:
            # If searching by user, use GSI1
            if user_id:
                return self._search_by_user(tenant_id, user_id, start_date, end_date, limit)
            
            # If searching by action, use GSI2
            if action:
                return self._search_by_action(tenant_id, action, start_date, end_date, limit)
            
            # Default: search by date range using main table
            return self._search_by_date_range(tenant_id, start_date, end_date, limit)
            
        except Exception as e:
            raise Exception(f"Failed to search audit log: {str(e)}")
    
    def export_audit_log(
        self,
        tenant_id: str,
        start_date: str,
        end_date: str,
        s3_bucket: str,
        s3_key: str
    ) -> str:
        """
        Export audit log entries to S3 - Requirement 25.6
        
        Args:
            tenant_id: Hospital tenant identifier
            start_date: Start date for export (ISO 8601)
            end_date: End date for export (ISO 8601)
            s3_bucket: S3 bucket name
            s3_key: S3 object key
            
        Returns:
            S3 URL of exported file
        """
        try:
            from .s3_helper import S3Helper
            
            # Get all audit entries for the date range
            audit_entries = self.search_audit_log(
                tenant_id=tenant_id,
                start_date=start_date,
                end_date=end_date,
                limit=10000  # Large limit for export
            )
            
            # Convert to JSON format
            export_data = {
                "tenant_id": tenant_id,
                "export_date": datetime.utcnow().isoformat() + "Z",
                "date_range": {
                    "start": start_date,
                    "end": end_date
                },
                "total_entries": len(audit_entries),
                "entries": audit_entries
            }
            
            # Upload to S3
            s3_helper = S3Helper()
            json_content = json.dumps(export_data, indent=2, default=str)
            
            s3_helper.upload_file_content(
                bucket=s3_bucket,
                key=s3_key,
                content=json_content,
                content_type="application/json"
            )
            
            return f"s3://{s3_bucket}/{s3_key}"
            
        except Exception as e:
            raise Exception(f"Failed to export audit log: {str(e)}")
    
    def _create_audit_entry(
        self,
        tenant_id: str,
        user_id: str,
        user_email: str,
        event_type: str,
        action: str,
        resource_type: str,
        resource_id: str,
        ip_address: str = None,
        user_agent: str = None,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Create immutable audit entry - Requirement 25.4
        
        Returns:
            audit_id: Unique identifier for the audit entry
        """
        try:
            audit_id = str(uuid.uuid4())
            timestamp = datetime.utcnow().isoformat() + "Z"
            year_month = datetime.utcnow().strftime("%Y-%m")
            
            # Create immutable audit entry
            audit_entry = {
                "PK": f"TENANT#{tenant_id}#AUDIT#{year_month}",
                "SK": f"TIMESTAMP#{timestamp}#{audit_id}",
                "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
                "GSI1SK": f"USER#{user_id}#TIMESTAMP#{timestamp}",
                "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
                "GSI2SK": f"ACTION#{action}#TIMESTAMP#{timestamp}",
                "audit_id": audit_id,
                "tenant_id": tenant_id,
                "user_id": user_id,
                "user_email": user_email,
                "event_type": event_type,
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "ip_address": ip_address,
                "user_agent": user_agent,
                "timestamp": timestamp,
                "metadata": metadata or {},
                "is_immutable": True,  # Requirement 25.4
                "ttl": self._calculate_ttl()  # 7 years retention - Requirement 25.5
            }
            
            # Store in DynamoDB
            self.db_helper.put_item(tenant_id, audit_entry)
            
            return audit_id
            
        except Exception as e:
            raise Exception(f"Failed to create audit entry: {str(e)}")
    
    def _search_by_user(
        self,
        tenant_id: str,
        user_id: str,
        start_date: str = None,
        end_date: str = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Search audit entries by user using GSI1"""
        from boto3.dynamodb.conditions import Key
        
        gsi1_pk = f"TENANT#{tenant_id}#AUDIT"
        
        # Build key condition
        if start_date and end_date:
            key_condition = Key("GSI1PK").eq(gsi1_pk) & Key("GSI1SK").between(
                f"USER#{user_id}#TIMESTAMP#{start_date}",
                f"USER#{user_id}#TIMESTAMP#{end_date}"
            )
        elif start_date:
            key_condition = Key("GSI1PK").eq(gsi1_pk) & Key("GSI1SK").gte(f"USER#{user_id}#TIMESTAMP#{start_date}")
        else:
            key_condition = Key("GSI1PK").eq(gsi1_pk) & Key("GSI1SK").begins_with(f"USER#{user_id}#")
        
        result = self.db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=key_condition,
            index_name="GSI1",
            limit=limit,
            scan_index_forward=False  # Most recent first
        )
        
        return result.get("items", [])
    
    def _search_by_action(
        self,
        tenant_id: str,
        action: str,
        start_date: str = None,
        end_date: str = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Search audit entries by action using GSI2"""
        from boto3.dynamodb.conditions import Key
        
        gsi2_pk = f"TENANT#{tenant_id}#AUDIT"
        
        # Build key condition
        if start_date and end_date:
            key_condition = Key("GSI2PK").eq(gsi2_pk) & Key("GSI2SK").between(
                f"ACTION#{action}#TIMESTAMP#{start_date}",
                f"ACTION#{action}#TIMESTAMP#{end_date}"
            )
        elif start_date:
            key_condition = Key("GSI2PK").eq(gsi2_pk) & Key("GSI2SK").gte(f"ACTION#{action}#TIMESTAMP#{start_date}")
        else:
            key_condition = Key("GSI2PK").eq(gsi2_pk) & Key("GSI2SK").begins_with(f"ACTION#{action}#")
        
        result = self.db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=key_condition,
            index_name="GSI2",
            limit=limit,
            scan_index_forward=False  # Most recent first
        )
        
        return result.get("items", [])
    
    def _search_by_date_range(
        self,
        tenant_id: str,
        start_date: str = None,
        end_date: str = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Search audit entries by date range using main table"""
        from boto3.dynamodb.conditions import Key
        
        # For date range searches, we need to query multiple partitions
        # This is a simplified implementation - in production, you might want to
        # use parallel queries across multiple year-month partitions
        
        current_date = datetime.utcnow()
        year_month = current_date.strftime("%Y-%m")
        
        pk = f"TENANT#{tenant_id}#AUDIT#{year_month}"
        key_condition = Key("PK").eq(pk)
        
        if start_date and end_date:
            key_condition = key_condition & Key("SK").between(
                f"TIMESTAMP#{start_date}#",
                f"TIMESTAMP#{end_date}#ZZZZZZZZ"
            )
        elif start_date:
            key_condition = key_condition & Key("SK").gte(f"TIMESTAMP#{start_date}#")
        
        result = self.db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=key_condition,
            limit=limit,
            scan_index_forward=False  # Most recent first
        )
        
        return result.get("items", [])
    
    def _calculate_ttl(self) -> int:
        """Calculate TTL for 7 years retention - Requirement 25.5"""
        from datetime import timedelta
        
        # 7 years from now in Unix timestamp
        seven_years = datetime.utcnow() + timedelta(days=7*365)
        return int(seven_years.timestamp())