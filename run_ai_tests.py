import subprocess
import os
import sys

# Change to frontend directory
frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
os.chdir(frontend_dir)

print("Running AI Features Tests...")
print("=" * 80)

# Run the tests
try:
    result = subprocess.run(
        ['npm', 'run', 'test', '--', 'src/pages/ai/__tests__/', '--run'],
        capture_output=True,
        text=True,
        shell=True
    )
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    sys.exit(result.returncode)
except Exception as e:
    print(f"Error running tests: {e}")
    sys.exit(1)
