@echo off
echo ================================================================================
echo TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE
echo ================================================================================
echo.

cd /d "%~dp0"

echo Running AI Features Tests...
echo.

call npx vitest run --reporter=verbose --run src/pages/ai/__tests__/

echo.
echo ================================================================================
if %ERRORLEVEL% EQU 0 (
    echo ALL TASK 34 TESTS PASSED!
) else (
    echo SOME TESTS FAILED
)
echo ================================================================================
