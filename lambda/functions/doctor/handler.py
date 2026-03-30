"""Doctor Service Lambda function handler"""
import os
import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, List
import boto3
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.dynamodb_helper import DynamoDBHelper
from utils.s3_helper import S3Helper
from utils.audit_helper import AuditHelper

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
    from utils.audit_helper import AuditHelper
    return AuditHelper(table_name=audit_table_name)

def get_s3_helper():
    """Get S3 helper with lazy initialization"""
    bucket_name = os.environ.get("BUCKET_NAME")
    if not bucket_name:
        raise ValueError("BUCKET_NAME must be provided or set in environment")
    return S3Helper(bucket_name=bucket_name)

# Initialize Bedrock client
bedrock_runtime = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "us-east-1"))


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for doctor service endpoints"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/patients/" in path:
        path_params = event.get("pathParameters", {})
        patient_id = path_params.get("patientId")
        
        if not patient_id:
            return ResponseFormatter.validation_error(
                message="patientId is required in path",
                request_id=request_id,
            )
        
        if path.endswith("/treatments"):
            if http_method == "GET":
                return handle_get_treatment_history(event, context)
        elif path.endswith("/lab-reports"):
            if http_method == "GET":
                return handle_get_lab_reports(event, context)
        elif path.endswith("/discharge-summary"):
            if http_method == "POST":
                return handle_generate_discharge_summary(event, context)
        elif "/discharge-summary/" in path:
            summary_id = path_params.get("summaryId")
            if http_method == "PUT":
                return handle_edit_discharge_summary(event, context)
            elif http_method == "POST" and path.endswith("/approve"):
                return handle_approve_discharge_summary(event, context)
        elif http_method == "GET":
            return handle_get_patient_record(event, context)
        elif http_method == "PUT":
            return handle_update_patient_record(event, context)
    
    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Read", resource_type="Patient")
def handle_get_patient_record(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle patient record retrieval with demographic data"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get patient_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    
    try:
        # Retrieve patient record from DynamoDB
        pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        sk = "METADATA"
        
        patient_item = get_db_helper().get_item(tenant_id, pk, sk)
        
        if not patient_item:
            return ResponseFormatter.not_found(
                message="Patient not found",
                request_id=request_id,
            )
        
        # Format patient data for response
        patient_data = {
            "patient_id": patient_item.get("patient_id"),
            "first_name": patient_item.get("first_name"),
            "last_name": patient_item.get("last_name"),
            "date_of_birth": patient_item.get("date_of_birth"),
            "gender": patient_item.get("gender"),
            "contact_phone": patient_item.get("contact_phone"),
            "contact_email": patient_item.get("contact_email"),
            "address": patient_item.get("address"),
            "emergency_contact": patient_item.get("emergency_contact"),
            "admission_date": patient_item.get("admission_date"),
            "discharge_date": patient_item.get("discharge_date"),
            "current_bed": patient_item.get("current_bed"),
            "created_at": patient_item.get("created_at"),
            "updated_at": patient_item.get("updated_at"),
        }
        
        return ResponseFormatter.success(
            data=patient_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Patient record retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve patient record",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Update", resource_type="Patient")
def handle_update_patient_record(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle patient record updates with validation"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get patient_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    # Validate that patient exists
    pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
    sk = "METADATA"
    
    existing_patient = get_db_helper().get_item(tenant_id, pk, sk)
    if not existing_patient:
        return ResponseFormatter.not_found(
            message="Patient not found",
            request_id=request_id,
        )
    
    try:
        # Build update expression dynamically based on provided fields
        update_parts = []
        expression_values = {}
        expression_names = {}
        
        # Allowed fields for update
        allowed_fields = [
            "first_name", "last_name", "date_of_birth", "gender",
            "contact_phone", "contact_email", "address", "emergency_contact",
            "current_bed", "discharge_date"
        ]
        
        for field in allowed_fields:
            if field in body:
                # Use expression attribute names to handle reserved words
                attr_name = f"#{field}"
                attr_value = f":{field}"
                expression_names[attr_name] = field
                expression_values[attr_value] = body[field]
                update_parts.append(f"{attr_name} = {attr_value}")
        
        if not update_parts:
            return ResponseFormatter.validation_error(
                message="No valid fields provided for update",
                request_id=request_id,
            )
        
        # Add updated_at timestamp
        expression_names["#updated_at"] = "updated_at"
        expression_values[":updated_at"] = datetime.utcnow().isoformat() + "Z"
        update_parts.append("#updated_at = :updated_at")
        
        # Build final update expression
        update_expression = "SET " + ", ".join(update_parts)
        
        # Update patient record
        updated_patient = get_db_helper().update_item(
            tenant_id=tenant_id,
            pk=pk,
            sk=sk,
            update_expression=update_expression,
            expression_attribute_names=expression_names,
            expression_attribute_values=expression_values,
        )
        
        # Format response
        patient_data = {
            "patient_id": updated_patient.get("patient_id"),
            "first_name": updated_patient.get("first_name"),
            "last_name": updated_patient.get("last_name"),
            "date_of_birth": updated_patient.get("date_of_birth"),
            "gender": updated_patient.get("gender"),
            "contact_phone": updated_patient.get("contact_phone"),
            "contact_email": updated_patient.get("contact_email"),
            "address": updated_patient.get("address"),
            "emergency_contact": updated_patient.get("emergency_contact"),
            "admission_date": updated_patient.get("admission_date"),
            "discharge_date": updated_patient.get("discharge_date"),
            "current_bed": updated_patient.get("current_bed"),
            "updated_at": updated_patient.get("updated_at"),
        }
        
        return ResponseFormatter.success(
            data=patient_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Patient record update error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to update patient record",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Read", resource_type="Treatment")
def handle_get_treatment_history(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle treatment history retrieval with chronological sorting"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get patient_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    
    try:
        # Verify patient exists
        pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        sk = "METADATA"
        patient_item = get_db_helper().get_item(tenant_id, pk, sk)
        
        if not patient_item:
            return ResponseFormatter.not_found(
                message="Patient not found",
                request_id=request_id,
            )
        
        # Query treatment records for this patient
        # Treatment records have SK pattern: TREATMENT#{timestamp}#{treatment_id}
        from boto3.dynamodb.conditions import Key
        
        result = get_db_helper().query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(pk) & Key("SK").begins_with("TREATMENT#"),
            scan_index_forward=False,  # Descending order (most recent first)
        )
        
        treatments = result.get("items", [])
        
        # Format treatment data
        treatment_list = []
        for treatment in treatments:
            treatment_data = {
                "treatment_id": treatment.get("treatment_id"),
                "doctor_id": treatment.get("doctor_id"),
                "treatment_type": treatment.get("treatment_type"),
                "diagnosis": treatment.get("diagnosis"),
                "medications": treatment.get("medications", []),
                "procedures": treatment.get("procedures", []),
                "notes": treatment.get("notes"),
                "timestamp": treatment.get("timestamp"),
            }
            treatment_list.append(treatment_data)
        
        return ResponseFormatter.success(
            data={
                "patient_id": patient_id,
                "treatments": treatment_list,
                "count": len(treatment_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Treatment history retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve treatment history",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Read", resource_type="LabReport")
def handle_get_lab_reports(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle lab reports retrieval with abnormal value highlighting"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    # Get patient_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    
    try:
        # Verify patient exists
        pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        sk = "METADATA"
        patient_item = get_db_helper().get_item(tenant_id, pk, sk)
        
        if not patient_item:
            return ResponseFormatter.not_found(
                message="Patient not found",
                request_id=request_id,
            )
        
        # Query lab reports for this patient
        # Lab reports have SK pattern: LAB#{timestamp}#{report_id}
        from boto3.dynamodb.conditions import Key
        
        result = get_db_helper().query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(pk) & Key("SK").begins_with("LAB#"),
            scan_index_forward=False,  # Descending order (most recent first)
        )
        
        lab_reports = result.get("items", [])
        
        # Format lab report data with abnormal value highlighting
        report_list = []
        for report in lab_reports:
            # Process results to highlight abnormal values
            results = report.get("results", {})
            processed_results = {}
            has_abnormal = False
            
            for test_name, test_data in results.items():
                is_abnormal = test_data.get("is_abnormal", False)
                if is_abnormal:
                    has_abnormal = True
                
                processed_results[test_name] = {
                    "value": test_data.get("value"),
                    "unit": test_data.get("unit"),
                    "normal_range": test_data.get("normal_range"),
                    "is_abnormal": is_abnormal,
                }
            
            report_data = {
                "report_id": report.get("report_id"),
                "test_type": report.get("test_type"),
                "results": processed_results,
                "has_abnormal_values": has_abnormal,
                "ordered_by": report.get("ordered_by"),
                "performed_at": report.get("performed_at"),
                "s3_document_key": report.get("s3_document_key"),
            }
            report_list.append(report_data)
        
        return ResponseFormatter.success(
            data={
                "patient_id": patient_id,
                "lab_reports": report_list,
                "count": len(report_list),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Lab reports retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve lab reports",
            request_id=request_id,
        )



@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Generate", resource_type="DischargeSummary")
def handle_generate_discharge_summary(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle AI-generated discharge summary generation
    
    Requirements: 5.1, 5.2, 5.3, 27.3
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    doctor_id = user_context.user_id
    
    # Get patient_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    
    try:
        # Fetch patient data
        patient_data = _fetch_patient_data(tenant_id, patient_id)
        
        if not patient_data:
            return ResponseFormatter.not_found(
                message="Patient not found",
                request_id=request_id,
            )
        
        # Fetch treatments, medications, and lab reports
        treatments = _fetch_patient_treatments(tenant_id, patient_id)
        lab_reports = _fetch_patient_lab_reports(tenant_id, patient_id)
        
        # Generate AI summary using Amazon Bedrock
        import time
        start_time = time.time()
        
        ai_summary = _generate_ai_summary_with_bedrock(
            patient_data=patient_data,
            treatments=treatments,
            lab_reports=lab_reports,
        )
        
        generation_time = time.time() - start_time
        
        # Verify generation completed within 10 seconds (Requirement 5.3)
        if generation_time > 10:
            print(f"Warning: Summary generation took {generation_time:.2f} seconds (exceeds 10s requirement)")
        
        # Create discharge summary record in DynamoDB
        summary_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        summary_record = {
            "PK": f"TENANT#{tenant_id}#PATIENT#{patient_id}",
            "SK": f"DISCHARGE_SUMMARY#{timestamp}#{summary_id}",
            "GSI1PK": f"TENANT#{tenant_id}#DISCHARGE_SUMMARIES",
            "GSI1SK": f"DATE#{timestamp[:10]}",
            "summary_id": summary_id,
            "patient_id": patient_id,
            "tenant_id": tenant_id,
            "generated_by": doctor_id,
            "ai_generated_content": ai_summary,
            "edited_content": None,
            "final_content": None,
            "status": "draft",  # draft, approved
            "ai_disclaimer_acknowledged": False,
            "generation_time_seconds": Decimal(str(round(generation_time, 2))),
            "created_at": timestamp,
            "updated_at": timestamp,
            "approved_at": None,
            "approved_by": None,
        }
        
        get_db_helper().put_item(tenant_id, summary_record)
        
        # Return response with AI disclaimer (Requirement 5.5, 27.3)
        return ResponseFormatter.success(
            data={
                "summary_id": summary_id,
                "patient_id": patient_id,
                "ai_generated_content": ai_summary,
                "status": "draft",
                "generation_time_seconds": float(round(generation_time, 2)),
                "created_at": timestamp,
                "ai_disclaimer": {
                    "message": "This discharge summary was generated by AI and requires doctor review and approval before finalization. AI provides operational recommendations only, not medical diagnosis.",
                    "requires_acknowledgment": True,
                    "requires_human_approval": True,
                },
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Discharge summary generation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to generate discharge summary",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Edit", resource_type="DischargeSummary")
def handle_edit_discharge_summary(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle editing of AI-generated discharge summary
    
    Requirements: 5.4, 27.4
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    doctor_id = user_context.user_id
    
    # Get patient_id and summary_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    summary_id = path_params.get("summaryId")
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    edited_content = body.get("edited_content")
    ai_disclaimer_acknowledged = body.get("ai_disclaimer_acknowledged", False)
    
    if not edited_content:
        return ResponseFormatter.validation_error(
            message="edited_content is required",
            request_id=request_id,
        )
    
    try:
        # Find the discharge summary
        from boto3.dynamodb.conditions import Key
        
        pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        result = get_db_helper().query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(pk) & Key("SK").begins_with("DISCHARGE_SUMMARY#"),
        )
        
        summaries = result.get("items", [])
        summary = next((s for s in summaries if s.get("summary_id") == summary_id), None)
        
        if not summary:
            return ResponseFormatter.not_found(
                message="Discharge summary not found",
                request_id=request_id,
            )
        
        # Update the summary with edited content
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        update_expression = "SET edited_content = :edited_content, ai_disclaimer_acknowledged = :ack, updated_at = :updated_at"
        expression_values = {
            ":edited_content": edited_content,
            ":ack": ai_disclaimer_acknowledged,
            ":updated_at": timestamp,
        }
        
        updated_summary = get_db_helper().update_item(
            tenant_id=tenant_id,
            pk=summary["PK"],
            sk=summary["SK"],
            update_expression=update_expression,
            expression_attribute_values=expression_values,
        )
        
        return ResponseFormatter.success(
            data={
                "summary_id": summary_id,
                "patient_id": patient_id,
                "ai_generated_content": updated_summary.get("ai_generated_content"),
                "edited_content": edited_content,
                "status": updated_summary.get("status"),
                "ai_disclaimer_acknowledged": ai_disclaimer_acknowledged,
                "updated_at": timestamp,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Discharge summary edit error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to edit discharge summary",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Doctor", "Administrator"])
@audit_log(action="Approve", resource_type="DischargeSummary")
def handle_approve_discharge_summary(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle approval and finalization of discharge summary
    
    Requirements: 5.4, 5.6, 27.4, 27.5
    """
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    doctor_id = user_context.user_id
    
    # Get patient_id and summary_id from path parameters
    path_params = event.get("pathParameters", {})
    patient_id = path_params.get("patientId")
    summary_id = path_params.get("summaryId")
    
    # Parse request body
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return ResponseFormatter.validation_error(
            message="Invalid JSON in request body",
            request_id=request_id,
        )
    
    ai_recommendation_rating = body.get("ai_recommendation_rating")  # Optional feedback (Requirement 27.6)
    
    try:
        # Find the discharge summary
        from boto3.dynamodb.conditions import Key
        
        pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        result = get_db_helper().query(
            tenant_id=tenant_id,
            key_condition_expression=Key("PK").eq(pk) & Key("SK").begins_with("DISCHARGE_SUMMARY#"),
        )
        
        summaries = result.get("items", [])
        summary = next((s for s in summaries if s.get("summary_id") == summary_id), None)
        
        if not summary:
            return ResponseFormatter.not_found(
                message="Discharge summary not found",
                request_id=request_id,
            )
        
        # Verify AI disclaimer was acknowledged (Requirement 27.2)
        if not summary.get("ai_disclaimer_acknowledged"):
            return ResponseFormatter.validation_error(
                message="AI disclaimer must be acknowledged before approval",
                request_id=request_id,
            )
        
        # Use edited content if available, otherwise use AI-generated content
        final_content = summary.get("edited_content") or summary.get("ai_generated_content")
        
        # Store final approved summary in S3 with encryption (Requirement 5.6)
        year = datetime.utcnow().year
        month = datetime.utcnow().strftime("%m")
        s3_key = f"discharge-summaries/{year}/{month}/{patient_id}/{summary_id}.txt"
        
        get_s3_helper().upload_file(
            tenant_id=tenant_id,
            file_content=final_content.encode("utf-8"),
            key=s3_key,
            content_type="text/plain",
            metadata={
                "patient_id": patient_id,
                "summary_id": summary_id,
                "approved_by": doctor_id,
                "approved_at": datetime.utcnow().isoformat() + "Z",
            },
        )
        
        # Update summary status to approved
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        update_parts = [
            "final_content = :final_content",
            "#status = :status",
            "approved_at = :approved_at",
            "approved_by = :approved_by",
            "s3_document_key = :s3_key",
            "updated_at = :updated_at",
        ]
        
        expression_values = {
            ":final_content": final_content,
            ":status": "approved",
            ":approved_at": timestamp,
            ":approved_by": doctor_id,
            ":s3_key": s3_key,
            ":updated_at": timestamp,
        }
        
        expression_names = {
            "#status": "status",
        }
        
        # Add rating if provided (Requirement 27.6)
        if ai_recommendation_rating is not None:
            update_parts.append("ai_recommendation_rating = :rating")
            expression_values[":rating"] = ai_recommendation_rating
        
        update_expression = "SET " + ", ".join(update_parts)
        
        updated_summary = get_db_helper().update_item(
            tenant_id=tenant_id,
            pk=summary["PK"],
            sk=summary["SK"],
            update_expression=update_expression,
            expression_attribute_names=expression_names,
            expression_attribute_values=expression_values,
        )
        
        # Log AI recommendation acceptance to audit log (Requirement 27.5)
        get_audit_helper().log_system_event(
            tenant_id=tenant_id,
            event_type="AI_Recommendation",
            action="AI_RECOMMENDATION_APPROVED",
            resource_type="DischargeSummary",
            resource_id=summary_id,
            user_id=doctor_id,
            user_email=user_context.email,
            metadata={
                "patient_id": patient_id,
                "summary_id": summary_id,
                "ai_recommendation_rating": ai_recommendation_rating,
                "was_edited": summary.get("edited_content") is not None,
                "ip_address": event.get("requestContext", {}).get("identity", {}).get("sourceIp", "unknown"),
                "user_agent": event.get("headers", {}).get("User-Agent", "unknown"),
            }
        )
        
        return ResponseFormatter.success(
            data={
                "summary_id": summary_id,
                "patient_id": patient_id,
                "status": "approved",
                "final_content": final_content,
                "s3_document_key": s3_key,
                "approved_at": timestamp,
                "approved_by": doctor_id,
                "ai_recommendation_logged": True,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Discharge summary approval error: {str(e)}")
        import traceback
        traceback.print_exc()
        return ResponseFormatter.internal_error(
            message="Failed to approve discharge summary",
            request_id=request_id,
        )


def _fetch_patient_data(tenant_id: str, patient_id: str) -> Dict[str, Any]:
    """Fetch patient demographic data"""
    pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
    sk = "METADATA"
    return get_db_helper().get_item(tenant_id, pk, sk)


def _fetch_patient_treatments(tenant_id: str, patient_id: str) -> List[Dict[str, Any]]:
    """Fetch patient treatment history"""
    from boto3.dynamodb.conditions import Key
    
    pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
    result = get_db_helper().query(
        tenant_id=tenant_id,
        key_condition_expression=Key("PK").eq(pk) & Key("SK").begins_with("TREATMENT#"),
        scan_index_forward=False,  # Most recent first
    )
    
    return result.get("items", [])


def _fetch_patient_lab_reports(tenant_id: str, patient_id: str) -> List[Dict[str, Any]]:
    """Fetch patient lab reports"""
    from boto3.dynamodb.conditions import Key
    
    pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
    result = get_db_helper().query(
        tenant_id=tenant_id,
        key_condition_expression=Key("PK").eq(pk) & Key("SK").begins_with("LAB#"),
        scan_index_forward=False,  # Most recent first
    )
    
    return result.get("items", [])


def _generate_ai_summary_with_bedrock(
    patient_data: Dict[str, Any],
    treatments: List[Dict[str, Any]],
    lab_reports: List[Dict[str, Any]],
) -> str:
    """
    Generate discharge summary using Amazon Bedrock (Claude 3)
    
    Requirements: 5.1, 5.2
    """
    
    # Build context for the LLM
    patient_info = f"""
Patient Information:
- Name: {patient_data.get('first_name')} {patient_data.get('last_name')}
- Date of Birth: {patient_data.get('date_of_birth')}
- Gender: {patient_data.get('gender')}
- Admission Date: {patient_data.get('admission_date')}
"""
    
    # Format treatments
    treatments_text = "Treatment History:\n"
    if treatments:
        for treatment in treatments[:5]:  # Limit to most recent 5
            treatments_text += f"""
- Date: {treatment.get('timestamp')}
  Type: {treatment.get('treatment_type')}
  Diagnosis: {treatment.get('diagnosis')}
  Medications: {', '.join([m.get('name', 'Unknown') for m in treatment.get('medications', [])])}
  Notes: {treatment.get('notes', 'None')}
"""
    else:
        treatments_text += "No treatment records available.\n"
    
    # Format lab reports
    lab_reports_text = "Laboratory Results:\n"
    if lab_reports:
        for report in lab_reports[:3]:  # Limit to most recent 3
            lab_reports_text += f"""
- Date: {report.get('performed_at')}
  Test Type: {report.get('test_type')}
  Results:
"""
            results = report.get('results', {})
            for test_name, test_data in results.items():
                abnormal_flag = " (ABNORMAL)" if test_data.get('is_abnormal') else ""
                lab_reports_text += f"    {test_name}: {test_data.get('value')} {test_data.get('unit')}{abnormal_flag}\n"
    else:
        lab_reports_text += "No laboratory results available.\n"
    
    # Create prompt for Claude
    prompt = f"""You are a medical documentation assistant. Generate a professional discharge summary based on the following patient information.

{patient_info}

{treatments_text}

{lab_reports_text}

Please generate a comprehensive discharge summary that includes:
1. Patient diagnosis
2. Treatment provided during hospitalization
3. Medications prescribed
4. Follow-up instructions

Format the summary in a clear, professional medical documentation style. Be concise but thorough."""
    
    # Call Bedrock API with Claude 3
    try:
        model_id = "anthropic.claude-3-sonnet-20240229-v1:0"
        
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            "temperature": 0.3,  # Lower temperature for more consistent medical documentation
        }
        
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=json.dumps(request_body),
        )
        
        response_body = json.loads(response["body"].read())
        
        # Extract the generated text from Claude's response
        ai_summary = response_body["content"][0]["text"]
        
        return ai_summary
        
    except Exception as e:
        print(f"Bedrock API error: {str(e)}")
        # Fallback to a basic template if Bedrock fails
        return _generate_fallback_summary(patient_data, treatments, lab_reports)


def _generate_fallback_summary(
    patient_data: Dict[str, Any],
    treatments: List[Dict[str, Any]],
    lab_reports: List[Dict[str, Any]],
) -> str:
    """Generate a basic discharge summary template as fallback"""
    
    summary = f"""DISCHARGE SUMMARY

Patient: {patient_data.get('first_name')} {patient_data.get('last_name')}
Date of Birth: {patient_data.get('date_of_birth')}
Admission Date: {patient_data.get('admission_date')}
Discharge Date: {datetime.utcnow().strftime('%Y-%m-%d')}

DIAGNOSIS:
"""
    
    if treatments:
        latest_treatment = treatments[0]
        summary += f"{latest_treatment.get('diagnosis', 'Not specified')}\n\n"
    else:
        summary += "Not specified\n\n"
    
    summary += "TREATMENT PROVIDED:\n"
    if treatments:
        for treatment in treatments[:3]:
            summary += f"- {treatment.get('treatment_type')}: {treatment.get('notes', 'No details')}\n"
    else:
        summary += "No treatment records available\n"
    
    summary += "\nMEDICATIONS PRESCRIBED:\n"
    medications_set = set()
    for treatment in treatments:
        for med in treatment.get('medications', []):
            medications_set.add(med.get('name', 'Unknown'))
    
    if medications_set:
        for med in medications_set:
            summary += f"- {med}\n"
    else:
        summary += "None prescribed\n"
    
    summary += "\nFOLLOW-UP INSTRUCTIONS:\n"
    summary += "- Schedule follow-up appointment in 2 weeks\n"
    summary += "- Continue prescribed medications as directed\n"
    summary += "- Contact physician if symptoms worsen\n"
    
    summary += "\n[Note: This is an AI-generated summary template. Please review and edit as needed.]\n"
    
    return summary
