@echo off
REM Batch script to run doctor module tests
cd /d "%~dp0"
node node_modules\vitest\vitest.mjs run src/pages/doctor/__tests__/PatientRecordPage.test.tsx src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx
