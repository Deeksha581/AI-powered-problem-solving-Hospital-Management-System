# Design Document: AI-Powered Hospital Management System

## Overview

The AI-Powered Hospital Management System is a cloud-native SaaS platform built on AWS serverless architecture that manages hospital operations while leveraging artificial intelligence for predictive analytics, anomaly detection, and operational optimization. The system serves multiple user roles across five core modules: Admin, Doctor, Billing, Inventory, and AI Engine.

### Key Design Principles

1. **Serverless-First Architecture**: Utilize AWS Lambda, API Gateway, DynamoDB, and S3 to achieve automatic scaling, high availability, and cost efficiency
2. **Multi-Tenant Isolation**: Implement tenant-based data partitioning to support multiple hospitals in a single deployment
3. **AI-Augmented Operations**: Integrate Amazon Bedrock for LLM capabilities and custom ML models for predictive analytics
4. **Security by Design**: Enforce encryption at rest and in transit, RBAC, and comprehensive audit logging
5. **Event-Driven Processing**: Use EventBridge and SQS for asynchronous workflows and decoupled components
6. **API-First Design**: Expose all functionality through RESTful APIs with OpenAPI specification

### Technology Stack

**Backend:**
- Runtime: Python 3.11 on AWS Lambda
- API Layer: Amazon API Gateway (REST API)
- Database: Amazon DynamoDB (NoSQL)
- Storage: Amazon S3 (documents, reports, backups)
- Authentication: Amazon Cognito
- AI/ML: Amazon Bedrock (Claude 3), Amazon SageMaker (custom models)
- Messaging: Amazon EventBridge, Amazon SQS
- Monitoring: Amazon CloudWatch, AWS X-Ray

**Frontend:**
- Framework: React.js 18 with TypeScript
- State Management: Redux Toolkit
- UI Components: Material-UI (MUI)
- API Client: Axios with interceptors
- Charts: Recharts
- Hosting: Amazon CloudFront + S3

**Infrastructure:**
- IaC: AWS CDK (Python)
- CI/CD: AWS CodePipeline, CodeBuild
- Secrets: AWS Secrets Manager
- Encryption: AWS KMS

## Architecture

### System Architecture Diagram

```mermaid
graph TB
    subgraph "Client Layer"
        WebApp[React.js Web Application]
    end
    
    subgraph "CDN & Edge"
        CloudFront[Amazon CloudFront]
    end
    
    subgraph "API Gateway Layer"
        APIGW[API Gateway REST API]
        Auth[Cognito Authorizer]
    end
    
    subgraph "Application Layer - Lambda Functions"
        AuthLambda[Auth Service]
        AdminLambda[Admin Service]
        DoctorLambda[Doctor Service]
        BillingLambda[Billing Service]
        InventoryLambda[Inventory Service]
        AILambda[AI Service]
        ReportLambda[Report Generator]
    end
    
    subgraph "AI/ML Layer"
        Bedrock[Amazon Bedrock]
        SageMaker[SageMaker Endpoints]
    end
    
    subgraph "Data Layer"
        DDB[(DynamoDB Tables)]
        S3[(S3 Buckets)]
        Cognito[Cognito User Pool]
    end
    
    subgraph "Event Processing"
        EventBridge[EventBridge]
        SQS[SQS Queues]
        ScheduledLambda[Scheduled Jobs]
    end
    
    subgraph "Monitoring & Security"
        CloudWatch[CloudWatch Logs/Metrics]
        XRay[X-Ray Tracing]
        KMS[KMS Encryption]
        AuditLog[Audit Log Stream]
    end
    
    WebApp --> CloudFront
    CloudFront --> APIGW
    APIGW --> Auth
    Auth --> Cognito
    APIGW --> AuthLambda
    APIGW --> AdminLambda
    APIGW --> DoctorLambda
    APIGW --> BillingLambda
    APIGW --> InventoryLambda
    APIGW --> AILambda
    
    AdminLambda --> DDB
    DoctorLambda --> DDB
    BillingLambda --> DDB
    InventoryLambda --> DDB
    AILambda --> DDB
    
    AdminLambda --> S3
    DoctorLambda --> S3
    BillingLambda --> S3
    ReportLambda --> S3
    
    AILambda --> Bedrock
    AILambda --> SageMaker
    
    AdminLambda --> EventBridge
    DoctorLambda --> EventBridge
    BillingLambda --> EventBridge
    InventoryLambda --> EventBridge
    
    EventBridge --> SQS
    SQS --> ScheduledLambda
    EventBridge --> ScheduledLambda
    
    ScheduledLambda --> AILambda
    ScheduledLambda --> ReportLambda
    
    AuthLambda -.-> CloudWatch
    AdminLambda -.-> CloudWatch
    DoctorLambda -.-> CloudWatch
    BillingLambda -.-> CloudWatch
    InventoryLambda -.-> CloudWatch
    AILambda -.-> CloudWatch
    
    CloudWatch --> AuditLog
    
    DDB -.-> KMS
    S3 -.-> KMS
```

