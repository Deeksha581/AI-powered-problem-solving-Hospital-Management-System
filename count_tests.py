#!/usr/bin/env python3
"""Count all passing tests across test files"""
import subprocess
import re

test_files = [
    'test_admin_handler.py',
    'test_auth_handler.py',
    'test_authorizer.py',
    'test_billing_handler.py',
    'test_decorators.py',
    'test_discharge_summary.py',
    'test_doctor_handler.py',
    'test_dynamodb_helper.py',
    'test_inventory_expiry_po.py',
    'test_inventory_handler.py',
    'test_jwt_helper.py',
    'test_nl_query.py',
    'test_report_generation.py',
    'test_response_formatter.py',
    'test_s3_helper.py',
    'test_ai_anomaly_detection.py',
    'test_ai_handler.py',
]

total_passed = 0
total_failed = 0
results = []

for test_file in test_files:
    try:
        result = subprocess.run(
            ['python', '-m', 'pytest', f'tests/{test_file}', '-q', '--tb=no'],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        output = result.stdout + result.stderr
        
        # Extract passed count
        passed_match = re.search(r'(\d+) passed', output)
        failed_match = re.search(r'(\d+) failed', output)
        
        passed = int(passed_match.group(1)) if passed_match else 0
        failed = int(failed_match.group(1)) if failed_match else 0
        
        total_passed += passed
        total_failed += failed
        
        status = "✓" if failed == 0 else "✗"
        results.append(f"{status} {test_file:40s} : {passed:3d} passed, {failed:3d} failed")
        
    except Exception as e:
        results.append(f"✗ {test_file:40s} : ERROR - {str(e)}")

print("\n" + "="*70)
print("TEST RESULTS SUMMARY")
print("="*70)
for r in results:
    print(r)
print("="*70)
print(f"TOTAL: {total_passed} passed, {total_failed} failed")
print("="*70)
