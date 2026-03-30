const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

// Create results directory
const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, -5);
const resultsDir = `test_results_${timestamp}`;
if (!fs.existsSync(resultsDir)) {
  fs.mkdirSync(resultsDir);
}

console.log('========================================');
console.log('Running Frontend Tests in Batches');
console.log('========================================\n');

// Test directories to run
const testDirs = [
  'src/pages/__tests__',
  'src/store/slices/__tests__',
  'src/pages/admin/__tests__',
  'src/pages/doctor/__tests__',
  'src/pages/billing/__tests__',
  'src/pages/inventory/__tests__',
  'src/pages/ai/__tests__'
];

let totalPassed = 0;
let totalFailed = 0;
let totalTests = 0;
const batchResults = [];

for (const dir of testDirs) {
  const dirName = dir.replace(/src\/pages\/|src\/store\/slices\/|\/__tests__/g, '').replace(/\//g, '_') || 'core';
  
  console.log(`\nRunning tests in: ${dir}`);
  console.log('----------------------------------------');
  
  const outputFile = path.join(resultsDir, `${dirName}_results.txt`);
  
  try {
    // Run tests for this directory
    const output = execSync(`npx vitest run --reporter=verbose ${dir}`, {
      encoding: 'utf8',
      stdio: 'pipe',
      maxBuffer: 10 * 1024 * 1024 // 10MB buffer
    });
    
    // Save output
    fs.writeFileSync(outputFile, output);
    
    // Parse results
    const passedMatch = output.match(/(\d+) passed/);
    const failedMatch = output.match(/(\d+) failed/);
    const testFilesMatch = output.match(/Test Files\s+\d+\s+passed.*\((\d+)\)/);
    
    const passed = passedMatch ? parseInt(passedMatch[1]) : 0;
    const failed = failedMatch ? parseInt(failedMatch[1]) : 0;
    const tests = testFilesMatch ? parseInt(testFilesMatch[1]) : passed + failed;
    
    totalPassed += passed;
    totalFailed += failed;
    totalTests += tests;
    
    batchResults.push({
      dir: dirName,
      passed,
      failed,
      tests,
      status: failed === 0 ? 'PASS' : 'FAIL'
    });
    
    console.log(`  Passed: ${passed}`);
    if (failed > 0) {
      console.log(`  Failed: ${failed}`);
    }
  } catch (error) {
    console.error(`  Error running tests: ${error.message}`);
    fs.writeFileSync(outputFile, error.stdout || error.message);
    
    // Try to parse partial results
    const output = error.stdout || '';
    const passedMatch = output.match(/(\d+) passed/);
    const failedMatch = output.match(/(\d+) failed/);
    
    const passed = passedMatch ? parseInt(passedMatch[1]) : 0;
    const failed = failedMatch ? parseInt(failedMatch[1]) : 0;
    
    totalPassed += passed;
    totalFailed += failed;
    totalTests += passed + failed;
    
    batchResults.push({
      dir: dirName,
      passed,
      failed,
      tests: passed + failed,
      status: 'ERROR'
    });
  }
}

// Create summary report
const passRate = totalTests > 0 ? ((totalPassed / totalTests) * 100).toFixed(2) : 0;

const summary = `========================================
FRONTEND TEST SUITE - COMPLETE RESULTS
========================================
Execution Date: ${new Date().toLocaleString()}

SUMMARY
========================================
Total Tests Run:    ${totalTests}
Tests Passed:       ${totalPassed}
Tests Failed:       ${totalFailed}
Pass Rate:          ${passRate}%

TEST BATCHES
========================================
${batchResults.map(r => `${r.status === 'PASS' ? '✓' : '✗'} ${r.dir.padEnd(20)} - ${r.passed}/${r.tests} passed`).join('\n')}

DETAILED RESULTS
========================================
See individual result files in: ${resultsDir}

`;

const summaryFile = path.join(resultsDir, 'SUMMARY.txt');
fs.writeFileSync(summaryFile, summary);

console.log('\n========================================');
console.log('TEST EXECUTION COMPLETE');
console.log('========================================\n');
console.log(`Total Tests:  ${totalTests}`);
console.log(`Passed:       ${totalPassed}`);
console.log(`Failed:       ${totalFailed}`);
console.log(`Pass Rate:    ${passRate}%\n`);
console.log(`Results saved to: ${resultsDir}`);
console.log(`Summary: ${summaryFile}\n`);

// Display summary
console.log(summary);

// Exit with error code if tests failed
process.exit(totalFailed > 0 ? 1 : 0);