### Multi-Tenant Architecture

The system implements tenant isolation using a combination of strategies:

1. **Tenant Identification**: Each request includes a `tenantId` extracted from the JWT token
2. **Data Partitioning**: DynamoDB partition keys include `tenantId` prefix (e.g., `TENANT#hospital123#USER#user456`)
3. **S3 Isolation**: Each tenant has a dedicated S3 prefix (`s3://bucket/tenants/{tenantId}/...`)
4. **Cognito Groups**: Users are assigned to tenant-specific Cognito groups for authorization
5. **API Gateway**: Custom authorizer validates tenant access on every request

### Deployment Architecture

```mermaid
graph LR
    subgraph "Production - us-east-1"
        ProdAPI[API Gateway]
        ProdLambda[Lambda Functions]
        ProdDDB[(DynamoDB)]
        ProdS3[(S3 Primary)]
    end
    
    subgraph "DR - us-west-2"
        DRS3[(S3 Replica)]
        DRBackup[(DynamoDB Backup)]
    end
    
    subgraph "Development"
        DevAPI[API Gateway]
        DevLambda[Lambda Functions]
        DevDDB[(DynamoDB)]
    end
    
    ProdS3 -.->|Cross-Region Replication| DRS3
    ProdDDB -.->|Daily Backup| DRBackup
```

## Components and Interfaces

### Core Services

#### 1. Authentication Service
**Responsibility**: User authentication, authorization, and session management

**Key Functions:**
- `authenticate(username, password) -> JWT`: Authenticate user via Cognito
- `refresh_token(refresh_token) -> JWT`: Refresh expired JWT
- `validate_token(token) -> UserContext`: Validate and decode JWT
- `get_user_permissions(user_id, tenant_id) -> Permissions`: Retrieve RBAC permissions

**Dependencies**: Amazon Cognito, DynamoDB (user metadata)

#### 2. Admin Service
**Responsibility**: Hospital administration, user management, and KPI dashboard

**Key Functions:**
- `get_dashboard_kpis(tenant_id) -> KPIData`: Retrieve current KPIs
- `create_user(tenant_id, user_data, role) -> User`: Create new user account
- `update_user_role(tenant_id, user_id, new_role) -> User`: Modify user permissions
- `deactivate_user(tenant_id, user_id) -> bool`: Deactivate user account
- `get_operational_metrics(tenant_id, date_range) -> Metrics`: Retrieve operational data

**Dependencies**: DynamoDB, Cognito, EventBridge

#### 3. Doctor Service
**Responsibility**: Patient record management and clinical workflows

**Key Functions:**
- `get_patient_record(tenant_id, patient_id) -> PatientRecord`: Retrieve patient data
- `update_patient_record(tenant_id, patient_id, updates) -> PatientRecord`: Update patient information
- `get_treatment_history(tenant_id, patient_id) -> List[Treatment]`: Retrieve treatment timeline
- `get_lab_reports(tenant_id, patient_id) -> List[LabReport]`: Retrieve lab results
- `request_discharge_summary(tenant_id, patient_id) -> str`: Trigger AI summary generation

