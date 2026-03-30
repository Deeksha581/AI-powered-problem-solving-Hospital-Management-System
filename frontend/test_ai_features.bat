@echo off
echo ================================================================================
echo TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE
echo ================================================================================
echo.

call npx vitest run src/pages/ai/__tests__/AIRecommendationsPage.test.tsx --reporter=verbose
if %ERRORLEVEL% NEQ 0 (
    echo FAILED: AIRecommendationsPage.test.tsx
    exit /b 1
)

call npx vitest run src/pages/ai/__tests__/NLQueryPage.test.tsx --reporter=verbose
if %ERRORLEVEL% NEQ 0 (
    echo FAILED: NLQueryPage.test.tsx
    exit /b 1
)

call npx vitest run src/pages/ai/__tests__/ReportsPage.test.tsx --reporter=verbose
if %ERRORLEVEL% NEQ 0 (
    echo FAILED: ReportsPage.test.tsx
    exit /b 1
)

echo.
echo ================================================================================
echo ALL TESTS PASSED!
echo ================================================================================
