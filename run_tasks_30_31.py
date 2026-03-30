#!/usr/bin/env python3
"""
Run Task 30 and Task 31 Tests
"""
import subprocess
import sys
import os

def run_tests():
    """Run Task 30 and Task 31 tests"""
    print("=" * 80)
    print("Running Task 30 & 31 - Admin and Doctor Module Tests")
    print("=" * 80)
    print()
    
    # Get the script directory and construct frontend path
    script_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(script_dir, 'frontend')
    
    if not os.path.exists(frontend_dir):
        print(f"ERROR: Frontend directory not found at {frontend_dir}")
        return 1
    
    print(f"Working directory: {frontend_dir}")
    print()
    
    # Task 30 test files (Admin Module)
    task30_tests = [
        "src/pages/admin/__tests__/AdminDashboardPage.test.tsx",
        "src/pages/admin/__tests__/UserManagementPage.test.tsx",
        "src/pages/admin/__tests__/OperationalMetricsPage.test.tsx"
    ]
    
    # Task 31 test files (Doctor Module)
    task31_tests = [
        "src/pages/doctor/__tests__/PatientRecordPage.test.tsx",
        "src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx",
        "src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx"
    ]
    
    all_tests = task30_tests + task31_tests
    
    print("Running all Task 30 & 31 tests...")
    print(f"Total test files: {len(all_tests)}")
    print("-" * 80)
    
    # Build the command
    cmd = ["npm.cmd", "test", "--", "--run"] + all_tests
    
    try:
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            shell=False
        )
        
        print()
        print("=" * 80)
        if result.returncode == 0:
            print("✓ ALL TESTS PASSED!")
        else:
            print("✗ SOME TESTS FAILED")
            print(f"Exit code: {result.returncode}")
        print("=" * 80)
        
        return result.returncode
            
    except Exception as e:
        print(f"ERROR running tests: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(run_tests())