**Dependencies**: DynamoDB, S3, AI Service, EventBridge

#### 4. Billing Service
**Responsibility**: Invoice generation, payment tracking, and insurance claims

**Key Functions:**
- `generate_invoice(tenant_id, patient_id, services) -> Invoice`: Create new invoice
- `record_payment(tenant_id, invoice_id, payment_data) -> Payment`: Record payment transaction
- `get_outstanding_invoices(tenant_id) -> List[Invoice]`: Retrieve unpaid invoices
- `create_insurance_claim(tenant_id, claim_data) -> Claim`: Submit insurance claim
- `update_claim_status(tenant_id, claim_id, status) -> Claim`: Update claim status
- `calculate_revenue(tenant_id, date_range) -> RevenueReport`: Calculate revenue metrics

**Dependencies**: DynamoDB, S3, EventBridge

#### 5. Inventory Service
**Responsibility**: Stock management, purchase orders, and expiry tracking

**Key Functions:**
- `get_stock_levels(tenant_id) -> List[InventoryItem]`: Retrieve current stock
- `record_stock_addition(tenant_id, item_id, quantity, batch_data) -> StockTransaction`: Add stock
- `record_stock_consumption(tenant_id, item_id, quantity, department) -> StockTransaction`: Record usage
- `create_purchase_order(tenant_id, po_data) -> PurchaseOrder`: Create PO
- `update_po_status(tenant_id, po_id, status) -> PurchaseOrder`: Update PO status
- `check_expiry_alerts(tenant_id) -> List[ExpiryAlert]`: Check for expiring medicines
- `get_stock_history(tenant_id, item_id) -> List[StockTransaction]`: Retrieve stock movements

**Dependencies**: DynamoDB, S3, EventBridge

#### 6. AI Service
**Responsibility**: Predictive analytics, anomaly detection, and AI recommendations

**Key Functions:**
- `predict_patient_inflow(tenant_id, days_ahead) -> Forecast`: Generate admission forecast
- `predict_bed_occupancy(tenant_id, days_ahead) -> Forecast`: Generate occupancy forecast
- `generate_staff_recommendations(tenant_id, forecast_data) -> StaffingPlan`: Recommend staffing
- `detect_waiting_time_anomalies(tenant_id) -> List[Anomaly]`: Detect waiting time spikes
- `detect_billing_fraud(tenant_id) -> List[FraudAlert]`: Identify suspicious billing
- `forecast_inventory_demand(tenant_id, item_id, days_ahead) -> Forecast`: Predict demand
- `generate_discharge_summary(tenant_id, patient_id) -> str`: Generate AI summary via Bedrock
- `process_natural_language_query(tenant_id, query) -> QueryResponse`: Answer NL questions
- `identify_bottlenecks(tenant_id) -> List[Bottleneck]`: Detect operational bottlenecks
- `calculate_readmission_rate(tenant_id) -> ReadmissionMetrics`: Calculate readmission metrics

**Dependencies**: DynamoDB, Amazon Bedrock, SageMaker, S3

#### 7. Report Service
**Responsibility**: Automated report generation and delivery

**Key Functions:**
- `generate_weekly_report(tenant_id) -> Report`: Generate weekly operational report
- `generate_monthly_report(tenant_id) -> Report`: Generate monthly operational report
- `deliver_report(tenant_id, report, recipients) -> bool`: Email report to recipients
- `store_report(tenant_id, report) -> str`: Store report in S3

**Dependencies**: DynamoDB, S3, AI Service, SES (email)

#### 8. Audit Service
**Responsibility**: Immutable audit logging for compliance

**Key Functions:**
- `log_event(tenant_id, event_type, user_id, resource, action, metadata) -> AuditEntry`: Create audit log
- `search_audit_log(tenant_id, filters) -> List[AuditEntry]`: Search audit entries
- `export_audit_log(tenant_id, date_range) -> str`: Export audit log to S3

**Dependencies**: DynamoDB (dedicated audit table), S3

### API Design

#### REST API Structure

Base URL: `https://api.hospital-system.com/v1`

