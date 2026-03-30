#!/usr/bin/env node

const { execSync } = require('child_process');

try {
  console.log('Running frontend tests in CI mode...\n');
  
  execSync('npx vitest run --reporter=verbose', {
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
