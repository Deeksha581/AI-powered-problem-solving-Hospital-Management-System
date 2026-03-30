@echo off
echo Running Task 34 AI Features Tests...
echo.
npx vitest run src/pages/ai/__tests__/ > task34_results.txt 2>&1
echo.
echo Test execution completed. Check task34_results.txt for results.
type task34_results.txt
