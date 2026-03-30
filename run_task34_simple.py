#!/usr/bin/env python3
import subprocess
import os
import sys

# Set environment variables to force non-interactive mode
env = os.environ.copy()
env['CI'] = 'true'
env['VITEST_WATCH'] = 'false'

# Change to frontend directory
os.chdir('frontend')

# Run vitest with explicit configuration
cmd = [
    'npx', 'vitest', 'run',
    '--config', 'vitest.task34.config.ts',
    '--reporter=verbose',
    '--no-watch'
]

print("Running Task 34 AI Features Tests...")
print(f"Command: {' '.join(cmd)}")
print("="*80)

result = subprocess.run(cmd, env=env, capture_output=False, text=True)

sys.exit(result.returncode)
