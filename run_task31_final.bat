@echo off
echo ========================================
echo Task 31 - Doctor Module Tests
echo ========================================
echo.
echo Clearing Vite cache...
if exist "frontend\node_modules\.vite" (
    rmdir /s /q "frontend\node_modules\.vite"
    echo Cache cleared!
) else (
    echo No cache found (OK)
)
echo.
echo Running tests...
echo.
cd frontend
call npm test -- --run src/pages/doctor/__tests__/
cd ..
echo.
echo ========================================
echo Tests Complete!
echo ========================================
pause
