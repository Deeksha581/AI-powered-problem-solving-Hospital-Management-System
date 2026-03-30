"""Inventory Service Lambda function handler"""
import os
import json
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any, List
import boto3
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.dynamodb_helper import DynamoDBHelper

# Initialize environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")
EVENT_BUS_NAME = os.environ.get("EVENT_BUS_NAME", "default")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)
audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME)
eventbridge_client = boto3.client("events")


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for inventory service endpoints"""
    
    # Check if this is an EventBridge scheduled event
    if event.get("source") == "aws.events" and event.get("detail-type") == "Scheduled Event":
        return handle_scheduled_expiry_check(event, context)
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/inventory/items" in path:
        if http_method == "GET" and "/history" in path:
            return handle_get_stock_history(event, context)
        elif http_method == "POST" and "/add-stock" in path:
            return handle_record_stock_addition(event, context)
        elif http_method == "POST" and "/consume-stock" in path:
            return handle_record_stock_consumption(event, context)
        elif http_method == "GET":
            return handle_get_stock_levels(event, context)
    elif "/inventory/alerts" in path:
        if http_method == "GET" and "/expiry" in path:
            return handle_get_expiry_alerts(event, context)
        elif http_method == "GET":
            return handle_get_low_stock_alerts(event, context)
    elif "/inventory/purchase-orders" in path:
        if http_method == "GET":
            return handle_get_purchase_orders(event, context)
        elif http_method == "POST":
            return handle_create_purchase_order(event, context)
        elif http_method == "PUT":
            return handle_update_po_status(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Inventory_Manager", "Pharmacy_Staff", "Administrator"])
def handle_get_stock_levels(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle stock levels retrieval with current quantities
    
    Requirements: 8.1
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    category = query_params.get("category")
    
    try:
        # Query inventory items using GSI1
        if category:
            items = db_helper.query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#INVENTORY",
                gsi1sk_begins_with=f"CATEGORY#{category}#",
                scan_index_forward=True,
            )
        else:
            items = db_helper.query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#INVENTORY",
                scan_index_forward=True,
            )
        
        # Format response
        inventory_list = []
        for item in items:
            inventory_data = {
                "item_id": item.get("item_id"),
                "item_name": item.get("item_name"),
                "category": item.get("category"),
                "current_quantity": item.get("current_quantity", 0),
                "unit": item.get("unit"),
                "reorder_level": item.get("reorder_level", 0),
                "unit_price": str(item.get("unit_price", 0)),
                "supplier": item.get("supplier"),
                "is_low_stock": item.get("current_quantity", 0) < item.get("reorder_level", 0),
                "updated_at": item.get("updated_at"),
            }
            inventory_list.append(inventory_data)
        
        return ResponseFormatter.success(
            data={
                "items": inventory_list,
                "count": len(inventory_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Stock levels retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve stock levels",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Pharmacy_Staff", "Administrator"])
@audit_log(action="Add", resource_type="Stock")
def handle_record_stock_addition(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle stock addition with batch tracking
    
    Requirements: 8.2, 8.6
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Extract item_id from path
    path_params = event.get("pathParameters", {})
    item_id = path_params.get("itemId")
    
    if not item_id:
        return ResponseFormatter.validation_error(
            message="item_id is required in path",
            request_id=request_id,
        )
    
    # Validate required fields
    quantity = body.get("quantity")
    batch_number = body.get("batch_number")
    supplier = body.get("supplier")
    
    if not quantity or quantity <= 0:
        return ResponseFormatter.validation_error(
            message="quantity must be a positive number",
            request_id=request_id,
        )
    
    if not batch_number:
        return ResponseFormatter.validation_error(
            message="batch_number is required",
            request_id=request_id,
        )
    
    try:
        # Get inventory item
        item_pk = f"TENANT#{tenant_id}#ITEM#{item_id}"
        item_sk = "METADATA"
        item = db_helper.get_item(tenant_id, item_pk, item_sk)
        
        if not item:
            return ResponseFormatter.not_found(
                message="Inventory item not found",
                request_id=request_id,
            )
        
        # Create stock transaction record
        transaction_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = timestamp[:10]
        
        transaction_item = {
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"TRANSACTION#{timestamp}#{transaction_id}",
            "GSI2PK": f"TENANT#{tenant_id}#STOCK_TRANSACTIONS",
            "GSI2SK": f"DATE#{date_only}",
            "transaction_id": transaction_id,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "transaction_type": "Addition",
            "quantity": quantity,
            "batch_number": batch_number,
            "supplier": supplier or item.get("supplier"),
            "performed_by": user_id,
            "timestamp": timestamp,
            "notes": body.get("notes"),
        }
        
        db_helper.put_item(tenant_id, transaction_item)
        
        # Create or update stock batch record
        expiry_date = body.get("expiry_date")
        received_date = body.get("received_date", timestamp)
        purchase_order_id = body.get("purchase_order_id")
        
        batch_item = {
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"BATCH#{batch_number}",
            "GSI2PK": f"TENANT#{tenant_id}#BATCHES",
            "GSI2SK": f"EXPIRY#{expiry_date}" if expiry_date else f"EXPIRY#9999-12-31",
            "batch_number": batch_number,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "quantity": quantity,
            "expiry_date": expiry_date,
            "received_date": received_date,
            "supplier": supplier or item.get("supplier"),
            "purchase_order_id": purchase_order_id,
        }
        
        db_helper.put_item(tenant_id, batch_item)
        
        # Update inventory item quantity (real-time update within 1 second)
        current_quantity = item.get("current_quantity", 0)
        new_quantity = current_quantity + quantity
        
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=item_pk,
            sk=item_sk,
            update_expression="SET current_quantity = :new_quantity",
            expression_attribute_values={":new_quantity": new_quantity},
        )
        
        # Check if stock is now above reorder level (clear low stock alert)
        reorder_level = item.get("reorder_level", 0)
        was_low_stock = current_quantity < reorder_level
        is_low_stock = new_quantity < reorder_level
        
        if was_low_stock and not is_low_stock:
            # Publish event that stock is now sufficient
            _publish_stock_event(
                tenant_id=tenant_id,
                event_type="stock.sufficient",
                item_id=item_id,
                item_name=item.get("item_name"),
                quantity=new_quantity,
                reorder_level=reorder_level,
            )
        
        response_data = {
            "transaction_id": transaction_id,
            "item_id": item_id,
            "item_name": item.get("item_name"),
            "transaction_type": "Addition",
            "quantity": quantity,
            "batch_number": batch_number,
            "supplier": supplier or item.get("supplier"),
            "previous_quantity": current_quantity,
            "new_quantity": new_quantity,
            "timestamp": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Stock addition error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to record stock addition",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Pharmacy_Staff", "Doctor", "Administrator"])
@audit_log(action="Consume", resource_type="Stock")
def handle_record_stock_consumption(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle stock consumption with department tracking
    
    Requirements: 8.3, 8.4, 8.6, 9.5
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Extract item_id from path
    path_params = event.get("pathParameters", {})
    item_id = path_params.get("itemId")
    
    if not item_id:
        return ResponseFormatter.validation_error(
            message="item_id is required in path",
            request_id=request_id,
        )
    
    # Validate required fields
    quantity = body.get("quantity")
    department = body.get("department")
    
    if not quantity or quantity <= 0:
        return ResponseFormatter.validation_error(
            message="quantity must be a positive number",
            request_id=request_id,
        )
    
    if not department:
        return ResponseFormatter.validation_error(
            message="department is required",
            request_id=request_id,
        )
    
    try:
        # Get inventory item
        item_pk = f"TENANT#{tenant_id}#ITEM#{item_id}"
        item_sk = "METADATA"
        item = db_helper.get_item(tenant_id, item_pk, item_sk)
        
        if not item:
            return ResponseFormatter.not_found(
                message="Inventory item not found",
                request_id=request_id,
            )
        
        # Check if item is a medicine and verify no expired batches
        if item.get("category") == "Medicine":
            expired_batches = _check_expired_batches(tenant_id, item_id)
            if expired_batches:
                return ResponseFormatter.validation_error(
                    message=f"Cannot dispense medicine. Expired batches detected: {', '.join(expired_batches)}. Please remove expired stock first.",
                    request_id=request_id,
                )
        
        # Check if sufficient stock available
        current_quantity = item.get("current_quantity", 0)
        if current_quantity < quantity:
            return ResponseFormatter.validation_error(
                message=f"Insufficient stock. Available: {current_quantity}, Requested: {quantity}",
                request_id=request_id,
            )
        
        # Create stock transaction record
        transaction_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = timestamp[:10]
        
        transaction_item = {
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"TRANSACTION#{timestamp}#{transaction_id}",
            "GSI2PK": f"TENANT#{tenant_id}#STOCK_TRANSACTIONS",
            "GSI2SK": f"DATE#{date_only}",
            "transaction_id": transaction_id,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "transaction_type": "Consumption",
            "quantity": quantity,
            "department": department,
            "batch_number": body.get("batch_number"),
            "performed_by": user_id,
            "timestamp": timestamp,
            "notes": body.get("notes"),
        }
        
        db_helper.put_item(tenant_id, transaction_item)
        
        # Update inventory item quantity (real-time update within 1 second)
        new_quantity = current_quantity - quantity
        
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=item_pk,
            sk=item_sk,
            update_expression="SET current_quantity = :new_quantity",
            expression_attribute_values={":new_quantity": new_quantity},
        )
        
        # Check if stock falls below reorder level (generate low stock alert)
        reorder_level = item.get("reorder_level", 0)
        was_low_stock = current_quantity < reorder_level
        is_low_stock = new_quantity < reorder_level
        
        alert_generated = False
        if not was_low_stock and is_low_stock:
            # Generate low stock alert
            alert_generated = _generate_low_stock_alert(
                tenant_id=tenant_id,
                item_id=item_id,
                item_name=item.get("item_name"),
                current_quantity=new_quantity,
                reorder_level=reorder_level,
                unit=item.get("unit"),
            )
        
        response_data = {
            "transaction_id": transaction_id,
            "item_id": item_id,
            "item_name": item.get("item_name"),
            "transaction_type": "Consumption",
            "quantity": quantity,
            "department": department,
            "previous_quantity": current_quantity,
            "new_quantity": new_quantity,
            "is_low_stock": is_low_stock,
            "alert_generated": alert_generated,
            "timestamp": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Stock consumption error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to record stock consumption",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Pharmacy_Staff", "Administrator"])
def handle_get_stock_history(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle stock history retrieval with transaction timeline
    
    Requirements: 8.5
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Extract item_id from path
    path_params = event.get("pathParameters", {})
    item_id = path_params.get("itemId")
    
    if not item_id:
        return ResponseFormatter.validation_error(
            message="item_id is required in path",
            request_id=request_id,
        )
    
    try:
        # Get inventory item
        item_pk = f"TENANT#{tenant_id}#ITEM#{item_id}"
        item_sk = "METADATA"
        item = db_helper.get_item(tenant_id, item_pk, item_sk)
        
        if not item:
            return ResponseFormatter.not_found(
                message="Inventory item not found",
                request_id=request_id,
            )
        
        # Query stock transactions for this item
        from boto3.dynamodb.conditions import Key
        
        transactions_result = db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(item_pk) & Key("SK").begins_with("TRANSACTION#"),
            scan_index_forward=False,  # Most recent first
        )
        
        transactions = transactions_result.get("items", [])
        
        # Format transaction history
        history_list = []
        for transaction in transactions:
            history_data = {
                "transaction_id": transaction.get("transaction_id"),
                "transaction_type": transaction.get("transaction_type"),
                "quantity": transaction.get("quantity"),
                "batch_number": transaction.get("batch_number"),
                "department": transaction.get("department"),
                "supplier": transaction.get("supplier"),
                "performed_by": transaction.get("performed_by"),
                "timestamp": transaction.get("timestamp"),
                "notes": transaction.get("notes"),
            }
            history_list.append(history_data)
        
        response_data = {
            "item_id": item_id,
            "item_name": item.get("item_name"),
            "current_quantity": item.get("current_quantity", 0),
            "unit": item.get("unit"),
            "history": history_list,
            "transaction_count": len(history_list),
        }
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Stock history retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve stock history",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Pharmacy_Staff", "Administrator"])
def handle_get_low_stock_alerts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle low stock alerts retrieval
    
    Requirements: 8.4
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Query low stock alerts using GSI3
        alerts = db_helper.query_gsi3(
            tenant_id=tenant_id,
            gsi3pk=f"TENANT#{tenant_id}#LOW_STOCK_ALERTS",
            gsi3sk_begins_with="PRIORITY#",
            scan_index_forward=False,  # High priority first
        )
        
        # Format response
        alert_list = []
        for alert in alerts:
            alert_data = {
                "alert_id": alert.get("alert_id"),
                "item_id": alert.get("item_id"),
                "item_name": alert.get("item_name"),
                "current_quantity": alert.get("current_quantity"),
                "reorder_level": alert.get("reorder_level"),
                "unit": alert.get("unit"),
                "priority": alert.get("priority"),
                "status": alert.get("status"),
                "created_at": alert.get("created_at"),
            }
            alert_list.append(alert_data)
        
        return ResponseFormatter.success(
            data={
                "alerts": alert_list,
                "count": len(alert_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Low stock alerts retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve low stock alerts",
            request_id=request_id,
        )


def _generate_low_stock_alert(
    tenant_id: str,
    item_id: str,
    item_name: str,
    current_quantity: int,
    reorder_level: int,
    unit: str,
) -> bool:
    """
    Generate low stock alert when quantity falls below reorder level
    
    Requirements: 8.4
    """
    try:
        alert_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Calculate priority based on how far below reorder level
        shortage_percentage = ((reorder_level - current_quantity) / reorder_level * 100) if reorder_level > 0 else 0
        
        if shortage_percentage >= 75:
            priority = "Critical"
        elif shortage_percentage >= 50:
            priority = "High"
        elif shortage_percentage >= 25:
            priority = "Medium"
        else:
            priority = "Low"
        
        # Create alert record
        alert_item = {
            "PK": f"TENANT#{tenant_id}#ALERT#{alert_id}",
            "SK": "METADATA",
            "GSI3PK": f"TENANT#{tenant_id}#LOW_STOCK_ALERTS",
            "GSI3SK": f"PRIORITY#{priority}#DATE#{timestamp}",
            "alert_id": alert_id,
            "tenant_id": tenant_id,
            "alert_type": "low_stock",
            "item_id": item_id,
            "item_name": item_name,
            "current_quantity": current_quantity,
            "reorder_level": reorder_level,
            "unit": unit,
            "priority": priority,
            "status": "Open",
            "created_at": timestamp,
        }
        
        db_helper.put_item(tenant_id, alert_item)
        
        # Publish low stock event
        _publish_stock_event(
            tenant_id=tenant_id,
            event_type="stock.low",
            item_id=item_id,
            item_name=item_name,
            quantity=current_quantity,
            reorder_level=reorder_level,
            priority=priority,
        )
        
        return True
        
    except Exception as e:
        print(f"Failed to generate low stock alert: {str(e)}")
        return False


def _publish_stock_event(
    tenant_id: str,
    event_type: str,
    item_id: str,
    item_name: str,
    quantity: int,
    reorder_level: int,
    priority: str = None,
) -> None:
    """Publish stock event to EventBridge"""
    try:
        event_detail = {
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": item_name,
            "current_quantity": quantity,
            "reorder_level": reorder_level,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        
        if priority:
            event_detail["priority"] = priority
        
        eventbridge_client.put_events(
            Entries=[
                {
                    "Source": "hospital.inventory",
                    "DetailType": event_type,
                    "Detail": json.dumps(event_detail),
                    "EventBusName": EVENT_BUS_NAME,
                }
            ]
        )
        
        print(f"Published {event_type} event for item {item_id}")
        
    except Exception as e:
        print(f"Failed to publish stock event: {str(e)}")


def handle_scheduled_expiry_check(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Scheduled job to check medicine expiry dates daily at midnight
    
    Requirements: 9.1, 9.2, 9.3, 9.4, 9.6
    """
    
    print("Starting scheduled expiry check")
    
    try:
        # Get all tenants (in a real system, this would query all active tenants)
        # For now, we'll process based on batches in the database
        
        # Query all batches sorted by expiry date using GSI2
        current_date = datetime.utcnow()
        thirty_days_from_now = current_date + timedelta(days=30)
        seven_days_from_now = current_date + timedelta(days=7)
        
        current_date_str = current_date.strftime("%Y-%m-%d")
        thirty_days_str = thirty_days_from_now.strftime("%Y-%m-%d")
        
        # Query batches expiring within 30 days
        # Note: In production, this would need to iterate through all tenants
        # For this implementation, we'll use a scan with filter
        from boto3.dynamodb.conditions import Key, Attr
        
        table = boto3.resource("dynamodb").Table(TABLE_NAME)
        
        # Scan for batches with expiry dates
        response = table.scan(
            FilterExpression=Attr("GSI2PK").begins_with("TENANT#") & 
                           Attr("GSI2PK").contains("#BATCHES") &
                           Attr("expiry_date").lte(thirty_days_str) &
                           Attr("expiry_date").gte(current_date_str)
        )
        
        batches = response.get("Items", [])
        
        alerts_generated = 0
        critical_alerts = 0
        
        for batch in batches:
            tenant_id = batch.get("tenant_id")
            item_id = batch.get("item_id")
            batch_number = batch.get("batch_number")
            expiry_date_str = batch.get("expiry_date")
            
            if not expiry_date_str:
                continue
            
            # Parse expiry date
            expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d")
            days_until_expiry = (expiry_date - current_date).days
            
            # Determine if critical (within 7 days)
            is_critical = days_until_expiry <= 7
            
            # Generate expiry alert
            alert_generated = _generate_expiry_alert(
                tenant_id=tenant_id,
                item_id=item_id,
                batch_number=batch_number,
                expiry_date=expiry_date_str,
                days_until_expiry=days_until_expiry,
                is_critical=is_critical,
            )
            
            if alert_generated:
                alerts_generated += 1
                if is_critical:
                    critical_alerts += 1
        
        # Send email notifications for critical alerts
        if critical_alerts > 0:
            _send_critical_expiry_notifications()
        
        print(f"Expiry check completed. Alerts generated: {alerts_generated}, Critical: {critical_alerts}")
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Expiry check completed",
                "alerts_generated": alerts_generated,
                "critical_alerts": critical_alerts,
            })
        }
        
    except Exception as e:
        print(f"Expiry check error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Failed to check expiry dates"})
        }


