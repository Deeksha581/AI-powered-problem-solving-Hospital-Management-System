#!/usr/bin/env python3
import subprocess
import sys
import os

def run_tests():
    """Run Task 34 AI features tests"""
    print("=" * 80)
    print("Running Task 34 - AI Features Tests")
    print("=" * 80)
    print()
    
    # Get frontend directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(script_dir, 'frontend')
    
    try:
        # Run vitest for AI tests using cmd
        cmd = 'npx vitest run src/pages/ai/__tests__/'
        
        print(f"Executing: {cmd}")
        print(f"Working directory: {frontend_dir}")
        print()
        
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            timeout=120,
            shell=True,
            encoding='utf-8',
            errors='replace'
        )
        
        # Print output
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        
        print()
        print("=" * 80)
        if result.returncode == 0:
            print("✓ All tests passed!")
        else:
            print(f"✗ Tests failed with exit code: {result.returncode}")
        print("=" * 80)
        
        return result.returncode
        
    except subprocess.TimeoutExpired:
        print("ERROR: Test execution timed out after 120 seconds")
        return 1
    except FileNotFoundError:
        print("ERROR: npx command not found. Make sure Node.js is installed.")
        return 1
    except Exception as e:
        print(f"ERROR: {str(e)}")
        return 1

if __name__ == '__main__':
    sys.exit(run_tests())
