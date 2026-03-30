#!/usr/bin/env python3
import subprocess
import sys
import os

def run_tests():
    """Run the doctor module tests for task 31"""
    frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
    
    print("Running Task 31 - Doctor Module Tests...")
    print(f"Working directory: {frontend_dir}\n")
    
    # Try to run vitest directly
    vitest_path = os.path.join(frontend_dir, 'node_modules', 'vitest', 'vitest.mjs')
    
    if not os.path.exists(vitest_path):
        print(f"ERROR: Vitest not found at {vitest_path}")
        print("Please run 'npm install' in the frontend directory first.")
        return 1
    
    cmd = [
        'node',
        vitest_path,
        'run',
        'src/pages/doctor/__tests__/'
    ]
    
    print(f"Command: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=False,
            text=True
        )
        return result.returncode
    except Exception as e:
        print(f"ERROR: Failed to run tests: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(run_tests())
