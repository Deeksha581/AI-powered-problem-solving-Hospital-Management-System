import { spawn } from 'child_process';

const child = spawn('npx', [
  'vitest',
  'run',
  '--reporter=verbose',
  'src/pages/inventory/__tests__/ExpiryAlertsPage.test.tsx',
  'src/pages/inventory/__tests__/InventoryTrackingPage.test.tsx',
  'src/pages/inventory/__tests__/PurchaseOrderPage.test.tsx'
], {
  stdio: 'inherit',
  shell: true
});

child.on('exit', (code) => {
  process.exit(code);
});
