#!/usr/bin/env python3
import subprocess
import sys
import os

def run_tests():
    """Run the doctor module tests for task 31"""
    frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
    output_file = os.path.join(os.path.dirname(__file__), 'TASK_31_TEST_OUTPUT.txt')
    
    print("Running Task 31 - Doctor Module Tests...")
    print(f"Working directory: {frontend_dir}")
    print(f"Output will be saved to: {output_file}\n")
    
    vitest_path = os.path.join(frontend_dir, 'node_modules', 'vitest', 'vitest.mjs')
    
    if not os.path.exists(vitest_path):
        print(f"ERROR: Vitest not found at {vitest_path}")
        return 1
    
    cmd = [
        'node',
        vitest_path,
        'run',
        'src/pages/doctor/__tests__/'
    ]
    
    try:
        # Run with output redirected to file
        with open(output_file, 'w', encoding='utf-8', errors='replace') as f:
            f.write("TASK 31 - DOCTOR MODULE TEST RESULTS\n")
            f.write("=" * 80 + "\n\n")
            f.flush()
            
            result = subprocess.run(
                cmd,
                cwd=frontend_dir,
                stdout=f,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=120
            )
            
            f.write(f"\n\nExit Code: {result.returncode}\n")
        
        print(f"Tests completed with exit code: {result.returncode}")
        print(f"Full output saved to: {output_file}")
        print("\nPlease check the output file for detailed results.")
        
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
