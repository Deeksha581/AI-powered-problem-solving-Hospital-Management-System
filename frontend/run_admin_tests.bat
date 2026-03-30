@echo off
npx vitest run src/pages/admin/__tests__/AdminDashboardPage.test.tsx > test_retry.txt 2>&1
type test_retry.txt
