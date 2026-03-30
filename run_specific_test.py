#!/usr/bin/env python3
"""Run specific failing test and capture detailed output."""

import subprocess
import sys
import os

def run_test(test_file):
    """Run a specific test file."""
    frontend_dir = os.path.join(os.getcwd(), 'frontend')
    
    # Try different node/npm paths
    npm_commands = [
        ['npm.cmd', 'test', '--', test_file, '--run'],
        ['npx.cmd', 'vitest', 'run', test_file],
        ['node_modules\\.bin\\vitest.cmd', 'run', test_file]
    ]
    
    for cmd in npm_commands:
        try:
            print(f"Trying command: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                cwd=frontend_dir,
                capture_output=True,
                text=True,
                timeout=60,
                shell=True
            )
            
            if result.returncode != 127:  # Command not found
                print("\n" + "="*80)
                print("STDOUT:")
                print("="*80)
                print(result.stdout)
                print("\n" + "="*80)
                print("STDERR:")
                print("="*80)
                print(result.stderr)
                print(f"\nExit Code: {result.returncode}")
                return result.returncode
                
        except subprocess.TimeoutExpired:
            print("Test execution timed out")
            return 1
        except Exception as e:
            print(f"Error with command {cmd[0]}: {e}")
            continue
    
    print("Could not find npm/npx command")
    return 1

if __name__ == '__main__':
    test_file = 'src/pages/ai/__tests__/ReportsPage.test.tsx'
    sys.exit(run_test(test_file))
