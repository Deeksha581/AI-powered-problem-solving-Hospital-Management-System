@echo off
cd /d "%~dp0"
node node_modules/vitest/vitest.mjs src/pages/inventory/__tests__/ --run --reporter=verbose > task33_results.txt 2>&1
echo Tests completed. Output saved to task33_results.txt
timeout /t 2 >nul
