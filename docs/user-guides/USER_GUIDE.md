# AI-Powered Hospital Management System — User Guide

**Version:** 1.0  
**Audience:** Hospital Administrators, Doctors, Billing Staff, Inventory Managers, Pharmacy Staff, Hospital Owners  
**Last Updated:** 2025

---

## Table of Contents

1. [Getting Started](#1-getting-started)
2. [Admin Module](#2-admin-module)
3. [Doctor Module](#3-doctor-module)
4. [Billing Module](#4-billing-module)
5. [Inventory Module](#5-inventory-module)
6. [AI Features](#6-ai-features)
7. [FAQ](#7-faq)

---

## 1. Getting Started

### 1.1 How to Log In

1. Open your web browser and navigate to your hospital's system URL.
2. Enter your **Email Address** and **Password** on the login screen.
3. Click **Sign In**.
4. If this is your first login, you will be prompted to change your temporary password.
5. On successful login, you are redirected to your role-specific dashboard.

> **Note:** Your session is valid for 8 hours. After that, you will be automatically logged out and must sign in again.

**Login Screen Layout:**

```
+------------------------------------------+
|   AI-Powered Hospital Management System  |
|                                          |
|   Email:    [________________________]   |
|   Password: [________________________]   |
|                                          |
|            [ Sign In ]                   |
|                                          |
|   Forgot password? Contact your Admin.   |
+------------------------------------------+
```

### 1.2 Understanding the Navigation

After login, the main navigation bar appears at the top of every page.

```
+------------------------------------------------------------------------+
| [Hospital Logo]  Dashboard | Patients | Billing | Inventory | AI | ... |
|                                                          [User] [Logout]|
+------------------------------------------------------------------------+
```

- **Dashboard** — Your home screen with key metrics.
- **Module tabs** — Only tabs relevant to your role are visible.
- **User icon** — View your profile and account settings.
- **Logout** — Ends your session securely.

### 1.3 Role-Based Access Overview

Your role determines which modules and features you can access.

| Role               | Admin | Doctor | Billing | Inventory | AI Features |
|--------------------|:-----:|:------:|:-------:|:---------:|:-----------:|
| Administrator      |  Yes  |   —    |   —     |    —      |     Yes     |
| Hospital Owner     |  Yes  |   —    |   —     |    —      |     Yes     |
| Doctor             |   —   |  Yes   |   —     |    —      |     Yes     |
| Billing Staff      |   —   |   —    |  Yes    |    —      |      —      |
| Inventory Manager  |   —   |   —    |   —     |   Yes     |      —      |
| Pharmacy Staff     |   —   |   —    |   —     |   Yes     |      —      |

### 1.4 How to Log Out

Click the **User icon** in the top-right corner, then select **Logout**. You can also close the browser tab — your session will expire automatically after 8 hours.

---

## 2. Admin Module

**Accessible by:** Administrators, Hospital Owners

### 2.1 Dashboard Overview

The Admin Dashboard is your central view of hospital operations. It loads automatically when you log in and refreshes every 5 minutes.

```
+------------------------------------------------------------------+
|  ADMIN DASHBOARD                          Last updated: 10:32 AM |
+------------------------------------------------------------------+
|  +----------------+  +----------------+  +--------------------+  |
|  | Bed Occupancy  |  | Patients Today |  | Pending Billing    |  |
|  |     78%        |  |      142       |  |    $24,500.00      |  |
|  +----------------+  +----------------+  +--------------------+  |
|  +----------------+                                              |
|  | Critical Items |                                              |
|  |       3        |                                              |
|  +----------------+                                              |
+------------------------------------------------------------------+
```

**KPI Descriptions:**

| KPI | What It Shows |
|-----|---------------|
| Bed Occupancy % | Percentage of hospital beds currently occupied |
| Patients Today | Total patient admissions for the current calendar day |
| Pending Billing Amount | Total value of unpaid invoices |
| Critical Inventory Items | Number of items currently below their reorder level |

KPI data is retrieved within 2 seconds of page load and refreshes automatically every 5 minutes. You do not need to reload the page.

### 2.2 Managing Users

Navigate to **Admin → User Management** to create, update, or deactivate user accounts.

#### Creating a New User

1. Click **+ Add User**.
2. Fill in the required fields:
   - Full Name
   - Email Address
   - Role (select from dropdown)
3. Click **Create User**.
4. The system sends activation credentials to the user's email automatically.

**Available Roles:**

- Administrator
- Doctor
- Billing_Staff
- Pharmacy_Staff
- Inventory_Manager
- Hospital_Owner

#### Updating a User's Role

1. Find the user in the user list (use the search bar if needed).
2. Click the **Edit** (pencil) icon next to their name.
3. Change the **Role** field to the new role.
4. Click **Save Changes**.

#### Deactivating a User

1. Find the user in the user list.
2. Click the **Edit** icon.
3. Toggle the **Account Status** switch to **Inactive**.
4. Click **Save Changes**.

> **Note:** Deactivating a user preserves all their historical data and audit records. The user will no longer be able to log in.

**User Management Workflow:**

```
Administrator
     |
     v
[ User Management Page ]
     |
     +---> [ + Add User ] ---> [ Fill Form ] ---> [ Create User ]
     |                                                    |
     |                                         [ Email sent to user ]
     |
     +---> [ Edit User ] ---> [ Change Role or Status ] ---> [ Save ]
     |
     +---> [ Deactivate User ] ---> [ Confirm ] ---> [ Account Disabled ]
                                                           |
                                              [ Historical data preserved ]
```

All user management actions are recorded in the system audit log.

### 2.3 Viewing Operational Metrics

Navigate to **Admin → Operational Metrics** to view charts and trend data.

- Charts display patient flow, bed utilization, billing activity, and inventory levels.
- Use the **date range picker** to filter data by time period.
- Hover over chart data points to see exact values.

### 2.4 Downloading Reports

Navigate to **Admin → Reports** to download operational reports.

1. Select the report type: **Weekly** or **Monthly**.
2. Select the specific period from the dropdown.
3. Click **Download Report**.
4. The report downloads as a PDF to your device.

> Weekly reports are generated every Monday at 8 AM. Monthly reports are generated on the first day of each month at 8 AM. Reports are also delivered automatically to Hospital Owner email addresses.

---

## 3. Doctor Module

**Accessible by:** Doctors

### 3.1 Finding and Viewing a Patient Record

1. Navigate to **Patients** in the top menu.
2. Use the **Search** bar to find a patient by name, ID, or admission number.
3. Click the patient's name to open their record.

The patient record displays:

- **Demographics** — Name, date of birth, contact information, address.
- **Admission Info** — Admission date, ward, attending doctor, current status.
- **Treatment History** — Chronological timeline of all treatments and notes.
- **Lab Reports** — Test results with abnormal values highlighted in red.

```
+------------------------------------------------------------------+
|  PATIENT RECORD: John Doe  (ID: P-00421)                         |
+------------------------------------------------------------------+
|  Demographics          |  Admission Info                         |
|  DOB: 12 Mar 1965      |  Admitted: 10 Jul 2025                  |
|  Gender: Male          |  Ward: General - Bed 14                 |
|  Contact: [phone]      |  Status: Admitted                       |
+------------------------+-----------------------------------------+
|  [ Treatment History ] [ Lab Reports ] [ Discharge Summary ]     |
+------------------------------------------------------------------+
|  Treatment History                                               |
|  ---------------------------------------------------------------  |
|  10 Jul 2025 - Admission note: Chest pain, shortness of breath  |
|  11 Jul 2025 - ECG performed, cardiology consult requested      |
|  12 Jul 2025 - Started on medication X                          |
+------------------------------------------------------------------+
```

### 3.2 Updating Patient Information

1. Open the patient record.
2. Click **Edit Record** in the top-right of the record view.
3. Update the relevant fields.
4. Click **Save**. Changes are saved within 1 second.

All edits are logged to the audit trail with your identity and timestamp.

### 3.3 Viewing Treatment History

1. Open the patient record.
2. Click the **Treatment History** tab.
3. The timeline shows all treatments in chronological order, oldest to newest.
4. Click any entry to expand it and see full details.

### 3.4 Viewing Lab Reports

1. Open the patient record.
2. Click the **Lab Reports** tab.
3. All lab results are listed with test name, date, result value, and reference range.

**Understanding Abnormal Value Highlighting:**

- Values displayed in **red** are outside the normal reference range.
- A small flag icon (⚑) appears next to abnormal results.
- Hover over a flagged value to see the normal range for that test.

```
Lab Report: Blood Panel — 12 Jul 2025
+---------------------+----------+----------------+--------+
| Test                | Result   | Reference Range| Status |
+---------------------+----------+----------------+--------+
| Hemoglobin          | 14.2 g/dL| 13.5–17.5 g/dL |  OK    |
| White Blood Cells   | 11.8 K/uL| 4.5–11.0 K/uL  |  ⚑ HIGH|  <-- highlighted red
| Platelets           | 210 K/uL | 150–400 K/uL   |  OK    |
+---------------------+----------+----------------+--------+
```

### 3.5 Generating an AI Discharge Summary

> ⚠️ **AI DISCLAIMER:** The AI-generated discharge summary is a documentation aid only. It is NOT a medical diagnosis or clinical decision. You must review, verify, and edit the summary before finalizing it. The final approved summary is your professional responsibility.

**Steps:**

1. Open the patient record.
2. Click the **Discharge Summary** tab.
3. Click **Generate AI Summary**.
4. Read and acknowledge the AI disclaimer by clicking **I Understand**.
5. Wait up to 10 seconds for the summary to generate.
6. Review the generated summary carefully. It includes:
   - Patient diagnosis
   - Treatments provided
   - Medications prescribed
   - Follow-up instructions
7. Edit any section as needed using the text editor.
8. Click **Finalize and Save** to store the approved summary.

**Discharge Summary Workflow:**

```
Doctor opens Patient Record
          |
          v
  [ Discharge Summary Tab ]
          |
          v
  [ Generate AI Summary ]
          |
          v
  [ AI Disclaimer Prompt ]
          |
    Acknowledge? ----No----> [ Return to Record ]
          |
         Yes
          |
          v
  [ AI generates summary ] (up to 10 seconds)
          |
          v
  [ Review & Edit Summary ]
          |
          v
  [ Finalize and Save ]
          |
          v
  [ Summary stored securely ]
          |
          v
  [ AI Generated badge displayed on summary ]
```

---

## 4. Billing Module

**Accessible by:** Billing Staff

### 4.1 Creating an Invoice

1. Navigate to **Billing → Invoices**.
2. Click **+ New Invoice**.
3. Search for and select the patient.
4. Add service line items:
   - Click **+ Add Service**.
   - Select the service from the dropdown.
   - Enter quantity and unit price.
   - Repeat for each service.
5. Review the total amount.
6. Click **Generate Invoice**.

The system assigns a unique invoice number automatically. The invoice is stored securely and can be printed or emailed to the patient.

```
+------------------------------------------------------------------+
|  NEW INVOICE                                                     |
+------------------------------------------------------------------+
|  Patient: [Search patient name or ID...]                         |
|  Invoice Date: 14 Jul 2025                                       |
+------------------------------------------------------------------+
|  Service Line Items                                              |
|  +---------------------------+------+----------+----------+      |
|  | Service                   | Qty  | Unit ($) | Total($) |      |
|  +---------------------------+------+----------+----------+      |
|  | Consultation - General    |  1   |  150.00  |  150.00  |      |
|  | Blood Panel               |  1   |   85.00  |   85.00  |      |
|  | ECG                       |  1   |  120.00  |  120.00  |      |
|  +---------------------------+------+----------+----------+      |
|  | TOTAL                     |                |  355.00  |      |
|  +---------------------------+------+----------+----------+      |
|                                                                  |
|  [ + Add Service ]                    [ Generate Invoice ]       |
+------------------------------------------------------------------+
```

### 4.2 Recording a Payment

1. Navigate to **Billing → Invoices**.
2. Find the invoice (use search or filter by patient name/invoice number).
3. Click the invoice to open it.
4. Click **Record Payment**.
5. Enter:
   - Amount paid
   - Payment method: **Cash**, **Card**, **Insurance**, or **Online**
   - Any reference number (for card/online payments)
6. Click **Confirm Payment**.

The payment is recorded with a timestamp. If the invoice is fully paid, its status changes to **Paid**.

### 4.3 Viewing Outstanding Invoices

1. Navigate to **Billing → Outstanding Invoices**.
2. Invoices are sorted by due date, with the most overdue at the top.
3. Use filters to narrow by patient, date range, or amount.
4. Click any invoice to view details or record a payment.

### 4.4 Creating and Tracking Insurance Claims

#### Creating a Claim

1. Navigate to **Billing → Insurance Claims**.
2. Click **+ New Claim**.
3. Select the patient and the related invoice.
4. Enter:
   - Insurance provider name
   - Treatment codes
   - Claim amount
5. Attach any supporting documents if required.
6. Click **Submit Claim**.

The claim status is set to **Submitted** automatically.

#### Tracking Claim Status

Claims move through the following statuses:

```
[ Submitted ] ---> [ Under Review ] ---> [ Approved ]
                                    \--> [ Rejected ]
```

You will receive a notification when a claim status changes. To view all claims:

1. Navigate to **Billing → Insurance Claims**.
2. Use the **Status** filter to view claims by stage.
3. Click a claim to see full details and history.

### 4.5 Viewing Revenue Reports

1. Navigate to **Billing → Revenue Reports**.
2. Set the **Start Date** and **End Date** for the period you want to review.
3. Click **Generate Report**.
4. The report shows total revenue, payment method breakdown, and outstanding amounts for the selected period.

**Invoice-to-Payment Workflow:**

```
Billing Staff
     |
     v
[ Create Invoice ] ---> [ Add Service Line Items ] ---> [ Generate Invoice ]
                                                               |
                                                    [ Unique Invoice # assigned ]
                                                               |
                                                               v
                                                    [ Send to Patient ]
                                                               |
                                                               v
                                                    [ Record Payment ]
                                                               |
                                              +----------------+----------------+
                                              |                                 |
                                    [ Full Payment ]                  [ Partial Payment ]
                                              |                                 |
                                    [ Status: Paid ]              [ Status: Partially Paid ]
                                                                                |
                                                                    [ Record remaining later ]
```

---

## 5. Inventory Module

**Accessible by:** Inventory Managers, Pharmacy Staff

### 5.1 Checking Stock Levels

1. Navigate to **Inventory → Stock**.
2. The stock list shows all items with current quantity, reorder level, and status.
3. Use the **Search** bar to find a specific item.
4. Use the **Filter** dropdown to show only low-stock or critical items.

```
+------------------------------------------------------------------+
|  STOCK LEVELS                                    [ + Add Stock ] |
+------------------------------------------------------------------+
|  Search: [_________________]  Filter: [ All Items ▼ ]           |
+------------------------------------------------------------------+
|  Item Name          | Qty   | Unit | Reorder Lvl | Status       |
+---------------------+-------+------+-------------+--------------+
|  Paracetamol 500mg  | 1,200 | tabs |     500     | OK           |
|  Amoxicillin 250mg  |   80  | caps |     200     | ⚠ LOW STOCK  |
|  Surgical Gloves L  |   15  | box  |      50     | 🔴 CRITICAL  |
+---------------------+-------+------+-------------+--------------+
```

### 5.2 Adding Stock

1. Navigate to **Inventory → Stock**.
2. Click **+ Add Stock**.
3. Select the item from the dropdown (or add a new item if it doesn't exist).
4. Enter:
   - Quantity received
   - Supplier name
   - Batch number
   - Expiry date (for medicines)
   - Date received
5. Click **Save**.

Stock quantities update in real time within 1 second of saving.

### 5.3 Recording Stock Consumption

1. Navigate to **Inventory → Consumption**.
2. Click **+ Record Consumption**.
3. Select the item.
4. Enter:
   - Quantity consumed
   - Requesting department
5. Click **Save**.

The system records the timestamp automatically and deducts the quantity from current stock.

### 5.4 Understanding Low Stock Alerts

When an item's quantity falls below its reorder level, the system generates a **Low Stock Alert**.

- A **⚠ LOW STOCK** badge appears next to the item in the stock list.
- The item also appears in the **Admin Dashboard** under "Critical Inventory Items."
- You will see the alert on your Inventory dashboard.

To resolve a low stock alert, add stock for the item (see Section 5.2) or create a purchase order (see Section 5.6).

### 5.5 Understanding Medicine Expiry Alerts

The system checks expiry dates daily at midnight and generates alerts automatically.

| Alert Type | Condition | Display |
|------------|-----------|---------|
| Expiry Warning | Expires within 30 days | ⚠ Yellow badge |
| Critical Expiry | Expires within 7 days | 🔴 Red badge + email notification |

To view expiry alerts:

1. Navigate to **Inventory → Expiry Alerts**.
2. Alerts are sorted by expiry date, with the most urgent at the top.
3. Take action promptly — the system prevents dispensing of expired medicines.

### 5.6 Creating and Managing Purchase Orders

#### Creating a Purchase Order

1. Navigate to **Inventory → Purchase Orders**.
2. Click **+ New Purchase Order**.
3. Enter:
   - Supplier name and contact
   - Items and quantities required
   - Expected delivery date
4. Click **Create PO**.

The system assigns a unique PO number automatically.

#### Tracking Purchase Order Status

Purchase orders move through the following statuses:

```
[ Created ] ---> [ Sent ] ---> [ Received ]
                          \--> [ Cancelled ]
```

When items are received:

1. Open the purchase order.
2. Click **Mark as Received**.
3. Confirm the quantities received.
4. Click **Confirm**.

Stock quantities are updated automatically when a PO is marked as received.

**Purchase Order Workflow:**

```
Inventory Manager
     |
     v
[ New Purchase Order ]
     |
     v
[ Enter Supplier + Items + Delivery Date ]
     |
     v
[ Create PO ] ---> [ Unique PO # assigned ]
     |
     v
[ Status: Created ]
     |
     v
[ Send to Supplier ] ---> [ Status: Sent ]
     |
     v
[ Items Arrive ]
     |
     v
[ Mark as Received ] ---> [ Confirm Quantities ]
     |
     v
[ Status: Received ]
     |
     v
[ Stock quantities updated automatically ]
```

---

## 6. AI Features

**Accessible by:** Administrators, Hospital Owners, Doctors

---

> ### ⚠️ IMPORTANT AI DISCLAIMER
>
> **All AI features in this system provide operational recommendations and decision support only.**
>
> - AI outputs are **NOT medical diagnoses** and must **NOT** be used as the sole basis for clinical decisions.
> - All AI-generated content is clearly labeled with an **"AI Generated"** badge.
> - **Human review and approval is required** before implementing any AI recommendation.
> - AI predictions are based on historical data patterns and may not account for all real-world factors.
> - The hospital and its staff remain fully responsible for all clinical and operational decisions.

---

### 6.1 AI Disclaimer Acknowledgment Process

The first time you access any AI feature in a session, you will see the disclaimer screen:

```
+------------------------------------------------------------------+
|  ⚠️  AI FEATURES DISCLAIMER                                      |
+------------------------------------------------------------------+
|  The AI features in this system provide operational              |
|  recommendations only. They do NOT constitute medical            |
|  diagnoses or replace professional clinical judgment.            |
|                                                                  |
|  All AI-generated content requires human review before          |
|  implementation. You are responsible for all decisions           |
|  made using this system.                                         |
|                                                                  |
|  [ ] I have read and understood this disclaimer                  |
|                                                                  |
|            [ Cancel ]        [ I Acknowledge ]                   |
+------------------------------------------------------------------+
```

You must check the box and click **I Acknowledge** to proceed. This acknowledgment is logged to the audit trail.

### 6.2 Understanding AI-Generated Content Badges

Any content produced by the AI engine is marked with a visible badge:

```
+----------------------------------+
|  🤖 AI Generated                 |
|  Patient Inflow Forecast         |
|  Generated: 14 Jul 2025, 06:00   |
+----------------------------------+
```

This badge appears on:
- Forecast charts
- Scheduling recommendations
- Anomaly alerts
- Discharge summaries
- Automated reports
- Natural language query responses

### 6.3 Patient Inflow Predictions

Navigate to **AI → Patient Inflow** to view the 7-day forecast.

- The chart shows predicted daily patient admissions for the next 7 days.
- Confidence intervals (shaded area) show the expected range.
- Predictions are updated daily at 6 AM based on the past 90 days of admission data.

**How to use it:** Use this forecast to plan staffing levels and resource allocation for the coming week.

### 6.4 Bed Occupancy Forecasts

Navigate to **AI → Bed Occupancy** to view the 7-day forecast.

- The chart shows predicted bed occupancy percentage for each of the next 7 days.
- When forecasted occupancy exceeds **90%**, a capacity warning banner appears.
- Forecasts account for seasonal patterns and historical trends.

**How to use it:** If a high-occupancy period is forecast, consider arranging additional beds or coordinating early discharges in advance.

### 6.5 Staff Scheduling Recommendations

Navigate to **AI → Staff Scheduling** to view recommendations.

The AI generates scheduling recommendations whenever patient inflow predictions are updated. Recommendations include:

- Suggested nurse-to-patient ratios per shift
- Recommended doctor shift coverage
- Departments that may need additional staffing

**Accepting or Modifying a Recommendation:**

1. Review the recommendation details and rationale.
2. To accept: Click **Accept Recommendation**. The suggestion is logged as accepted.
3. To modify: Click **Modify**, adjust the values, then click **Save Modified Plan**.
4. To reject: Click **Reject** and optionally provide a reason.

> All acceptances and rejections are logged to the audit trail.

### 6.6 Anomaly Detection Alerts

The AI monitors operations continuously and raises alerts when unusual patterns are detected.

#### Waiting Time Anomalies

- The AI calculates average waiting times hourly.
- If current waiting time exceeds the 30-day average by more than **50%**, an alert is raised.
- The alert identifies the affected department and suggests actions.
- Critical alerts are also sent by email.

Navigate to **AI → Anomaly Alerts** to view all active alerts.

#### Billing Fraud Detection

- The AI analyzes billing transactions daily for unusual patterns.
- Flagged patterns include: duplicate billing, excessive discounts, unusual service combinations.
- Flagged transactions appear in **Billing → Flagged Transactions** with an anomaly score and reason.
- High-risk transactions require supervisor approval before processing.

#### Operational Bottleneck Identification

- The AI analyzes operational metrics daily to identify bottlenecks in patient flow, billing, and inventory.
- Each bottleneck alert includes the impact on operations and specific recommendations for resolution.
- Alerts are ranked by priority.

Navigate to **AI → Bottleneck Alerts** to view current bottlenecks.

### 6.7 Inventory Demand Forecasting

Navigate to **AI → Inventory Forecast** to view demand predictions.

- The AI generates 30-day demand forecasts for each inventory item, updated weekly.
- Forecasts are based on 180 days of historical consumption data.
- Recommended reorder quantities are shown alongside each forecast.
- Confidence intervals indicate the expected range of demand.

**How to use it:** Use these forecasts when creating purchase orders to order the right quantities and avoid both stockouts and overstocking.

### 6.8 Readmission Rate Monitoring

Navigate to **AI → Readmission Monitoring** (Doctors) or **AI → Readmission Alerts** (Administrators).

- The AI calculates hospital readmission rates weekly.
- If the readmission rate for any diagnosis category exceeds **15%**, an alert is generated.
- The alert identifies the affected diagnosis categories and provides recommendations for reducing readmissions.
- Trends over time are tracked and displayed.

**For Doctors:** Readmission alerts appear in your Doctor dashboard to support better discharge planning.

### 6.9 Natural Language Query Interface ("Ask the AI")

Navigate to **AI → Ask the AI** to use the natural language query interface.

Type your question in plain English and the AI will respond with relevant data and visualizations.

**Example queries you can ask:**

```
"How many patients were admitted last week?"
"What is the current bed occupancy rate?"
"Show me revenue for the past 30 days."
"Which department has the highest waiting times today?"
"What medicines are running low?"
"What is the readmission rate for cardiac patients this month?"
"Are there any billing anomalies this week?"
```

- Responses are generated within 5 seconds.
- If the AI cannot answer your question, it will ask clarifying questions.
- All queries and responses are logged for audit purposes.
- AI responses are labeled with the **AI Generated** badge.

```
+------------------------------------------------------------------+
|  🤖 Ask the AI                                                   |
+------------------------------------------------------------------+
|  Ask a question about hospital operations...                     |
|  [_____________________________________________] [ Ask ]         |
+------------------------------------------------------------------+
|  Response:                                                       |
|  ┌─────────────────────────────────────────────────────────┐    |
|  │ 🤖 AI Generated                                          │    |
|  │ Bed occupancy today is 78%. This is 5% higher than the  │    |
|  │ 7-day average of 73%.                                    │    |
|  │                                                          │    |
|  │ [Chart: Bed Occupancy - Last 7 Days]                     │    |
|  └─────────────────────────────────────────────────────────┘    |
+------------------------------------------------------------------+
```

### 6.10 Automated Reports

Weekly and monthly operational reports are generated automatically by the AI:

- **Weekly reports** — Generated every Monday at 8 AM.
- **Monthly reports** — Generated on the first day of each month at 8 AM.

Reports include KPIs, trends, anomalies detected, and AI recommendations. They are:

- Delivered automatically to Hospital Owner email addresses.
- Available for download by Administrators via **Admin → Reports**.
- Stored securely and retained for historical reference.

All automated reports are labeled with the **AI Generated** badge and include the standard AI disclaimer.

---

## 7. FAQ

### Login and Access

**Q: I forgot my password. What do I do?**  
A: Contact your Hospital Administrator. They can reset your account. You will receive a new temporary password by email.

**Q: My account says it is inactive. Who do I contact?**  
A: Contact your Hospital Administrator. Only Administrators can reactivate user accounts.

**Q: I can't see a module I need (e.g., Billing). Why?**  
A: Module access is based on your assigned role. If you need access to a module, ask your Administrator to update your role.

**Q: My session expired while I was working. Did I lose my data?**  
A: Any data you saved before the session expired is safe. Unsaved form data may be lost. Sessions expire after 8 hours for security. Log in again to continue.

**Q: Can I be logged in on multiple devices at the same time?**  
A: Yes, but for security reasons, we recommend logging out of devices you are not actively using.

---

### Admin Module

**Q: The dashboard KPIs look outdated. How do I refresh them?**  
A: KPIs refresh automatically every 5 minutes. You can also reload the page to force an immediate refresh.

**Q: I created a user but they say they didn't receive the activation email.**  
A: Ask them to check their spam/junk folder. If the email is not there, verify the email address you entered is correct, then contact your IT support team to resend the activation.

**Q: Can I delete a user account instead of deactivating it?**  
A: No. The system only supports deactivation to preserve historical records and audit trails. Deactivated users cannot log in, but their data is retained for compliance purposes.

**Q: How far back do the operational metrics charts go?**  
A: Charts support custom date ranges. Use the date range picker to select any historical period available in the system.

**Q: Where can I find older reports that were generated automatically?**  
A: Navigate to **Admin → Reports** and use the period dropdown to select historical weekly or monthly reports.

---

### Doctor Module

**Q: I searched for a patient but can't find them. What should I do?**  
A: Try searching by patient ID or admission number instead of name. If the patient still doesn't appear, they may not be registered in the system — contact your Administrator.

**Q: Can I edit a finalized discharge summary?**  
A: Once a discharge summary is finalized and saved, it cannot be edited to preserve the integrity of the medical record. If a correction is needed, contact your Administrator.

**Q: The AI discharge summary generation is taking longer than expected. Is that normal?**  
A: Generation can take up to 10 seconds. If it takes longer than 30 seconds, try refreshing the page and generating again. If the issue persists, contact IT support.

**Q: Do I have to use the AI-generated discharge summary?**  
A: No. The AI summary is a starting point to save you time. You can edit it as much as needed, or write your own from scratch. The AI summary requires your review before it can be finalized.

**Q: What does the readmission alert mean for my patients?**  
A: A readmission alert indicates that a diagnosis category has a higher-than-expected readmission rate (above 15%). It is a signal to review discharge planning practices for patients with those diagnoses. It is not a prediction about any individual patient.

---

### Billing Module

**Q: I made an error on an invoice. Can I edit it?**  
A: Contact your Billing Supervisor. Invoice corrections follow your hospital's financial control procedures and may require supervisor authorization.

**Q: A patient paid in multiple installments. How do I record that?**  
A: Record each payment separately using **Record Payment** on the invoice. The system tracks partial payments and updates the outstanding balance each time.

**Q: How do I know if an insurance claim has been approved?**  
A: You will receive a notification when the claim status changes. You can also check the current status at any time in **Billing → Insurance Claims**.

**Q: A transaction was flagged as suspicious by the AI. What do I do?**  
A: Review the flagged transaction and the reason provided. If you believe it is legitimate, escalate to your supervisor for approval. High-risk flagged transactions require supervisor sign-off before processing.

**Q: Can I generate a revenue report for a custom date range?**  
A: Yes. In **Billing → Revenue Reports**, use the Start Date and End Date fields to specify any date range you need.

---

### Inventory Module

**Q: An item shows as low stock but I know we have more. What happened?**  
A: The system reflects quantities based on recorded transactions. If stock was received but not entered into the system, add it using **+ Add Stock**. If there is a discrepancy, perform a stock count and update accordingly.

**Q: How do I add a new medicine or supply item that isn't in the system yet?**  
A: When adding stock, if the item doesn't appear in the dropdown, select **+ Add New Item** and fill in the item details. Contact your Administrator if you don't have permission to add new items.

**Q: A medicine is showing a critical expiry alert but we've already disposed of it. How do I clear the alert?**  
A: Record the disposal as a stock consumption entry with your department noted as "Disposal" or "Waste." This will reduce the quantity to zero and clear the alert.

**Q: Can I cancel a purchase order after it has been sent to the supplier?**  
A: Yes. Open the purchase order and click **Cancel PO**. Note that cancellation should be coordinated with the supplier directly — the system records the cancellation but does not automatically notify the supplier.

**Q: The system won't let me dispense a medicine. Why?**  
A: The system prevents dispensing of expired medicines. Check the expiry date of the batch. If the medicine is not expired and you are still blocked, contact your Administrator.

---

### AI Features

**Q: Do I have to acknowledge the AI disclaimer every time I use AI features?**  
A: You acknowledge the disclaimer once per session. If you log out and log back in, you will need to acknowledge it again.

**Q: The AI prediction seems wrong. What should I do?**  
A: AI predictions are based on historical patterns and may not always be accurate. Use your professional judgment alongside the AI output. You can provide feedback on AI recommendations using the feedback option on each AI result. This helps improve the system over time.

**Q: Can the AI make medical decisions for my patients?**  
A: No. The AI provides operational recommendations and documentation support only. It does not make medical diagnoses or clinical decisions. All clinical decisions remain the responsibility of the treating doctor.

**Q: Who can see the AI features?**  
A: AI features are available to Administrators, Hospital Owners, and Doctors. Billing Staff and Inventory Staff do not have access to the AI module, though AI-driven alerts (such as billing fraud flags and low stock alerts) may appear in their respective modules.

**Q: How does the AI natural language query work?**  
A: You type a question in plain English and the AI interprets it using a large language model. It then queries the relevant hospital data and returns a response with data and charts. All queries are logged for audit purposes.

**Q: Are AI-generated reports the same as manually downloaded reports?**  
A: Automated AI reports include AI-generated analysis, trends, and recommendations in addition to raw data. Manually downloaded reports from **Admin → Reports** are the same documents. All AI-generated content in reports is labeled with the AI Generated badge.

**Q: What happens if I reject an AI recommendation?**  
A: The rejection is logged to the audit trail. The AI will continue to generate new recommendations based on updated data. Your feedback on why you rejected a recommendation helps improve future suggestions.

---

### Data and Privacy

**Q: Who can see patient data?**  
A: Patient data is accessible only to users with the Doctor role. Administrators can manage user accounts but do not have access to clinical patient records. All access is logged.

**Q: Is patient data encrypted?**  
A: Yes. All patient data is encrypted at rest using AES-256 and in transit using TLS 1.3.

**Q: How long are audit logs kept?**  
A: Audit log entries are retained for 7 years in compliance with healthcare regulations.

**Q: Can I export audit logs?**  
A: Authorized users (Administrators and Hospital Owners) can search and export audit log entries from the system.

**Q: Is data shared between hospitals?**  
A: No. The system is multi-tenant and each hospital's data is fully isolated. Users from one hospital cannot access data from another hospital.

**Q: What happens to data if our subscription expires?**  
A: If a subscription expires, the system switches to read-only mode. No data is deleted. Contact your account manager to renew your subscription and restore full access.

---

*For technical support, contact your IT Administrator or the system support team.*  
*For clinical or operational questions, consult your department head or Hospital Administrator.*
