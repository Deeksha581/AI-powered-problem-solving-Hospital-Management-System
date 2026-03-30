@echo off
cd /d "%~dp0"
call npx vitest run src/pages/ai/__tests__/ReportsPage.test.tsx --reporter=verbose
