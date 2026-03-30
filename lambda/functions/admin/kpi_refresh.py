"""Scheduled Lambda function for KPI refresh"""
import os
import json
import boto3
from datetime import datetime
from typing import Dict, Any
from utils.dynamodb_helper import DynamoDBHelper

# Initialize AWS clients
TABLE_NAME = os.environ.get("TABLE_NAME")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Scheduled handler to refresh KPIs for all tenants
    Triggered by EventBridge every 5 minutes
    """
    
    print(f"Starting KPI refresh at {datetime.utcnow().isoformat()}")
    
    try:
        # Get all active tenants
        # For now, we'll scan for unique tenant_ids
        # In production, you'd maintain a separate tenant registry
        tenants = get_active_tenants()
        
        print(f"Found {len(tenants)} active tenants")
        
        # Refresh KPIs for each tenant
        for tenant_id in tenants:
            try:
                refresh_tenant_kpis(tenant_id)
                print(f"Refreshed KPIs for tenant: {tenant_id}")
            except Exception as e:
                print(f"Failed to refresh KPIs for tenant {tenant_id}: {str(e)}")
                # Continue with other tenants
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "KPI refresh completed",
                "tenants_processed": len(tenants),
            })
        }
        
    except Exception as e:
        print(f"KPI refresh error: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({
                "message": "KPI refresh failed",
                "error": str(e),
            })
        }


def get_active_tenants() -> list:
    """
    Get list of active tenant IDs
    In production, this would query a tenant registry table
    For now, we'll use a simple approach
    """
    # This is a placeholder - in production you'd have a tenant registry
    # For now, return empty list and tenants will be added as they're created
    # The KPI endpoint will calculate on-demand for each tenant
    return []


def refresh_tenant_kpis(tenant_id: str):
    """Refresh KPIs for a specific tenant"""
    
    # Import the calculation functions from handler at runtime to avoid circular imports
    try:
        from handler import calculate_kpis, cache_kpis
        
        # Calculate fresh KPIs
        kpis = calculate_kpis(tenant_id)
        
        # Cache the results
        cache_kpis(tenant_id, kpis)
    except ImportError as e:
        print(f"Warning: Could not import from handler: {str(e)}")
        print("KPI refresh will be handled by on-demand calculation in the API endpoint")
