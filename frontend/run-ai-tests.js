const { execSync } = require('child_process');

console.log('================================================================================');
console.log('TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE');
console.log('================================================================================\n');

const testFiles = [
  'src/pages/ai/__tests__/AIRecommendationsPage.test.tsx',
  'src/pages/ai/__tests__/NLQueryPage.test.tsx',
  'src/pages/ai/__tests__/ReportsPage.test.tsx'
];

let allPassed = true;

for (const testFile of testFiles) {
  const testName = testFile.split('/').pop();
  console.log(`\nRunning ${testName}...`);
  console.log('--------------------------------------------------------------------------------');
  
  try {
    execSync(`npx vitest run "${testFile}" --reporter=verbose`, {
      stdio: 'inherit',
      cwd: __dirname
    });
    console.log(`✓ PASSED: ${testName}`);
  } catch (error) {
    console.log(`✗ FAILED: ${testName}`);
    allPassed = false;
  }
}

console.log('\n================================================================================');
console.log('TEST SUMMARY - TASK 34: AI FEATURES');
console.log('================================================================================\n');

if (allPassed) {
  console.log('✓ ALL TESTS PASSED!');
  console.log('Task 34 AI Features module is complete and all tests are passing.');
  process.exit(0);
} else {
  console.log('✗ SOME TESTS FAILED');
  console.log('Please review the test output above for details.');
  process.exit(1);
}
