@echo off
echo ================================================================================
echo TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE
echo ================================================================================
echo.

echo Running AI Recommendations Page tests...
call npm run test -- src/pages/ai/__tests__/AIRecommendationsPage.test.tsx --run
if %ERRORLEVEL% NEQ 0 (
    echo FAILED: AIRecommendationsPage tests
    set TEST_FAILED=1
) else (
    echo PASSED: AIRecommendationsPage tests
)
echo.

echo Running NL Query Page tests...
call npm run test -- src/pages/ai/__tests__/NLQueryPage.test.tsx --run
if %ERRORLEVEL% NEQ 0 (
    echo FAILED: NLQueryPage tests
    set TEST_FAILED=1
) else (
    echo PASSED: NLQueryPage tests
)
echo.

echo Running Reports Page tests...
call npm run test -- src/pages/ai/__tests__/ReportsPage.test.tsx --run
if %ERRORLEVEL% NEQ 0 (
    echo FAILED: ReportsPage tests
    set TEST_FAILED=1
) else (
    echo PASSED: ReportsPage tests
)
echo.

echo ================================================================================
echo TEST SUMMARY - TASK 34: AI FEATURES
echo ================================================================================

if defined TEST_FAILED (
    echo.
    echo SOME TESTS FAILED
    echo Please review the test output above for details.
    exit /b 1
) else (
    echo.
    echo ALL TESTS PASSED!
    echo Task 34 AI Features module is complete and all tests are passing.
    exit /b 0
)