**Authentication Endpoints:**
```
POST   /auth/login
POST   /auth/refresh
POST   /auth/logout
```

**Admin Module Endpoints:**
```
GET    /admin/dashboard/kpis
GET    /admin/users
POST   /admin/users
PUT    /admin/users/{userId}
DELETE /admin/users/{userId}
GET    /admin/metrics
```

**Doctor Module Endpoints:**
```
GET    /patients/{patientId}
PUT    /patients/{patientId}
GET    /patients/{patientId}/treatments
GET    /patients/{patientId}/lab-reports
POST   /patients/{patientId}/discharge-summary
```

**Billing Module Endpoints:**
```
GET    /billing/invoices
POST   /billing/invoices
GET    /billing/invoices/{invoiceId}
POST   /billing/payments
GET    /billing/claims
POST   /billing/claims
PUT    /billing/claims/{claimId}
GET    /billing/revenue
```

**Inventory Module Endpoints:**
```
GET    /inventory/items
POST   /inventory/items/{itemId}/add-stock
POST   /inventory/items/{itemId}/consume-stock
GET    /inventory/items/{itemId}/history
GET    /inventory/alerts/expiry
GET    /inventory/purchase-orders
POST   /inventory/purchase-orders
PUT    /inventory/purchase-orders/{poId}
```

**AI Module Endpoints:**
```
GET    /ai/predictions/patient-inflow
GET    /ai/predictions/bed-occupancy
GET    /ai/predictions/inventory-demand
GET    /ai/recommendations/staffing
GET    /ai/anomalies/waiting-times
GET    /ai/anomalies/billing-fraud
GET    /ai/anomalies/bottlenecks
POST   /ai/query
GET    /ai/readmission-metrics
```

**Report Endpoints:**
```
GET    /reports
GET    /reports/{reportId}
POST   /reports/generate
```

#### API Request/Response Format

**Standard Request Headers:**
```
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
X-Tenant-ID: <tenant_id>  (optional, extracted from JWT if not provided)
```

**Standard Response Format:**
```json
{
  "success": true,
  "data": { ... },
  "metadata": {
    "timestamp": "2024-01-15T10:30:00Z",
    "requestId": "req-123456"
  }
}
```

**Error Response Format:**
```json
{
  "success": false,
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Invalid or expired token",
    "details": {}
  },
  "metadata": {
    "timestamp": "2024-01-15T10:30:00Z",
    "requestId": "req-123456"
  }
}
```

### Event-Driven Architecture

**EventBridge Event Types:**

1. **User Events:**
   - `user.created`
   - `user.role.updated`
   - `user.deactivated`

2. **Patient Events:**
   - `patient.record.accessed`
   - `patient.record.updated`
   - `patient.discharged`

3. **Billing Events:**
   - `invoice.generated`
   - `payment.received`
   - `claim.status.changed`

4. **Inventory Events:**
   - `stock.low`
   - `stock.added`
   - `stock.consumed`
   - `medicine.expiring`
   - `purchase.order.created`

5. **AI Events:**
   - `anomaly.detected`
   - `prediction.updated`
   - `recommendation.generated`

6. **System Events:**
   - `report.generated`
   - `backup.completed`
   - `alert.triggered`

**Event Processing Flow:**
```mermaid
sequenceDiagram
    participant Service
    participant EventBridge
    participant SQS
    participant Consumer
    participant DynamoDB
    
    Service->>EventBridge: Publish Event
    EventBridge->>SQS: Route to Queue
    Consumer->>SQS: Poll Messages
    Consumer->>DynamoDB: Process Event
    Consumer->>SQS: Delete Message
```

## Data Models

### DynamoDB Table Design

The system uses a single-table design pattern with the following structure:

**Table Name:** `HospitalManagementSystem`

**Primary Key:**
- Partition Key (PK): `STRING`
- Sort Key (SK): `STRING`

**Global Secondary Indexes (GSI):**
1. **GSI1**: `GSI1PK` (partition), `GSI1SK` (sort) - For tenant-wide queries
2. **GSI2**: `GSI2PK` (partition), `GSI2SK` (sort) - For time-based queries
3. **GSI3**: `GSI3PK` (partition), `GSI3SK` (sort) - For status-based queries

