#!/usr/bin/env python3
"""
Test runner for Task 34: AI Features Frontend Module
Runs all tests for AI recommendations, NL query, and reports pages
"""

import subprocess
import sys
import os

def run_command(cmd, cwd=None):
    """Run a command and return the result"""
    print(f"\n{'='*80}")
    print(f"Running: {' '.join(cmd)}")
    print(f"{'='*80}\n")
    
    result = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True
    )
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    
    return result.returncode == 0

def main():
    """Run all Task 34 tests"""
    frontend_dir = "frontend"
    
    if not os.path.exists(frontend_dir):
        print(f"Error: {frontend_dir} directory not found")
        return False
    
    print("\n" + "="*80)
    print("TASK 34: AI FEATURES FRONTEND MODULE - TEST SUITE")
    print("="*80)
    
    # Test files to run
    test_files = [
        "src/pages/ai/__tests__/AIRecommendationsPage.test.tsx",
        "src/pages/ai/__tests__/NLQueryPage.test.tsx",
        "src/pages/ai/__tests__/ReportsPage.test.tsx",
    ]
    
    all_passed = True
    results = {}
    
    for test_file in test_files:
        test_name = os.path.basename(test_file)
        print(f"\n{'='*80}")
        print(f"Testing: {test_name}")
        print(f"{'='*80}")
        
        success = run_command(
            ["npm", "run", "test", "--", test_file, "--run"],
            cwd=frontend_dir
        )
        
        results[test_name] = "✓ PASSED" if success else "✗ FAILED"
        if not success:
            all_passed = False
    
    # Print summary
    print("\n" + "="*80)
    print("TEST SUMMARY - TASK 34: AI FEATURES")
    print("="*80)
    
    for test_name, result in results.items():
        print(f"{result} - {test_name}")
    
    print("="*80)
    
    if all_passed:
        print("\n✓ ALL TESTS PASSED!")
        print("\nTask 34 AI Features module is complete and all tests are passing.")
        return True
    else:
        print("\n✗ SOME TESTS FAILED")
        print("\nPlease review the test output above for details.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
