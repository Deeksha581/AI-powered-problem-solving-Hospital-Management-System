# Frontend Deployment Guide

This document provides comprehensive instructions for deploying the Hospital Management System React.js frontend to AWS.

## Overview

The frontend deployment consists of:
- **S3 Static Website Hosting**: Hosts the built React application
- **CloudFront Distribution**: Global CDN with caching and SSL
- **CI/CD Pipeline**: Automated deployment via CodePipeline/GitHub Actions
- **End-to-End Testing**: Comprehensive test suite with Playwright

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   GitHub Repo   │───▶│  GitHub Actions  │───▶│   AWS S3 Bucket │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                                         │
                                                         ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│      Users      │◀───│   CloudFront     │◀───│   S3 Website    │
└─────────────────┘    │   Distribution   │    │    Hosting      │
                       └──────────────────┘    └─────────────────┘
```

## Prerequisites

1. **AWS Account** with appropriate permissions
2. **AWS CLI** configured with credentials
3. **Node.js 18+** and npm
4. **AWS CDK** installed globally
5. **Domain name** (optional, for custom domain)

## Infrastructure Setup

### 1. Deploy CDK Stacks

```bash
# Install CDK dependencies
npm install -g aws-cdk
pip install aws-cdk-lib constructs

# Deploy frontend infrastructure
cdk deploy HospitalSystem-dev-Frontend HospitalSystem-dev-Frontend-CICD \
  --context environment=dev \
  --require-approval never
```

### 2. Configure Environment Variables

Create environment-specific configuration files:

**`.env.development`*