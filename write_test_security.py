"""Script to write test_security_compliance.py"""
import os

CONTENT = r'''"""Security and Compliance Tests - Task 41.2. Validates: Requirements 1, 25, 26"""
import os
import sys
import json
import uuid
import functools
import importlib.util
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

import pytest
import boto3

lambda_layers_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python")
if lambda_layers_path not in sys.path:
    sys.path.insert(0, lambda_layers_path)

lambda_functions_path = os.path.join(os.path.dirname(__file__), "..", "lambda", "functions")
if lambda_functions_path not in sys.path:
    sys.path.insert(0, lambda_functions_path)


def _mock_require_tenant(allowed_roles=None):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(event, context):
            return func(event, context)
        return wrapper
    return decorator


def _mock_audit_log(action, resource_type):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(event, context):
            return func(event, context)
        return wrapper
    return decorator


def _make_user_context(role="Administrator", tenant_id="hospital123", user_id="user123"):
    from utils.jwt_helper import UserContext
    return UserContext(
        user_id=user_id,
        tenant_id=tenant_id,
        role=role,
        email=user_id + "@hospital.com",
        groups=[role],
        token="mock-token",
    )


def _make_context():
    ctx = Mock()
    ctx.request_id = "test-request-id"
    return ctx
'''

with open('tests/test_security_compliance.py', 'w', encoding='utf-8') as f:
    f.write(CONTENT)
print('Part 1 written, size:', os.path.getsize('tests/test_security_compliance.py'))
