"""
Verify all tests pass by running each module individually
"""
import subprocess
import sys

test_modules = [
    "tests/test_admin_handler.py",
    "tests/test_ai_anomaly_detection.py",
    "tests/test_ai_disclaimer_feedback.py",
    "tests/test_ai_handler.py",
    "tests/test_audit_decorators.py",
    "tests/test_audit_handler.py",
    "tests/test_audit_helper.py",
    "tests/test_auth_handler.py",
    "tests/test_authorizer.py",
    "tests/test_backup_handler.py",
    "tests/test_backup_test_handler.py",
    "tests/test_billing_handler.py",
    "tests/test_cache_helper.py",
    "tests/test_decorators.py",
    "tests/test_discharge_summary.py",
    "tests/test_doctor_handler.py",
    "tests/test_dynamodb_helper.py",
    "tests/test_encryption.py",
    "tests/test_inventory_expiry_po.py",
    "tests/test_inventory_handler.py",
    "tests/test_jwt_helper.py",
    "tests/test_multi_tenant.py",
    "tests/test_nl_query.py",
    "tests/test_pagination_helper.py",
    "tests/test_performance_helper.py",
    "tests/test_report_generation.py",
    "tests/test_response_formatter.py",
    "tests/test_s3_helper.py",
    "tests/test_subscription_handler.py",
]

total_passed = 0
total_failed = 0
failed_modules = []

print("Running all test modules individually...\n")

for module in test_modules:
    print(f"Testing {module}...", end=" ")
    result = subprocess.run(
        ["python", "-m", "pytest", module, "-v", "--tb=no", "-q"],
        capture_output=True,
        text=True
    )
    
    # Parse output for pass/fail counts
    output = result.stdout + result.stderr
    if "passed" in output:
        # Extract numbers
        import re
        match = re.search(r'(\d+) passed', output)
        if match:
            passed = int(match.group(1))
            total_passed += passed
            print(f"✓ {passed} passed")
        else:
            print("✓ PASSED")
    
    if "failed" in output:
        match = re.search(r'(\d+) failed', output)
        if match:
            failed = int(match.group(1))
            total_failed += failed
            failed_modules.append(module)
            print(f"✗ {failed} failed")

print(f"\n{'='*60}")
print(f"TOTAL RESULTS:")
print(f"  Passed: {total_passed}")
print(f"  Failed: {total_failed}")
print(f"  Success Rate: {total_passed/(total_passed+total_failed)*100:.1f}%")

if failed_modules:
    print(f"\nFailed modules:")
    for module in failed_modules:
        print(f"  - {module}")
else:
    print(f"\n🎉 ALL TESTS PASSED! 🎉")

sys.exit(0 if total_failed == 0 else 1)
