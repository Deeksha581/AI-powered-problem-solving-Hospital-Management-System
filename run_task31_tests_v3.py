#!/usr/bin/env python3
import subprocess
import sys
import os

def run_tests():
    """Run the doctor module tests for task 31"""
    frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
    
    print("Running Task 31 - Doctor Module Tests...\n")
    print(f"Working directory: {frontend_dir}\n")
    
    vitest_path = os.path.join(frontend_dir, 'node_modules', 'vitest', 'vitest.mjs')
    
    if not os.path.exists(vitest_path):
        print(f"ERROR: Vitest not found at {vitest_path}")
        print("Please run 'npm install' in the frontend directory first.")
        return 1
    
    cmd = [
        'node',
        vitest_path,
        'run',
        'src/pages/doctor/__tests__/',
        '--reporter=verbose'
    ]
    
    print(f"Command: {' '.join(cmd)}\n")
    print("=" * 80)
    
    try:
        # Use UTF-8 encoding and handle errors gracefully
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',  # Replace invalid characters instead of failing
            timeout=120
        )
        
        print(result.stdout)
        if result.stderr:
            print("\nSTDERR:")
            print(result.stderr)
        
        print("=" * 80)
        print(f"\nTest process exited with code {result.returncode}")
        
        # Write output to file for review
        output_file = os.path.join(os.path.dirname(__file__), 'TASK_31_TEST_OUTPUT.txt')
        with open(output_file, 'w', encoding='utf-8', errors='replace') as f:
            f.write("TASK 31 - DOCTOR MODULE TEST RESULTS\n")
            f.write("=" * 80 + "\n\n")
            f.write("STDOUT:\n")
            f.write(result.stdout)
            f.write("\n\nSTDERR:\n")
            f.write(result.stderr if result.stderr else "(none)")
            f.write(f"\n\nExit Code: {result.returncode}\n")
        
        print(f"\nFull output saved to: {output_file}")
        
        return result.returncode
    except subprocess.TimeoutExpired:
        print("ERROR: Test execution timed out after 120 seconds")
        return 1
    except Exception as e:
        print(f"ERROR: Failed to run tests: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == '__main__':
    sys.exit(run_tests())