### Entity Access Patterns

#### User Entity
```python
PK: "TENANT#{tenant_id}#USER#{user_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#USERS"
GSI1SK: "ROLE#{role}#USER#{user_id}"

Attributes:
- user_id: str
- tenant_id: str
- email: str
- role: str (Administrator, Doctor, Billing_Staff, etc.)
- first_name: str
- last_name: str
- is_active: bool
- created_at: str (ISO 8601)
- updated_at: str (ISO 8601)
- cognito_user_id: str
```

#### Patient Entity
```python
PK: "TENANT#{tenant_id}#PATIENT#{patient_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#PATIENTS"
GSI1SK: "NAME#{last_name}#{first_name}"

Attributes:
- patient_id: str
- tenant_id: str
- first_name: str
- last_name: str
- date_of_birth: str
- gender: str
- contact_phone: str
- contact_email: str
- address: dict
- emergency_contact: dict
- admission_date: str (ISO 8601)
- discharge_date: str (ISO 8601, optional)
- current_bed: str (optional)
- created_at: str
- updated_at: str
```

#### Treatment Record Entity
```python
PK: "TENANT#{tenant_id}#PATIENT#{patient_id}"
SK: "TREATMENT#{timestamp}#{treatment_id}"
GSI2PK: "TENANT#{tenant_id}#TREATMENTS"
GSI2SK: "DATE#{date}"

Attributes:
- treatment_id: str
- patient_id: str
- tenant_id: str
- doctor_id: str
- treatment_type: str
- diagnosis: str
- medications: list[dict]
- procedures: list[dict]
- notes: str
- timestamp: str (ISO 8601)
```

#### Lab Report Entity
```python
PK: "TENANT#{tenant_id}#PATIENT#{patient_id}"
SK: "LAB#{timestamp}#{report_id}"
GSI2PK: "TENANT#{tenant_id}#LABS"
GSI2SK: "DATE#{date}"

Attributes:
- report_id: str
- patient_id: str
- tenant_id: str
- test_type: str
- results: dict  # {test_name: {value, unit, normal_range, is_abnormal}}
- ordered_by: str (doctor_id)
- performed_at: str (ISO 8601)
- s3_document_key: str (optional)
```

#### Invoice Entity
```python
PK: "TENANT#{tenant_id}#INVOICE#{invoice_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#INVOICES"
GSI1SK: "STATUS#{status}#DATE#{date}"
GSI2PK: "TENANT#{tenant_id}#PATIENT#{patient_id}#INVOICES"
GSI2SK: "DATE#{date}"

Attributes:
- invoice_id: str
- invoice_number: str (unique, human-readable)
- tenant_id: str
- patient_id: str
- services: list[dict]  # {service_name, quantity, unit_price, total}
- subtotal: decimal
- tax: decimal
- discount: decimal
- total_amount: decimal
- status: str (Pending, Paid, Overdue, Cancelled)
- due_date: str (ISO 8601)
- created_at: str
- s3_document_key: str
```

#### Payment Entity
```python
PK: "TENANT#{tenant_id}#INVOICE#{invoice_id}"
SK: "PAYMENT#{timestamp}#{payment_id}"
GSI2PK: "TENANT#{tenant_id}#PAYMENTS"
GSI2SK: "DATE#{date}"

Attributes:
- payment_id: str
- invoice_id: str
- tenant_id: str
- amount: decimal
- payment_method: str (Cash, Card, Insurance, Online)
- transaction_id: str (optional)
- timestamp: str (ISO 8601)
- recorded_by: str (user_id)
```

#### Insurance Claim Entity
```python
PK: "TENANT#{tenant_id}#CLAIM#{claim_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#CLAIMS"
GSI1SK: "STATUS#{status}#DATE#{date}"
GSI3PK: "TENANT#{tenant_id}#PATIENT#{patient_id}#CLAIMS"
GSI3SK: "DATE#{date}"

Attributes:
- claim_id: str
- claim_number: str
- tenant_id: str
- patient_id: str
- invoice_id: str
- insurance_provider: str
- policy_number: str
- claim_amount: decimal
- status: str (Submitted, Under_Review, Approved, Rejected)
- treatment_codes: list[str]
- submitted_at: str (ISO 8601)
- updated_at: str
- supporting_documents: list[str]  # S3 keys
```

