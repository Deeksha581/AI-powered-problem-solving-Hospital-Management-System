@echo off
cd /d "%~dp0"
call npx vitest run src/pages/ai/__tests__/ReportsPage.test.tsx --reporter=verbose > test_output.txt 2>&1
type test_output.txt
