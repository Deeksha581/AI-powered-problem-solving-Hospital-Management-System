# Hospital Management System — API Reference

## Overview

The Hospital Management System exposes a REST API served via **Amazon API Gateway**.
All endpoints are versioned under `/v1` and return JSON.

**Base URL:** `https://api.hospital-system.com/v1`

The API is organized into six modules:

| Module | Path prefix | Description |
|--------|-------------|-------------|
| Authentication | `/auth` | Login, token refresh, logout |
| Admin | `/admin`, `/reports` | Dashboard KPIs, user management, reports |
| Doctor | `/patients` | Patient records, treatments, lab reports, discharge summaries |
| Billing | `/billing` | Invoices, payments, insurance claims, revenue |
| Inventory | `/inventory` | Stock management, purchase orders, expiry alerts |
| AI | `/ai` | Predictions, anomaly detection, staffing recommendations, NL queries |

---

## Authentication

The API uses **Amazon Cognito** JWT tokens. Every protected endpoint requires:

```
Authorization: Bearer <access_token>
```

### Step-by-step login

**1. Obtain tokens**

```http
POST /auth/login
Content-Type: application/json

{
  "username": "doctor@hospital.com",
  "password": "P@ssw0rd!"
}
```

Response:

```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGci...",
    "id_token": "eyJhbGci...",
    "refresh_token": "eyJjdHki...",
    "expires_in": 28800,
    "token_type": "Bearer",
    "user": {
      "user_id": "550e8400-...",
      "email": "doctor@hospital.com",
      "tenant_id": "hospital-abc",
      "role": "Doctor"
    }
  },
  "metadata": { "timestamp": "2024-01-15T10:30:00Z", "requestId": "req-abc123" }
}
```

**2. Use the access token**

Include the `access_token` in every subsequent request:

```http
GET /patients/pat-001
Authorization: Bearer eyJhbGci...
```

**3. Refresh before expiry**

Tokens expire after **8 hours**. Refresh without re-entering credentials:

```http
POST /auth/refresh
Content-Type: application/json

{
  "refresh_token": "eyJjdHki..."
}
```

**4. Logout**

Invalidates all tokens for the user (global sign-out):

```http
POST /auth/logout
Authorization: Bearer eyJhbGci...
```

---

## Role-Based Access Control (RBAC)

Each user is assigned exactly one role. The table below shows which roles can call each endpoint.

| Endpoint | Administrator | Hospital_Owner | Doctor | Billing_Staff | Inventory_Manager | Pharmacy_Staff |
|----------|:---:|:---:|:---:|:---:|:---:|:---:|
| POST /auth/login | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| POST /auth/refresh | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| POST /auth/logout | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GET /admin/dashboard/kpis | ✓ | ✓ | | | | |
| GET /admin/users | ✓ | ✓ | | | | |
| POST /admin/users | ✓ | | | | | |
| PUT /admin/users/{userId} | ✓ | | | | | |
| DELETE /admin/users/{userId} | ✓ | | | | | |
| GET /admin/metrics | ✓ | ✓ | | | | |
| GET /reports | ✓ | ✓ | | | | |
| GET /reports/{reportId} | ✓ | ✓ | | | | |
| POST /reports/generate | ✓ | ✓ | | | | |
| GET /patients/{patientId} | | | ✓ | | | |
| PUT /patients/{patientId} | | | ✓ | | | |
| GET /patients/{patientId}/treatments | | | ✓ | | | |
| GET /patients/{patientId}/lab-reports | | | ✓ | | | |
| POST /patients/{patientId}/discharge-summary | | | ✓ | | | |
| GET /billing/invoices | | | | ✓ | | |
| POST /billing/invoices | | | | ✓ | | |
| GET /billing/invoices/{invoiceId} | | | | ✓ | | |
| POST /billing/payments | | | | ✓ | | |
| GET /billing/claims | | | | ✓ | | |
| POST /billing/claims | | | | ✓ | | |
| PUT /billing/claims/{claimId} | | | | ✓ | | |
| GET /billing/revenue | | | | ✓ | | |
| GET /inventory/items | | | | | ✓ | ✓ |
| POST /inventory/items/{itemId}/add-stock | | | | | ✓ | ✓ |
| POST /inventory/items/{itemId}/consume-stock | | | | | ✓ | ✓ |
| GET /inventory/items/{itemId}/history | | | | | ✓ | ✓ |
| GET /inventory/alerts/expiry | | | | | ✓ | ✓ |
| GET /inventory/purchase-orders | | | | | ✓ | ✓ |
| POST /inventory/purchase-orders | | | | | ✓ | |
| PUT /inventory/purchase-orders/{poId} | | | | | ✓ | |
| GET /ai/predictions/patient-inflow | ✓ | ✓ | ✓ | | | |
| GET /ai/predictions/bed-occupancy | ✓ | ✓ | ✓ | | | |
| GET /ai/predictions/inventory-demand | ✓ | ✓ | ✓ | | | |
| GET /ai/recommendations/staffing | ✓ | ✓ | ✓ | | | |
| GET /ai/anomalies/waiting-times | ✓ | ✓ | ✓ | | | |
| GET /ai/anomalies/billing-fraud | ✓ | ✓ | ✓ | | | |
| GET /ai/anomalies/bottlenecks | ✓ | ✓ | ✓ | | | |
| POST /ai/query | ✓ | ✓ | ✓ | | | |
| GET /ai/readmission-metrics | ✓ | ✓ | ✓ | | | |

