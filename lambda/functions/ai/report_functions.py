"""Report generation functions for automated operational reports"""
import os
import json
import boto3
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from decimal import Decimal
from io import BytesIO
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# Initialize AWS clients
s3_client = boto3.client("s3")
ses_client = boto3.client("ses")

BUCKET_NAME = os.environ.get("BUCKET_NAME")
FROM_EMAIL = os.environ.get("FROM_EMAIL", "noreply@hospital-system.com")


def generate_weekly_report(
    tenant_id: str,
    kpis: Dict[str, Any],
    predictions: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate weekly operational report with KPIs, trends, anomalies, and recommendations"""
    
    try:
        # Calculate report period (last 7 days)
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=6)
        
        # Create report metadata
        report_id = str(uuid.uuid4())
        report_date = datetime.utcnow().isoformat() + "Z"
        week_number = end_date.isocalendar()[1]
        year = end_date.year
        
        # Generate PDF report
        pdf_buffer = create_weekly_report_pdf(
            tenant_id=tenant_id,
            start_date=start_date,
            end_date=end_date,
            week_number=week_number,
            year=year,
            kpis=kpis,
            predictions=predictions,
            anomalies=anomalies,
            recommendations=recommendations,
        )
        
        # Store report in S3
        s3_key = f"tenants/{tenant_id}/reports/weekly/{year}/week-{week_number}.pdf"
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=s3_key,
            Body=pdf_buffer.getvalue(),
            ContentType="application/pdf",
            ServerSideEncryption="AES256",
            Metadata={
                "report_id": report_id,
                "report_type": "weekly",
                "tenant_id": tenant_id,
                "week_number": str(week_number),
                "year": str(year),
                "generated_at": report_date,
            },
        )
        
        print(f"Weekly report stored in S3: {s3_key}")
        
        return {
            "success": True,
            "report_id": report_id,
            "report_type": "weekly",
            "period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "week_number": week_number,
                "year": year,
            },
            "s3_key": s3_key,
            "generated_at": report_date,
            "file_size_bytes": len(pdf_buffer.getvalue()),
        }
        
    except Exception as e:
        print(f"Error generating weekly report: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def generate_monthly_report(
    tenant_id: str,
    kpis: Dict[str, Any],
    predictions: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
    trends: Dict[str, Any],
) -> Dict[str, Any]:
    """Generate monthly operational report with comprehensive analytics"""
    
    try:
        # Calculate report period (last month)
        today = datetime.utcnow().date()
        first_day_this_month = today.replace(day=1)
        last_day_last_month = first_day_this_month - timedelta(days=1)
        first_day_last_month = last_day_last_month.replace(day=1)
        
        month = last_day_last_month.month
        year = last_day_last_month.year
        
        # Create report metadata
        report_id = str(uuid.uuid4())
        report_date = datetime.utcnow().isoformat() + "Z"
        
        # Generate PDF report
        pdf_buffer = create_monthly_report_pdf(
            tenant_id=tenant_id,
            start_date=first_day_last_month,
            end_date=last_day_last_month,
            month=month,
            year=year,
            kpis=kpis,
            predictions=predictions,
            anomalies=anomalies,
            recommendations=recommendations,
            trends=trends,
        )
        
        # Store report in S3
        s3_key = f"tenants/{tenant_id}/reports/monthly/{year}/{month:02d}.pdf"
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=s3_key,
            Body=pdf_buffer.getvalue(),
            ContentType="application/pdf",
            ServerSideEncryption="AES256",
            Metadata={
                "report_id": report_id,
                "report_type": "monthly",
                "tenant_id": tenant_id,
                "month": str(month),
                "year": str(year),
                "generated_at": report_date,
            },
        )
        
        print(f"Monthly report stored in S3: {s3_key}")
        
        return {
            "success": True,
            "report_id": report_id,
            "report_type": "monthly",
            "period": {
                "start_date": first_day_last_month.isoformat(),
                "end_date": last_day_last_month.isoformat(),
                "month": month,
                "year": year,
            },
            "s3_key": s3_key,
            "generated_at": report_date,
            "file_size_bytes": len(pdf_buffer.getvalue()),
        }
        
    except Exception as e:
        print(f"Error generating monthly report: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def create_weekly_report_pdf(
    tenant_id: str,
    start_date,
    end_date,
    week_number: int,
    year: int,
    kpis: Dict[str, Any],
    predictions: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
) -> BytesIO:
    """Create PDF document for weekly report"""
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a237e'),
        spaceAfter=30,
        alignment=TA_CENTER,
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#283593'),
        spaceAfter=12,
        spaceBefore=12,
    )
    
    # Title
    title = Paragraph(f"Weekly Operational Report<br/>Week {week_number}, {year}", title_style)
    story.append(title)
    story.append(Spacer(1, 0.2 * inch))
    
    # Report period
    period_text = f"<b>Report Period:</b> {start_date.strftime('%B %d, %Y')} - {end_date.strftime('%B %d, %Y')}"
    story.append(Paragraph(period_text, styles['Normal']))
    story.append(Spacer(1, 0.3 * inch))
    
    # Key Performance Indicators
    story.append(Paragraph("Key Performance Indicators", heading_style))
    kpi_data = [
        ['Metric', 'Value'],
        ['Bed Occupancy', f"{kpis.get('bed_occupancy_percentage', 0)}%"],
        ['Patient Count (Today)', str(kpis.get('patient_count_today', 0))],
        ['Pending Billing', f"${kpis.get('pending_billing_amount', 0)}"],
        ['Critical Inventory Items', str(len(kpis.get('critical_inventory_items', [])))],
    ]
    
    kpi_table = Table(kpi_data, colWidths=[3 * inch, 2 * inch])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3f51b5')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 0.3 * inch))
    
    # Predictions Summary
    story.append(Paragraph("AI Predictions (Next 7 Days)", heading_style))
    
    patient_inflow = predictions.get('patient_inflow', [])
    if patient_inflow:
        avg_predicted_admissions = sum(p.get('predicted_admissions', 0) for p in patient_inflow) / len(patient_inflow)
        story.append(Paragraph(f"<b>Average Predicted Daily Admissions:</b> {avg_predicted_admissions:.1f} patients", styles['Normal']))
    
    bed_occupancy = predictions.get('bed_occupancy', [])
    if bed_occupancy:
        max_predicted_occupancy = max(p.get('predicted_occupancy_percentage', 0) for p in bed_occupancy)
        story.append(Paragraph(f"<b>Peak Predicted Bed Occupancy:</b> {max_predicted_occupancy:.1f}%", styles['Normal']))
        
        if max_predicted_occupancy > 90:
            warning = Paragraph(
                "<font color='red'><b>⚠ WARNING:</b> Bed occupancy forecast exceeds 90% capacity. Consider capacity planning measures.</font>",
                styles['Normal']
            )
            story.append(warning)
    
    story.append(Spacer(1, 0.3 * inch))
    
    # Anomalies Detected
    story.append(Paragraph(f"Anomalies Detected ({len(anomalies)})", heading_style))
    
    if anomalies:
        for anomaly in anomalies[:5]:  # Show top 5 anomalies
            anomaly_text = f"<b>{anomaly.get('anomaly_type', 'Unknown')}:</b> {anomaly.get('description', 'No description')}"
            story.append(Paragraph(f"• {anomaly_text}", styles['Normal']))
        
        if len(anomalies) > 5:
            story.append(Paragraph(f"<i>... and {len(anomalies) - 5} more anomalies</i>", styles['Normal']))
    else:
        story.append(Paragraph("No anomalies detected this week.", styles['Normal']))
    
    story.append(Spacer(1, 0.3 * inch))
    
    # AI Recommendations
    story.append(Paragraph(f"AI Recommendations ({len(recommendations)})", heading_style))
    
    if recommendations:
        for rec in recommendations[:5]:  # Show top 5 recommendations
            rec_text = f"<b>{rec.get('recommendation_type', 'General')}:</b> {rec.get('summary', 'No summary')}"
            story.append(Paragraph(f"• {rec_text}", styles['Normal']))
        
        if len(recommendations) > 5:
            story.append(Paragraph(f"<i>... and {len(recommendations) - 5} more recommendations</i>", styles['Normal']))
    else:
        story.append(Paragraph("No new recommendations this week.", styles['Normal']))
    
    story.append(Spacer(1, 0.5 * inch))
    
    # Footer
    footer_text = f"<i>Generated on {datetime.utcnow().strftime('%B %d, %Y at %H:%M UTC')}</i>"
    story.append(Paragraph(footer_text, styles['Normal']))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    return buffer


def create_monthly_report_pdf(
    tenant_id: str,
    start_date,
    end_date,
    month: int,
    year: int,
    kpis: Dict[str, Any],
    predictions: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
    trends: Dict[str, Any],
) -> BytesIO:
    """Create PDF document for monthly report"""
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a237e'),
        spaceAfter=30,
        alignment=TA_CENTER,
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#283593'),
        spaceAfter=12,
        spaceBefore=12,
    )
    
    month_name = datetime(year, month, 1).strftime('%B')
    
    # Title
    title = Paragraph(f"Monthly Operational Report<br/>{month_name} {year}", title_style)
    story.append(title)
    story.append(Spacer(1, 0.2 * inch))
    
    # Report period
    period_text = f"<b>Report Period:</b> {start_date.strftime('%B %d, %Y')} - {end_date.strftime('%B %d, %Y')}"
    story.append(Paragraph(period_text, styles['Normal']))
    story.append(Spacer(1, 0.3 * inch))
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", heading_style))
    summary_text = f"""
    This report provides a comprehensive overview of hospital operations for {month_name} {year}.
    Key highlights include operational KPIs, AI-driven predictions, detected anomalies, and actionable recommendations
    for improving hospital efficiency and patient care quality.
    """
    story.append(Paragraph(summary_text, styles['Normal']))
    story.append(Spacer(1, 0.3 * inch))
    
    # Key Performance Indicators
    story.append(Paragraph("Key Performance Indicators", heading_style))
    kpi_data = [
        ['Metric', 'Current Value', 'Monthly Trend'],
        ['Bed Occupancy', f"{kpis.get('bed_occupancy_percentage', 0)}%", trends.get('bed_occupancy_trend', 'Stable')],
        ['Total Patients', str(kpis.get('total_patients_month', 0)), trends.get('patient_count_trend', 'Stable')],
        ['Revenue', f"${kpis.get('total_revenue_month', 0)}", trends.get('revenue_trend', 'Stable')],
        ['Pending Billing', f"${kpis.get('pending_billing_amount', 0)}", trends.get('billing_trend', 'Stable')],
        ['Critical Inventory', str(len(kpis.get('critical_inventory_items', []))), trends.get('inventory_trend', 'Stable')],
    ]
    
    kpi_table = Table(kpi_data, colWidths=[2.5 * inch, 1.5 * inch, 1.5 * inch])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3f51b5')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 0.3 * inch))
    
    # Page break before detailed sections
    story.append(PageBreak())
    
    # Predictions and Forecasts
    story.append(Paragraph("AI Predictions and Forecasts", heading_style))
    story.append(Paragraph("<b>Patient Inflow Forecast:</b>", styles['Normal']))
    
    patient_inflow = predictions.get('patient_inflow', [])
    if patient_inflow:
        avg_predicted = sum(p.get('predicted_admissions', 0) for p in patient_inflow) / len(patient_inflow)
        story.append(Paragraph(f"Average predicted daily admissions for next week: {avg_predicted:.1f} patients", styles['Normal']))
    
    story.append(Paragraph("<b>Bed Occupancy Forecast:</b>", styles['Normal']))
    bed_occupancy = predictions.get('bed_occupancy', [])
    if bed_occupancy:
        avg_occupancy = sum(p.get('predicted_occupancy_percentage', 0) for p in bed_occupancy) / len(bed_occupancy)
        story.append(Paragraph(f"Average predicted bed occupancy for next week: {avg_occupancy:.1f}%", styles['Normal']))
    
    story.append(Spacer(1, 0.3 * inch))
    
    # Anomalies Analysis
    story.append(Paragraph(f"Anomalies Detected This Month ({len(anomalies)})", heading_style))
    
    if anomalies:
        # Group anomalies by type
        anomaly_types = {}
        for anomaly in anomalies:
            anom_type = anomaly.get('anomaly_type', 'Unknown')
            if anom_type not in anomaly_types:
                anomaly_types[anom_type] = []
            anomaly_types[anom_type].append(anomaly)
        
        for anom_type, anom_list in anomaly_types.items():
            story.append(Paragraph(f"<b>{anom_type} ({len(anom_list)}):</b>", styles['Normal']))
            for anomaly in anom_list[:3]:  # Show top 3 per type
                desc = anomaly.get('description', 'No description')
                story.append(Paragraph(f"  • {desc}", styles['Normal']))
            if len(anom_list) > 3:
                story.append(Paragraph(f"  <i>... and {len(anom_list) - 3} more</i>", styles['Normal']))
    else:
        story.append(Paragraph("No anomalies detected this month.", styles['Normal']))
    
    story.append(Spacer(1, 0.3 * inch))
    
    # AI Recommendations
    story.append(Paragraph(f"AI Recommendations ({len(recommendations)})", heading_style))
    
    if recommendations:
        # Group recommendations by type
        rec_types = {}
        for rec in recommendations:
            rec_type = rec.get('recommendation_type', 'General')
            if rec_type not in rec_types:
                rec_types[rec_type] = []
            rec_types[rec_type].append(rec)
        
        for rec_type, rec_list in rec_types.items():
            story.append(Paragraph(f"<b>{rec_type} ({len(rec_list)}):</b>", styles['Normal']))
            for rec in rec_list[:3]:  # Show top 3 per type
                summary = rec.get('summary', 'No summary')
                story.append(Paragraph(f"  • {summary}", styles['Normal']))
            if len(rec_list) > 3:
                story.append(Paragraph(f"  <i>... and {len(rec_list) - 3} more</i>", styles['Normal']))
    else:
        story.append(Paragraph("No new recommendations this month.", styles['Normal']))
    
    story.append(Spacer(1, 0.5 * inch))
    
    # Conclusion
    story.append(Paragraph("Conclusion", heading_style))
    conclusion_text = f"""
    The hospital operations for {month_name} {year} show overall {trends.get('overall_trend', 'stable')} performance.
    AI-driven insights have identified {len(anomalies)} anomalies and generated {len(recommendations)} actionable recommendations
    to improve operational efficiency and patient care quality. Continued monitoring and implementation of AI recommendations
    will help optimize resource utilization and maintain high standards of care.
    """
    story.append(Paragraph(conclusion_text, styles['Normal']))
    
    story.append(Spacer(1, 0.5 * inch))
    
    # Footer
    footer_text = f"<i>Generated on {datetime.utcnow().strftime('%B %d, %Y at %H:%M UTC')}</i>"
    story.append(Paragraph(footer_text, styles['Normal']))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    return buffer


def send_report_email(
    tenant_id: str,
    report_type: str,
    report_s3_key: str,
    recipient_emails: List[str],
    report_period: Dict[str, Any],
) -> Dict[str, Any]:
    """Send report to hospital owner email addresses via SES"""
    
    try:
        # Generate presigned URL for report download (valid for 7 days)
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': BUCKET_NAME, 'Key': report_s3_key},
            ExpiresIn=604800,  # 7 days
        )
        
        # Prepare email content
        if report_type == "weekly":
            subject = f"Weekly Operational Report - Week {report_period.get('week_number')}, {report_period.get('year')}"
            period_text = f"Week {report_period.get('week_number')}, {report_period.get('year')}"
        else:  # monthly
            month_name = datetime(report_period.get('year'), report_period.get('month'), 1).strftime('%B')
            subject = f"Monthly Operational Report - {month_name} {report_period.get('year')}"
            period_text = f"{month_name} {report_period.get('year')}"
        
        body_text = f"""
Hospital Management System - {report_type.capitalize()} Report

Your {report_type} operational report for {period_text} is now available.

Download Report: {presigned_url}

This link will expire in 7 days. You can also access historical reports from the admin dashboard.

Best regards,
Hospital Management System
"""
        
        body_html = f"""
<html>
<head></head>
<body>
  <h2>Hospital Management System - {report_type.capitalize()} Report</h2>
  <p>Your {report_type} operational report for <b>{period_text}</b> is now available.</p>
  <p><a href="{presigned_url}" style="background-color: #3f51b5; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Download Report</a></p>
  <p><small>This link will expire in 7 days. You can also access historical reports from the admin dashboard.</small></p>
  <p>Best regards,<br>Hospital Management System</p>
</body>
</html>
"""
        
        # Send email to all recipients
        for email in recipient_emails:
            try:
                ses_client.send_email(
                    Source=FROM_EMAIL,
                    Destination={"ToAddresses": [email]},
                    Message={
                        "Subject": {"Data": subject},
                        "Body": {
                            "Text": {"Data": body_text},
                            "Html": {"Data": body_html},
                        },
                    },
                )
                print(f"Report email sent to {email}")
            except Exception as e:
                print(f"Failed to send report email to {email}: {str(e)}")
        
        return {
            "success": True,
            "recipients_count": len(recipient_emails),
            "presigned_url_expires_in": "7 days",
        }
        
    except Exception as e:
        print(f"Error sending report email: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def get_hospital_owner_emails(tenant_id: str, db_helper) -> List[str]:
    """Get email addresses of all hospital owners for the tenant"""
    
    try:
        # Query users with Hospital_Owner role using GSI1
        owners = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
            gsi1sk_begins_with="ROLE#Hospital_Owner",
        )
        
        emails = []
        for owner in owners:
            if owner.get("is_active", False):
                email = owner.get("email")
                if email:
                    emails.append(email)
        
        return emails
        
    except Exception as e:
        print(f"Error fetching hospital owner emails: {str(e)}")
        return []
