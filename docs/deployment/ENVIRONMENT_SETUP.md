# Environment Setup Guide — AI-Powered Hospital Management System

This guide covers local development environment setup, running tests, and a complete reference for all environment variables.

---

## Table of Contents

1. [Local Development Environment](#1-local-development-environment)
2. [Running Tests Locally](#2-running-tests-locally)
3. [Running the Frontend Locally](#3-running-the-frontend-locally)
4. [Environment Variables Reference](#4-environment-variables-reference)
5. [AWS Service Limits and Quotas](#5-aws-service-limits-and-quotas)

---

## 1. Local Development Environment

### System Requirements

- OS: Linux, macOS, or Windows (WSL2 recommended on Windows)
- Python 3.11+
- Node.js 18+
- AWS CLI v2
- AWS CDK CLI 2.120.0+

### Backend Setup

```bash
# Clone the repository
git clone <repository-url>
cd AI-powered-problem-solving-Hospital-Management-System

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

# Install all dependencies (including dev tools)
pip install -r requirements-dev.txt
```

### Verify CDK Setup

```bash
# Synthesize the CDK app to verify everything is wired correctly
cdk synth --context env=dev

# Expected output: CloudFormation templates written to cdk.out/
```

### AWS Credentials for Local Development

For local development, use a named profile to avoid accidentally deploying to production:

```bash
# Configure a dev profile
aws configure --profile hospital-dev
# AWS Access Key ID: <dev-access-key>
# AWS Secret Access Key: <dev-secret-key>
# Default region name: us-east-1
# Default output format: json

# Use the profile for CDK commands
export AWS_PROFILE=hospital-dev
cdk deploy --all --context env=dev
```

### Lambda Layer Setup

The shared Lambda layer must be built before deploying or running integration tests:

```bash
# Install shared layer dependencies
pip install -r lambda/layers/shared/requirements.txt \
  --target lambda/layers/shared/python/lib/python3.11/site-packages/
```

---

## 2. Running Tests Locally

### Unit Tests

The test suite uses `pytest` with `moto` for AWS service mocking.

```bash
# Run all tests
pytest tests/ -v

# Run a specific test file
pytest tests/test_cdk_stacks.py -v

# Run tests matching a keyword
pytest tests/ -k "billing" -v

# Run with coverage report
pytest tests/ --cov=lambda --cov=infrastructure --cov-report=html
# Open htmlcov/index.html in a browser to view the report

# Run with coverage summary in terminal
pytest tests/ --cov=lambda --cov=infrastructure --cov-report=term-missing
```

### Test Categories

| Test File | What It Tests |
|-----------|--------------|
| `tests/test_cdk_stacks.py` | CDK stack synthesis and resource creation |
| `tests/test_api_gateway_integration.py` | API Gateway routes and Lambda integrations |
| `tests/test_event_processing.py` | EventBridge rules and SQS message handling |

### Running CDK Stack Tests

```bash
# Test that all stacks synthesize without errors
pytest tests/test_cdk_stacks.py -v

# Test a specific stack
pytest tests/test_cdk_stacks.py -k "database" -v
```

### Linting and Type Checking

```bash
# Format code with Black
black lambda/ infrastructure/ tests/

# Check code style with flake8
flake8 lambda/ infrastructure/ tests/ --max-line-length=120

# Type checking with mypy
mypy lambda/ infrastructure/ --ignore-missing-imports
```

### Local Lambda Testing with moto

`moto` intercepts AWS SDK calls and simulates DynamoDB, S3, Cognito, etc. locally. Tests in `tests/` use it automatically via fixtures.

To run a Lambda handler locally without deploying:

```python
# Example: invoke the auth handler locally
import os
os.environ["TABLE_NAME"] = "HospitalManagement-dev"
os.environ["AUDIT_TABLE_NAME"] = "HospitalManagement-AuditLog-dev"
os.environ["ENV_NAME"] = "dev"

from lambda.functions.auth.handler import lambda_handler

event = {
    "httpMethod": "POST",
    "path": "/auth/login",
    "body": '{"username": "admin", "password": "password123"}'
}
result = lambda_handler(event, {})
print(result)
```

---

## 3. Running the Frontend Locally

### Frontend Prerequisites

```bash
cd frontend
node --version   # Must be 18+
npm --version    # 9+
```

### Install Frontend Dependencies

```bash
cd frontend
npm install
```

### Configure Local Environment

Create a `.env.local` file in the `frontend/` directory:

```bash
# frontend/.env.local
VITE_API_URL=https://<api-id>.execute-api.us-east-1.amazonaws.com/dev
VITE_COGNITO_USER_POOL_ID=us-east-1_XXXXXXXXX
VITE_COGNITO_CLIENT_ID=<cognito-client-id>
VITE_COGNITO_REGION=us-east-1
VITE_ENV=development
```

To get these values after deploying the dev environment:

```bash
# Get API URL
aws cloudformation describe-stacks \
  --stack-name HospitalSystem-dev-API \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" \
  --output text

# Get Cognito User Pool ID
aws cloudformation describe-stacks \
  --stack-name HospitalSystem-dev-Auth \
  --query "Stacks[0].Outputs[?OutputKey=='UserPoolId'].OutputValue" \
  --output text

# Get Cognito Client ID
aws cloudformation describe-stacks \
  --stack-name HospitalSystem-dev-Auth \
  --query "Stacks[0].Outputs[?OutputKey=='UserPoolClientId'].OutputValue" \
  --output text
```

### Start the Development Server

```bash
cd frontend
npm run dev
# App available at http://localhost:5173
```

### Run Frontend Tests

```bash
cd frontend

# Run unit tests (Vitest)
npm run test -- --run

# Run tests in watch mode (interactive)
npm run test

# Run with coverage
npm run test -- --run --coverage
```

### Build for Production

```bash
cd frontend
npm run build
# Output in frontend/dist/
```

---

## 4. Environment Variables Reference

### Lambda Function Environment Variables

These are injected automatically by the CDK `ApiStack` into every Lambda function.

| Variable | Type | Example Value | Description |
|----------|------|---------------|-------------|
| `TABLE_NAME` | String | `HospitalManagement-dev` | Main DynamoDB table name |
| `AUDIT_TABLE_NAME` | String | `HospitalManagement-AuditLog-dev` | Audit log DynamoDB table name |
| `DOCUMENTS_BUCKET` | String | `hospital-docs-dev-123456789012` | S3 bucket for patient documents |
| `EVENT_BUS_NAME` | String | `hospital-system-dev` | EventBridge custom bus name |
| `ENV_NAME` | String | `dev` / `staging` / `prod` | Current deployment environment |
| `CLOUDWATCH_NAMESPACE` | String | `HospitalManagement` | CloudWatch metrics namespace |

### CDK Context Variables (`cdk.json`)

| Context Key | Type | Default (dev) | Description |
|-------------|------|---------------|-------------|
| `env` | String | `dev` | Target environment name |
| `environments.<env>.account` | String | `123456789012` | AWS account ID |
| `environments.<env>.region` | String | `us-east-1` | AWS region |
| `environments.<env>.dynamodb_billing_mode` | String | `PAY_PER_REQUEST` | DynamoDB billing mode |
| `environments.<env>.dynamodb_read_capacity` | Number | `5` | Provisioned read capacity units |
| `environments.<env>.dynamodb_write_capacity` | Number | `5` | Provisioned write capacity units |
| `environments.<env>.lambda_memory` | Number | `512` | Lambda memory in MB |
| `environments.<env>.lambda_timeout` | Number | `30` | Lambda timeout in seconds |
| `environments.<env>.api_throttle_rate` | Number | `1000` | API Gateway steady-state rate limit (req/s) |
| `environments.<env>.api_throttle_burst` | Number | `2000` | API Gateway burst limit |
| `environments.<env>.lambda_reserved_concurrency` | Number | `10` | Reserved concurrent executions per function |
| `environments.<env>.enable_xray_tracing` | Boolean | `true` | Enable AWS X-Ray tracing |
| `environments.<env>.log_retention_days` | Number | `7` | CloudWatch log retention in days |
| `environments.<env>.alarm_email` | String | `dev-alerts@...` | Email for CloudWatch alarm notifications |
| `environments.<env>.bedrock_model_id` | String | `anthropic.claude-3-sonnet-20240229-v1:0` | Amazon Bedrock model ID |
| `environments.<env>.cognito_user_pool_name` | String | `hospital-system-dev-users` | Cognito user pool name |
| `environments.prod.enable_cross_region_replication` | Boolean | `true` | Enable DynamoDB cross-region replication |
| `environments.prod.dr_region` | String | `us-west-2` | Disaster recovery region |

### Frontend Environment Variables

| Variable | Required | Example | Description |
|----------|----------|---------|-------------|
| `VITE_API_URL` | Yes | `https://abc123.execute-api.us-east-1.amazonaws.com/dev` | Backend API Gateway URL |
| `VITE_COGNITO_USER_POOL_ID` | Yes | `us-east-1_XXXXXXXXX` | Cognito User Pool ID |
| `VITE_COGNITO_CLIENT_ID` | Yes | `1abc2defghij3klmnop4qrstu5` | Cognito App Client ID |
| `VITE_COGNITO_REGION` | Yes | `us-east-1` | AWS region for Cognito |
| `VITE_ENV` | No | `development` | Environment label for UI |

### Shell Environment Variables (CDK Deployment)

| Variable | Required | Description |
|----------|----------|-------------|
| `CDK_DEFAULT_ACCOUNT` | Yes | AWS account ID for deployment |
| `CDK_DEFAULT_REGION` | Yes | AWS region for deployment |
| `AWS_PROFILE` | No | Named AWS CLI profile to use |
| `AWS_ACCESS_KEY_ID` | No | AWS access key (alternative to profile) |
| `AWS_SECRET_ACCESS_KEY` | No | AWS secret key (alternative to profile) |
| `AWS_SESSION_TOKEN` | No | Session token for temporary credentials |

### Secrets Manager Secrets

These secrets are created by `SecretsStack` and must be updated post-deployment:

| Secret Name | Keys | Description |
|-------------|------|-------------|
| `hospital-system/<env>/cognito-config` | `user_pool_id`, `client_id`, `region` | Cognito configuration |
| `hospital-system/<env>/api-config` | `api_url`, `api_stage` | API Gateway configuration |
| `hospital-system/<env>/bedrock-config` | `model_id`, `region`, `max_tokens` | Bedrock model configuration |
| `hospital-system/<env>/notification-config` | `sender_email`, `admin_email`, `api_key` | SES notification configuration |

---

## 5. AWS Service Limits and Quotas

Be aware of these limits when deploying and operating the system. Request quota increases via the AWS Service Quotas console before hitting them in production.

### AWS Lambda

| Limit | Default | Notes |
|-------|---------|-------|
| Concurrent executions per account | 1,000 | Request increase for prod; prod uses 200 reserved |
| Function memory | 128 MB – 10,240 MB | Prod uses 2,048 MB |
| Function timeout | 15 minutes max | System uses 30–60 s |
| Deployment package size (zipped) | 50 MB | Use Lambda layers for large dependencies |
| Lambda layer size | 250 MB unzipped | Shared layer must stay under this limit |
| Environment variables total size | 4 KB | Keep env vars minimal |

### Amazon DynamoDB

| Limit | Default | Notes |
|-------|---------|-------|
| Maximum item size | 400 KB | Keep documents in S3, store references in DynamoDB |
| GSIs per table | 20 | System uses 3 GSIs per table |
| Partition throughput (on-demand) | 40,000 RCU / 40,000 WCU | Burst limit per partition |
| Tables per account | 2,500 | Well within system needs |
| PITR restore time | Up to 35 days back | Enabled on all tables |

### Amazon API Gateway

| Limit | Default | Notes |
|-------|---------|-------|
| Throttle rate (account-level) | 10,000 req/s | Prod is configured at 10,000 req/s |
| Throttle burst (account-level) | 5,000 | Prod burst is 20,000 — request increase |
| Payload size (REST API) | 10 MB | For large document uploads, use S3 pre-signed URLs |
| Timeout | 29 seconds | Lambda functions must respond within 29 s |
| Resources per API | 300 | System uses ~50 resources |
| Stages per API | 10 | One stage per environment |

### Amazon Cognito

| Limit | Default | Notes |
|-------|---------|-------|
| Users per user pool | Unlimited | No hard limit |
| API rate limit (AdminCreateUser) | 50 req/s | Batch user imports may need throttling |
| Token validity — access token | 5 min – 24 hours | Default is 1 hour |
| Token validity — refresh token | 60 min – 10 years | Default is 30 days |
| User pool custom attributes | 50 | Plan attribute schema carefully |

### Amazon S3

| Limit | Default | Notes |
|-------|---------|-------|
| Buckets per account | 100 | Request increase if needed; system uses ~5 buckets |
| Object size | 5 TB | Multipart upload required for objects > 5 GB |
| PUT request rate per prefix | 3,500 req/s | Use random prefixes for high-throughput uploads |
| GET request rate per prefix | 5,500 req/s | Distribute objects across prefixes |

### Amazon Bedrock

| Limit | Default | Notes |
|-------|---------|-------|
| Requests per minute (Claude 3 Sonnet) | Varies by region | Check current limits in Bedrock console |
| Max tokens per request | 200,000 input / 4,096 output | System uses 4,096 output tokens |
| Concurrent requests | Varies | Monitor `ThrottlingException` in CloudWatch |

### Amazon EventBridge

| Limit | Default | Notes |
|-------|---------|-------|
| Events per second per bus | 10,000 | Sufficient for hospital-scale operations |
| Rules per bus | 300 | System uses a small number of rules |
| Targets per rule | 5 | Each rule can fan out to 5 targets |
| Event size | 256 KB | Keep event payloads small; reference S3 for large data |

### Amazon SQS

| Limit | Default | Notes |
|-------|---------|-------|
| Message size | 256 KB | Use S3 for larger payloads |
| Message retention | 4 days (default), up to 14 days | Configure retention based on processing SLA |
| In-flight messages (standard queue) | 120,000 | Monitor queue depth in CloudWatch |
| Visibility timeout | 30 s (default), up to 12 hours | Set higher than Lambda timeout |

### AWS CloudWatch

| Limit | Default | Notes |
|-------|---------|-------|
| Log groups per account | 1,000,000 | No practical limit |
| Metric resolution | 1 second (high-res) | Standard metrics are 1-minute resolution |
| Alarms per account | 5,000 | Request increase for large deployments |
| Dashboard widgets | 500 per dashboard | Split across multiple dashboards if needed |

### Requesting Quota Increases

For production deployments, proactively request increases for:

1. Lambda concurrent executions (target: 2,000+)
2. API Gateway burst limit (target: 20,000)
3. DynamoDB provisioned capacity (auto-scaling handles this automatically)

```bash
# Check current quotas
aws service-quotas list-service-quotas --service-code lambda
aws service-quotas list-service-quotas --service-code apigateway
aws service-quotas list-service-quotas --service-code dynamodb

# Request a quota increase
aws service-quotas request-service-quota-increase \
  --service-code lambda \
  --quota-code L-B99A9384 \
  --desired-value 2000
```
