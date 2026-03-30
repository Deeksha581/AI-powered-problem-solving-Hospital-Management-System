#!/usr/bin/env python3
"""
Run Task 33 Inventory Module Tests
"""
import subprocess
import sys
import os

def run_inventory_tests():
    """Run the inventory module tests using vitest"""
    print("=" * 80)
    print("Running Task 33: Inventory Module Tests")
    print("=" * 80)
    print()
    
    # Change to frontend directory
    frontend_dir = os.path.join(os.getcwd(), 'frontend')
    
    if not os.path.exists(frontend_dir):
        print(f"Error: Frontend directory not found at {frontend_dir}")
        return False
    
    print(f"Working directory: {frontend_dir}")
    print()
    
    # Run vitest with specific test files
    test_files = [
        "src/pages/inventory/__tests__/InventoryTrackingPage.test.tsx",
        "src/pages/inventory/__tests__/ExpiryAlertsPage.test.tsx",
        "src/pages/inventory/__tests__/PurchaseOrderPage.test.tsx"
    ]
    
    print("Running inventory tests...")
    print()
    
    try:
        # Run vitest in run mode (non-interactive)
        cmd = ["npx", "vitest", "run", "--reporter=verbose"] + test_files
        
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=120
        )
        
        # Print output
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        print()
        print("=" * 80)
        
        if result.returncode == 0:
            print("✅ All inventory tests PASSED!")
            print("=" * 80)
            return True
        else:
            print("❌ Some tests FAILED")
            print(f"Exit code: {result.returncode}")
            print("=" * 80)
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ Tests timed out after 120 seconds")
        return False
    except Exception as e:
        print(f"❌ Error running tests: {e}")
        return False

if __name__ == "__main__":
    success = run_inventory_tests()
    sys.exit(0 if success else 1)
