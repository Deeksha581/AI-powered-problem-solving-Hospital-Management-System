import { spawn } from 'child_process';

const child = spawn('npx', [
  'vitest',
  'run',
  '--reporter=verbose',
  '--no-watch',
  'src/pages/inventory/__tests__/'
], {
  stdio: 'inherit',
  shell: true
});

child.on('exit', (code) => {
  process.exit(code);
});
