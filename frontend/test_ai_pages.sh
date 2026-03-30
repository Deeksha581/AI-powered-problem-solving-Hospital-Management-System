#!/bin/bash

echo "================================================================================"
echo "TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE"
echo "================================================================================"
echo ""

cd "$(dirname "$0")"

echo "Running AI Recommendations Page tests..."
npx vitest run src/pages/ai/__tests__/AIRecommendationsPage.test.tsx --reporter=verbose --no-coverage
if [ $? -ne 0 ]; then
    echo "FAILED: AIRecommendationsPage tests"
    exit 1
fi
echo "PASSED: AIRecommendationsPage tests"
echo ""

echo "Running NL Query Page tests..."
npx vitest run src/pages/ai/__tests__/NLQueryPage.test.tsx --reporter=verbose --no-coverage
if [ $? -ne 0 ]; then
    echo "FAILED: NLQueryPage tests"
    exit 1
fi
echo "PASSED: NLQueryPage tests"
echo ""

echo "Running Reports Page tests..."
npx vitest run src/pages/ai/__tests__/ReportsPage.test.tsx --reporter=verbose --no-coverage
if [ $? -ne 0 ]; then
    echo "FAILED: ReportsPage tests"
    exit 1
fi
echo "PASSED: ReportsPage tests"
echo ""

echo "================================================================================"
echo "TEST SUMMARY - TASK 34: AI FEATURES"
echo "================================================================================"
echo ""
echo "ALL TESTS PASSED!"
echo "Task 34 AI Features module is complete and all tests are passing."
