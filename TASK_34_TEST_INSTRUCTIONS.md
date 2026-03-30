# Task 34: AI Features Frontend - Test Instructions

## Problem Identified

Vitest is currently running in **watch mode** in your terminal, which is why you're seeing:
```
PASS  Waiting for file changes...press h to show help, press q to quit
```

## Solution

### Step 1: Stop the Watch Mode
In your terminal where Vitest is running, press **`q`** to quit the watch mode.

### Step 2: Run the Tests

You have several options:

#### Option A: Run All AI Tests (Recommended)
```bash
cd frontend
npx vitest run src/pages/ai/__tests__/
```

#### Option B: Run Individual Test Files
```bash
cd frontend
npx vitest run src/pages/ai/__tests__/AIRecommendationsPage.test.tsx
npx vitest run src/pages/ai/__tests__/NLQueryPage.test.tsx
npx vitest run src/pages/ai/__tests__/ReportsPage.test.tsx
```

#### Option C: Run All Frontend Tests
```bash
cd frontend
npm test -- --run
```

#### Option D: Use the Batch File (Windows)
```bash
cd frontend
test_ai_simple.bat
```

### Step 3: Verify Test Results

You should see output like:
```
✓ src/pages/ai/__tests__/AIRecommendationsPage.test.tsx (X tests)
✓ src/pages/ai/__tests__/NLQueryPage.test.tsx (X tests)
✓ src/pages/ai/__tests__/ReportsPage.test.tsx (X tests)

Test Files  3 passed (3)
     Tests  X passed (X)
```

## What Was Fixed

1. **Updated vite.config.ts** - Added explicit `include` pattern for test files
2. **Created test_ai_simple.bat** - Simple batch file to run AI tests
3. **Created run_ai_tests.ps1** - PowerShell script with better formatting

## Common Issues

### Issue: "no tests" message
**Cause**: Vitest is in watch mode waiting for input
**Solution**: Press 'q' to quit, then run tests with `--run` flag

### Issue: Tests not found
**Cause**: Wrong working directory
**Solution**: Make sure you're in the `frontend` directory

### Issue: Module not found errors
**Cause**: Dependencies not installed
**Solution**: Run `npm install` in the frontend directory

## Next Steps

After tests pass:
1. Mark Task 34.4 as complete
2. Proceed to Task 35 (Frontend Deployment)
