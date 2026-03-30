#!/usr/bin/env python
"""Test runner for task 41 tests"""
import subprocess
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

result = subprocess.run(
    ["pytest",
     "tests/test_security_compliance.py",
     "tests/test_load_performance.py",
     "tests/test_user_acceptance.py",
     "-v", "--tb=short"],
    capture_output=False
)
sys.exit(result.returncode)
