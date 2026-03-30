@echo off
cd /d "%~dp0"
node ./node_modules/vitest/vitest.mjs run src/pages/inventory/__tests__/ > task33_test_results_v2.txt 2>&1
type task33_test_results_v2.txt
