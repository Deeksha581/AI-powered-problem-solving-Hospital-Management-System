#!/usr/bin/env python3
"""Check for failing tests in the frontend."""

import subprocess
import sys
import os

def run_tests():
    """Run frontend tests and capture output."""
    frontend_dir = os.path.join(os.getcwd(), 'frontend')
    
    try:
        # Run npm test with --run flag
        result = subprocess.run(
            ['npm', 'test', '--', '--run', '--reporter=verbose'],
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=60
        )
        
        print("STDOUT:")
        print(result.stdout)
        print("\nSTDERR:")
        print(result.stderr)
        print(f"\nExit Code: {result.returncode}")
        
        return result.returncode
        
    except subprocess.TimeoutExpired:
        print("Test execution timed out after 60 seconds")
        return 1
    except Exception as e:
        print(f"Error running tests: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(run_tests())
