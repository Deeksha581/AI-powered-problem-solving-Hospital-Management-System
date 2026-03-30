@echo off
echo Running Inventory Module Tests...
cd /d "%~dp0"
call npm run test -- src/pages/inventory/__tests__/ --run > task33_test_output.txt 2>&1
echo Tests completed! Output saved to task33_test_output.txt
type task33_test_output.txt