#### Inventory Item Entity
```python
PK: "TENANT#{tenant_id}#ITEM#{item_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#INVENTORY"
GSI1SK: "CATEGORY#{category}#ITEM#{item_id}"

Attributes:
- item_id: str
- tenant_id: str
- item_name: str
- category: str (Medicine, Supply, Equipment)
- current_quantity: int
- unit: str
- reorder_level: int
- unit_price: decimal
- supplier: str
- created_at: str
- updated_at: str
```

#### Stock Batch Entity
```python
PK: "TENANT#{tenant_id}#ITEM#{item_id}"
SK: "BATCH#{batch_number}"
GSI2PK: "TENANT#{tenant_id}#BATCHES"
GSI2SK: "EXPIRY#{expiry_date}"

Attributes:
- batch_number: str
- item_id: str
- tenant_id: str
- quantity: int
- expiry_date: str (ISO 8601, optional)
- received_date: str (ISO 8601)
- supplier: str
- purchase_order_id: str (optional)
```

#### Stock Transaction Entity
```python
PK: "TENANT#{tenant_id}#ITEM#{item_id}"
SK: "TRANSACTION#{timestamp}#{transaction_id}"
GSI2PK: "TENANT#{tenant_id}#STOCK_TRANSACTIONS"
GSI2SK: "DATE#{date}"

Attributes:
- transaction_id: str
- item_id: str
- tenant_id: str
- transaction_type: str (Addition, Consumption)
- quantity: int
- batch_number: str (optional)
- department: str (optional, for consumption)
- performed_by: str (user_id)
- timestamp: str (ISO 8601)
- notes: str (optional)
```

#### Purchase Order Entity
```python
PK: "TENANT#{tenant_id}#PO#{po_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#PURCHASE_ORDERS"
GSI1SK: "STATUS#{status}#DATE#{expected_delivery}"
GSI3PK: "TENANT#{tenant_id}#SUPPLIER#{supplier_id}"
GSI3SK: "DATE#{created_at}"

Attributes:
- po_id: str
- po_number: str
- tenant_id: str
- supplier_id: str
- supplier_name: str
- items: list[dict]  # {item_id, item_name, quantity, unit_price}
- total_amount: decimal
- status: str (Created, Sent, Received, Cancelled)
- expected_delivery_date: str (ISO 8601)
- actual_delivery_date: str (ISO 8601, optional)
- created_at: str
- created_by: str (user_id)
- s3_document_key: str (optional)
```

#### AI Prediction Entity
```python
PK: "TENANT#{tenant_id}#PREDICTION#{prediction_type}"
SK: "DATE#{date}"
GSI1PK: "TENANT#{tenant_id}#PREDICTIONS"
GSI1SK: "TYPE#{prediction_type}#DATE#{date}"

Attributes:
- prediction_id: str
- tenant_id: str
- prediction_type: str (patient_inflow, bed_occupancy, inventory_demand)
- target_date: str (ISO 8601)
- predicted_value: float
- confidence_interval_lower: float
- confidence_interval_upper: float
- model_version: str
- generated_at: str (ISO 8601)
- actual_value: float (optional, filled after target_date)
```

#### Anomaly Entity
```python
PK: "TENANT#{tenant_id}#ANOMALY#{anomaly_id}"
SK: "METADATA"
GSI1PK: "TENANT#{tenant_id}#ANOMALIES"
GSI1SK: "TYPE#{anomaly_type}#DATE#{detected_at}"
GSI3PK: "TENANT#{tenant_id}#ANOMALIES"
GSI3SK: "STATUS#{status}#DATE#{detected_at}"

Attributes:
- anomaly_id: str
- tenant_id: str
- anomaly_type: str (waiting_time, billing_fraud, bottleneck)
- severity: str (Low, Medium, High, Critical)
- description: str
- affected_resource: str
- metric_value: float
- baseline_value: float
- deviation_percentage: float
- recommendations: list[str]
- status: str (Open, Acknowledged, Resolved)
- detected_at: str (ISO 8601)
- resolved_at: str (ISO 8601, optional)
```

