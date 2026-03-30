@echo off
cd frontend
echo Installing dependencies...
call npm install
echo.
echo Running tests...
call npm test -- --run