@require_tenant(allowed_roles=["Pharmacy_Staff", "Inventory_Manager", "Administrator"])
def handle_get_expiry_alerts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle expiry alerts retrieval sorted by expiry date
    
    Requirements: 9.3
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Query expiry alerts using GSI3
        alerts = db_helper.query_gsi3(
            tenant_id=tenant_id,
            gsi3pk=f"TENANT#{tenant_id}#EXPIRY_ALERTS",
            gsi3sk_begins_with="DATE#",
            scan_index_forward=True,  # Earliest expiry first
        )
        
        # Format response
        alert_list = []
        for alert in alerts:
            alert_data = {
                "alert_id": alert.get("alert_id"),
                "item_id": alert.get("item_id"),
                "item_name": alert.get("item_name"),
                "batch_number": alert.get("batch_number"),
                "expiry_date": alert.get("expiry_date"),
                "days_until_expiry": alert.get("days_until_expiry"),
                "is_critical": alert.get("is_critical"),
                "status": alert.get("status"),
                "created_at": alert.get("created_at"),
            }
            alert_list.append(alert_data)
        
        return ResponseFormatter.success(
            data={
                "alerts": alert_list,
                "count": len(alert_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Expiry alerts retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve expiry alerts",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Administrator"])
def handle_create_purchase_order(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle purchase order creation with unique PO number
    
    Requirements: 10.1, 10.2, 10.6
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    supplier_id = body.get("supplier_id")
    supplier_name = body.get("supplier_name")
    items = body.get("items", [])
    expected_delivery_date = body.get("expected_delivery_date")
    
    if not supplier_id or not supplier_name:
        return ResponseFormatter.validation_error(
            message="supplier_id and supplier_name are required",
            request_id=request_id,
        )
    
    if not items or len(items) == 0:
        return ResponseFormatter.validation_error(
            message="items list cannot be empty",
            request_id=request_id,
        )
    
    if not expected_delivery_date:
        return ResponseFormatter.validation_error(
            message="expected_delivery_date is required",
            request_id=request_id,
        )
    
    try:
        # Generate unique PO number
        po_id = str(uuid.uuid4())
        timestamp = datetime.utcnow()
        po_number = f"PO-{timestamp.strftime('%Y%m%d')}-{po_id[:8].upper()}"
        
        # Calculate total amount
        total_amount = Decimal("0")
        for item in items:
            quantity = item.get("quantity", 0)
            unit_price = Decimal(str(item.get("unit_price", 0)))
            total_amount += quantity * unit_price
        
        # Create purchase order record
        timestamp_str = timestamp.isoformat() + "Z"
        
        po_item = {
            "PK": f"TENANT#{tenant_id}#PO#{po_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PURCHASE_ORDERS",
            "GSI1SK": f"STATUS#Created#DATE#{expected_delivery_date}",
            "GSI3PK": f"TENANT#{tenant_id}#SUPPLIER#{supplier_id}",
            "GSI3SK": f"DATE#{timestamp_str}",
            "po_id": po_id,
            "po_number": po_number,
            "tenant_id": tenant_id,
            "supplier_id": supplier_id,
            "supplier_name": supplier_name,
            "items": items,
            "total_amount": total_amount,
            "status": "Created",
            "expected_delivery_date": expected_delivery_date,
            "created_at": timestamp_str,
            "created_by": user_id,
            "notes": body.get("notes"),
        }
        
        db_helper.put_item(tenant_id, po_item)
        
        # Store PO document in S3 if provided
        s3_document_key = None
        if body.get("document_content"):
            s3_document_key = _store_po_document(
                tenant_id=tenant_id,
                po_id=po_id,
                po_number=po_number,
                document_content=body.get("document_content"),
            )
            
            if s3_document_key:
                db_helper.update_item(
                    tenant_id=tenant_id,
                    pk=f"TENANT#{tenant_id}#PO#{po_id}",
                    sk="METADATA",
                    update_expression="SET s3_document_key = :key",
                    expression_attribute_values={":key": s3_document_key},
                )
        
        response_data = {
            "po_id": po_id,
            "po_number": po_number,
            "supplier_name": supplier_name,
            "items": items,
            "total_amount": str(total_amount),
            "status": "Created",
            "expected_delivery_date": expected_delivery_date,
            "created_at": timestamp_str,
            "s3_document_key": s3_document_key,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Purchase order creation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to create purchase order",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Administrator"])
def handle_update_po_status(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle purchase order status update with automatic stock update on receipt
    
    Requirements: 10.3, 10.4
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Extract po_id from path
    path_params = event.get("pathParameters", {})
    po_id = path_params.get("poId")
    
    if not po_id:
        return ResponseFormatter.validation_error(
            message="po_id is required in path",
            request_id=request_id,
        )
    
    # Validate required fields
    new_status = body.get("status")
    
    if not new_status:
        return ResponseFormatter.validation_error(
            message="status is required",
            request_id=request_id,
        )
    
    valid_statuses = ["Created", "Sent", "Received", "Cancelled"]
    if new_status not in valid_statuses:
        return ResponseFormatter.validation_error(
            message=f"status must be one of: {', '.join(valid_statuses)}",
            request_id=request_id,
        )
    
    try:
        # Get purchase order
        po_pk = f"TENANT#{tenant_id}#PO#{po_id}"
        po_sk = "METADATA"
        po = db_helper.get_item(tenant_id, po_pk, po_sk)
        
        if not po:
            return ResponseFormatter.not_found(
                message="Purchase order not found",
                request_id=request_id,
            )
        
        old_status = po.get("status")
        expected_delivery_date = po.get("expected_delivery_date")
        
        # Update PO status
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        update_expression = "SET #status = :new_status, #updated_at = :timestamp"
        expression_attribute_names = {
            "#status": "status",
            "#updated_at": "updated_at",
        }
        expression_attribute_values = {
            ":new_status": new_status,
            ":timestamp": timestamp,
        }
        
        # Update GSI1SK for status-based queries
        new_gsi1sk = f"STATUS#{new_status}#DATE#{expected_delivery_date}"
        update_expression += ", GSI1SK = :gsi1sk"
        expression_attribute_values[":gsi1sk"] = new_gsi1sk
        
        # If status is Received, record actual delivery date
        if new_status == "Received":
            actual_delivery_date = body.get("actual_delivery_date", timestamp[:10])
            update_expression += ", actual_delivery_date = :delivery_date"
            expression_attribute_values[":delivery_date"] = actual_delivery_date
        
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=po_pk,
            sk=po_sk,
            update_expression=update_expression,
            expression_attribute_names=expression_attribute_names,
            expression_attribute_values=expression_attribute_values,
        )
        
        # If status changed to Received, automatically update stock quantities
        stock_updates = []
        if new_status == "Received" and old_status != "Received":
            items = po.get("items", [])
            supplier_name = po.get("supplier_name")
            po_number = po.get("po_number")
            
            for item in items:
                item_id = item.get("item_id")
                quantity = item.get("quantity")
                
                if item_id and quantity:
                    # Update stock for this item
                    stock_updated = _update_stock_from_po(
                        tenant_id=tenant_id,
                        item_id=item_id,
                        quantity=quantity,
                        supplier=supplier_name,
                        po_id=po_id,
                        po_number=po_number,
                        user_id=user_id,
                    )
                    
                    if stock_updated:
                        stock_updates.append({
                            "item_id": item_id,
                            "item_name": item.get("item_name"),
                            "quantity": quantity,
                        })
        
        response_data = {
            "po_id": po_id,
            "po_number": po.get("po_number"),
            "old_status": old_status,
            "new_status": new_status,
            "updated_at": timestamp,
            "stock_updates": stock_updates,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Purchase order status update error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to update purchase order status",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Inventory_Manager", "Pharmacy_Staff", "Administrator"])
