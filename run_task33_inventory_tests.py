#!/usr/bin/env python3
"""
Task 33 Inventory Module Test Runner
Runs the inventory module tests and captures results
"""

import subprocess
import sys
import os
from pathlib import Path

def run_inventory_tests():
    """Run Task 33 inventory module tests"""
    
    print("=" * 80)
    print("TASK 33: INVENTORY MODULE TESTS")
    print("=" * 80)
    print()
    
    # Change to frontend directory
    frontend_dir = Path(__file__).parent / "frontend"
    
    if not frontend_dir.exists():
        print(f"ERROR: Frontend directory not found: {frontend_dir}")
        return False
    
    print(f"Working directory: {frontend_dir}")
    print()
    
    # Run vitest with specific test files
    test_pattern = "src/pages/inventory/__tests__/"
    
    print(f"Running tests: {test_pattern}")
    print("-" * 80)
    print()
    
    try:
        # Use npx to run vitest
        result = subprocess.run(
            ["npx", "vitest", "run", test_pattern, "--reporter=verbose"],
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=180  # 3 minutes timeout
        )
        
        # Print output
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        
        print()
        print("=" * 80)
        
        if result.returncode == 0:
            print("✅ ALL TESTS PASSED!")
            print("=" * 80)
            return True
        else:
            print(f"❌ TESTS FAILED (Exit code: {result.returncode})")
            print("=" * 80)
            return False
            
    except subprocess.TimeoutExpired:
        print()
        print("=" * 80)
        print("❌ TEST EXECUTION TIMED OUT (3 minutes)")
        print("=" * 80)
        return False
    except FileNotFoundError:
        print()
        print("=" * 80)
        print("❌ ERROR: npx command not found")
        print("Please ensure Node.js and npm are installed and in PATH")
        print("=" * 80)
        return False
    except Exception as e:
        print()
        print("=" * 80)
        print(f"❌ ERROR: {str(e)}")
        print("=" * 80)
        return False

if __name__ == "__main__":
    success = run_inventory_tests()
    sys.exit(0 if success else 1)
