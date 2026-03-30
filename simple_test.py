import subprocess
import os

os.chdir('frontend')

result = subprocess.run(
    ['cmd', '/c', 'npx vitest run src/pages/admin/__tests__ > ..\\test_results.txt 2>&1'],
    shell=True
)

print(f"Test execution completed with exit code: {result.returncode}")
