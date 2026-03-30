import subprocess
import sys
import os

os.chdir('frontend')

# Run vitest with specific test files
cmd = [
    'npx',
    'vitest',
    'run',
    'src/pages/ai/__tests__/AIRecommendationsPage.test.tsx',
    'src/pages/ai/__tests__/NLQueryPage.test.tsx',
    'src/pages/ai/__tests__/ReportsPage.test.tsx',
    '--reporter=verbose',
    '--no-coverage'
]

print("Running Task 34 AI Features tests...")
print(f"Command: {' '.join(cmd)}\n")

result = subprocess.run(
    cmd,
    capture_output=True,
    text=True,
    env={**os.environ, 'CI': 'true'}
)

print("STDOUT:")
print(result.stdout)
print("\nSTDERR:")
print(result.stderr)
print(f"\nExit code: {result.returncode}")

sys.exit(result.returncode)
