#!/usr/bin/env pwsh

Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE" -ForegroundColor Cyan
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""

$testFailed = $false

# Run all AI tests
Write-Host "Running AI module tests..." -ForegroundColor Yellow
& npx vitest run "src/pages/ai/__tests__"

if ($LASTEXITCODE -ne 0) {
    Write-Host "FAILED: AI module tests" -ForegroundColor Red
    $testFailed = $true
} else {
    Write-Host "PASSED: AI module tests" -ForegroundColor Green
}

Write-Host ""
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "TEST SUMMARY - TASK 34: AI FEATURES" -ForegroundColor Cyan
Write-Host "================================================================================" -ForegroundColor Cyan

if ($testFailed) {
    Write-Host ""
    Write-Host "SOME TESTS FAILED" -ForegroundColor Red
    Write-Host "Please review the test output above for details." -ForegroundColor Yellow
    exit 1
} else {
    Write-Host ""
    Write-Host "ALL TESTS PASSED!" -ForegroundColor Green
    Write-Host "Task 34 AI Features module is complete and all tests are passing." -ForegroundColor Green
    exit 0
}
