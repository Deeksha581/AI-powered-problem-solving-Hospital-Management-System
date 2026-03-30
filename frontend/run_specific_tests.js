#!/usr/bin/env node

const { execSync } = require('child_process');

const testFiles = [
  'src/pages/__tests__/LoginPage.test.tsx',
  'src/pages/admin/__tests__/UserManagementPage.test.tsx',
  'src/pages/billing/__tests__/InvoiceManagementPage.test.tsx',
  'src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx',
];

try {
  console.log('Running specific failing tests...\n');
  
  execSync(`npx vitest run --no-watch --reporter=verbose ${testFiles.join(' ')}`, {
    cwd: __dirname,
    stdio: 'inherit',
    env: { ...process.env, CI: 'true', NODE_ENV: 'test' }
  });
  
  console.log('\n✅ All tests passed!');
  process.exit(0);
} catch (error) {
  console.error('\n❌ Tests failed');
  process.exit(1);
}
