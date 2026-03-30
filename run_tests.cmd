@echo off
chcp 65001 >nul
cd frontend
echo Running Admin Module Tests...
echo.
npx vitest run src/pages/admin/__tests__ --reporter=verbose > ..\test_output_task30.txt 2>&1
type ..\test_output_task30.txt
