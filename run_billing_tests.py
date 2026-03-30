#!/usr/bin/env python3
"""Run billing module tests and capture results."""

import subprocess
import sys
import os

def run_tests():
    """Run the billing module tests."""
    os.chdir('frontend')
    
    # Run vitest with specific test files
    cmd = [
        'npm', 'run', 'test', '--',
        'src/pages/billing/__tests__/InvoiceManagementPage.test.tsx',
        'src/pages/billing/__tests__/InsuranceClaimsPage.test.tsx',
        '--run',
        '--reporter=verbose'
    ]
    
    print("Running billing module tests...")
    print(f"Command: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            shell=True
        )
        
        print("STDOUT:")
        print(result.stdout)
        print("\nSTDERR:")
        print(result.stderr)
        print(f"\nReturn code: {result.returncode}")
        
        return result.returncode
        
    except subprocess.TimeoutExpired:
        print("ERROR: Test execution timed out after 120 seconds")
        return 1
    except Exception as e:
        print(f"ERROR: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(run_tests())
