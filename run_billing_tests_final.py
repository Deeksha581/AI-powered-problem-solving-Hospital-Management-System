#!/usr/bin/env python3
"""Run billing module tests and capture results."""

import subprocess
import sys
import os

def run_tests():
    """Run the billing module tests."""
    os.chdir('frontend')
    
    try:
        result = subprocess.run(
            ['npm', 'run', 'test', '--', 'src/pages/billing/__tests__/', '--run'],
            capture_output=True,
            text=True,
            timeout=120
        )
        
        print("STDOUT:")
        print(result.stdout)
        print("\nSTDERR:")
        print(result.stderr)
        print(f"\nReturn code: {result.returncode}")
        
        return result.returncode
    except subprocess.TimeoutExpired:
        print("Tests timed out after 120 seconds")
        return 1
    except Exception as e:
        print(f"Error running tests: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(run_tests())
