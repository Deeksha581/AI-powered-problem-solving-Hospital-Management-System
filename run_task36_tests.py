#!/usr/bin/env python3
"""
Task 36 - Frontend End-to-End Test Runner
Runs all frontend tests to verify the system works end-to-end
"""

import subprocess
import sys
import os

def run_command(cmd, cwd=None):
    """Run a command and return the result"""
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=180
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out after 180 seconds"
    except Exception as e:
        return -1, "", str(e)

def main():
    print("=" * 80)
    print("TASK 36: Frontend End-to-End Verification")
    print("=" * 80)
    print()
    
    frontend_dir = os.path.join(os.getcwd(), "frontend")
    
    if not os.path.exists(frontend_dir):
        print("ERROR: Frontend directory not found!")
        return 1
    
    print("Running all frontend tests...")
    print("-" * 80)
    
    # Run npm test
    returncode, stdout, stderr = run_command(
        "npm test -- --run --reporter=verbose",
        cwd=frontend_dir
    )
    
    print(stdout)
    if stderr:
        print("STDERR:", stderr)
    
    print()
    print("=" * 80)
    
    if returncode == 0:
        print("✓ ALL FRONTEND TESTS PASSED!")
        print("=" * 80)
        return 0
    else:
        print("✗ Some tests failed or encountered errors")
        print(f"Exit code: {returncode}")
        print("=" * 80)
        return returncode

if __name__ == "__main__":
    sys.exit(main())
