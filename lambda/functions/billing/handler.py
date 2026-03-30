"""Billing Service Lambda function handler"""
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
from utils.s3_helper import S3Helper

# Initialize helpers lazily to avoid environment variable issues during import
def get_db_helper():
    """Get DynamoDB helper with lazy initialization"""
    table_name = os.environ.get("TABLE_NAME")
    if not table_name:
        raise ValueError("TABLE_NAME must be provided or set in environment")
    return DynamoDBHelper(table_name=table_name)

def get_audit_helper():
    """Get audit helper with lazy initialization"""
    audit_table_name = os.environ.get("AUDIT_TABLE_NAME")
    if not audit_table_name:
        raise ValueError("AUDIT_TABLE_NAME must be provided or set in environment")
    return DynamoDBHelper(table_name=audit_table_name)

def get_s3_helper():
    """Get S3 helper with lazy initialization"""
    bucket_name = os.environ.get("BUCKET_NAME")
    if not bucket_name:
        raise ValueError("BUCKET_NAME must be provided or set in environment")
    return S3Helper(bucket_name=bucket_name)


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for billing service endpoints"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/billing/invoices" in path:
        if http_method == "POST":
            return handle_generate_invoice(event, context)
        elif http_method == "GET" and "outstanding" in path:
            return handle_get_outstanding_invoices(event, context)
        elif http_method == "GET":
            return handle_get_invoices(event, context)
    elif "/billing/payments" in path:
        if http_method == "POST":
            return handle_record_payment(event, context)
    elif "/billing/revenue" in path:
        if http_method == "GET":
            return handle_calculate_revenue(event, context)
    elif "/billing/claims" in path:
        if http_method == "POST":
            return handle_create_insurance_claim(event, context)
        elif http_method == "PUT":
            return handle_update_claim_status(event, context)
        elif http_method == "GET":
            return handle_get_claims(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Billing_Staff", "Administrator"])
@audit_log(action="Generate", resource_type="Invoice")
def handle_generate_invoice(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle invoice generation with unique invoice number
    
    Requirements: 6.1, 6.2, 6.6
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
    patient_id = body.get("patient_id")
    services = body.get("services", [])
    due_date = body.get("due_date")
    
    if not patient_id:
        return ResponseFormatter.validation_error(
            message="patient_id is required",
            request_id=request_id,
        )
    
    if not services or not isinstance(services, list):
        return ResponseFormatter.validation_error(
            message="services must be a non-empty list",
            request_id=request_id,
        )
    
    # Validate service structure
    for service in services:
        if not all(k in service for k in ["service_name", "quantity", "unit_price"]):
            return ResponseFormatter.validation_error(
                message="Each service must have service_name, quantity, and unit_price",
                request_id=request_id,
            )
    
    try:
        # Verify patient exists
        patient_pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        patient_sk = "METADATA"
        patient = get_db_helper().get_item(tenant_id, patient_pk, patient_sk)
        
        if not patient:
            return ResponseFormatter.not_found(
                message="Patient not found",
                request_id=request_id,
            )
        
        # Generate unique invoice ID and invoice number
        invoice_id = str(uuid.uuid4())
        invoice_number = _generate_unique_invoice_number(tenant_id)
        
        # Calculate invoice totals
        subtotal = Decimal("0")
        processed_services = []
        
        for service in services:
            quantity = Decimal(str(service["quantity"]))
            unit_price = Decimal(str(service["unit_price"]))
            total = quantity * unit_price
            
            processed_services.append({
                "service_name": service["service_name"],
                "quantity": quantity,
                "unit_price": unit_price,
                "total": total,
            })
            subtotal += total
        
        # Calculate tax and discount (if provided)
        tax_rate = Decimal(str(body.get("tax_rate", "0")))
        discount_amount = Decimal(str(body.get("discount", "0")))
        
        tax = subtotal * tax_rate
        total_amount = subtotal + tax - discount_amount
        
        # Set due date (default to 30 days from now if not provided)
        if not due_date:
            due_date = (datetime.utcnow() + timedelta(days=30)).isoformat() + "Z"
        
        # Create invoice record
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = timestamp[:10]
        
        invoice_item = {
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#INVOICES",
            "GSI1SK": f"STATUS#Pending#DATE#{date_only}",
            "GSI2PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}#INVOICES",
            "GSI2SK": f"DATE#{date_only}",
            "invoice_id": invoice_id,
            "invoice_number": invoice_number,
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "patient_name": f"{patient.get('first_name', '')} {patient.get('last_name', '')}",
            "services": processed_services,
            "subtotal": subtotal,
            "tax": tax,
            "discount": discount_amount,
            "total_amount": total_amount,
            "status": "Pending",
            "due_date": due_date,
            "created_at": timestamp,
            "updated_at": timestamp,
            "created_by": user_id,
        }
        
        get_db_helper().put_item(tenant_id, invoice_item)
        
        # Generate PDF invoice document and store in S3
        pdf_content = _generate_invoice_pdf(invoice_item, patient)
        year = datetime.utcnow().year
        month = datetime.utcnow().strftime("%m")
        s3_key = f"invoices/{year}/{month}/{invoice_id}.pdf"
        
        get_s3_helper().upload_file(
            tenant_id=tenant_id,
            file_content=pdf_content,
            key=s3_key,
            content_type="application/pdf",
            metadata={
                "invoice_id": invoice_id,
                "invoice_number": invoice_number,
                "patient_id": patient_id,
                "created_at": timestamp,
            },
        )
        
        # Update invoice with S3 document key
        get_db_helper().update_item(
            tenant_id=tenant_id,
            pk=invoice_item["PK"],
            sk=invoice_item["SK"],
            update_expression="SET s3_document_key = :s3_key",
            expression_attribute_values={":s3_key": s3_key},
        )
        
        # Convert Decimal to string for JSON response
        response_data = {
            "invoice_id": invoice_id,
            "invoice_number": invoice_number,
            "patient_id": patient_id,
            "patient_name": invoice_item["patient_name"],
            "services": [
                {
                    "service_name": s["service_name"],
                    "quantity": str(s["quantity"]),
                    "unit_price": str(s["unit_price"]),
                    "total": str(s["total"]),
                }
                for s in processed_services
            ],
            "subtotal": str(subtotal),
            "tax": str(tax),
            "discount": str(discount_amount),
            "total_amount": str(total_amount),
            "status": "Pending",
            "due_date": due_date,
            "s3_document_key": s3_key,
            "created_at": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Invoice generation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to generate invoice",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Billing_Staff", "Administrator"])
@audit_log(action="Record", resource_type="Payment")
def handle_record_payment(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle payment recording with transaction tracking
    
    Requirements: 6.3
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
    invoice_id = body.get("invoice_id")
    amount = body.get("amount")
    payment_method = body.get("payment_method")
    
    if not invoice_id or not amount or not payment_method:
        return ResponseFormatter.validation_error(
            message="invoice_id, amount, and payment_method are required",
            request_id=request_id,
        )
    
    # Validate payment method
    valid_payment_methods = ["Cash", "Card", "Insurance", "Online"]
    if payment_method not in valid_payment_methods:
        return ResponseFormatter.validation_error(
            message=f"payment_method must be one of: {', '.join(valid_payment_methods)}",
            request_id=request_id,
        )
    
    try:
        # Get invoice
        invoice_pk = f"TENANT#{tenant_id}#INVOICE#{invoice_id}"
        invoice_sk = "METADATA"
        invoice = get_db_helper().get_item(tenant_id, invoice_pk, invoice_sk)
        
        if not invoice:
            return ResponseFormatter.not_found(
                message="Invoice not found",
                request_id=request_id,
            )
        
        # Create payment record
        payment_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = timestamp[:10]
        payment_amount = Decimal(str(amount))
        
        payment_item = {
            "PK": f"TENANT#{tenant_id}#INVOICE#{invoice_id}",
            "SK": f"PAYMENT#{timestamp}#{payment_id}",
            "GSI2PK": f"TENANT#{tenant_id}#PAYMENTS",
            "GSI2SK": f"DATE#{date_only}",
            "payment_id": payment_id,
            "invoice_id": invoice_id,
            "tenant_id": tenant_id,
            "amount": payment_amount,
            "payment_method": payment_method,
            "transaction_id": body.get("transaction_id"),
            "timestamp": timestamp,
            "recorded_by": user_id,
            "notes": body.get("notes"),
        }
        
        get_db_helper().put_item(tenant_id, payment_item)
        
        # Calculate total payments for this invoice
        from boto3.dynamodb.conditions import Key
        
        payments_result = get_db_helper().query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(invoice_pk) & Key("SK").begins_with("PAYMENT#"),
        )
        
        total_paid = Decimal("0")
        for payment in payments_result.get("items", []):
            total_paid += Decimal(str(payment.get("amount", 0)))
        
        # Update invoice status if fully paid
        invoice_total = Decimal(str(invoice.get("total_amount", 0)))
        new_status = "Paid" if total_paid >= invoice_total else "Pending"
        
        # Update invoice status and payment info
        get_db_helper().update_item(
            tenant_id=tenant_id,
            pk=invoice_pk,
            sk=invoice_sk,
            update_expression="SET #status = :status, total_paid = :total_paid, GSI1SK = :gsi1sk",
            expression_attribute_names={"#status": "status"},
            expression_attribute_values={
                ":status": new_status,
                ":total_paid": total_paid,
                ":gsi1sk": f"STATUS#{new_status}#DATE#{invoice.get('created_at', timestamp)[:10]}",
            },
        )
        
        # Convert Decimal to string for JSON response
        response_data = {
            "payment_id": payment_id,
            "invoice_id": invoice_id,
            "amount": str(payment_amount),
            "payment_method": payment_method,
            "transaction_id": payment_item.get("transaction_id"),
            "timestamp": timestamp,
            "recorded_by": user_id,
            "invoice_status": new_status,
            "total_paid": str(total_paid),
            "invoice_total": str(invoice_total),
            "remaining_balance": str(invoice_total - total_paid),
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Payment recording error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to record payment",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Billing_Staff", "Administrator", "Hospital_Owner"])
def handle_get_outstanding_invoices(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle outstanding invoices retrieval sorted by due date
    
    Requirements: 6.4
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Query pending and overdue invoices using GSI1
        pending_invoices = get_db_helper().query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVOICES",
            gsi1sk_begins_with="STATUS#Pending#",
            scan_index_forward=True,  # Ascending order by date
        )
        
        overdue_invoices = get_db_helper().query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVOICES",
            gsi1sk_begins_with="STATUS#Overdue#",
            scan_index_forward=True,
        )
        
        # Combine and sort by due date
        all_outstanding = pending_invoices + overdue_invoices
        current_date = datetime.utcnow().isoformat() + "Z"
        
        # Update status to Overdue if past due date
        for invoice in all_outstanding:
            if invoice.get("status") == "Pending" and invoice.get("due_date", "") < current_date:
                # Update status to Overdue
                get_db_helper().update_item(
                    tenant_id=tenant_id,
                    pk=invoice["PK"],
                    sk=invoice["SK"],
                    update_expression="SET #status = :status, GSI1SK = :gsi1sk",
                    expression_attribute_names={"#status": "status"},
                    expression_attribute_values={
                        ":status": "Overdue",
                        ":gsi1sk": f"STATUS#Overdue#DATE#{invoice.get('created_at', current_date)[:10]}",
                    },
                )
                invoice["status"] = "Overdue"
        
        # Sort by due date
        all_outstanding.sort(key=lambda x: x.get("due_date", ""))
        
        # Format response
        invoice_list = []
        for invoice in all_outstanding:
            invoice_data = {
                "invoice_id": invoice.get("invoice_id"),
                "invoice_number": invoice.get("invoice_number"),
                "patient_id": invoice.get("patient_id"),
                "patient_name": invoice.get("patient_name"),
                "total_amount": str(invoice.get("total_amount", 0)),
                "total_paid": str(invoice.get("total_paid", 0)),
                "remaining_balance": str(
                    Decimal(str(invoice.get("total_amount", 0))) - 
                    Decimal(str(invoice.get("total_paid", 0)))
                ),
                "status": invoice.get("status"),
                "due_date": invoice.get("due_date"),
                "created_at": invoice.get("created_at"),
            }
            invoice_list.append(invoice_data)
        
        return ResponseFormatter.success(
            data={
                "outstanding_invoices": invoice_list,
                "count": len(invoice_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Outstanding invoices retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve outstanding invoices",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Billing_Staff", "Administrator", "Hospital_Owner"])
def handle_get_invoices(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle general invoice retrieval with optional filters"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    patient_id = query_params.get("patient_id")
    status = query_params.get("status")
    
    try:
        if patient_id:
            # Query invoices for specific patient using GSI2
            invoices = get_db_helper().query_gsi2(
                tenant_id=tenant_id,
                gsi2pk=f"TENANT#{tenant_id}#PATIENT#{patient_id}#INVOICES",
                scan_index_forward=False,  # Most recent first
            )
        elif status:
            # Query invoices by status using GSI1
            invoices = get_db_helper().query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#INVOICES",
                gsi1sk_begins_with=f"STATUS#{status}#",
                scan_index_forward=False,
            )
        else:
            # Query all invoices using GSI1
            invoices = get_db_helper().query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#INVOICES",
                scan_index_forward=False,
            )
        
        # Format response
        invoice_list = []
        for invoice in invoices:
            invoice_data = {
                "invoice_id": invoice.get("invoice_id"),
                "invoice_number": invoice.get("invoice_number"),
                "patient_id": invoice.get("patient_id"),
                "patient_name": invoice.get("patient_name"),
                "total_amount": str(invoice.get("total_amount", 0)),
                "status": invoice.get("status"),
                "due_date": invoice.get("due_date"),
                "created_at": invoice.get("created_at"),
                "s3_document_key": invoice.get("s3_document_key"),
            }
            invoice_list.append(invoice_data)
        
        return ResponseFormatter.success(
            data={
                "invoices": invoice_list,
                "count": len(invoice_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Invoice retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve invoices",
            request_id=request_id,
        )


def _generate_unique_invoice_number(tenant_id: str) -> str:
    """
    Generate unique invoice number in format: INV-YYYYMMDD-XXXX
    
    Requirements: 6.2
    """
    # Get current date
    date_str = datetime.utcnow().strftime("%Y%m%d")
    
    # Query invoices created today to get the next sequence number
    today_start = datetime.utcnow().date().isoformat()
    
    invoices_today = get_db_helper().query_gsi1(
        tenant_id=tenant_id,
        gsi1pk=f"TENANT#{tenant_id}#INVOICES",
        gsi1sk_begins_with=f"STATUS#",
    )
    
    # Filter invoices created today and extract sequence numbers
    today_invoice_numbers = []
    for invoice in invoices_today:
        created_date = invoice.get("created_at", "")[:10]
        if created_date == today_start:
            invoice_num = invoice.get("invoice_number", "")
            if invoice_num.startswith(f"INV-{date_str}-"):
                try:
                    seq = int(invoice_num.split("-")[-1])
                    today_invoice_numbers.append(seq)
                except ValueError:
                    pass
    
    # Get next sequence number
    next_seq = max(today_invoice_numbers, default=0) + 1
    
    # Format invoice number
    invoice_number = f"INV-{date_str}-{next_seq:04d}"
    
    return invoice_number


def _generate_invoice_pdf(invoice: Dict[str, Any], patient: Dict[str, Any]) -> bytes:
    """
    Generate PDF invoice document
    
    Requirements: 6.6
    """
    # Simple text-based invoice (in production, use a proper PDF library like ReportLab)
    invoice_text = f"""
INVOICE
========================================

Invoice Number: {invoice.get('invoice_number')}
Invoice Date: {invoice.get('created_at', '')[:10]}
Due Date: {invoice.get('due_date', '')[:10]}

BILL TO:
Patient Name: {invoice.get('patient_name')}
Patient ID: {invoice.get('patient_id')}

SERVICES:
----------------------------------------
"""
    
    for service in invoice.get('services', []):
        invoice_text += f"""
Service: {service.get('service_name')}
Quantity: {service.get('quantity')}
Unit Price: ${service.get('unit_price')}
Total: ${service.get('total')}
"""
    
    invoice_text += f"""
----------------------------------------

Subtotal: ${invoice.get('subtotal')}
Tax: ${invoice.get('tax')}
Discount: ${invoice.get('discount')}

TOTAL AMOUNT: ${invoice.get('total_amount')}

Status: {invoice.get('status')}

========================================
"""
    
    return invoice_text.encode('utf-8')




@require_tenant(allowed_roles=["Billing_Staff", "Administrator", "Hospital_Owner"])
def handle_calculate_revenue(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle revenue calculation for specified date ranges
    
    Requirements: 6.5
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    start_date = query_params.get("start_date")
    end_date = query_params.get("end_date")
    
    if not start_date or not end_date:
        return ResponseFormatter.validation_error(
            message="start_date and end_date are required query parameters (format: YYYY-MM-DD)",
            request_id=request_id,
        )
    
    try:
        # Validate date format
        try:
            datetime.fromisoformat(start_date)
            datetime.fromisoformat(end_date)
        except ValueError:
            return ResponseFormatter.validation_error(
                message="Invalid date format. Use YYYY-MM-DD",
                request_id=request_id,
            )
        
        # Query all payments in the date range using GSI2
        from boto3.dynamodb.conditions import Key
        
        payments_result = get_db_helper().query(
            tenant_id=tenant_id,
            key_condition_expression=Key("GSI2PK").eq(f"TENANT#{tenant_id}#PAYMENTS") & 
                                    Key("GSI2SK").between(f"DATE#{start_date}", f"DATE#{end_date}Z"),
            index_name="GSI2",
        )
        
        payments = payments_result.get("items", [])
        
        # Aggregate revenue by date, payment method, and department
        total_revenue = Decimal("0")
        revenue_by_date = {}
        revenue_by_payment_method = {}
        payment_count = 0
        
        for payment in payments:
            amount = Decimal(str(payment.get("amount", 0)))
            payment_method = payment.get("payment_method", "Unknown")
            payment_date = payment.get("timestamp", "")[:10]
            
            total_revenue += amount
            payment_count += 1
            
            # Aggregate by date
            if payment_date not in revenue_by_date:
                revenue_by_date[payment_date] = Decimal("0")
            revenue_by_date[payment_date] += amount
            
            # Aggregate by payment method
            if payment_method not in revenue_by_payment_method:
                revenue_by_payment_method[payment_method] = {
                    "total": Decimal("0"),
                    "count": 0,
                }
            revenue_by_payment_method[payment_method]["total"] += amount
            revenue_by_payment_method[payment_method]["count"] += 1
        
        # Format revenue by date for visualization
        revenue_by_date_list = [
            {"date": date, "revenue": str(amount)}
            for date, amount in sorted(revenue_by_date.items())
        ]
        
        # Format revenue by payment method
        revenue_by_method_list = [
            {
                "payment_method": method,
                "total_revenue": str(data["total"]),
                "transaction_count": data["count"],
                "percentage": str(round((data["total"] / total_revenue * 100) if total_revenue > 0 else 0, 2)),
            }
            for method, data in revenue_by_payment_method.items()
        ]
        
        # Calculate average daily revenue
        from datetime import datetime as dt
        date_range_days = (dt.fromisoformat(end_date) - dt.fromisoformat(start_date)).days + 1
        avg_daily_revenue = total_revenue / date_range_days if date_range_days > 0 else Decimal("0")
        
        # Generate revenue report
        revenue_report = {
            "date_range": {
                "start_date": start_date,
                "end_date": end_date,
                "days": date_range_days,
            },
            "summary": {
                "total_revenue": str(total_revenue),
                "payment_count": payment_count,
                "average_daily_revenue": str(round(avg_daily_revenue, 2)),
                "average_transaction_amount": str(round(total_revenue / payment_count, 2)) if payment_count > 0 else "0",
            },
            "revenue_by_date": revenue_by_date_list,
            "revenue_by_payment_method": revenue_by_method_list,
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }
        
        return ResponseFormatter.success(
            data=revenue_report,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Revenue calculation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to calculate revenue",
            request_id=request_id,
        )


# Initialize EventBridge client for claim status notifications
eventbridge_client = boto3.client("events")
EVENT_BUS_NAME = os.environ.get("EVENT_BUS_NAME", "default")


@require_tenant(allowed_roles=["Billing_Staff", "Administrator"])
@audit_log(action="Create", resource_type="InsuranceClaim")
def handle_create_insurance_claim(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle insurance claim creation with treatment codes and supporting documents
    
    Requirements: 7.1, 7.2, 7.4, 7.5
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
    patient_id = body.get("patient_id")
    invoice_id = body.get("invoice_id")
    insurance_provider = body.get("insurance_provider")
    policy_number = body.get("policy_number")
    claim_amount = body.get("claim_amount")
    treatment_codes = body.get("treatment_codes", [])
    
    if not all([patient_id, invoice_id, insurance_provider, policy_number, claim_amount]):
        return ResponseFormatter.validation_error(
            message="patient_id, invoice_id, insurance_provider, policy_number, and claim_amount are required",
            request_id=request_id,
        )
    
    if not isinstance(treatment_codes, list):
        return ResponseFormatter.validation_error(
            message="treatment_codes must be a list",
            request_id=request_id,
        )
    
    try:
        # Verify patient exists
        patient_pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        patient_sk = "METADATA"
        patient = get_db_helper().get_item(tenant_id, patient_pk, patient_sk)
        
        if not patient:
            return ResponseFormatter.not_found(
                message="Patient not found",
                request_id=request_id,
            )
        
        # Verify invoice exists
        invoice_pk = f"TENANT#{tenant_id}#INVOICE#{invoice_id}"
        invoice_sk = "METADATA"
        invoice = get_db_helper().get_item(tenant_id, invoice_pk, invoice_sk)
        
        if not invoice:
            return ResponseFormatter.not_found(
                message="Invoice not found",
                request_id=request_id,
            )
        
        # Generate unique claim ID and claim number
        claim_id = str(uuid.uuid4())
        claim_number = _generate_unique_claim_number(tenant_id)
        
        # Get supporting documents from request (S3 keys)
        supporting_documents = body.get("supporting_documents", [])
        
        # Create claim record
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = timestamp[:10]
        claim_amount_decimal = Decimal(str(claim_amount))
        
        claim_item = {
            "PK": f"TENANT#{tenant_id}#CLAIM#{claim_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#CLAIMS",
            "GSI1SK": f"STATUS#Submitted#DATE#{date_only}",
            "GSI3PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}#CLAIMS",
            "GSI3SK": f"DATE#{date_only}",
            "claim_id": claim_id,
            "claim_number": claim_number,
            "tenant_id": tenant_id,
            "patient_id": patient_id,
            "patient_name": f"{patient.get('first_name', '')} {patient.get('last_name', '')}",
            "invoice_id": invoice_id,
            "insurance_provider": insurance_provider,
            "policy_number": policy_number,
            "claim_amount": claim_amount_decimal,
            "status": "Submitted",
            "treatment_codes": treatment_codes,
            "supporting_documents": supporting_documents,
            "submitted_at": timestamp,
            "updated_at": timestamp,
            "submitted_by": user_id,
        }
        
        get_db_helper().put_item(tenant_id, claim_item)
        
        # Log claim creation to audit table
        _log_claim_modification(
            tenant_id=tenant_id,
            claim_id=claim_id,
            user_id=user_id,
            action="Created",
            old_status=None,
            new_status="Submitted",
            timestamp=timestamp,
        )
        
        # Convert Decimal to string for JSON response
        response_data = {
            "claim_id": claim_id,
            "claim_number": claim_number,
            "patient_id": patient_id,
            "patient_name": claim_item["patient_name"],
            "invoice_id": invoice_id,
            "insurance_provider": insurance_provider,
            "policy_number": policy_number,
            "claim_amount": str(claim_amount_decimal),
            "status": "Submitted",
            "treatment_codes": treatment_codes,
            "supporting_documents": supporting_documents,
            "submitted_at": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            status_code=201,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Claim creation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to create insurance claim",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Billing_Staff", "Administrator"])
@audit_log(action="Update", resource_type="InsuranceClaim")
def handle_update_claim_status(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle claim status update with status tracking and notifications
    
    Requirements: 7.2, 7.3, 7.6
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    # Extract claim_id from path
    path = event.get("path", "")
    path_parts = path.split("/")
    if len(path_parts) < 4:
        return ResponseFormatter.validation_error(
            message="Invalid path: claim_id is required",
            request_id=request_id,
        )
    claim_id = path_parts[3]
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate required fields
    new_status = body.get("status")
    
    if not new_status:
        return ResponseFormatter.validation_error(
            message="status is required",
            request_id=request_id,
        )
    
    # Validate status value
    valid_statuses = ["Submitted", "Under_Review", "Approved", "Rejected"]
    if new_status not in valid_statuses:
        return ResponseFormatter.validation_error(
            message=f"status must be one of: {', '.join(valid_statuses)}",
            request_id=request_id,
        )
    
    try:
        # Get existing claim
        claim_pk = f"TENANT#{tenant_id}#CLAIM#{claim_id}"
        claim_sk = "METADATA"
        claim = get_db_helper().get_item(tenant_id, claim_pk, claim_sk)
        
        if not claim:
            return ResponseFormatter.not_found(
                message="Claim not found",
                request_id=request_id,
            )
        
        old_status = claim.get("status")
        
        # Update claim status
        timestamp = datetime.utcnow().isoformat() + "Z"
        date_only = claim.get("submitted_at", timestamp)[:10]
        
        get_db_helper().update_item(
            tenant_id=tenant_id,
            pk=claim_pk,
            sk=claim_sk,
            update_expression="SET #status = :status, updated_at = :updated_at, GSI1SK = :gsi1sk",
            expression_attribute_names={"#status": "status"},
            expression_attribute_values={
                ":status": new_status,
                ":updated_at": timestamp,
                ":gsi1sk": f"STATUS#{new_status}#DATE#{date_only}",
            },
        )
        
        # Log claim modification to audit table
        _log_claim_modification(
            tenant_id=tenant_id,
            claim_id=claim_id,
            user_id=user_id,
            action="StatusChanged",
            old_status=old_status,
            new_status=new_status,
            timestamp=timestamp,
        )
        
        # Publish claim status change event to EventBridge
        _publish_claim_status_change_event(
            tenant_id=tenant_id,
            claim_id=claim_id,
            claim_number=claim.get("claim_number"),
            patient_id=claim.get("patient_id"),
            patient_name=claim.get("patient_name"),
            old_status=old_status,
            new_status=new_status,
            insurance_provider=claim.get("insurance_provider"),
            claim_amount=str(claim.get("claim_amount", 0)),
            timestamp=timestamp,
        )
        
        # Get updated claim
        updated_claim = get_db_helper().get_item(tenant_id, claim_pk, claim_sk)
        
        # Convert Decimal to string for JSON response
        response_data = {
            "claim_id": claim_id,
            "claim_number": updated_claim.get("claim_number"),
            "patient_id": updated_claim.get("patient_id"),
            "patient_name": updated_claim.get("patient_name"),
            "invoice_id": updated_claim.get("invoice_id"),
            "insurance_provider": updated_claim.get("insurance_provider"),
            "policy_number": updated_claim.get("policy_number"),
            "claim_amount": str(updated_claim.get("claim_amount", 0)),
            "status": new_status,
            "previous_status": old_status,
            "treatment_codes": updated_claim.get("treatment_codes", []),
            "supporting_documents": updated_claim.get("supporting_documents", []),
            "submitted_at": updated_claim.get("submitted_at"),
            "updated_at": timestamp,
        }
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Claim status update error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to update claim status",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Billing_Staff", "Administrator", "Hospital_Owner"])
def handle_get_claims(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle claims retrieval with optional filters and approval rate calculation
    
    Requirements: 7.4
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get query parameters
    query_params = event.get("queryStringParameters") or {}
    patient_id = query_params.get("patient_id")
    status = query_params.get("status")
    start_date = query_params.get("start_date")
    end_date = query_params.get("end_date")
    calculate_approval_rate = query_params.get("calculate_approval_rate", "false").lower() == "true"
    
    try:
        if patient_id:
            # Query claims for specific patient using GSI3
            claims = get_db_helper().query_gsi3(
                tenant_id=tenant_id,
                gsi3pk=f"TENANT#{tenant_id}#PATIENT#{patient_id}#CLAIMS",
                scan_index_forward=False,  # Most recent first
            )
        elif status:
            # Query claims by status using GSI1
            claims = get_db_helper().query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#CLAIMS",
                gsi1sk_begins_with=f"STATUS#{status}#",
                scan_index_forward=False,
            )
        else:
            # Query all claims using GSI1
            claims = get_db_helper().query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#CLAIMS",
                scan_index_forward=False,
            )
        
        # Filter by date range if provided
        if start_date and end_date:
            claims = [
                claim for claim in claims
                if start_date <= claim.get("submitted_at", "")[:10] <= end_date
            ]
        
        # Format response
        claim_list = []
        for claim in claims:
            claim_data = {
                "claim_id": claim.get("claim_id"),
                "claim_number": claim.get("claim_number"),
                "patient_id": claim.get("patient_id"),
                "patient_name": claim.get("patient_name"),
                "invoice_id": claim.get("invoice_id"),
                "insurance_provider": claim.get("insurance_provider"),
                "policy_number": claim.get("policy_number"),
                "claim_amount": str(claim.get("claim_amount", 0)),
                "status": claim.get("status"),
                "treatment_codes": claim.get("treatment_codes", []),
                "supporting_documents": claim.get("supporting_documents", []),
                "submitted_at": claim.get("submitted_at"),
                "updated_at": claim.get("updated_at"),
            }
            claim_list.append(claim_data)
        
        response_data = {
            "claims": claim_list,
            "count": len(claim_list),
        }
        
        # Calculate approval rate if requested
        if calculate_approval_rate:
            approval_rate_data = _calculate_claim_approval_rate(
                tenant_id=tenant_id,
                start_date=start_date,
                end_date=end_date,
            )
            response_data["approval_rate"] = approval_rate_data
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Claims retrieval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to retrieve claims",
            request_id=request_id,
        )


