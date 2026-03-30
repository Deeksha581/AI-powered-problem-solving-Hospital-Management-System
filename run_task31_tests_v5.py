#!/usr/bin/env python3
"""
Task 31 Test Runner - Version 5 with Cache Clearing
Runs the Doctor Module tests and captures output
"""

import subprocess
import os
import shutil
from pathlib import Path

def main():
    print("Running Task 31 - Doctor Module Tests (with cache clear)...")
    print()
    
    # Get the frontend directory
    frontend_dir = Path(__file__).parent / "frontend"
    
    if not frontend_dir.exists():
        print(f"Error: Frontend directory not found at {frontend_dir}")
        return
    
    print(f"Working directory: {frontend_dir.absolute()}")
    
    # Clear Vite cache
    vite_cache = frontend_dir / "node_modules" / ".vite"
    if vite_cache.exists():
        print(f"Clearing Vite cache at: {vite_cache}")
        try:
            shutil.rmtree(vite_cache)
            print("✓ Cache cleared successfully")
        except Exception as e:
            print(f"Warning: Could not clear cache: {e}")
    else:
        print("No Vite cache found (this is fine)")
    
    print()
    
    # Output file
    output_file = Path(__file__).parent / "TASK_31_TEST_OUTPUT.txt"
    print(f"Output will be saved to: {output_file.absolute()}")
    print()
    
    # Run the tests
    cmd = ["npm", "test", "--", "--run", "src/pages/doctor/__tests__/"]
    
    try:
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            shell=True  # Required for Windows
        )
        
        # Combine stdout and stderr
        full_output = "TASK 31 - DOCTOR MODULE TEST RESULTS\n"
        full_output += "=" * 80 + "\n\n"
        full_output += result.stdout
        if result.stderr:
            full_output += "\n\nSTDERR:\n"
            full_output += result.stderr
        
        # Save to file
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(full_output)
        
        print(f"Tests completed with exit code: {result.returncode}")
        print(f"Full output saved to: {output_file.absolute()}")
        print()
        
        # Show summary
        if "Test Files" in result.stdout:
            lines = result.stdout.split('\n')
            for line in lines:
                if "Test Files" in line or "Tests" in line and ("passed" in line or "failed" in line):
                    print(line)
        
        print()
        print("Please check the output file for detailed results.")
        
    except Exception as e:
        print(f"Error running tests: {e}")
        return

if __name__ == "__main__":
    main()
