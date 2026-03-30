@echo off
cd /d "%~dp0"
call npm run test -- src/pages/billing/__tests__/ --run > test_output.txt 2>&1
type test_output.txt
