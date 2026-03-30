#!/usr/bin/env python3
"""
Run Task 33 Inventory Module Tests
"""
import subprocess
import sys
import os
from datetime import datetime

def run_inventory_tests():
    """Run the inventory module tests using vitest"""
    print("=" * 80)
    print("Task 33: Inventory Module Test Execution")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Change to frontend directory
    frontend_dir = os.path.join(os.getcwd(), 'frontend')
    
    if not os.path.exists(frontend_dir):
        print(f"ERROR: Frontend directory not found at {frontend_dir}")
        return 1
    
    print(f"Working directory: {frontend_dir}")
    print()
    
    # Run vitest with specific test files
    test_files = [
        "src/pages/inventory/__tests__/InventoryTrackingPage.test.tsx",
        "src/pages/inventory/__tests__/ExpiryAlertsPage.test.tsx",
        "src/pages/inventory/__tests__/PurchaseOrderPage.test.tsx"
    ]
    
    print("Running inventory module tests...")
    print("-" * 80)
    
    try:
        # Run vitest in run mode (non-interactive)
        cmd = ["npx", "vitest", "run", "--reporter=verbose"] + test_files
        
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=120  # 2 minute timeout
        )
        
        # Print output
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        print()
        print("-" * 80)
        print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Exit code: {result.returncode}")
        
        if result.returncode == 0:
            print()
            print("✅ ALL TESTS PASSED!")
            print()
            
            # Create success report
            with open('TASK_33_TEST_SUCCESS.md', 'w') as f:
                f.write("# Task 33: Inventory Module Tests - SUCCESS\n\n")
                f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"**Status:** ✅ ALL TESTS PASSED\n\n")
                f.write("## Test Output\n\n")
                f.write("```\n")
                f.write(result.stdout)
                f.write("\n```\n")
            
            print("Report saved to: TASK_33_TEST_SUCCESS.md")
        else:
            print()
            print("❌ SOME TESTS FAILED")
            print()
            
            # Create failure report
            with open('TASK_33_TEST_FAILURES.md', 'w') as f:
                f.write("# Task 33: Inventory Module Tests - FAILURES\n\n")
                f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"**Status:** ❌ TESTS FAILED\n")
                f.write(f"**Exit Code:** {result.returncode}\n\n")
                f.write("## Test Output\n\n")
                f.write("```\n")
                f.write(result.stdout)
                f.write("\n```\n")
                if result.stderr:
                    f.write("\n## Error Output\n\n")
                    f.write("```\n")
                    f.write(result.stderr)
                    f.write("\n```\n")
            
            print("Report saved to: TASK_33_TEST_FAILURES.md")
        
        return result.returncode
        
    except subprocess.TimeoutExpired:
        print()
        print("❌ TEST EXECUTION TIMED OUT (120 seconds)")
        return 1
    except Exception as e:
        print()
        print(f"❌ ERROR: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(run_inventory_tests())
