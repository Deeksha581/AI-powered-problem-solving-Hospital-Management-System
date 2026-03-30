@echo off
cd frontend
if not exist node_modules (
    echo Installing dependencies...
    npm install
)
echo.
echo Running Admin Module tests...
npx vitest run src/pages/admin/__tests__
