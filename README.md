# AI-Powered Hospital Management System

A cloud-native SaaS platform built on AWS serverless architecture for managing hospital operations with AI-powered predictive analytics, anomaly detection, and operational optimization.

## Architecture

- **Backend**: Python 3.11 on AWS Lambda
- **API**: Amazon API Gateway (REST API)
- **Database**: Amazon DynamoDB (single-table design)
- **Storage**: Amazon S3
- **Authentication**: Amazon Cognito
- **AI/ML**: Amazon Bedrock, Amazon SageMaker
- **Events**: Amazon EventBridge, Amazon SQS
- **Infrastructure**: AWS CDK (Python)

## Project Structure

```
.
├── app.py                          # CDK app entry point
├── cdk.json                        # CDK configuration
├── requirements.txt                # Python dependencies
├── requirements-dev.txt            # Development dependencies
├── infrastructure/                 # CDK stacks
│   └── stacks/
│       ├── api_stack.py           # API Gateway and Lambda
│       ├── auth_stack.py          # Cognito authentication
│       ├── database_stack.py      # DynamoDB tables
│       ├── event_stack.py         # EventBridge and SQS
│       ├── monitoring_stack.py    # CloudWatch monitoring
│       └── storage_stack.py       # S3 buckets
├── lambda/                         # Lambda function code
│   ├── layers/                    # Lambda layers
│   │   └── shared/                # Shared utilities
│   └── functions/                 # Individual Lambda functions
└── tests/                         # Unit and integration tests
```

## Prerequisites

- Python 3.11+
- Node.js 18+ (for AWS CDK)
- AWS CLI configured with appropriate credentials
- AWS CDK CLI: `npm install -g aws-cdk`

## Setup

1. **Create virtual environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements-dev.txt
   ```

3. **Bootstrap CDK** (first time only):
   ```bash
   cdk bootstrap aws://ACCOUNT-NUMBER/REGION
   ```

## Deployment

### Deploy to Development
```bash
cdk deploy --all --context env=dev
```

### Deploy to Staging
```bash
cdk deploy --all --context env=staging
```

### Deploy to Production
```bash
cdk deploy --all --context env=prod
```

## Environment Configuration

Environment-specific configurations are defined in `cdk.json` under the `environments` context:

- **dev**: Pay-per-request DynamoDB, 512MB Lambda memory
- **staging**: Provisioned DynamoDB, 1024MB Lambda memory
- **prod**: Provisioned DynamoDB with auto-scaling, 2048MB Lambda memory, cross-region replication

## Testing

Run unit tests:
```bash
pytest tests/ -v
```

Run with coverage:
```bash
pytest tests/ --cov=lambda --cov=infrastructure --cov-report=html
```

## Multi-Tenant Architecture

The system implements tenant isolation using:
- Tenant ID in JWT tokens
- DynamoDB partition keys with tenant prefix
- S3 folder structure per tenant
- Cognito groups for RBAC

## Security

- All data encrypted at rest (KMS)
- All data encrypted in transit (TLS 1.3)
- JWT token validation on all API requests
- RBAC enforcement
- Comprehensive audit logging
- Point-in-time recovery enabled

## Monitoring

CloudWatch dashboards and alarms monitor:
- API Gateway request rates and latency
- Lambda function errors and duration
- DynamoDB throttling events
- System health metrics

## License

Proprietary - All rights reserved
