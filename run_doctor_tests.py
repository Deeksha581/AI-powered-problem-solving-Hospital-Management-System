#!/usr/bin/env python3
"""
Script to run Task 31 Doctor Module tests
"""
import subprocess
import sys
import os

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
    
    # Test files to run
    test_files = [
        "src/pages/doctor/__tests__/PatientRecordPage.test.tsx",
        "src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx",
        "src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx"
    ]
    
    print(f"Working directory: {frontend_dir}")
    print(f"Test files: {len(test_files)}")
    print()
    
    # Try to run tests using npx vitest
    try:
        cmd = ["npx", "vitest", "run"] + test_files
        print(f"Running command: {' '.join(cmd)}")
        print()
        
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=120
        )
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        return result.returncode
        
    except subprocess.TimeoutExpired:
        print("Error: Test execution timed out after 120 seconds")
        return 1
    except FileNotFoundError:
        print("Error: npx command not found. Please ensure Node.js and npm are installed.")
        return 1
    except Exception as e:
        print(f"Error running tests: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(run_tests())
