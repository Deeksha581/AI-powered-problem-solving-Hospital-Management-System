@echo off
cd frontend
call npm test -- --run src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx
pause
