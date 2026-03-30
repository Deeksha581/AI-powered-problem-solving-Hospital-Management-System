"""Report generation handlers for AI service"""
import os
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List
from utils.response_formatter import ResponseFormatter
from utils.decorators import require_tenant
from utils.dynamodb_helper import DynamoDBHelper
from report_functions import (
    generate_weekly_report,
    generate_monthly_report,
    send_report_email,
    get_hospital_owner_emails,
)

TABLE_NAME = os.environ.get("TABLE_NAME")
db_helper = DynamoDBHelper(table_name=TABLE_NAME)


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_generate_report(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle manual report generation request"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Parse request body
        body = json.loads(event.get("body", "{}"))
        report_type = body.get("report_type", "weekly")  # weekly or monthly
        
        if report_type not in ["weekly", "monthly"]:
            return ResponseFormatter.validation_error(
                message="report_type must be 'weekly' or 'monthly'",
                request_id=request_id,
            )
        
        # Generate the report
        if report_type == "weekly":
            result = generate_weekly_report_for_tenant(tenant_id)
        else:
            result = generate_monthly_report_for_tenant(tenant_id)
        
        if not result.get("success"):
            return ResponseFormatter.internal_error(
                message=f"Failed to generate {report_type} report: {result.get('error', 'Unknown error')}",
                request_id=request_id,
            )
        
        # Store report metadata in DynamoDB
        store_report_metadata(tenant_id, result)
        
        # Send report via email
        owner_emails = get_hospital_owner_emails(tenant_id, db_helper)
        if owner_emails:
            email_result = send_report_email(
                tenant_id=tenant_id,
                report_type=report_type,
                report_s3_key=result.get("s3_key"),
                recipient_emails=owner_emails,
                report_period=result.get("period"),
            )
            result["email_delivery"] = email_result
        
        return ResponseFormatter.success(
            data={
                "message": f"{report_type.capitalize()} report generated successfully",
                "report_id": result.get("report_id"),
                "report_type": report_type,
                "period": result.get("period"),
                "s3_key": result.get("s3_key"),
                "generated_at": result.get("generated_at"),
                "email_sent": len(owner_emails) > 0,
                "recipients_count": len(owner_emails),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Report generation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to generate report",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_reports(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle report list retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get query parameters
        query_params = event.get("queryStringParameters") or {}
        report_type = query_params.get("report_type")  # Optional filter
        limit = int(query_params.get("limit", "20"))
        
        # Query reports from DynamoDB
        reports = get_reports_list(tenant_id, report_type, limit)
        
        return ResponseFormatter.success(
            data={
                "reports": reports,
                "count": len(reports),
                "report_type_filter": report_type,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Report retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve reports",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_report_download_url(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle report download URL generation"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get report_id from path parameters
        path_params = event.get("pathParameters", {})
        report_id = path_params.get("reportId")
        
        if not report_id:
            return ResponseFormatter.validation_error(
                message="reportId is required in path",
                request_id=request_id,
            )
        
        # Get report metadata from DynamoDB
        report = get_report_metadata(tenant_id, report_id)
        
        if not report:
            return ResponseFormatter.not_found(
                message="Report not found",
                request_id=request_id,
            )
        
        # Generate presigned URL for download (valid for 1 hour)
        import boto3
        s3_client = boto3.client("s3")
        bucket_name = os.environ.get("BUCKET_NAME")
        
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket_name, 'Key': report.get("s3_key")},
            ExpiresIn=3600,  # 1 hour
        )
        
        return ResponseFormatter.success(
            data={
                "report_id": report_id,
                "download_url": presigned_url,
                "expires_in_seconds": 3600,
                "report_type": report.get("report_type"),
                "generated_at": report.get("generated_at"),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Report download URL generation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to generate download URL",
            request_id=request_id,
        )


def handle_scheduled_report_generation(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle scheduled report generation (called by EventBridge)"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    try:
        # Extract details from EventBridge event
        detail = event.get("detail", {})
        report_type = detail.get("report_type")  # weekly or monthly
        tenant_id = detail.get("tenant_id")
        
        if not tenant_id or not report_type:
            return ResponseFormatter.validation_error(
                message="tenant_id and report_type are required",
                request_id=request_id,
            )
        
        # Generate the report
        if report_type == "weekly":
            result = generate_weekly_report_for_tenant(tenant_id)
        elif report_type == "monthly":
            result = generate_monthly_report_for_tenant(tenant_id)
        else:
            return ResponseFormatter.validation_error(
                message="report_type must be 'weekly' or 'monthly'",
                request_id=request_id,
            )
        
        if not result.get("success"):
            return ResponseFormatter.internal_error(
                message=f"Failed to generate {report_type} report: {result.get('error', 'Unknown error')}",
                request_id=request_id,
            )
        
        # Store report metadata in DynamoDB
        store_report_metadata(tenant_id, result)
        
        # Send report via email
        owner_emails = get_hospital_owner_emails(tenant_id, db_helper)
        if owner_emails:
            email_result = send_report_email(
                tenant_id=tenant_id,
                report_type=report_type,
                report_s3_key=result.get("s3_key"),
                recipient_emails=owner_emails,
                report_period=result.get("period"),
            )
            result["email_delivery"] = email_result
        
        return ResponseFormatter.success(
            data={
                "message": f"Scheduled {report_type} report generated successfully",
                "tenant_id": tenant_id,
                "report_id": result.get("report_id"),
                "report_type": report_type,
                "period": result.get("period"),
                "generated_at": result.get("generated_at"),
                "email_sent": len(owner_emails) > 0,
                "recipients_count": len(owner_emails),
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Scheduled report generation error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to generate scheduled report",
            request_id=request_id,
        )


def generate_weekly_report_for_tenant(tenant_id: str) -> Dict[str, Any]:
    """Generate weekly report for a tenant by collecting all necessary data"""
    
    try:
        # Collect KPIs
        kpis = collect_current_kpis(tenant_id)
        
        # Collect predictions
        predictions = collect_predictions(tenant_id)
        
        # Collect anomalies from the past week
        anomalies = collect_recent_anomalies(tenant_id, days=7)
        
        # Collect recommendations from the past week
        recommendations = collect_recent_recommendations(tenant_id, days=7)
        
        # Generate the report
        result = generate_weekly_report(
            tenant_id=tenant_id,
            kpis=kpis,
            predictions=predictions,
            anomalies=anomalies,
            recommendations=recommendations,
        )
        
        return result
        
    except Exception as e:
        print(f"Error generating weekly report for tenant {tenant_id}: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def generate_monthly_report_for_tenant(tenant_id: str) -> Dict[str, Any]:
    """Generate monthly report for a tenant by collecting all necessary data"""
    
    try:
        # Collect KPIs
        kpis = collect_monthly_kpis(tenant_id)
        
        # Collect predictions
        predictions = collect_predictions(tenant_id)
        
        # Collect anomalies from the past month
        anomalies = collect_recent_anomalies(tenant_id, days=30)
        
        # Collect recommendations from the past month
        recommendations = collect_recent_recommendations(tenant_id, days=30)
        
        # Collect trends
        trends = collect_monthly_trends(tenant_id)
        
        # Generate the report
        result = generate_monthly_report(
            tenant_id=tenant_id,
            kpis=kpis,
            predictions=predictions,
            anomalies=anomalies,
            recommendations=recommendations,
            trends=trends,
        )
        
        return result
        
    except Exception as e:
        print(f"Error generating monthly report for tenant {tenant_id}: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def collect_current_kpis(tenant_id: str) -> Dict[str, Any]:
    """Collect current KPIs for the report"""
    
    try:
        # Import KPI calculation functions from admin handler
        from lambda.functions.admin.handler import (
            calculate_bed_occupancy,
            calculate_patient_count,
            calculate_pending_billing,
            identify_critical_inventory,
        )
        
        return {
            "bed_occupancy_percentage": calculate_bed_occupancy(tenant_id),
            "patient_count_today": calculate_patient_count(tenant_id),
            "pending_billing_amount": calculate_pending_billing(tenant_id),
            "critical_inventory_items": identify_critical_inventory(tenant_id),
        }
        
    except Exception as e:
        print(f"Error collecting KPIs: {str(e)}")
        return {}


def collect_monthly_kpis(tenant_id: str) -> Dict[str, Any]:
    """Collect monthly KPIs for the report"""
    
    try:
        # Get current KPIs
        kpis = collect_current_kpis(tenant_id)
        
        # Add monthly-specific metrics
        # Calculate total patients for the month
        first_day_this_month = datetime.utcnow().date().replace(day=1)
        last_day_last_month = first_day_this_month - timedelta(days=1)
        first_day_last_month = last_day_last_month.replace(day=1)
        
        # Query patients admitted in the last month
        patients = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        total_patients_month = 0
        for patient in patients:
            admission_date_str = patient.get("admission_date", "")
            if admission_date_str:
                try:
                    admission_date = datetime.fromisoformat(admission_date_str.replace("Z", "")).date()
                    if first_day_last_month <= admission_date <= last_day_last_month:
                        total_patients_month += 1
                except ValueError:
                    continue
        
        kpis["total_patients_month"] = total_patients_month
        
        # Calculate total revenue for the month (sum of paid invoices)
        payments = db_helper.query_gsi2(
            tenant_id=tenant_id,
            gsi2pk=f"TENANT#{tenant_id}#PAYMENTS",
        )
        
        total_revenue = 0.0
        for payment in payments:
            timestamp_str = payment.get("timestamp", "")
            if timestamp_str:
                try:
                    payment_date = datetime.fromisoformat(timestamp_str.replace("Z", "")).date()
                    if first_day_last_month <= payment_date <= last_day_last_month:
                        amount = payment.get("amount", 0)
                        total_revenue += float(amount)
                except ValueError:
                    continue
        
        kpis["total_revenue_month"] = round(total_revenue, 2)
        
        return kpis
        
    except Exception as e:
        print(f"Error collecting monthly KPIs: {str(e)}")
        return collect_current_kpis(tenant_id)


def collect_predictions(tenant_id: str) -> Dict[str, Any]:
    """Collect AI predictions for the report"""
    
    try:
        # Import prediction functions
        from lambda.functions.ai.handler import (
            get_patient_inflow_predictions,
            get_bed_occupancy_predictions,
        )
        
        return {
            "patient_inflow": get_patient_inflow_predictions(tenant_id),
            "bed_occupancy": get_bed_occupancy_predictions(tenant_id),
        }
        
    except Exception as e:
        print(f"Error collecting predictions: {str(e)}")
        return {}


def collect_recent_anomalies(tenant_id: str, days: int = 7) -> List[Dict[str, Any]]:
    """Collect anomalies from the past N days"""
    
    try:
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Query anomalies using GSI1
        anomalies = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#ANOMALIES",
        )
        
        # Filter by date range
        recent_anomalies = []
        for anomaly in anomalies:
            detected_at_str = anomaly.get("detected_at", "")
            if detected_at_str:
                try:
                    detected_at = datetime.fromisoformat(detected_at_str.replace("Z", ""))
                    if start_date <= detected_at <= end_date:
                        recent_anomalies.append({
                            "anomaly_id": anomaly.get("anomaly_id"),
                            "anomaly_type": anomaly.get("anomaly_type"),
                            "description": anomaly.get("description"),
                            "severity": anomaly.get("severity"),
                            "detected_at": detected_at_str,
                            "status": anomaly.get("status"),
                        })
                except ValueError:
                    continue
        
        return recent_anomalies
        
    except Exception as e:
        print(f"Error collecting anomalies: {str(e)}")
        return []


def collect_recent_recommendations(tenant_id: str, days: int = 7) -> List[Dict[str, Any]]:
    """Collect AI recommendations from the past N days"""
    
    try:
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Query staff scheduling recommendations
        recommendations = []
        
        staff_recs = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#STAFF_RECOMMENDATIONS",
        )
        
        for rec in staff_recs:
            generated_at_str = rec.get("generated_at", "")
            if generated_at_str:
                try:
                    generated_at = datetime.fromisoformat(generated_at_str.replace("Z", ""))
                    if start_date <= generated_at <= end_date:
                        recommendations.append({
                            "recommendation_id": rec.get("recommendation_id"),
                            "recommendation_type": "Staff Scheduling",
                            "summary": f"Staffing recommendations for {rec.get('target_start_date')} to {rec.get('target_end_date')}",
                            "status": rec.get("status"),
                            "generated_at": generated_at_str,
                        })
                except ValueError:
                    continue
        
        return recommendations
        
    except Exception as e:
        print(f"Error collecting recommendations: {str(e)}")
        return []


def collect_monthly_trends(tenant_id: str) -> Dict[str, Any]:
    """Collect monthly trends for comparison"""
    
    try:
        # This is a simplified version - in production, you'd compare with previous months
        return {
            "bed_occupancy_trend": "Stable",
            "patient_count_trend": "Increasing",
            "revenue_trend": "Stable",
            "billing_trend": "Decreasing",
            "inventory_trend": "Stable",
            "overall_trend": "stable",
        }
        
    except Exception as e:
        print(f"Error collecting trends: {str(e)}")
        return {}


def store_report_metadata(tenant_id: str, report_result: Dict[str, Any]):
    """Store report metadata in DynamoDB"""
    
    try:
        import uuid
        from decimal import Decimal
        
        report_id = report_result.get("report_id")
        report_type = report_result.get("report_type")
        period = report_result.get("period", {})
        
        report_item = {
            "PK": f"TENANT#{tenant_id}#REPORT#{report_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#REPORTS",
            "GSI1SK": f"TYPE#{report_type}#DATE#{report_result.get('generated_at')}",
            "report_id": report_id,
            "tenant_id": tenant_id,
            "report_type": report_type,
            "period": period,
            "s3_key": report_result.get("s3_key"),
            "generated_at": report_result.get("generated_at"),
            "file_size_bytes": Decimal(str(report_result.get("file_size_bytes", 0))),
            "status": "completed",
        }
        
        db_helper.put_item(tenant_id, report_item)
        print(f"Report metadata stored: {report_id}")
        
    except Exception as e:
        print(f"Error storing report metadata: {str(e)}")


def get_reports_list(tenant_id: str, report_type: str = None, limit: int = 20) -> List[Dict[str, Any]]:
    """Get list of reports for a tenant"""
    
    try:
        # Query reports using GSI1
        if report_type:
            reports = db_helper.query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#REPORTS",
                gsi1sk_begins_with=f"TYPE#{report_type}#",
            )
        else:
            reports = db_helper.query_gsi1(
                tenant_id=tenant_id,
                gsi1pk=f"TENANT#{tenant_id}#REPORTS",
            )
        
        # Sort by generated_at (most recent first) and limit
        sorted_reports = sorted(
            reports,
            key=lambda x: x.get("generated_at", ""),
            reverse=True,
        )[:limit]
        
        # Format response
        formatted_reports = []
        for report in sorted_reports:
            formatted_reports.append({
                "report_id": report.get("report_id"),
                "report_type": report.get("report_type"),
                "period": report.get("period"),
                "generated_at": report.get("generated_at"),
                "status": report.get("status"),
                "file_size_bytes": int(report.get("file_size_bytes", 0)),
            })
        
        return formatted_reports
        
    except Exception as e:
        print(f"Error getting reports list: {str(e)}")
        return []


def get_report_metadata(tenant_id: str, report_id: str) -> Dict[str, Any]:
    """Get report metadata from DynamoDB"""
    
    try:
        pk = f"TENANT#{tenant_id}#REPORT#{report_id}"
        sk = "METADATA"
        
        report = db_helper.get_item(tenant_id, pk, sk)
        
        return report if report else None
        
    except Exception as e:
        print(f"Error getting report metadata: {str(e)}")
        return None
