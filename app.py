#!/usr/bin/env python3
"""
AWS CDK App Entry Point for AI-Powered Hospital Management System
"""
import os
import aws_cdk as cdk
from infrastructure.stacks.api_stack import ApiStack
from infrastructure.stacks.database_stack import DatabaseStack
from infrastructure.stacks.storage_stack import StorageStack
from infrastructure.stacks.auth_stack import AuthStack
from infrastructure.stacks.event_stack import EventStack
from infrastructure.stacks.monitoring_stack import MonitoringStack
from infrastructure.stacks.backup_stack import BackupStack
from infrastructure.stacks.security_stack import SecurityStack
from infrastructure.stacks.frontend_stack import FrontendStack
from infrastructure.stacks.frontend_cicd_stack import FrontendCicdStack
from infrastructure.stacks.cicd_stack import CicdStack
from infrastructure.stacks.secrets_stack import SecretsStack

app = cdk.App()

# Get environment from context or default to dev
env_name = app.node.try_get_context("env") or "dev"
account = os.environ.get("CDK_DEFAULT_ACCOUNT")
region = os.environ.get("CDK_DEFAULT_REGION", "us-east-1")

env = cdk.Environment(account=account, region=region)

# Stack naming convention
stack_prefix = f"HospitalSystem-{env_name}"

# Security Stack - Centralized encryption and security management
security_stack = SecurityStack(
    app,
    f"{stack_prefix}-Security",
    env=env,
    env_name=env_name,
    description="Security and encryption management for Hospital Management System"
)

# Database Stack - DynamoDB tables
database_stack = DatabaseStack(
    app,
    f"{stack_prefix}-Database",
    env=env,
    env_name=env_name,
    description="DynamoDB tables for Hospital Management System"
)

# Storage Stack - S3 buckets
storage_stack = StorageStack(
    app,
    f"{stack_prefix}-Storage",
    env=env,
    env_name=env_name,
    description="S3 buckets for Hospital Management System"
)

# Auth Stack - Cognito user pool
auth_stack = AuthStack(
    app,
    f"{stack_prefix}-Auth",
    env=env,
    env_name=env_name,
    description="Cognito authentication for Hospital Management System"
)

# Event Stack - EventBridge and SQS
event_stack = EventStack(
    app,
    f"{stack_prefix}-Events",
    env=env,
    env_name=env_name,
    description="EventBridge and SQS for Hospital Management System"
)

# Secrets Stack - Environment-specific secrets in Secrets Manager
secrets_stack = SecretsStack(
    app,
    f"{stack_prefix}-Secrets",
    env=env,
    env_name=env_name,
    description="Secrets Manager secrets for Hospital Management System"
)

# API Stack - API Gateway and Lambda functions
api_stack = ApiStack(
    app,
    f"{stack_prefix}-API",
    env=env,
    env_name=env_name,
    database_table=database_stack.table,
    audit_table=database_stack.audit_table,
    documents_bucket=storage_stack.documents_bucket,
    user_pool=auth_stack.user_pool,
    event_bus=event_stack.event_bus,
    description="API Gateway and Lambda functions for Hospital Management System"
)

# Wire EventBridge scheduled rule Lambda targets now that both stacks exist
event_stack.add_lambda_targets(api_stack)

# Monitoring Stack - CloudWatch dashboards and alarms
monitoring_stack = MonitoringStack(
    app,
    f"{stack_prefix}-Monitoring",
    env=env,
    env_name=env_name,
    api_gateway=api_stack.api,
    database_table=database_stack.table,
    description="CloudWatch monitoring for Hospital Management System"
)

# Backup Stack - Backup automation and disaster recovery
backup_stack = BackupStack(
    app,
    f"{stack_prefix}-Backup",
    env=env,
    env_name=env_name,
    database_stack=database_stack,
    storage_stack=storage_stack,
    description="Backup automation and disaster recovery for Hospital Management System"
)

# Frontend Stack - CloudFront distribution and S3 hosting
frontend_stack = FrontendStack(
    app,
    f"{stack_prefix}-Frontend",
    env=env,
    description="React.js frontend hosting infrastructure for Hospital Management System"
)

# Frontend CI/CD Stack - CodePipeline for automated deployments
frontend_cicd_stack = FrontendCicdStack(
    app,
    f"{stack_prefix}-Frontend-CICD",
    env=env,
    website_bucket=frontend_stack.website_bucket,
    distribution_id=frontend_stack.distribution.distribution_id,
    description="CI/CD pipeline for Hospital Management System frontend"
)

# Add dependencies
frontend_cicd_stack.add_dependency(frontend_stack)

# CDK CI/CD Pipeline Stack
cicd_stack = CicdStack(
    app,
    f"{stack_prefix}-CICD",
    env=env,
    env_name=env_name,
    description="CDK deployment pipeline for Hospital Management System"
)

# Add tags to all stacks
for stack in [security_stack, database_stack, storage_stack, auth_stack, event_stack, secrets_stack, api_stack, monitoring_stack, backup_stack, frontend_stack, frontend_cicd_stack, cicd_stack]:
    cdk.Tags.of(stack).add("Project", "HospitalManagementSystem")
    cdk.Tags.of(stack).add("Environment", env_name)

app.synth()