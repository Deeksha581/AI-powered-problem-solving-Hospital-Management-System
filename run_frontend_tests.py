#!/usr/bin/env python3
import subprocess
import sys
import os

try:
    # Change to frontend directory
    os.chdir('frontend')
    
    # Run npm test directly with vitest --run flag
    # Use shell=True to avoid encoding issues with subprocess
    result = subprocess.run(
        'npm test -- --run',
        shell=True,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='ignore',  # Ignore undecodable characters completely
        timeout=120
    )
    
    # Print output
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    
    sys.exit(result.returncode)
    
except subprocess.TimeoutExpired:
    print("Test execution timed out after 120 seconds")
    sys.exit(1)
except Exception as e:
    print(f"Error running tests: {e}", file=sys.stderr)
    sys.exit(1)
