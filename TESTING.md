# Testing Guide

## Setup

1. **Create virtual environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements-dev.txt
   pip install -e .
   ```

## Running Tests

### Run all tests
```bash
pytest tests/ -v
```

### Run with coverage
```bash
pytest tests/ --cov=lambda/layers/shared/python/utils --cov-report=html
```

### Run specific test file
```bash
pytest tests/test_dynamodb_helper.py -v
```

### Run specific test
```bash
pytest tests/test_dynamodb_helper.py::TestDynamoDBHelper::test_put_item -v
```

## Test Structure

```
tests/
├── conftest.py                    # Pytest fixtures and configuration
├── test_dynamodb_helper.py        # DynamoDB helper tests
├── test_s3_helper.py              # S3 helper tests
├── test_jwt_helper.py             # JWT validation tests
├── test_response_formatter.py     # Response formatter tests
└── test_decorators.py             # Decorator tests
```

## Test Coverage

The test suite covers:

### DynamoDB Helper (test_dynamodb_helper.py)
- ✓ Put item with tenant isolation
- ✓ Get item with tenant isolation
- ✓ Get item with wrong tenant (returns None)
- ✓ Query with tenant isolation
- ✓ Update item with tenant isolation
- ✓ Update item with wrong tenant (fails)
- ✓ Delete item with tenant isolation
- ✓ Delete item with wrong tenant (fails)
- ✓ Batch get items with tenant isolation

### S3 Helper (test_s3_helper.py)
- ✓ Upload file with tenant isolation
- ✓ Download file with tenant isolation
- ✓ Download nonexistent file (raises error)
- ✓ Generate presigned URL
- ✓ Delete file
- ✓ List files with tenant isolation
- ✓ Check file exists
- ✓ Get file metadata
- ✓ Tenant isolation (different tenants can't access each other's files)

### JWT Helper (test_jwt_helper.py)
- ✓ Validate token success
- ✓ Validate token missing
- ✓ Extract user context with missing claims
- ✓ Extract from event with missing header
- ✓ Extract from event with Authorization header
- ✓ Verify role allowed
- ✓ Verify role not allowed
- ✓ Verify tenant match
- ✓ Verify tenant mismatch
- ✓ UserContext dataclass

### Response Formatter (test_response_formatter.py)
- ✓ Success response
- ✓ Success response with custom request ID
- ✓ Error response
- ✓ Unauthorized response (401)
- ✓ Forbidden response (403)
- ✓ Not found response (404)
- ✓ Validation error response (400)
- ✓ Internal error response (500)
- ✓ Timeout error response (504)
- ✓ CORS headers included
- ✓ APIResponse dataclass

### Decorators (test_decorators.py)
- ✓ Error handler with success
- ✓ Error handler catches ValueError
- ✓ Error handler catches PermissionError
- ✓ Error handler catches FileNotFoundError
- ✓ Error handler catches unexpected errors
- ✓ Log execution decorator
- ✓ Require tenant with valid token
- ✓ Require tenant with missing header
- ✓ Require tenant with role check
- ✓ Require tenant with role denied
- ✓ Combined decorators

## Mocking

Tests use `moto` library to mock AWS services:
- DynamoDB tables
- S3 buckets
- Cognito user pools

This allows tests to run without actual AWS resources.

## Continuous Integration

To run tests in CI/CD:

```yaml
# Example GitHub Actions workflow
- name: Run tests
  run: |
    pip install -r requirements-dev.txt
    pytest tests/ --cov --cov-report=xml
```

## Expected Test Results

All tests should pass when run with proper dependencies installed:
- Total: 50+ test cases
- Coverage: >90% for core utilities
- Duration: <10 seconds
