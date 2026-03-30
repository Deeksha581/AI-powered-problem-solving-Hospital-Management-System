const { spawn } = require('child_process');
const path = require('path');

const frontendDir = path.join(__dirname, 'frontend');

console.log('Running doctor module tests...\n');

const testProcess = spawn('node', [
  path.join(frontendDir, 'node_modules', 'vitest', 'vitest.mjs'),
  'run',
  'src/pages/doctor/__tests__/'
], {
  cwd: frontendDir,
  stdio: 'inherit',
  shell: true
});

testProcess.on('close', (code) => {
  console.log(`\nTest process exited with code ${code}`);
  process.exit(code);
});

testProcess.on('error', (err) => {
  console.error('Failed to start test process:', err);
  process.exit(1);
});
