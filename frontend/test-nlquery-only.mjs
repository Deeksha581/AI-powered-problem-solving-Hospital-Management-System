import { exec } from 'child_process';
import { promisify } from 'util';

const execAsync = promisify(exec);

async function runTest() {
  try {
    console.log('Running NLQueryPage test...\n');
    const { stdout, stderr } = await execAsync(
      'npx vitest run src/pages/ai/__tests__/NLQueryPage.test.tsx',
      { cwd: process.cwd(), maxBuffer: 10 * 1024 * 1024 }
    );
    
    console.log(stdout);
    if (stderr) console.error(stderr);
    
    process.exit(0);
  } catch (error) {
    console.error('Test execution failed:', error.message);
    if (error.stdout) console.log(error.stdout);
    if (error.stderr) console.error(error.stderr);
    process.exit(1);
  }
}

runTest();
