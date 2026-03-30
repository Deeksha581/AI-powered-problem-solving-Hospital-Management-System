#!/usr/bin/env python3
import subprocess
import sys
import os

def run_frontend_tests():
    """Run frontend tests for Task 30 (Admin Module)"""
    
    frontend_dir = os.path.join(os.getcwd(), 'frontend')
    
    print("=" * 80)
    print("TASK 30: Running Admin Module Frontend Tests")
    print("=" * 80)
    print()
    
    # Check if node_modules exists
    node_modules = os.path.join(frontend_dir, 'node_modules')
    if not os.path.exists(node_modules):
        print("Installing dependencies...")
        try:
            result = subprocess.run(
                ['npm', 'install'],
                cwd=frontend_dir,
                capture_output=True,
                text=True,
                shell=True,
                timeout=300
            )
            if result.returncode != 0:
                print(f"Error installing dependencies: {result.stderr}")
                return False
            print("Dependencies installed successfully!")
            print()
        except subprocess.TimeoutExpired:
            print("npm install timed out after 5 minutes")
            return False
        except Exception as e:
            print(f"Error during npm install: {e}")
            return False
    
    # Run tests
    print("Running tests...")
    print()
    
    try:
        # Run vitest with specific test files
        result = subprocess.run(
            ['npx', 'vitest', 'run', 'src/pages/admin/__tests__'],
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            shell=True,
            timeout=120
        )
        
        # Print output
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        print()
        print("=" * 80)
        if result.returncode == 0:
            print("✓ ALL TESTS PASSED")
            print("=" * 80)
            return True
        else:
            print("✗ TESTS FAILED")
            print("=" * 80)
            return False
            
    except subprocess.TimeoutExpired:
        print("Tests timed out after 2 minutes")
        return False
    except Exception as e:
        print(f"Error running tests: {e}")
        return False

if __name__ == '__main__':
    success = run_frontend_tests()
    sys.exit(0 if success else 1)
