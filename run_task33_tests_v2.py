#!/usr/bin/env python3
"""
Script to run Task 33 Inventory Module tests and capture output
"""
import subprocess
import sys
import os
from datetime import datetime

def run_tests():
    """Run the inventory module tests"""
    print("=" * 80)
    print("Running Task 33: Inventory Module Tests")
    print("=" * 80)
    print()
    
    # Change to frontend directory
    frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
    
    # Output file
    output_file = 'TASK_33_TEST_RESULTS.md'
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(f"# Task 33: Inventory Module Test Results\n\n")
        f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("## Test Execution\n\n")
        
        # Run all inventory tests together
        print("Running all inventory module tests...")
        
        try:
            result = subprocess.run(
                ['node', 'node_modules/vitest/vitest.mjs', 'run', 'src/pages/inventory/__tests__/', '--reporter=verbose'],
                cwd=frontend_dir,
                capture_output=True,
                text=True,
                timeout=120
            )
            
            output = result.stdout + result.stderr
            print(output)
            
            f.write("### All Inventory Tests\n\n")
            f.write("```\n")
            f.write(output)
            f.write("\n```\n\n")
            
            if result.returncode == 0:
                f.write("## ✅ Result: ALL TESTS PASSED\n\n")
                print("\n✅ ALL TESTS PASSED")
            else:
                f.write(f"## ❌ Result: TESTS FAILED (Exit code: {result.returncode})\n\n")
                print(f"\n❌ TESTS FAILED (Exit code: {result.returncode})")
                
        except subprocess.TimeoutExpired:
            error_msg = "⏱️ Tests TIMEOUT after 120 seconds"
            f.write(f"## {error_msg}\n\n")
            print(f"\n{error_msg}")
        except Exception as e:
            error_msg = f"❌ Error running tests: {e}"
            f.write(f"## {error_msg}\n\n")
            print(f"\n{error_msg}")
    
    print(f"\n{'=' * 80}")
    print(f"Results saved to: {output_file}")
    print('=' * 80)

if __name__ == '__main__':
    run_tests()
