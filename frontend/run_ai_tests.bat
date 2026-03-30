@echo off
cd /d "%~dp0"
call npm run test -- src/pages/ai/__tests__/ --run
