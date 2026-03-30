# Frontend Deployment Script for Hospital Management System
# This script builds and deploys the React frontend to AWS

param(
    [string]$Environment = "dev",
    [string]$AwsRegion = "us-east-1"
)

$ErrorActionPreference = "Stop"

# Configuration
$StackPrefix = "HospitalSystem-$Environment"

Write-Host "🚀 Starting deployment for environment: $Environment" -ForegroundColor Green

# Check if AWS CLI is installed
try {
    aws --version | Out-Null
} catch {
    Write-Host "❌ AWS CLI is not installed. Please install it first." -ForegroundColor Red
    exit 1
}

# Check if CDK is installed
try {
    cdk --version | Out-Null
} catch {
    Write-Host "❌ AWS CDK is not installed. Please install it first." -ForegroundColor Red
    exit 1
}

# Check if we're in the right directory
if (-not (Test-Path "package.json")) {
    Write-Host "❌ Please run this script from the frontend directory" -ForegroundColor Red
    exit 1
}

Write-Host "📦 Installing dependencies..." -ForegroundColor Yellow
npm ci

Write-Host "🔧 Building React application..." -ForegroundColor Yellow
npm run build

Write-Host "☁️  Deploying infrastructure..." -ForegroundColor Yellow
Set-Location ..
cdk deploy "$StackPrefix-Frontend" "$StackPrefix-Frontend-CICD" `
    --context environment="$Environment" `
    --require-approval never

Write-Host "📤 Getting deployment information..." -ForegroundColor Yellow
$WebsiteBucket = aws cloudformation describe-stacks `
    --stack-name "$StackPrefix-Frontend" `
    --query 'Stacks[0].Outputs[?OutputKey==`WebsiteBucketName`].OutputValue' `
    --output text `
    --region "$AwsRegion"

$DistributionId = aws cloudformation describe-stacks `
    --stack-name "$StackPrefix-Frontend" `
    --query 'Stacks[0].Outputs[?OutputKey==`DistributionId`].OutputValue' `
    --output text `
    --region "$AwsRegion"

$WebsiteUrl = aws cloudformation describe-stacks `
    --stack-name "$StackPrefix-Frontend" `
    --query 'Stacks[0].Outputs[?OutputKey==`WebsiteUrl`].OutputValue' `
    --output text `
    --region "$AwsRegion"

Write-Host "📁 Uploading files to S3..." -ForegroundColor Yellow
Set-Location frontend
aws s3 sync dist/ "s3://$WebsiteBucket" --delete `
    --cache-control 'max-age=31536000' --exclude '*.html'
aws s3 sync dist/ "s3://$WebsiteBucket" --delete `
    --cache-control 'max-age=3600' --include '*.html'

Write-Host "🔄 Creating CloudFront invalidation..." -ForegroundColor Yellow
$InvalidationId = aws cloudfront create-invalidation `
    --distribution-id "$DistributionId" `
    --paths '/*' `
    --query 'Invalidation.Id' `
    --output text

Write-Host "⏳ Waiting for invalidation to complete..." -ForegroundColor Yellow
aws cloudfront wait invalidation-completed `
    --distribution-id "$DistributionId" `
    --id "$InvalidationId"

Write-Host "✅ Deployment completed successfully!" -ForegroundColor Green
Write-Host "🌐 Website URL: $WebsiteUrl" -ForegroundColor Cyan
Write-Host "📊 CloudFront Distribution ID: $DistributionId" -ForegroundColor Cyan
Write-Host "🪣 S3 Bucket: $WebsiteBucket" -ForegroundColor Cyan