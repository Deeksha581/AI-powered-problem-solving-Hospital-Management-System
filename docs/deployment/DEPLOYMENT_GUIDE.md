# Deployment Guide — AI-Powered Hospital Management System

This guide covers end-to-end deployment of the Hospital Management System on AWS using CDK (Python).

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Initial Setup](#2-initial-setup)
3. [Environment Configuration](#3-environment-configuration)
4. [Step-by-Step Deployment](#4-step-by-step-deployment)
5. [CI/CD Pipeline](#5-cicd-pipeline)
6. [Rollback Procedures](#6-rollback-procedures)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Prerequisites

### Required Tools

| Tool | Minimum Version | Install |
|------|----------------|---------|
| Python | 3.11 | [python.org](https://www.python.org/downloads/) |
| Node.js | 18.x | [nodejs.org](https://nodejs.org/) |
| AWS CLI | 2.x | `pip install awscli` or [docs](https://docs.aws.amazon.com/cli/latest/userguide/install-cliv2.html) |
| AWS CDK CLI | 2.120.0+ | `npm install -g aws-cdk` |
| Git | 2.x | [git-scm.com](https://git-scm.com/) |

Verify installations:

```bash
python --version        # Python 3.11.x
node --version          # v18.x.x
aws --version           # aws-cli/2.x.x
cdk --version           # 2.120.0 (build ...)
```

### Required AWS IAM Permissions

The deploying IAM user/role needs the following managed policies (or equivalent inline policies):

- `AdministratorAccess` — recommended for initial bootstrap and full stack deployment
- For least-privilege deployments, the following service-level permissions are required:
  - `AmazonDynamoDBFullAccess`
  - `AmazonS3FullAccess`
  - `AWSLambda_FullAccess`
  - `AmazonAPIGatewayAdministrator`
  - `AmazonCognitoPowerUser`
  - `AWSKeyManagementServicePowerUser`
  - `AmazonEventBridgeFullAccess`
  - `AmazonSQSFullAccess`
  - `CloudWatchFullAccess`
  - `AWSXRayFullAccess`
  - `AWSCodePipelineFullAccess`
  - `AWSCodeBuildAdminAccess`
  - `SecretsManagerReadWrite`
  - `CloudFormationFullAccess`
  - `IAMFullAccess` (required for CDK to create roles)

### Required Environment Variables

Set these before running any CDK commands:

```bash
export CDK_DEFAULT_ACCOUNT=<your-aws-account-id>
export CDK_DEFAULT_REGION=us-east-1
```

---

## 2. Initial Setup

### Clone the Repository

```bash
git clone <repository-url>
cd AI-powered-problem-solving-Hospital-Management-System
```

### Create Python Virtual Environment

```bash
python -m venv .venv

# Activate (Linux/macOS)
source .venv/bin/activate

# Activate (Windows)
.venv\Scripts\activate
```

### Install Dependencies

```bash
# Production + CDK dependencies
pip install -r requirements.txt

# Development dependencies (includes pytest, moto, etc.)
pip install -r requirements-dev.txt
```

### Configure AWS Credentials

```bash
aws configure
# AWS Access Key ID: <your-access-key>
# AWS Secret Access Key: <your-secret-key>
# Default region name: us-east-1
# Default output format: json
```

For SSO or role-based access:

```bash
aws configure sso
# or
aws sts assume-role --role-arn arn:aws:iam::<account>:role/<role-name> \
  --role-session-name deploy-session
```

Verify credentials:

```bash
aws sts get-caller-identity
```

### Bootstrap CDK (First Time Only)

CDK bootstrap provisions the S3 bucket and IAM roles that CDK needs to deploy assets.

```bash
# Bootstrap for a single region
cdk bootstrap aws://<account-id>/us-east-1

# Bootstrap for prod with cross-region replication (also bootstrap DR region)
cdk bootstrap aws://<account-id>/us-east-1
cdk bootstrap aws://<account-id>/us-west-2
```

---

## 3. Environment Configuration

### Environment Overview

Environments are defined in `cdk.json` under the `context.environments` key:

| Parameter | dev | staging | prod |
|-----------|-----|---------|------|
| DynamoDB billing | PAY_PER_REQUEST | PROVISIONED | PROVISIONED + auto-scaling |
| Lambda memory | 512 MB | 1024 MB | 2048 MB |
| Lambda timeout | 30 s | 60 s | 60 s |
| API throttle rate | 1,000 req/s | 5,000 req/s | 10,000 req/s |
| Reserved concurrency | 10 | 50 | 200 |
| Log retention | 7 days | 30 days | 90 days |
| Cross-region replication | No | No | Yes (us-west-2) |

### Updating `cdk.json` Context Parameters

Edit `cdk.json` to change environment-specific values:

```json
{
  "context": {
    "environments": {
      "prod": {
        "account": "123456789012",
        "region": "us-east-1",
        "dynamodb_read_capacity": 50,
        "dynamodb_write_capacity": 50,
        "lambda_memory": 2048,
        "alarm_email": "prod-alerts@your-domain.com",
        "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0"
      }
    }
  }
}
```

### Lambda Environment Variables

Lambda functions receive these environment variables automatically from the CDK stacks:

| Variable | Source | Description |
|----------|--------|-------------|
| `TABLE_NAME` | DatabaseStack output | Main DynamoDB table name |
| `AUDIT_TABLE_NAME` | DatabaseStack output | Audit log table name |
| `DOCUMENTS_BUCKET` | StorageStack output | S3 documents bucket name |
| `EVENT_BUS_NAME` | EventStack output | EventBridge bus name |
| `ENV_NAME` | CDK context | Current environment (dev/staging/prod) |
| `CLOUDWATCH_NAMESPACE` | Hardcoded | `HospitalManagement` |

### Secrets Manager Setup

The SecretsStack creates placeholder secrets that must be updated after deployment:

```bash
# Update Cognito config after AuthStack deploys
aws secretsmanager update-secret \
  --secret-id "hospital-system/<env>/cognito-config" \
  --secret-string '{
    "user_pool_id": "<cognito-user-pool-id>",
    "client_id": "<cognito-client-id>",
    "region": "us-east-1"
  }'

# Update API config after ApiStack deploys
aws secretsmanager update-secret \
  --secret-id "hospital-system/<env>/api-config" \
  --secret-string '{
    "api_url": "https://<api-id>.execute-api.us-east-1.amazonaws.com/<env>",
    "api_stage": "<env>"
  }'

# Update Bedrock config if using a different model
aws secretsmanager update-secret \
  --secret-id "hospital-system/<env>/bedrock-config" \
  --secret-string '{
    "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
    "region": "us-east-1",
    "max_tokens": 4096
  }'
```

---

## 4. Step-by-Step Deployment

### Stack Deployment Order

Stacks must be deployed in dependency order. The CDK app (`app.py`) defines these dependencies automatically when using `--all`, but for manual stack-by-stack deployment use this order:

```
1. Security      (KMS keys — no dependencies)
2. Database      (DynamoDB — no dependencies)
3. Storage       (S3 — no dependencies)
4. Auth          (Cognito — no dependencies)
5. Events        (EventBridge/SQS — no dependencies)
6. Secrets       (Secrets Manager — no dependencies)
7. API           (Lambda + API GW — depends on 2, 3, 4, 5)
8. Monitoring    (CloudWatch — depends on 7)
9. Backup        (AWS Backup — depends on 2, 3)
10. Frontend     (S3 + CloudFront — no dependencies)
11. Frontend-CICD (CodePipeline — depends on 10)
12. CICD         (CDK pipeline — no dependencies)
```

### Deploy to Development

```bash
# Deploy all stacks at once (recommended)
cdk deploy --all --context env=dev --require-approval never

# Or deploy individual stacks
cdk deploy HospitalSystem-dev-Security --context env=dev
cdk deploy HospitalSystem-dev-Database --context env=dev
cdk deploy HospitalSystem-dev-Storage --context env=dev
cdk deploy HospitalSystem-dev-Auth --context env=dev
cdk deploy HospitalSystem-dev-Events --context env=dev
cdk deploy HospitalSystem-dev-Secrets --context env=dev
cdk deploy HospitalSystem-dev-API --context env=dev
cdk deploy HospitalSystem-dev-Monitoring --context env=dev
cdk deploy HospitalSystem-dev-Backup --context env=dev
cdk deploy HospitalSystem-dev-Frontend --context env=dev
cdk deploy HospitalSystem-dev-Frontend-CICD --context env=dev
cdk deploy HospitalSystem-dev-CICD --context env=dev
```

### Deploy to Staging

```bash
cdk deploy --all --context env=staging --require-approval never
```

### Deploy to Production

Production requires explicit approval for security-sensitive changes:

```bash
# Review the diff first
cdk diff --all --context env=prod

# Deploy with approval prompts enabled
cdk deploy --all --context env=prod
# You will be prompted to approve IAM/security changes
```

### Deploy the Frontend

The frontend is a React.js app built and uploaded to S3, served via CloudFront.

```bash
# Build the frontend
cd frontend
npm install
npm run build

# Upload to S3 (replace with actual bucket name from CDK output)
BUCKET=$(aws cloudformation describe-stacks \
  --stack-name HospitalSystem-<env>-Frontend \
  --query "Stacks[0].Outputs[?OutputKey=='WebsiteBucketName'].OutputValue" \
  --output text)

aws s3 sync dist/ s3://$BUCKET --delete

# Invalidate CloudFront cache
DIST_ID=$(aws cloudformation describe-stacks \
  --stack-name HospitalSystem-<env>-Frontend \
  --query "Stacks[0].Outputs[?OutputKey=='DistributionId'].OutputValue" \
  --output text)

aws cloudfront create-invalidation \
  --distribution-id $DIST_ID \
  --paths "/*"
```

### Post-Deployment Verification

After deploying, verify the system is healthy:

```bash
# 1. Check all CloudFormation stacks are in CREATE_COMPLETE or UPDATE_COMPLETE
aws cloudformation list-stacks \
  --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE \
  --query "StackSummaries[?contains(StackName,'HospitalSystem')].[StackName,StackStatus]" \
  --output table

# 2. Test the API health endpoint
API_URL=$(aws cloudformation describe-stacks \
  --stack-name HospitalSystem-<env>-API \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" \
  --output text)

curl -X POST "$API_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"test"}'

# 3. Verify DynamoDB tables exist
aws dynamodb list-tables --query "TableNames[?contains(@,'HospitalManagement')]"

# 4. Verify Lambda functions are active
aws lambda list-functions \
  --query "Functions[?contains(FunctionName,'HospitalManagement')].[FunctionName,State]" \
  --output table

# 5. Check CloudWatch for recent errors (last 5 minutes)
aws logs filter-log-events \
  --log-group-name "/aws/lambda/HospitalManagement-Auth-<env>" \
  --start-time $(date -d '5 minutes ago' +%s000) \
  --filter-pattern "ERROR"
```

---

## 5. CI/CD Pipeline

### Pipeline Architecture

The CDK CI/CD pipeline (`CicdStack`) uses AWS CodePipeline with the following stages:

```
Source (S3 poll) → Synth (CDK synth) → [Manual Approval (prod only)] → Deploy (CDK deploy --all)
```

The frontend CI/CD pipeline (`FrontendCicdStack`) handles React app builds and S3 deployments separately.

### How the Pipeline is Set Up

The pipeline is deployed as part of the `HospitalSystem-<env>-CICD` stack. It polls an S3 bucket (`hospital-system-cdk-artifacts-<env>-<account>`) for a `source.zip` file.

To trigger a deployment, upload a new `source.zip` to the artifacts bucket:

```bash
# Package the source code
zip -r source.zip . \
  --exclude ".git/*" \
  --exclude ".venv/*" \
  --exclude "__pycache__/*" \
  --exclude "*.pyc" \
  --exclude "node_modules/*" \
  --exclude "cdk.out/*"

# Upload to trigger the pipeline
ARTIFACTS_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name HospitalSystem-<env>-CICD \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactsBucketName'].OutputValue" \
  --output text)

aws s3 cp source.zip s3://$ARTIFACTS_BUCKET/source.zip
```

### Branch Strategy

| Branch | Target Environment | Approval Required |
|--------|--------------------|-------------------|
| `develop` | dev | No |
| `staging` | staging | No |
| `main` | prod | Yes — manual approval in CodePipeline |

For production deployments, a reviewer must approve the `ManualApproval` stage in the AWS CodePipeline console before the deploy stage executes.

### Monitoring Pipeline Executions

```bash
# List recent pipeline executions
PIPELINE=$(aws cloudformation describe-stacks \
  --stack-name HospitalSystem-<env>-CICD \
  --query "Stacks[0].Outputs[?OutputKey=='PipelineName'].OutputValue" \
  --output text)

aws codepipeline list-pipeline-executions \
  --pipeline-name $PIPELINE \
  --query "pipelineExecutionSummaries[0:5].[pipelineExecutionId,status,startTime]" \
  --output table
```

---

## 6. Rollback Procedures

### Roll Back a CDK Stack Deployment

CDK deployments use CloudFormation under the hood. To roll back to the previous version:

```bash
# Option 1: Roll back via CloudFormation console
# Navigate to CloudFormation → select the stack → Actions → Roll back stack

# Option 2: Roll back via AWS CLI
aws cloudformation rollback-stack \
  --stack-name HospitalSystem-<env>-API

# Option 3: Redeploy from a previous git commit
git checkout <previous-commit-sha>
cdk deploy HospitalSystem-<env>-API --context env=<env>
```

### Roll Back a Lambda Function

Lambda versions and aliases allow instant rollback without redeployment:

```bash
# List versions of a Lambda function
aws lambda list-versions-by-function \
  --function-name HospitalManagement-Auth-<env> \
  --query "Versions[*].[Version,LastModified]" \
  --output table

# Update the function code to a previous version's S3 location
# (or redeploy the CDK stack from the previous commit)

# Quick rollback: update function code from a known-good zip
aws lambda update-function-code \
  --function-name HospitalManagement-Auth-<env> \
  --zip-file fileb://lambda/functions/auth/previous-good.zip
```

### Restore DynamoDB from Backup

Point-in-time recovery (PITR) is enabled on all tables. To restore:

```bash
# Restore to a specific point in time (creates a new table)
aws dynamodb restore-table-to-point-in-time \
  --source-table-name HospitalManagement-<env> \
  --target-table-name HospitalManagement-<env>-restored \
  --restore-date-time "2024-01-15T12:00:00Z"

# Monitor restore progress
aws dynamodb describe-table \
  --table-name HospitalManagement-<env>-restored \
  --query "Table.TableStatus"

# Once restore is complete, update Lambda environment variable to point to restored table
aws lambda update-function-configuration \
  --function-name HospitalManagement-Auth-<env> \
  --environment "Variables={TABLE_NAME=HospitalManagement-<env>-restored,...}"
```

To restore from AWS Backup (managed by `BackupStack`):

```bash
# List available recovery points
aws backup list-recovery-points-by-backup-vault \
  --backup-vault-name hospital-system-backup-vault-<env> \
  --query "RecoveryPoints[*].[RecoveryPointArn,CreationDate,Status]" \
  --output table

# Start a restore job
aws backup start-restore-job \
  --recovery-point-arn <recovery-point-arn> \
  --metadata '{"tableName":"HospitalManagement-<env>-restored"}' \
  --iam-role-arn arn:aws:iam::<account>:role/AWSBackupDefaultServiceRole \
  --resource-type DynamoDB
```

### Roll Back Frontend Deployment

S3 versioning is enabled on the website bucket. To roll back:

```bash
# List object versions for index.html
aws s3api list-object-versions \
  --bucket <website-bucket-name> \
  --prefix index.html \
  --query "Versions[*].[VersionId,LastModified]" \
  --output table

# Restore a previous version by copying it as the current version
aws s3api copy-object \
  --bucket <website-bucket-name> \
  --copy-source "<website-bucket-name>/index.html?versionId=<version-id>" \
  --key index.html

# Invalidate CloudFront cache to serve the restored version
aws cloudfront create-invalidation \
  --distribution-id <distribution-id> \
  --paths "/*"
```

---

## 7. Troubleshooting

### Common Deployment Errors

#### `CDK bootstrap stack version X is required`

```
Error: This stack uses assets, so the toolkit stack must be deployed to the environment
```

**Fix:** Re-run CDK bootstrap for the target account/region:

```bash
cdk bootstrap aws://<account-id>/<region>
```

#### `Resource handler returned message: "Resource of type 'AWS::IAM::Role' already exists"`

**Fix:** The stack was partially deployed. Either delete the conflicting resource manually or import it:

```bash
# Delete the stuck stack and redeploy
aws cloudformation delete-stack --stack-name <stack-name>
# Wait for deletion, then redeploy
cdk deploy <stack-name> --context env=<env>
```

#### `Lambda function code exceeds the maximum allowed size`

**Fix:** Ensure Lambda layers are used for large dependencies. Check that `lambda/layers/shared` contains shared packages and they are not duplicated in individual function directories.

#### `DynamoDB table already exists`

**Fix:** If a table with `RemovalPolicy.RETAIN` was previously deployed, import it into the new stack:

```bash
cdk import HospitalSystem-<env>-Database --context env=<env>
```

#### `Cognito User Pool cannot be updated`

Some Cognito properties are immutable after creation (e.g., username attributes). If you need to change them, you must delete and recreate the user pool — this will delete all users. Plan carefully before changing Cognito configuration in production.

### Checking CloudWatch Logs

```bash
# Tail Lambda function logs in real time
aws logs tail /aws/lambda/HospitalManagement-Auth-<env> --follow

# Search for errors in the last hour
aws logs filter-log-events \
  --log-group-name "/aws/lambda/HospitalManagement-Auth-<env>" \
  --start-time $(date -d '1 hour ago' +%s000) \
  --filter-pattern "ERROR"

# Check API Gateway access logs
aws logs filter-log-events \
  --log-group-name "/aws/apigateway/HospitalManagement-<env>" \
  --start-time $(date -d '1 hour ago' +%s000) \
  --filter-pattern "5"
```

### Debugging Lambda Function Errors

```bash
# Get the most recent Lambda invocation errors
aws logs filter-log-events \
  --log-group-name "/aws/lambda/HospitalManagement-<function>-<env>" \
  --filter-pattern "{ $.level = \"ERROR\" }" \
  --limit 20

# Invoke a Lambda function directly for testing
aws lambda invoke \
  --function-name HospitalManagement-Auth-<env> \
  --payload '{"httpMethod":"POST","path":"/auth/login","body":"{\"username\":\"test\",\"password\":\"test\"}"}' \
  --cli-binary-format raw-in-base64-out \
  response.json && cat response.json

# Check X-Ray traces for a specific function
aws xray get-trace-summaries \
  --start-time $(date -d '1 hour ago' +%s) \
  --end-time $(date +%s) \
  --filter-expression 'service("HospitalManagement-Auth-<env>")'
```

### CDK Deployment Failures

```bash
# View detailed CloudFormation events for a failed stack
aws cloudformation describe-stack-events \
  --stack-name HospitalSystem-<env>-API \
  --query "StackEvents[?ResourceStatus=='CREATE_FAILED' || ResourceStatus=='UPDATE_FAILED'].[LogicalResourceId,ResourceStatusReason]" \
  --output table

# Check CDK diff before deploying to preview changes
cdk diff --all --context env=<env>

# Synthesize templates without deploying (useful for debugging)
cdk synth --context env=<env>
# Templates are written to cdk.out/

# Enable verbose CDK output
cdk deploy --all --context env=<env> --verbose 2>&1 | tee deploy.log
```

### DynamoDB Throttling

If you see `ProvisionedThroughputExceededException` in logs:

```bash
# Check current consumed capacity
aws cloudwatch get-metric-statistics \
  --namespace AWS/DynamoDB \
  --metric-name ConsumedWriteCapacityUnits \
  --dimensions Name=TableName,Value=HospitalManagement-<env> \
  --start-time $(date -d '1 hour ago' -u +%Y-%m-%dT%H:%M:%SZ) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%SZ) \
  --period 300 \
  --statistics Sum

# Temporarily increase provisioned capacity (staging/prod)
aws dynamodb update-table \
  --table-name HospitalManagement-<env> \
  --provisioned-throughput ReadCapacityUnits=100,WriteCapacityUnits=100
```
