@echo off
echo Running Task 33 Inventory Module Tests...
echo Output will be saved to test_results.txt
echo.

npm test -- --run --reporter=verbose src/pages/inventory/__tests__/ > test_results.txt 2>&1

echo.
echo Test execution completed. Check test_results.txt for results.
type test_results.txt
