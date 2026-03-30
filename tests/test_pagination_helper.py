"""Unit tests for pagination helper"""
import pytest
import base64
import json
import sys
import os

# Add lambda layers to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda", "layers", "shared", "python"))

from utils.pagination_helper import PaginationHelper


class TestPaginationHelper:
    """Test suite for PaginationHelper"""

    def test_encode_cursor(self):
        """Test encoding DynamoDB LastEvaluatedKey to cursor"""
        last_evaluated_key = {
            "PK": "TENANT#hospital123#PATIENT#patient456",
            "SK": "METADATA",
        }
        
        cursor = PaginationHelper.encode_cursor(last_evaluated_key)
        
        assert cursor is not None
        assert isinstance(cursor, str)
        assert len(cursor) > 0

    def test_decode_cursor(self):
        """Test decoding cursor to DynamoDB ExclusiveStartKey"""
        original_key = {
            "PK": "TENANT#hospital123#PATIENT#patient456",
            "SK": "METADATA",
        }
        
        cursor = PaginationHelper.encode_cursor(original_key)
        decoded_key = PaginationHelper.decode_cursor(cursor)
        
        assert decoded_key == original_key

    def test_encode_decode_roundtrip(self):
        """Test that encode/decode is reversible"""
        original_key = {
            "PK": "TENANT#hospital123#INVOICE#invoice789",
            "SK": "METADATA",
            "GSI1PK": "TENANT#hospital123#INVOICES",
        }
        
        cursor = PaginationHelper.encode_cursor(original_key)
        decoded_key = PaginationHelper.decode_cursor(cursor)
        
        assert decoded_key == original_key

    def test_encode_empty_key(self):
        """Test encoding empty/None key"""
        cursor = PaginationHelper.encode_cursor(None)
        assert cursor == ""
        
        cursor = PaginationHelper.encode_cursor({})
        assert cursor == ""

    def test_decode_invalid_cursor(self):
        """Test decoding invalid cursor"""
        invalid_cursor = "invalid_base64_string!!!"
        result = PaginationHelper.decode_cursor(invalid_cursor)
        assert result is None

    def test_decode_empty_cursor(self):
        """Test decoding empty cursor"""
        result = PaginationHelper.decode_cursor("")
        assert result is None
        
        result = PaginationHelper.decode_cursor(None)
        assert result is None

    def test_get_page_size_default(self):
        """Test getting default page size"""
        page_size = PaginationHelper.get_page_size(None)
        assert page_size == PaginationHelper.DEFAULT_PAGE_SIZE

    def test_get_page_size_valid(self):
        """Test getting valid page size"""
        page_size = PaginationHelper.get_page_size(25)
        assert page_size == 25

    def test_get_page_size_max_limit(self):
        """Test page size is capped at maximum"""
        page_size = PaginationHelper.get_page_size(200)
        assert page_size == PaginationHelper.MAX_PAGE_SIZE

    def test_get_page_size_negative(self):
        """Test negative page size returns default"""
        page_size = PaginationHelper.get_page_size(-10)
        assert page_size == PaginationHelper.DEFAULT_PAGE_SIZE

    def test_get_page_size_zero(self):
        """Test zero page size returns default"""
        page_size = PaginationHelper.get_page_size(0)
        assert page_size == PaginationHelper.DEFAULT_PAGE_SIZE

    def test_paginate_response_with_more_pages(self):
        """Test paginated response with more pages"""
        items = [{"id": i} for i in range(10)]
        last_evaluated_key = {"PK": "test", "SK": "test"}
        
        response = PaginationHelper.paginate_response(items, last_evaluated_key)
        
        assert response["items"] == items
        assert response["count"] == 10
        assert response["has_more"] is True
        assert "next_cursor" in response
        assert len(response["next_cursor"]) > 0

    def test_paginate_response_last_page(self):
        """Test paginated response for last page"""
        items = [{"id": i} for i in range(5)]
        
        response = PaginationHelper.paginate_response(items, None)
        
        assert response["items"] == items
        assert response["count"] == 5
        assert response["has_more"] is False
        assert "next_cursor" not in response

    def test_paginate_response_with_total_count(self):
        """Test paginated response with total count"""
        items = [{"id": i} for i in range(10)]
        total_count = 100
        
        response = PaginationHelper.paginate_response(items, None, total_count)
        
        assert response["total_count"] == total_count

    def test_extract_pagination_params_default(self):
        """Test extracting pagination params with defaults"""
        page_size, exclusive_start_key = PaginationHelper.extract_pagination_params(None)
        
        assert page_size == PaginationHelper.DEFAULT_PAGE_SIZE
        assert exclusive_start_key is None

    def test_extract_pagination_params_with_page_size(self):
        """Test extracting pagination params with page_size"""
        query_params = {"page_size": "25"}
        
        page_size, exclusive_start_key = PaginationHelper.extract_pagination_params(query_params)
        
        assert page_size == 25
        assert exclusive_start_key is None

    def test_extract_pagination_params_with_limit(self):
        """Test extracting pagination params with limit (alias for page_size)"""
        query_params = {"limit": "30"}
        
        page_size, exclusive_start_key = PaginationHelper.extract_pagination_params(query_params)
        
        assert page_size == 30

    def test_extract_pagination_params_with_cursor(self):
        """Test extracting pagination params with cursor"""
        last_key = {"PK": "test", "SK": "test"}
        cursor = PaginationHelper.encode_cursor(last_key)
        query_params = {"cursor": cursor}
        
        page_size, exclusive_start_key = PaginationHelper.extract_pagination_params(query_params)
        
        assert page_size == PaginationHelper.DEFAULT_PAGE_SIZE
        assert exclusive_start_key == last_key

    def test_extract_pagination_params_complete(self):
        """Test extracting all pagination params"""
        last_key = {"PK": "test", "SK": "test"}
        cursor = PaginationHelper.encode_cursor(last_key)
        query_params = {
            "page_size": "20",
            "cursor": cursor,
        }
        
        page_size, exclusive_start_key = PaginationHelper.extract_pagination_params(query_params)
        
        assert page_size == 20
        assert exclusive_start_key == last_key

    def test_paginate_list_first_page(self):
        """Test paginating in-memory list - first page"""
        items = [{"id": i} for i in range(100)]
        
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=1)
        
        assert len(response["items"]) == 10
        assert response["items"][0]["id"] == 0
        assert response["items"][-1]["id"] == 9
        assert response["count"] == 10
        assert response["page"] == 1
        assert response["page_size"] == 10
        assert response["total_count"] == 100
        assert response["total_pages"] == 10
        assert response["has_more"] is True

    def test_paginate_list_middle_page(self):
        """Test paginating in-memory list - middle page"""
        items = [{"id": i} for i in range(100)]
        
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=5)
        
        assert len(response["items"]) == 10
        assert response["items"][0]["id"] == 40
        assert response["items"][-1]["id"] == 49
        assert response["page"] == 5
        assert response["has_more"] is True

    def test_paginate_list_last_page(self):
        """Test paginating in-memory list - last page"""
        items = [{"id": i} for i in range(100)]
        
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=10)
        
        assert len(response["items"]) == 10
        assert response["items"][0]["id"] == 90
        assert response["items"][-1]["id"] == 99
        assert response["page"] == 10
        assert response["has_more"] is False

    def test_paginate_list_partial_last_page(self):
        """Test paginating in-memory list - partial last page"""
        items = [{"id": i} for i in range(95)]
        
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=10)
        
        assert len(response["items"]) == 5
        assert response["items"][0]["id"] == 90
        assert response["items"][-1]["id"] == 94
        assert response["has_more"] is False

    def test_paginate_list_empty(self):
        """Test paginating empty list"""
        items = []
        
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=1)
        
        assert len(response["items"]) == 0
        assert response["count"] == 0
        assert response["total_count"] == 0
        assert response["total_pages"] == 0
        assert response["has_more"] is False

    def test_paginate_list_invalid_page_number(self):
        """Test paginating with invalid page number"""
        items = [{"id": i} for i in range(50)]
        
        # Page number too low
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=0)
        assert response["page"] == 1
        
        # Page number too high
        response = PaginationHelper.paginate_list(items, page_size=10, page_number=100)
        assert response["page"] == 5  # Last valid page
