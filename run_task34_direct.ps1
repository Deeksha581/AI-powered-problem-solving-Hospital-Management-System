# Task 34: AI Features Frontend Tests
# Direct PowerShell test runner

Write-Host ""
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE" -ForegroundColor Cyan
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""

Set-Location frontend

Write-Host "Running AI Features Tests..." -ForegroundColor Yellow
Write-Host ""

# Run all AI tests together
npx vitest run --reporter=verbose src/pages/ai/__tests__/

$exitCode = $LASTEXITCODE

Set-Location ..

Write-Host ""
Write-Host "================================================================================" -ForegroundColor Cyan
if ($exitCode -eq 0) {
    Write-Host "ALL TASK 34 TESTS PASSED!" -ForegroundColor Green
} else {
    Write-Host "SOME TESTS FAILED" -ForegroundColor Red
}
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""

exit $exitCode
