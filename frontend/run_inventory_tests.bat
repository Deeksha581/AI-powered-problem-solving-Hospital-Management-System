@echo off
echo Running Task 33 Inventory Module Tests...
echo.

cd /d "%~dp0"

call npx vitest run src/pages/inventory/__tests__/ --reporter=verbose

echo.
echo Test execution completed.
pause