---

## Standard Response Format

Every response follows the same envelope:

**Success:**

```json
{
  "success": true,
  "data": { ... },
  "metadata": {
    "timestamp": "2024-01-15T10:30:00Z",
    "requestId": "req-abc123"
  }
}
```

**Error:**

```json
{
  "success": false,
  "error": {
    "code": "NOT_FOUND",
    "message": "Resource not found",
    "details": {}
  },
  "metadata": {
    "timestamp": "2024-01-15T10:30:00Z",
    "requestId": "req-abc123"
  }
}
```

---

## Error Codes Reference

| HTTP Status | Error Code | Description | Troubleshooting |
|-------------|------------|-------------|-----------------|
| 400 | `VALIDATION_ERROR` | Request body or parameters are invalid | Check required fields and data types in the request |
| 400 | `INVALID_USER_ATTRIBUTES` | JWT is missing `tenant_id` or `role` claims | Re-authenticate; contact admin if the issue persists |
| 401 | `UNAUTHORIZED` | Token is missing, malformed, or expired | Call `POST /auth/refresh` to get a new token |
| 401 | `AUTHENTICATION_FAILED` | Login credentials are incorrect | Verify username and password; check account is active |
| 401 | `TOKEN_REFRESH_FAILED` | Refresh token is invalid or expired | Re-authenticate via `POST /auth/login` |
| 403 | `FORBIDDEN` | Authenticated user lacks the required role | Contact your administrator to update your role |
| 404 | `NOT_FOUND` | The requested resource does not exist | Verify the resource ID in the path |
| 429 | _(API Gateway)_ | Rate limit exceeded | Reduce request frequency; see Rate Limiting section |
| 500 | `INTERNAL_ERROR` | Unexpected server-side error | Retry with exponential back-off; contact support if it persists |

---

## Rate Limiting

Rate limits are enforced per API key based on the subscription tier.

| Tier | Requests/second | Burst limit | Daily quota |
|------|:-:|:-:|:-:|
| Basic | 10 | 20 | 100 |
| Standard | 50 | 100 | 1,000 |
| Premium | 200 | 400 | 10,000 |

When a limit is exceeded the API returns HTTP **429** with a `Retry-After` header.
Implement exponential back-off starting at 1 second.

API keys are provisioned per tenant during onboarding and must be included in the
`X-Api-Key` header for usage-plan enforcement.

---

## Common Troubleshooting Scenarios

### "UNAUTHORIZED" on every request

1. Confirm the `Authorization` header is present and formatted as `Bearer <token>`.
2. Check whether the token has expired (8-hour TTL). Call `POST /auth/refresh`.
3. If the refresh token is also expired, call `POST /auth/login` again.

### "FORBIDDEN" after login

Your account's role does not permit the requested operation. Refer to the RBAC table
above. Ask an Administrator to update your role via `PUT /admin/users/{userId}`.

### "INVALID_USER_ATTRIBUTES" after login

The Cognito user is missing the `custom:tenant_id` or `custom:role` attribute.
Contact your system administrator to correct the user attributes in Cognito.

### 404 on a resource that should exist

- Confirm the ID in the path is correct (UUIDs are case-sensitive).
- Ensure you are authenticated to the correct tenant — each tenant's data is isolated.

### AI endpoints return stale predictions

Predictions are generated by scheduled jobs. If data looks stale, check the
`generated_at` field in the response. Predictions refresh every 6 hours by default.

### Discharge summary generation is slow

`POST /patients/{patientId}/discharge-summary` calls Amazon Bedrock synchronously.
Expect up to 15 seconds for complex patient histories. The endpoint has a 30-second
Lambda timeout; if it exceeds this, retry once before contacting support.

### Rate limit (429) errors

Switch to a higher subscription tier or implement client-side request queuing with
exponential back-off. The `Retry-After` response header indicates how many seconds
to wait before retrying.

---

## OpenAPI Specification

The full machine-readable spec is available at [`openapi.yaml`](./openapi.yaml).
It can be imported into tools such as Postman, Insomnia, or Swagger UI.

To run Swagger UI locally:

```bash
docker run -p 8080:8080 \
  -e SWAGGER_JSON=/spec/openapi.yaml \
  -v $(pwd)/docs/api:/spec \
  swaggerapi/swagger-ui
```

Then open `http://localhost:8080`.
