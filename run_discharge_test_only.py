#!/usr/bin/env python3
"""
Run only DischargeSummaryPage tests
"""

import subprocess
import os
import shutil
from pathlib import Path

def main():
    print("Running DischargeSummaryPage Tests Only...")
    print()
    
    frontend_dir = Path(__file__).parent / "frontend"
    
    # Clear Vite cache
    vite_cache = frontend_dir / "node_modules" / ".vite"
    if vite_cache.exists():
        print("Clearing Vite cache...")
        try:
            shutil.rmtree(vite_cache)
            print("✓ Cache cleared")
        except Exception as e:
            print(f"Warning: {e}")
    
    print()
    print("Running tests...")
    print()
    
    # Run the specific test file
    cmd = ["npm", "test", "--", "--run", "src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx"]
    
    try:
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            shell=True,
            text=True
        )
        
        print()
        print(f"Exit code: {result.returncode}")
        
        if result.returncode == 0:
            print("✓ All tests passed!")
        else:
            print("✗ Some tests failed")
            print("Check the terminal output above for details")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
