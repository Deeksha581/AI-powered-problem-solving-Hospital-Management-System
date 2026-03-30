@echo off
cd /d "%~dp0"
echo Running Task 33 Inventory Module Tests (Retry)...
echo ================================================================================
npm run test -- src/pages/inventory/__tests__/ --run > task33_results_v2.txt 2>&1
echo.
echo Tests completed. Check task33_results_v2.txt for results.
timeout /t 2 >nul
