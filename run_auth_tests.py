#!/usr/bin/env python
"""Test runner for authentication service tests"""
import subprocess
import sys

def run_tests():
    """Run authentication tests separately to avoid import conflicts"""
    print("=" * 70)
    print("Running Authentication Service Tests")
    print("=" * 70)
    
    # Run auth handler tests
    print("\n1. Testing Authentication Lambda Handler...")
    print("-" * 70)
    result1 = subprocess.run(
        ["pytest", "tests/test_auth_handler.py", "-v", "--tb=short"],
        capture_output=False
    )
    
    # Run authorizer tests
    print("\n2. Testing API Gateway Custom Authorizer...")
    print("-" * 70)
    result2 = subprocess.run(
        ["pytest", "tests/test_authorizer.py", "-v", "--tb=short"],
        capture_output=False
    )
    
    # Summary
    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)
    
    auth_status = "✓ PASSED" if result1.returncode == 0 else "✗ FAILED"
    authorizer_status = "✓ PASSED" if result2.returncode == 0 else "✗ FAILED"
    
    print(f"Authentication Handler Tests: {auth_status}")
    print(f"Custom Authorizer Tests: {authorizer_status}")
    
    if result1.returncode == 0 and result2.returncode == 0:
        print("\n✓ All authentication service tests passed!")
        return 0
    else:
        print("\n✗ Some tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(run_tests())