#### Audit Log Entity
```python
PK: "TENANT#{tenant_id}#AUDIT#{year_month}"
SK: "TIMESTAMP#{timestamp}#{audit_id}"
GSI1PK: "TENANT#{tenant_id}#AUDIT"
GSI1SK: "USER#{user_id}#TIMESTAMP#{timestamp}"
GSI2PK: "TENANT#{tenant_id}#AUDIT"
GSI2SK: "ACTION#{action}#TIMESTAMP#{timestamp}"

Attributes:
- audit_id: str
- tenant_id: str
- user_id: str
- user_email: str
- event_type: str (Authentication, DataAccess, DataModification, Configuration)
- action: str (Login, Read, Update, Delete, etc.)
- resource_type: str (Patient, Invoice, User, etc.)
- resource_id: str
- ip_address: str
- user_agent: str
- timestamp: str (ISO 8601)
- metadata: dict
- is_immutable: bool (always true)
```

#### Configuration Entity
```python
PK: "TENANT#{tenant_id}#CONFIG"
SK: "VERSION#{version}"
GSI1PK: "TENANT#{tenant_id}#CONFIGS"
GSI1SK: "TIMESTAMP#{updated_at}"

Attributes:
- tenant_id: str
- version: int
- hospital_name: str
- bed_count: int
- departments: list[str]
- subscription_tier: str
- features_enabled: dict
- notification_settings: dict
- ai_settings: dict
- updated_at: str (ISO 8601)
- updated_by: str (user_id)
```

### S3 Bucket Structure

**Bucket Name:** `hospital-system-{environment}-{region}`

**Folder Structure:**
```
/tenants/{tenant_id}/
  /invoices/
    /{year}/{month}/{invoice_id}.pdf
  /lab-reports/
    /{year}/{month}/{patient_id}/{report_id}.pdf
  /discharge-summaries/
    /{year}/{month}/{patient_id}/{summary_id}.pdf
  /purchase-orders/
    /{year}/{month}/{po_id}.pdf
  /reports/
    /weekly/{year}/week-{week_number}.pdf
    /monthly/{year}/{month}.pdf
  /backups/
    /dynamodb/{date}/
  /configurations/
    /config-{version}.json
```

**S3 Lifecycle Policies:**
- Invoices: Transition to Glacier after 1 year, retain for 7 years
- Lab Reports: Transition to Glacier after 1 year, retain for 7 years
- Reports: Transition to Glacier after 90 days, retain for 3 years
- Backups: Retain for 30 days (daily), 1 year (monthly)

### Data Relationships

```mermaid
erDiagram
    TENANT ||--o{ USER : has
    TENANT ||--o{ PATIENT : manages
    TENANT ||--o{ INVOICE : generates
    TENANT ||--o{ INVENTORY_ITEM : tracks
    TENANT ||--o{ PURCHASE_ORDER : creates
    TENANT ||--o{ PREDICTION : receives
    TENANT ||--o{ ANOMALY : detects
    
    PATIENT ||--o{ TREATMENT : receives
    PATIENT ||--o{ LAB_REPORT : has
    PATIENT ||--o{ INVOICE : billed_for
    PATIENT ||--o{ INSURANCE_CLAIM : files
    
    INVOICE ||--o{ PAYMENT : receives
    INVOICE ||--o| INSURANCE_CLAIM : associated_with
    
    INVENTORY_ITEM ||--o{ STOCK_BATCH : contains
    INVENTORY_ITEM ||--o{ STOCK_TRANSACTION : tracks
    
    PURCHASE_ORDER ||--o{ INVENTORY_ITEM : orders
    
    USER ||--o{ TREATMENT : performs
    USER ||--o{ AUDIT_LOG : generates
```

