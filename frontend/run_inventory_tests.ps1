$ErrorActionPreference = "Continue"

Write-Host "Running Inventory Module Tests..." -ForegroundColor Cyan
Write-Host "=================================" -ForegroundColor Cyan
Write-Host ""

Set-Location $PSScriptRoot

# Run vitest with explicit configuration
$env:CI = "true"
npx vitest run --reporter=verbose --config=vite.config.ts src/pages/inventory/__tests__/

Write-Host ""
Write-Host "Test execution completed" -ForegroundColor Green
