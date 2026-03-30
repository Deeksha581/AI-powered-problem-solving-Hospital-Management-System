#!/usr/bin/env python3
"""Fix billing handler to use lazy initialization"""

import re

def fix_billing_handler():
    """Fix all helper calls in billing handler"""
    
    # Read the file
    with open("lambda/functions/billing/handler.py", "r") as f:
        content = f.read()
    
    # Replace all helper calls
    content = re.sub(r'\bdb_helper\.', 'get_db_helper().', content)
    content = re.sub(r'\baudit_helper\.', 'get_audit_helper().', content)
    content = re.sub(r'\bs3_helper\.', 'get_s3_helper().', content)
    
    # Write back
    with open("lambda/functions/billing/handler.py", "w") as f:
        f.write(content)
    
    print("Fixed billing handler helper calls")

if __name__ == "__main__":
    fix_billing_handler()