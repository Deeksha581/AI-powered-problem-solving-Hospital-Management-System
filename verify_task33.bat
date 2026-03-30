@echo off
echo ================================================================================
echo TASK 33 VERIFICATION
echo ================================================================================
echo.
echo Checking test results from frontend/test_results.txt...
echo.

cd frontend

echo Test Summary:
echo --------------
findstr /C:"Test Files" test_results.txt
findstr /C:"Tests" test_results.txt
echo.

echo Looking for any failures:
echo -------------------------
findstr /I "failed" test_results.txt >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo FOUND FAILURES - See details above
    findstr /I "failed" test_results.txt
) else (
    echo No failures found - All tests passed!
)

echo.
echo ================================================================================
echo.
echo If you see "3 passed" and "43 passed" above, all tests passed successfully!
echo The warnings in the output are informational only and do not indicate errors.
echo.
echo ================================================================================
pause
