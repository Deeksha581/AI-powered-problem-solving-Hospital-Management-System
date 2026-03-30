#!/usr/bin/env python3
"""Fix audit decorators test patches"""

import re

def fix_audit_decorators_test():
    """Fix all AuditHelper patches in audit decorators test"""
    
    # Read the file
    with open("tests/test_audit_decorators.py", "r") as f:
        content = f.read()
    
    # Replace all incorrect patches
    content = re.sub(r"@patch\('utils\.decorators\.AuditHelper'\)", "@patch('utils.audit_helper.AuditHelper')", content)
    
    # Write back
    with open("tests/test_audit_decorators.py", "w") as f:
        f.write(content)
    
    print("Fixed audit decorators test patches")

if __name__ == "__main__":
    fix_audit_decorators_test()