def _generate_unique_claim_number(tenant_id: str) -> str:
    """
    Generate unique claim number in format: CLM-YYYYMMDD-XXXX
    
    Requirements: 7.1
    """
    # Get current date
    date_str = datetime.utcnow().strftime("%Y%m%d")
    
    # Query claims created today to get the next sequence number
    today_start = datetime.utcnow().date().isoformat()
    
    claims_today = get_db_helper().query_gsi1(
        tenant_id=tenant_id,
        gsi1pk=f"TENANT#{tenant_id}#CLAIMS",
        gsi1sk_begins_with=f"STATUS#",
    )
    
    # Filter claims created today and extract sequence numbers
    today_claim_numbers = []
    for claim in claims_today:
        submitted_date = claim.get("submitted_at", "")[:10]
        if submitted_date == today_start:
            claim_num = claim.get("claim_number", "")
            if claim_num.startswith(f"CLM-{date_str}-"):
                try:
                    seq = int(claim_num.split("-")[-1])
                    today_claim_numbers.append(seq)
                except ValueError:
                    pass
    
    # Get next sequence number
    next_seq = max(today_claim_numbers, default=0) + 1
    
    # Format claim number
    claim_number = f"CLM-{date_str}-{next_seq:04d}"
    
    return claim_number


def _log_claim_modification(
    tenant_id: str,
    claim_id: str,
    user_id: str,
    action: str,
    old_status: str,
    new_status: str,
    timestamp: str,
) -> None:
    """
    Log claim modification to audit table
    
    Requirements: 7.6
    """
    try:
        get_audit_helper().log_data_modification_event(
            tenant_id=tenant_id,
            user_id=user_id,
            user_email="unknown",  # Email not available in this context
            resource_type="InsuranceClaim",
            resource_id=claim_id,
            action=action,
            ip_address=None,
            user_agent=None
        )
        
    except Exception as e:
        print(f"Audit logging error: {str(e)}")
        # Don't fail the main operation if audit logging fails


