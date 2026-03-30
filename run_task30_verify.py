#!/usr/bin/env python3
import subprocess
import os
import sys

os.chdir('frontend')
with open('../task30_output.txt', 'w', encoding='utf-8') as f:
    result = subprocess.run(
        ['npm.cmd', 'test', '--', '--run', 'src/pages/admin/__tests__/'],
        stdout=f,
        stderr=subprocess.STDOUT,
        text=True
    )

print(f"Tests completed with exit code: {result.returncode}")

# Read and print summary
try:
    with open('../task30_output.txt', 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()
        print("\n=== Test Summary (Last 30 lines) ===")
        for line in lines[-30:]:
            print(line, end='')
except Exception as e:
    print(f"Error reading output: {e}")

sys.exit(result.returncode)
