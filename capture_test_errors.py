#!/usr/bin/env python3
"""
Capture detailed test errors for Task 31
"""

import subprocess
from pathlib import Path

def main():
    print("Capturing detailed test errors...")
    print()
    
    frontend_dir = Path(__file__).parent / "frontend"
    
    # Run tests with verbose output
    cmd = ["npm", "test", "--", "--run", "--reporter=verbose", "src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx"]
    
    try:
        result = subprocess.run(
            cmd,
            cwd=frontend_dir,
            capture_output=True,
            text=True,
            shell=True
        )
        
        output = result.stdout + "\n\n" + result.stderr
        
        # Save full output
        output_file = Path(__file__).parent / "DETAILED_TEST_ERRORS.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(output)
        
        print(f"Full output saved to: {output_file}")
        print()
        
        # Extract and display just the failure messages
        lines = output.split('\n')
        in_failure = False
        failure_lines = []
        
        for line in lines:
            if 'FAIL' in line and 'src/pages/doctor' in line:
                in_failure = True
                failure_lines.append('\n' + '='*60)
                failure_lines.append(line)
            elif in_failure:
                failure_lines.append(line)
                if line.strip().startswith('⎯') or 'Duration' in line:
                    in_failure = False
        
        if failure_lines:
            print("FAILURE DETAILS:")
            print('\n'.join(failure_lines[:200]))  # First 200 lines of failures
        
        # Show summary
        for line in lines:
            if 'Test Files' in line or ('Tests' in line and 'failed' in line):
                print(line)
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__ma