def _publish_claim_status_change_event(
    tenant_id: str,
    claim_id: str,
    claim_number: str,
    patient_id: str,
    patient_name: str,
    old_status: str,
    new_status: str,
    insurance_provider: str,
    claim_amount: str,
    timestamp: str,
) -> None:
    """
    Publish claim status change event to EventBridge
    
    Requirements: 7.3
    """
    try:
        event_detail = {
            "tenant_id": tenant_id,
            "claim_id": claim_id,
            "claim_number": claim_number,
            "patient_id": patient_id,
            "patient_name": patient_name,
            "old_status": old_status,
            "new_status": new_status,
            "insurance_provider": insurance_provider,
            "claim_amount": claim_amount,
            "timestamp": timestamp,
        }
        
        eventbridge_client.put_events(
            Entries=[
                {
                    "Source": "hospital.billing",
                    "DetailType": "claim.status.changed",
                    "Detail": json.dumps(event_detail),
                    "EventBusName": EVENT_BUS_NAME,
                }
            ]
        )
        
        print(f"Published claim status change event for claim {claim_id}: {old_status} -> {new_status}")
        
    except Exception as e:
        print(f"EventBridge publish error: {str(e)}")
        # Don't fail the main operation if event publishing fails


def _calculate_claim_approval_rate(
    tenant_id: str,
    start_date: str = None,
    end_date: str = None,
) -> Dict[str, Any]:
    """
    Calculate claim approval rate for a specified period
    
    Requirements: 7.4
    """
    try:
        # Query all claims
        all_claims = get_db_helper().query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#CLAIMS",
            scan_index_forward=False,
        )
        
        # Filter by date range if provided
        if start_date and end_date:
            all_claims = [
                claim for claim in all_claims
                if start_date <= claim.get("submitted_at", "")[:10] <= end_date
            ]
        
        # Count claims by status
        total_claims = len(all_claims)
        approved_claims = sum(1 for claim in all_claims if claim.get("status") == "Approved")
        rejected_claims = sum(1 for claim in all_claims if claim.get("status") == "Rejected")
        under_review_claims = sum(1 for claim in all_claims if claim.get("status") == "Under_Review")
        submitted_claims = sum(1 for claim in all_claims if claim.get("status") == "Submitted")
        
        # Calculate approval rate (only for finalized claims: Approved or Rejected)
        finalized_claims = approved_claims + rejected_claims
        approval_rate = (approved_claims / finalized_claims * 100) if finalized_claims > 0 else 0
        
        return {
            "total_claims": total_claims,
            "approved_claims": approved_claims,
            "rejected_claims": rejected_claims,
            "under_review_claims": under_review_claims,
            "submitted_claims": submitted_claims,
            "finalized_claims": finalized_claims,
            "approval_rate_percentage": round(approval_rate, 2),
            "date_range": {
                "start_date": start_date,
                "end_date": end_date,
            } if start_date and end_date else None,
        }
        
    except Exception as e:
        print(f"Approval rate calculation error: {str(e)}")
        return {
            "error": "Failed to calculate approval rate",
        }
