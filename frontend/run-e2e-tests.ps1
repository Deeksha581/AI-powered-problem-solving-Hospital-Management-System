# End-to-End Test Runner for Hospital Management System Frontend
# This script runs all E2E tests with proper setup and reporting

param(
    [string]$Environment = "dev",
    [string]$BaseUrl = "http://localhost:5173",
    [switch]$Headed = $false,
    [switch]$Debug = $false,
    [string]$Project = "chromium"
)

$ErrorActionPreference = "Stop"

Write-Host "🧪 Running End-to-End Tests for Hospital Management System" -ForegroundColor Green
Write-Host "Environment: $Environment" -ForegroundColor Yellow
Write-Host "Base URL: $BaseUrl" -ForegroundColor Yellow
Write-Host "Project: $Project" -ForegroundColor Yellow

# Check if Playwright is installed
try {
    npx playwright --version | Out-Null
} catch {
    Write-Host "❌ Playwright is not installed. Installing..." -ForegroundColor Red
    npm install @playwright/test
    npx playwright install
}

# Set environment variables
$env:BASE_URL = $BaseUrl
$env:TEST_ENVIRONMENT = $Environment

# Build the command
$command = "npx playwright test"

if ($Headed) {
    $command += " --headed"
}

if ($Debug) {
    $command += " --debug"
}

$command += " --project=$Project"

# Create test results directory
if (-not (Test-Path "test-results")) {
    New-Item -ItemType Directory -Path "test-results" | Out-Null
}

Write-Host "🚀 Starting E2E tests..." -ForegroundColor Green

try {
    # Run the tests
    Invoke-Expression $command
    
    Write-Host "✅ E2E tests completed successfully!" -ForegroundColor Green
    
    # Check if HTML report exists
    if (Test-Path "playwright-report/index.html") {
        Write-Host "📊 Test report available at: playwright-report/index.html" -ForegroundColor Cyan
        Write-Host "💡 Run 'npx playwright show-report' to view the report" -ForegroundColor Yellow
    }
    
} catch {
    Write-Host "❌ E2E tests failed!" -ForegroundColor Red
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    
    # Show report on failure
    if (Test-Path "playwright-report/index.html") {
        Write-Host "📊 Opening test report for debugging..." -ForegroundColor Yellow
        npx playwright show-report
    }
    
    exit 1
}

Write-Host "🎉 All E2E tests passed!" -ForegroundColor Green