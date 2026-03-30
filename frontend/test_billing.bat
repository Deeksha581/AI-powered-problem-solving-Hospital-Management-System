@echo off
cd /d "%~dp0"
call npm run test -- src/pages/billing/__tests__/ --run
