#!/usr/bin/env python3
"""
Script to run Task 33 Inventory Module tests
"""
import subprocess
import sys
import os

def run_tests():
    """Run the inventory module tests"""
    print("=" * 80)
    print("Running Task 33: Inventory Module Tests")
    print("=" * 80)
    print()
    
    # Change to frontend directory
    frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
    
    # Run the tests
    test_paths = [
        'src/pages/inventory/__tests__/InventoryTrackingPage.test.tsx',
        'src/pages/inventory/__tests__/ExpiryAlertsPage.test.tsx',
        'src/pages/inventory/__tests__/PurchaseOrderPage.test.tsx',
    ]
    
    for test_path in test_paths:
        print(f"\n{'=' * 80}")
        print(f"Running: {test_path}")
        print('=' * 80)
        
        try:
            result = subprocess.run(
                ['npx', 'vitest', 'run', test_path],
                cwd=frontend_dir,
                capture_output=True,
                text=True,
                timeout=120
            )
            
            print(result.stdout)
            if result.stderr:
                print("STDERR:", result.stderr)
            
            if result.returncode != 0:
                print(f"\n❌ Tests FAILED for {test_path}")
                print(f"Exit code: {result.returncode}")
            else:
                print(f"\n✅ Tests PASSED for {test_path}")
                
        except subprocess.TimeoutExpired:
            print(f"\n⏱️ Tests TIMEOUT for {test_path}")
        except Exception as e:
            print(f"\n❌ Error running tests for {test_path}: {e}")
    
    print("\n" + "=" * 80)
    print("Task 33 Test Execution Complete")
    print("=" * 80)

if __name__ == '__main__':
    run_tests()
