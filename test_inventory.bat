@echo off
cd frontend
call npx vitest run --no-watch --reporter=verbose src/pages/inventory/__tests__/ > ../inventory_test_results.txt 2>&1
type ../inventory_test_results.txt
