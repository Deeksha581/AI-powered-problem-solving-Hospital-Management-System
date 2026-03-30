#!/usr/bin/env python3
"""
Task 34: AI Features Frontend Module - Test Runner
Runs all tests for the AI features frontend pages
"""

import subprocess
import sys
import os

def run_command(cmd, cwd=None):
    """Run a command and return the result"""
    print(f"Running: {' '.join(cmd)}")
    print("-" * 80)
    
    result = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        shell=True
    )
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    return result.returncode == 0

def main():
    print("=" * 80)
    print("TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE")
    print("=" * 80)
    print()
    
    frontend_dir = os.path.join(os.getcwd(), 'frontend')
    
    if not os.path.exists(frontend_dir):
        print("ERROR: frontend directory not found")
        return 1
    
    # Test files to run
    test_files = [
        'src/pages/ai/__tests__/AIRecommendationsPage.test.tsx',
        'src/pages/ai/__tests__/NLQueryPage.test.tsx',
        'src/pages/ai/__tests__/ReportsPage.test.tsx'
    ]
    
    all_passed = True
    
    for test_file in test_files:
        test_name = os.path.basename(test_file)
        print(f"\nRunning {test_name}...")
        print("-" * 80)
        
        # Run vitest with the specific test file
        cmd = f'npx vitest run "{test_file}" --reporter=verbose'
        success = run_command(cmd.split(), cwd=frontend_dir)
        
        if success:
            print(f"✓ PASSED: {test_name}")
        else:
            print(f"✗ FAILED: {test_name}")
            all_passed = False
        
        print()
    
    print("=" * 80)
    print("TEST SUMMARY - TASK 34: AI FEATURES")
    print("=" * 80)
    print()
    
    if all_passed:
        print("✓ ALL TESTS PASSED!")
        print("Task 34 AI Features module is complete and all tests are passing.")
        return 0
    else:
        print("✗ SOME TESTS FAILED")
        print("Please review the test output above for details.")
        return 1

if __name__ == '__main__':
    sys.exit(main())