def handle_get_purchase_orders(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle purchase orders retrieval sorted by expected delivery date
    
    Requirements: 10.5, 10.6
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    status_filter = query_params.get("status", "Created,Sent")  # Default to pending POs
    
    try:
        # Query purchase orders using GSI1
        all_pos = []
        
        for status in status_filter.split(","):
            status = status.strip()
            pos = db_helper.query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#PURCHASE_ORDERS",
                gsi1sk_begins_with=f"STATUS#{status}#",
                scan_index_forward=True,  # Earliest delivery date first
            )
            all_pos.extend(pos)
        
        # Sort all POs by expected delivery date (earliest first)
        all_pos.sort(key=lambda po: po.get("expected_delivery_date", "9999-12-31"))
        
        # Format response
        po_list = []
        for po in all_pos:
            po_data = {
                "po_id": po.get("po_id"),
                "po_number": po.get("po_number"),
                "supplier_name": po.get("supplier_name"),
                "items": po.get("items", []),
                "total_amount": str(po.get("total_amount", 0)),
                "status": po.get("status"),
                "expected_delivery_date": po.get("expected_delivery_date"),
                "actual_delivery_date": po.get("actual_delivery_date"),
                "created_at": po.get("created_at"),
                "created_by": po.get("created_by"),
                "s3_document_key": po.get("s3_document_key"),
            }
            po_list.append(po_data)
        
        return ResponseFormatter.success(
            data={
                "purchase_orders": po_list,
                "count": len(po_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Purchase orders retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve purchase orders",
            request_id=request_id,
        )


def _check_expired_batches(tenant_id: str, item_id: str) -> List[str]:
    """
    Check if any batches for an item are expired
    
    Requirements: 9.5
    """
    try:
        from boto3.dynamodb.conditions import Key
        
        current_date = datetime.utcnow().strftime("%Y-%m-%d")
        
        # Query batches for this item
        batches_result = db_helper.query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(f"TENANT#{tenant_id}#ITEM#{item_id}") & 
                                    Key("SK").begins_with("BATCH#"),
        )
        
        batches = batches_result.get("items", [])
        expired_batch_numbers = []
        
        for batch in batches:
            expiry_date = batch.get("expiry_date")
            if expiry_date and expiry_date < current_date:
                expired_batch_numbers.append(batch.get("batch_number"))
        
        return expired_batch_numbers
        
    except Exception as e:
        print(f"Error checking expired batches: {str(e)}")
        return []


def _generate_expiry_alert(
    tenant_id: str,
    item_id: str,
    batch_number: str,
    expiry_date: str,
    days_until_expiry: int,
    is_critical: bool,
) -> bool:
    """
    Generate expiry alert for medicine nearing expiry
    
    Requirements: 9.2, 9.3, 9.4
    """
    try:
        # Check if alert already exists for this batch
        alert_pk = f"TENANT#{tenant_id}#BATCH#{batch_number}#EXPIRY_ALERT"
        alert_sk = "METADATA"
        existing_alert = db_helper.get_item(tenant_id, alert_pk, alert_sk)
        
        if existing_alert:
            # Update existing alert if criticality changed
            if existing_alert.get("is_critical") != is_critical:
                db_helper.update_item(
                    tenant_id=tenant_id,
                    pk=alert_pk,
                    sk=alert_sk,
                    update_expression="SET is_critical = :critical, days_until_expiry = :days",
                    expression_attribute_values={
                        ":critical": is_critical,
                        ":days": days_until_expiry,
                    },
                )
            return False  # Alert already exists
        
        # Get item details
        item = db_helper.get_item(tenant_id, f"TENANT#{tenant_id}#ITEM#{item_id}", "METADATA")
        if not item:
            return False
        
        alert_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Create alert record
        alert_item = {
            "PK": alert_pk,
            "SK": alert_sk,
            "GSI3PK": f"TENANT#{tenant_id}#EXPIRY_ALERTS",
            "GSI3SK": f"DATE#{expiry_date}",
            "alert_id": alert_id,
            "tenant_id": tenant_id,
            "alert_type": "expiry",
            "item_id": item_id,
            "item_name": item.get("item_name"),
            "batch_number": batch_number,
            "expiry_date": expiry_date,
            "days_until_expiry": days_until_expiry,
            "is_critical": is_critical,
            "status": "Open",
            "created_at": timestamp,
        }
        
        db_helper.put_item(tenant_id, alert_item)
        
        # Publish expiry event
        _publish_expiry_event(
            tenant_id=tenant_id,
            item_id=item_id,
            item_name=item.get("item_name"),
            batch_number=batch_number,
            expiry_date=expiry_date,
            days_until_expiry=days_until_expiry,
            is_critical=is_critical,
        )
        
        return True
        
    except Exception as e:
        print(f"Failed to generate expiry alert: {str(e)}")
        return False


def _send_critical_expiry_notifications() -> None:
    """
    Send email notifications to pharmacy staff for critical expiry alerts
    
    Requirements: 9.6
    """
    try:
        # This would be triggered by EventBridge or called directly
        # The notification service will handle the actual email sending
        eventbridge_client.put_events(
            Entries=[
                {
                    "Source": "hospital.inventory",
                    "DetailType": "medicine.expiry.critical",
                    "Detail": json.dumps({
                        "message": "Critical medicine expiry alerts detected",
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                    }),
                    "EventBusName": EVENT_BUS_NAME,
                }
            ]
        )
        
        print("Published critical expiry notification event")
        
    except Exception as e:
        print(f"Failed to send critical expiry notifications: {str(e)}")


def _publish_expiry_event(
    tenant_id: str,
    item_id: str,
    item_name: str,
    batch_number: str,
    expiry_date: str,
    days_until_expiry: int,
    is_critical: bool,
) -> None:
    """Publish expiry event to EventBridge"""
    try:
        event_detail = {
            "tenant_id": tenant_id,
            "item_id": item_id,
            "item_name": item_name,
            "batch_number": batch_number,
            "expiry_date": expiry_date,
            "days_until_expiry": days_until_expiry,
            "is_critical": is_critical,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        
        event_type = "medicine.expiry.critical" if is_critical else "medicine.expiry.warning"
        
        eventbridge_client.put_events(
            Entries=[
                {
                    "Source": "hospital.inventory",
                    "DetailType": event_type,
                    "Detail": json.dumps(event_detail),
                    "EventBusName": EVENT_BUS_NAME,
                }
            ]
        )
        
        print(f"Published {event_type} event for batch {batch_number}")
        
    except Exception as e:
        print(f"Failed to publish expiry event: {str(e)}")


def _update_stock_from_po(
    tenant_id: str,
    item_id: str,
    quantity: int,
    supplier: str,
    po_id: str,
    po_number: str,
    user_id: str,
) -> bool:
    """
    Update stock quantities when PO is received
    
    Requirements: 10.4
    """
    try:
        # Get inventory item
        item_pk = f"TENANT#{tenant_id}#ITEM#{item_id}"
        item_sk = "METADATA"
        item = db_helper.get_item(tenant_id, item_pk, item_sk)
        
        if not item:
            print(f"Item {item_id} not found")
            return False
        
        # Create stock transaction record
        transaction_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = timestamp[:10]
        
        transaction_item = {
            "PK": f"TENANT#{tenant_id}#ITEM#{item_id}",
            "SK": f"TRANSACTION#{timestamp}#{transaction_id}",
            "GSI2PK": f"TENANT#{tenant_id}#STOCK_TRANSACTIONS",
            "GSI2SK": f"DATE#{date_only}",
            "transaction_id": transaction_id,
            "item_id": item_id,
            "tenant_id": tenant_id,
            "transaction_type": "Addition",
            "quantity": quantity,
            "supplier": supplier,
            "purchase_order_id": po_id,
            "purchase_order_number": po_number,
            "performed_by": user_id,
            "timestamp": timestamp,
            "notes": f"Automatic stock update from PO {po_number}",
        }
        
        db_helper.put_item(tenant_id, transaction_item)
        
        # Update inventory item quantity
        current_quantity = item.get("current_quantity", 0)
        new_quantity = current_quantity + quantity
        
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=item_pk,
            sk=item_sk,
            update_expression="SET current_quantity = :new_quantity",
            expression_attribute_values={":new_quantity": new_quantity},
        )
        
        print(f"Updated stock for item {item_id}: {current_quantity} -> {new_quantity}")
        
        return True
        
    except Exception as e:
        print(f"Failed to update stock from PO: {str(e)}")
        return False


def _store_po_document(
    tenant_id: str,
    po_id: str,
    po_number: str,
    document_content: str,
) -> str:
    """
    Store purchase order document in S3
    
    Requirements: 10.6
    """
    try:
        from utils.s3_helper import S3Helper
        
        s3_helper = S3Helper()
        
        # Generate S3 key
        timestamp = datetime.utcnow()
        year = timestamp.strftime("%Y")
        month = timestamp.strftime("%m")
        
        s3_key = f"tenants/{tenant_id}/purchase-orders/{year}/{month}/{po_id}.pdf"
        
        # Upload document
        s3_helper.upload_file_content(
            content=document_content,
            key=s3_key,
            content_type="application/pdf",
        )
        
        print(f"Stored PO document at {s3_key}")
        
        return s3_key
        
    except Exception as e:
        print(f"Failed to store PO document: {str(e)}")
        return None
