@echo off
cd /d "%~dp0frontend"
call npm test -- --run src/pages/doctor/__tests__/PatientRecordPage.test.tsx src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx
pause
