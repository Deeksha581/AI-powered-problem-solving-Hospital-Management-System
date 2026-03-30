"""Pagination helper for API responses"""
import base64
import json
from typing import Dict, List, Any, Optional, Tuple


class PaginationHelper:
    """Helper class for paginating API responses"""

    DEFAULT_PAGE_SIZE = 50
    MAX_PAGE_SIZE = 100

    @staticmethod
    def encode_cursor(last_evaluated_key: Dict[str, Any]) -> str:
        """
        Encode DynamoDB LastEvaluatedKey as a cursor
        
        Args:
            last_evaluated_key: DynamoDB LastEvaluatedKey
            
        Returns:
            Base64-encoded cursor string
        """
        if not last_evaluated_key:
            return ""
        
        cursor_json = json.dumps(last_evaluated_key, sort_keys=True)
        cursor_bytes = cursor_json.encode("utf-8")
        return base64.urlsafe_b64encode(cursor_bytes).decode("utf-8")

    @staticmethod
    def decode_cursor(cursor: str) -> Optional[Dict[str, Any]]:
        """
        Decode cursor to DynamoDB ExclusiveStartKey
        
        Args:
            cursor: Base64-encoded cursor string
            
        Returns:
            DynamoDB ExclusiveStartKey or None if invalid
        """
        if not cursor:
            return None
        
        try:
            cursor_bytes = base64.urlsafe_b64decode(cursor.encode("utf-8"))
            cursor_json = cursor_bytes.decode("utf-8")
            return json.loads(cursor_json)
        except (ValueError, json.JSONDecodeError):
            return None

    @staticmethod
    def get_page_size(requested_size: Optional[int] = None) -> int:
        """
        Get validated page size
        
        Args:
            requested_size: Requested page size from query params
            
        Returns:
            Validated page size between 1 and MAX_PAGE_SIZE
        """
        if requested_size is None:
            return PaginationHelper.DEFAULT_PAGE_SIZE
        
        try:
            size = int(requested_size)
            if size < 1:
                return PaginationHelper.DEFAULT_PAGE_SIZE
            if size > PaginationHelper.MAX_PAGE_SIZE:
                return PaginationHelper.MAX_PAGE_SIZE
            return size
        except (ValueError, TypeError):
            return PaginationHelper.DEFAULT_PAGE_SIZE

    @staticmethod
    def paginate_response(
        items: List[Dict[str, Any]],
        last_evaluated_key: Optional[Dict[str, Any]] = None,
        total_count: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Create paginated response structure
        
        Args:
            items: List of items for current page
            last_evaluated_key: DynamoDB LastEvaluatedKey for next page
            total_count: Optional total count of items
            
        Returns:
            Paginated response dictionary
        """
        response = {
            "items": items,
            "count": len(items),
            "has_more": last_evaluated_key is not None,
        }
        
        if last_evaluated_key:
            response["next_cursor"] = PaginationHelper.encode_cursor(last_evaluated_key)
        
        if total_count is not None:
            response["total_count"] = total_count
        
        return response

    @staticmethod
    def extract_pagination_params(
        query_params: Optional[Dict[str, Any]] = None
    ) -> Tuple[int, Optional[Dict[str, Any]]]:
        """
        Extract pagination parameters from query string
        
        Args:
            query_params: Query string parameters
            
        Returns:
            Tuple of (page_size, exclusive_start_key)
        """
        if not query_params:
            return PaginationHelper.DEFAULT_PAGE_SIZE, None
        
        # Get page size
        page_size = PaginationHelper.get_page_size(
            query_params.get("page_size") or query_params.get("limit")
        )
        
        # Get cursor
        cursor = query_params.get("cursor") or query_params.get("next_cursor")
        exclusive_start_key = PaginationHelper.decode_cursor(cursor) if cursor else None
        
        return page_size, exclusive_start_key

    @staticmethod
    def paginate_list(
        items: List[Any],
        page_size: int = DEFAULT_PAGE_SIZE,
        page_number: int = 1,
    ) -> Dict[str, Any]:
        """
        Paginate an in-memory list (for non-DynamoDB data)
        
        Args:
            items: List of items to paginate
            page_size: Items per page
            page_number: Page number (1-indexed)
            
        Returns:
            Paginated response with items and metadata
        """
        total_count = len(items)
        total_pages = (total_count + page_size - 1) // page_size  # Ceiling division
        
        # Validate page number
        if page_number < 1:
            page_number = 1
        if page_number > total_pages and total_pages > 0:
            page_number = total_pages
        
        # Calculate slice indices
        start_idx = (page_number - 1) * page_size
        end_idx = start_idx + page_size
        
        page_items = items[start_idx:end_idx]
        
        return {
            "items": page_items,
            "count": len(page_items),
            "page": page_number,
            "page_size": page_size,
            "total_count": total_count,
            "total_pages": total_pages,
            "has_more": page_number < total_pages,
        }
