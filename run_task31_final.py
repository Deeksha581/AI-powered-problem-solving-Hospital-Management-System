#!/usr/bin/env python3
import subprocess
import os
import sys

# Get the absolute path to the frontend directory
script_dir = os.path.dirname(os.path.abspath(__file__))
frontend_dir = os.path.join(script_dir, 'frontend')

print("Running Task 31 - Doctor Module Tests")
print(f"Frontend directory: {frontend_dir}")
print("=" * 80)

# Change to frontend directory
os.chdir(frontend_dir)

# Run the tests using npm.cmd directly
tests = [
    "src/pages/doctor/__tests__/PatientRecordPage.test.tsx",
    "src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx",
    "src/pages/doctor/__tests__/ReadmissionAlertsPage.test.tsx"
]

cmd = ["npm.cmd", "test", "--", "--run"] + tests

print(f"Command: {' '.join(cmd)}")
print("=" * 80)

try:
    result = subprocess.run(cmd, shell=False)
    sys.exit(result.returncode)
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
