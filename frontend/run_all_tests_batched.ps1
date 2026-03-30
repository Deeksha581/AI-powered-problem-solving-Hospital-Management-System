# Run all frontend tests in batches to avoid timeout
# This script runs tests by directory and compiles results

$ErrorActionPreference = "Continue"
$timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$resultsDir = "test_results_$timestamp"
New-Item -ItemType Directory -Path $resultsDir -Force | Out-Null

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Running Frontend Tests in Batches" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Test directories to run
$testDirs = @(
    "src/pages/__tests__",
    "src/store/slices/__tests__",
    "src/pages/admin/__tests__",
    "src/pages/doctor/__tests__",
    "src/pages/billing/__tests__",
    "src/pages/inventory/__tests__",
    "src/pages/ai/__tests__"
)

$totalPassed = 0
$totalFailed = 0
$totalTests = 0

foreach ($dir in $testDirs) {
    $dirName = $dir -replace "src/pages/|src/store/slices/|/__tests__", "" -replace "/", "_"
    if ($dirName -eq "") { $dirName = "core" }
    
    Write-Host "Running tests in: $dir" -ForegroundColor Yellow
    Write-Host "----------------------------------------" -ForegroundColor Gray
    
    $outputFile = "$resultsDir/${dirName}_results.txt"
    
    # Run tests for this directory
    npx vitest run --reporter=verbose $dir 2>&1 | Tee-Object -FilePath $outputFile
    
    # Parse results from output
    $content = Get-Content $outputFile -Raw
    if ($content -match "(\d+) passed") {
        $passed = [int]$matches[1]
        $totalPassed += $passed
        Write-Host "  Passed: $passed" -ForegroundColor Green
    }
    if ($content -match "(\d+) failed") {
        $failed = [int]$matches[1]
        $totalFailed += $failed
        Write-Host "  Failed: $failed" -ForegroundColor Red
    }
    if ($content -match "Test Files\s+\d+\s+passed.*\((\d+)\)") {
        $tests = [int]$matches[1]
        $totalTests += $tests
    }
    
    Write-Host ""
}

# Create summary report
$summaryFile = "$resultsDir/SUMMARY.txt"
$summary = @"
========================================
FRONTEND TEST SUITE - COMPLETE RESULTS
========================================
Execution Date: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")

SUMMARY
========================================
Total Tests Run:    $totalTests
Tests Passed:       $totalPassed
Tests Failed:       $totalFailed
Pass Rate:          $(if ($totalTests -gt 0) { [math]::Round(($totalPassed / $totalTests) * 100, 2) } else { 0 })%

TEST BATCHES
========================================
"@

foreach ($dir in $testDirs) {
    $dirName = $dir -replace "src/pages/|src/store/slices/|/__tests__", "" -replace "/", "_"
    if ($dirName -eq "") { $dirName = "core" }
    $summary += "`n- $dirName : See ${dirName}_results.txt"
}

$summary += @"

========================================
DETAILED RESULTS
========================================
See individual result files in: $resultsDir

"@

$summary | Out-File -FilePath $summaryFile -Encoding UTF8

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "TEST EXECUTION COMPLETE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Total Tests:  $totalTests" -ForegroundColor White
Write-Host "Passed:       $totalPassed" -ForegroundColor Green
Write-Host "Failed:       $totalFailed" -ForegroundColor $(if ($totalFailed -gt 0) { "Red" } else { "Green" })
Write-Host "Pass Rate:    $(if ($totalTests -gt 0) { [math]::Round(($totalPassed / $totalTests) * 100, 2) } else { 0 })%" -ForegroundColor White
Write-Host ""
Write-Host "Results saved to: $resultsDir" -ForegroundColor Cyan
Write-Host "Summary: $summaryFile" -ForegroundColor Cyan

# Display summary
Get-Content $summaryFile
