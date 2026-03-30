@echo off
echo ========================================
echo Task 34: AI Features Tests
echo ========================================
cd frontend
call npx vitest run src/pages/ai/__tests__/ --reporter=verbose --no-coverage
cd ..
