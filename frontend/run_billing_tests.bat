@echo off
cd /d "%~dp0"
call npm test -- src/pages/billing/__tests__/InvoiceManagementPage.test.tsx --run
call npm test -- src/pages/billing/__tests__/InsuranceClaimsPage.test.tsx --run
