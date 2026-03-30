@echo off
echo ========================================
echo Running Task 34 AI Features Tests
echo ========================================
cd frontend
call npm test -- --run --reporter=verbose AIRecommendationsPage.test.tsx NLQueryPage.test.tsx ReportsPage.test.tsx 2>&1
echo.
echo ========================================
echo Test execution completed
echo ========================================
