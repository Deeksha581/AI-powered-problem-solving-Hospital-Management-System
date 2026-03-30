@echo off
cd /d "%~dp0"
echo Running Inventory Module Tests...
call npm test -- --run --reporter=verbose src/pages/inventory/__tests__/ > test_results.txt 2>&1
type test_results.txt
