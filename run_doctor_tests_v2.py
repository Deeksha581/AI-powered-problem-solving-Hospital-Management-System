#!/usr/bin/env python3
"""
Script to run Task 31 Doctor Module tests using node directly
"""
import subprocess
import sys
import os
import json

def run_tests():
    """Run the doctor module tests"""
    print("=" * 80)
    print("Running Task 31: Doctor Module Tests")
    print("=" * 80)
    print()
    
    # Change to frontend directory
    frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
    
    if not os.path.exists(frontend_dir):
        print(f"Error: Frontend directory not found at {frontend_dir}")
        return 1
    
    # Check if node_modules exists
    node_modules = os.path.join(frontend_dir, 'node_modules')
    if not os.path.exists(node_modules):
        print("Error: node_modules not found. Please run 'npm install' first.")
        return 1
    
    # Test files to run
    test_files = [
        "src/pages/doctor/__tests__/PatientRecordPage.test.tsx",
        "src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx",
        "src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx"
    ]
    
    print(f"Working directory: {frontend_dir}")
    print(f"Test files: {len(test_files)}")
    print()
    
    # Try to run tests using node directly with vitest
    try:
        vitest_path = os.path.join(node_modules, '.bin', 'vitest.cmd')
        
        if not os.path.exists(vitest_path):
            vitest_path = os.path.join(node_modules, 'vitest', 'vitest.mjs')
        
        if not os.path.exists(vitest_path):
            print(f"Error: vitest not found in node_modules")
            print("Please run: npm install")
            return 1
        
        # Use the npm test script instead
        cmd = ["npm", "test", "--", "--run"] + test_files
        print(f"Running command: {' '.join(cmd)}")
        print()
        
        # Use shell=True for Windows
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=120,
            shell=True
        )
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        return result.returncode
        
    except subprocess.TimeoutExpired:
        print("Error: Test execution timed out after 120 seconds")
        return 1
    except Exception as e:
        print(f"Error running tests: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(run_tests())
