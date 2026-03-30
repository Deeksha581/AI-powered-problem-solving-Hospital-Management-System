#!/usr/bin/env python3
import subprocess
import os

os.chdir('frontend')
with open('../test_output.txt', 'w') as f:
    result = subprocess.run(
        ['npm.cmd', 'test', '--', '--run', 'src/pages/doctor/__tests__/'],
        stdout=f,
        stderr=subprocess.STDOUT,
        text=True
    )

print(f"Tests completed with exit code: {result.returncode}")
print("Output saved to test_output.txt")

# Read and print last 50 lines
with open('../test_output.txt', 'r') as f:
    lines = f.readlines()
    print("\n=== Last 50 lines of output ===")
    for line in lines[-50:]:
        print(line, end='')
