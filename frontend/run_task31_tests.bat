@echo off
echo Running Task 31 - Doctor Module Tests
echo =====================================
npm test -- --run src/pages/doctor/__tests__/PatientRecordPage.test.tsx src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx
