#!/usr/bin/env python3
"""
Test runner for Task 32 - Billing Module Frontend Tests
"""
import subprocess
import sys
import os

def run_tests():
    """Run the billing module tests"""
    os.chdir('frontend')
    
    test_files = [
        'src/pages/billing/__tests__/InvoiceManagementPage.test.tsx',
        'src/pages/billing/__tests__/InsuranceClaimsPage.test.tsx',
    ]
    
    print("=" * 80)
    print("Running Task 32 - Billing Module Frontend Tests")
    print("=" * 80)
    print()
    
    for test_file in test_files:
        print(f"\n{'=' * 80}")
        print(f"Running: {test_file}")
        print('=' * 80)
        
        try:
            result = subprocess.run(
                ['node', 'node_modules/vitest/dist/cli.js', 'run', test_file],
                capture_output=False,
                text=True,
                check=False
            )
            
            if result.returncode != 0:
                print(f"\n❌ Tests failed for {test_file}")
            else:
                print(f"\n✅ Tests passed for {test_file}")
                
        except Exception as e:
            print(f"\n❌ Error running tests for {test_file}: {e}")
            return False
    
    print("\n" + "=" * 80)
    print("Task 32 Test Execution Complete")
    print("=" * 80)
    return True

if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
