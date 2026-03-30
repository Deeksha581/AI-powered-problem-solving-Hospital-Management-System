"""Notification Service Lambda function handler"""
import os
import json
from typing import Dict, Any
import boto3
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution
from utils.dynamodb_helper import DynamoDBHelper

# Initialize environment variables
TABLE_NAME = os.environ.get("TABLE_NAME")
SES_SENDER_EMAIL = os.environ.get("SES_SENDER_EMAIL", "noreply@hospital-system.com")

# Initialize helpers
db_helper = DynamoDBHelper(table_name=TABLE_NAME)
ses_client = boto3.client("ses")


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for notification service
    Processes EventBridge events and sends notifications
    """
    
    print(f"Received event: {json.dumps(event)}")
    
    # Handle EventBridge events
    if "detail-type" in event:
        detail_type = event.get("detail-type")
        detail = event.get("detail", {})
        
        if detail_type == "claim.status.changed":
            return handle_claim_status_notification(detail, context)
    
    # Handle SQS events
    if "Records" in event:
        for record in event["Records"]:
            if record.get("eventSource") == "aws:sqs":
                body = json.loads(record.get("body", "{}"))
                detail_type = body.get("detail-type")
                detail = body.get("detail", {})
                
                if detail_type == "claim.status.changed":
                    handle_claim_status_notification(detail, context)
    
    return {"statusCode": 200, "body": json.dumps({"message": "Notification processed"})}


def handle_claim_status_notification(detail: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle claim status change notification
    Send email to billing staff
    
    Requirements: 7.3
    """
    
    try:
        tenant_id = detail.get("tenant_id")
        claim_id = detail.get("claim_id")
        claim_number = detail.get("claim_number")
        patient_name = detail.get("patient_name")
        old_status = detail.get("old_status")
        new_status = detail.get("new_status")
        insurance_provider = detail.get("insurance_provider")
        claim_amount = detail.get("claim_amount")
        
        print(f"Processing claim status notification: {claim_number} - {old_status} -> {new_status}")
        
        # Get all billing staff users for this tenant
        billing_staff = _get_billing_staff_emails(tenant_id)
        
        if not billing_staff:
            print(f"No billing staff found for tenant {tenant_id}")
            return {"statusCode": 200, "body": json.dumps({"message": "No recipients found"})}
        
        # Prepare email content
        subject = f"Insurance Claim Status Update - {claim_number}"
        
        body_text = f"""
Insurance Claim Status Update

Claim Number: {claim_number}
Patient Name: {patient_name}
Insurance Provider: {insurance_provider}
Claim Amount: ${claim_amount}

Status Change: {old_status} → {new_status}

Please log in to the Hospital Management System to view full claim details.

This is an automated notification. Please do not reply to this email.
"""
        
        body_html = f"""
<html>
<head></head>
<body>
  <h2>Insurance Claim Status Update</h2>
  
  <table style="border-collapse: collapse; width: 100%; max-width: 600px;">
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Claim Number:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">{claim_number}</td>
    </tr>
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Patient Name:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">{patient_name}</td>
    </tr>
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Insurance Provider:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">{insurance_provider}</td>
    </tr>
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Claim Amount:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">${claim_amount}</td>
    </tr>
    <tr>
      <td style="padding: 8px; border: 1px solid #ddd;"><strong>Status Change:</strong></td>
      <td style="padding: 8px; border: 1px solid #ddd;">
        <span style="color: #666;">{old_status}</span> → 
        <span style="color: #007bff; font-weight: bold;">{new_status}</span>
      </td>
    </tr>
  </table>
  
  <p style="margin-top: 20px;">
    Please log in to the Hospital Management System to view full claim details.
  </p>
  
  <p style="color: #666; font-size: 12px; margin-top: 30px;">
    This is an automated notification. Please do not reply to this email.
  </p>
</body>
</html>
"""
        
        # Send email to all billing staff
        for email in billing_staff:
            try:
                _send_email(
                    recipient=email,
                    subject=subject,
                    body_text=body_text,
                    body_html=body_html,
                )
                print(f"Sent notification email to {email}")
            except Exception as e:
                print(f"Failed to send email to {email}: {str(e)}")
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Notifications sent",
                "recipients": len(billing_staff),
            })
        }
        
    except Exception as e:
        print(f"Notification error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Failed to send notification"})
        }


def _get_billing_staff_emails(tenant_id: str) -> list:
    """
    Get email addresses of all billing staff for a tenant
    
    Requirements: 7.3
    """
    try:
        # Query users with Billing_Staff role using GSI1
        billing_staff = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
            gsi1sk_begins_with="ROLE#Billing_Staff#",
        )
        
        # Extract email addresses from active users
        emails = [
            user.get("email")
            for user in billing_staff
            if user.get("is_active", False) and user.get("email")
        ]
        
        return emails
        
    except Exception as e:
        print(f"Error getting billing staff emails: {str(e)}")
        return []


def _send_email(
    recipient: str,
    subject: str,
    body_text: str,
    body_html: str,
) -> None:
    """
    Send email using Amazon SES
    
    Requirements: 7.3
    """
    try:
        response = ses_client.send_email(
            Source=SES_SENDER_EMAIL,
            Destination={
                "ToAddresses": [recipient],
            },
            Message={
                "Subject": {
                    "Data": subject,
                    "Charset": "UTF-8",
                },
                "Body": {
                    "Text": {
                        "Data": body_text,
                        "Charset": "UTF-8",
                    },
                    "Html": {
                        "Data": body_html,
                        "Charset": "UTF-8",
                    },
                },
            },
        )
        
        print(f"Email sent successfully. Message ID: {response.get('MessageId')}")
        
    except Exception as e:
        print(f"SES send email error: {str(e)}")
        raise
