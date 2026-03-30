# Task 34 - How to Run Tests

## Current Status
✅ **Test fix has been applied** - The failing test in `NLQueryPage.test.tsx` has been fixed
❌ **Tests have not been run yet** - Due to Unicode encoding errors with Python wrappers

## The Problem
Python subprocess cannot read vitest's Unicode output (progress bars, checkmarks) on Windows with cp1252 encoding.

## The Solution
Run the tests directly in your terminal WITHOUT any Python or batch file wrappers.

---

## STEP-BY-STEP INSTRUCTIONS

### Option 1: PowerShell (Recommended)
1. Open PowerShell
2. Navigate to the frontend directory:
   ```powershell
   cd "C:\AI-powered, problem-solving Hospital Management System\AI-powered-problem-solving-Hospital-Management-System\frontend"
   ```
3. Run the tests:
   ```powershell
   npx vitest run src/pages/ai/__tests__/
   ```

### Option 2: Command Prompt
1. Open Command Prompt (cmd)
2. Navigate to the frontend directory:
   ```cmd
   cd "C:\AI-powered, problem-solving Hospital Management System\AI-powered-problem-solving-Hospital-Management-System\frontend"
   ```
3. Run the tests:
   ```cmd
   npx vitest run src/pages/ai/__tests__/
   ```

### Option 3: Git Bash (If installed)
1. Open Git Bash
2. Navigate to the frontend directory:
   ```bash
   cd "/c/AI-powered, problem-solving Hospital Management System/AI-powered-problem-solving-Hospital-Management-System/frontend"
   ```
3. Run the tests:
   ```bash
   npx vitest run src/pages/ai/__tests__/
   ```

---

## Expected Results

If the fix worked correctly, you should see:

```
✓ src/pages/ai/__tests__/AIRecommendationsPage.test.tsx (16 tests)
✓ src/pages/ai/__tests__/NLQueryPage.test.tsx (14 tests)
✓ src/pages/ai/__tests__/ReportsPage.test.tsx (14 tests)

Test Files  3 passed (3)
     Tests  44 passed (44)
```

---

## What Was Fixed

The test "should load query from history when clicked" in `NLQueryPage.test.tsx` was failing because the mock history data was missing required fields:
- `data: {}`
- `visualizations: []`
- `clarificationNeeded: false`

These fields have been added to the mock data.

---

## If Tests Still Fail

If you see any failures after running the tests, please copy the ENTIRE output from your terminal and share it so I can help debug further.

---

## Quick Copy-Paste Commands

**For PowerShell:**
```powershell
cd "C:\AI-powered, problem-solving Hospital Management System\AI-powered-problem-solving-Hospital-Management-System\frontend"; npx vitest run src/pages/ai/__tests__/
```

**For Command Prompt:**
```cmd
cd "C:\AI-powered, problem-solving Hospital Management System\AI-powered-problem-solving-Hospital-Management-System\frontend" && npx vitest run src/pages/ai/__tests__/
```
