#!/bin/bash

# Frontend Deployment Script for Hospital Management System
# This script builds and deploys the React frontend to AWS

set -e

# Configuration
ENVIRONMENT=${1:-dev}
AWS_REGION=${AWS_REGION:-us-east-1}
STACK_PREFIX="HospitalSystem-${ENVIRONMENT}"

echo "🚀 Starting deployment for environment: $ENVIRONMENT"

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo "❌ AWS CLI is not installed. Please install it first."
    exit 1
fi

# Check if CDK is installed
if ! command -v cdk &> /dev/null; then
    echo "❌ AWS CDK is not installed. Please install it first."
    exit 1
fi

# Check if we're in the right directory
if [ ! -f "package.json" ]; then
    echo "❌ Please run this script from the frontend directory"
    exit 1
fi

echo "📦 Installing dependencies..."
npm ci

echo "🔧 Building React application..."
npm run build

echo "☁️  Deploying infrastructure..."
cd ..
cdk deploy "${STACK_PREFIX}-Frontend" "${STACK_PREFIX}-Frontend-CICD" \
    --context environment="$ENVIRONMENT" \
    --require-approval never

echo "📤 Getting deployment information..."
WEBSITE_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name "${STACK_PREFIX}-Frontend" \
    --query 'Stacks[0].Outputs[?OutputKey==`WebsiteBucketName`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

DISTRIBUTION_ID=$(aws cloudformation describe-stacks \
    --stack-name "${STACK_PREFIX}-Frontend" \
    --query 'Stacks[0].Outputs[?OutputKey==`DistributionId`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

WEBSITE_URL=$(aws cloudformation describe-stacks \
    --stack-name "${STACK_PREFIX}-Frontend" \
    --query 'Stacks[0].Outputs[?OutputKey==`WebsiteUrl`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

echo "📁 Uploading files to S3..."
cd frontend
aws s3 sync dist/ "s3://$WEBSITE_BUCKET" --delete \
    --cache-control 'max-age=31536000' --exclude '*.html'
aws s3 sync dist/ "s3://$WEBSITE_BUCKET" --delete \
    --cache-control 'max-age=3600' --include '*.html'

echo "🔄 Creating CloudFront invalidation..."
INVALIDATION_ID=$(aws cloudfront create-invalidation \
    --distribution-id "$DISTRIBUTION_ID" \
    --paths '/*' \
    --query 'Invalidation.Id' \
    --output text)

echo "⏳ Waiting for invalidation to complete..."
aws cloudfront wait invalidation-completed \
    --distribution-id "$DISTRIBUTION_ID" \
    --id "$INVALIDATION_ID"

echo "✅ Deployment completed successfully!"
echo "🌐 Website URL: $WEBSITE_URL"
echo "📊 CloudFront Distribution ID: $DISTRIBUTION_ID"
echo "🪣 S3 Bucket: $WEBSITE_BUCKET"