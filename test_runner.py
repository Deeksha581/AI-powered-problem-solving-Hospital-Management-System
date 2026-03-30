import subprocess
import os
import sys

os.chdir('frontend')

# Try to run tests
try:
    proc = subprocess.Popen(
        'npx vitest run src/pages/admin/__tests__',
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding='utf-8',
        errors='replace'
    )
    
    stdout, stderr = proc.communicate(timeout=120)
    
    print(stdout)
    if stderr:
        print("STDERR:", stderr, file=sys.stderr)
    
    sys.exit(proc.returncode)
    
except subprocess.TimeoutExpired:
    proc.kill()
    print("Test execution timed out")
    sys.exit(1)
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
