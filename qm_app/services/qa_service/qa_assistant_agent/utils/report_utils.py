"""Report generation utilities."""

from datetime import datetime
from typing import Optional, Any


def generate_output_filename(
    prefix: str,
    timestamp: datetime
) -> str:
    """
    Generate timestamped output filename.

    Args:
        prefix: Filename prefix
        timestamp: Timestamp to include in filename

    Returns:
        Filename string

    Example:
        >>> generate_output_filename("rca_report", datetime(2025, 12, 10, 14, 30, 0))
        'rca_report_20251210_143000.md'
    """
    return f"{prefix}_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"


def extract_text_content(mcp_result: Any) -> Optional[str]:
    """
    Extract text content from MCP result object.

    Handles the low-level iteration and type checking for MCP result parsing.
    This centralizes the parsing logic to avoid repetition across workflows.

    Args:
        mcp_result: MCP result object with potential .content attribute

    Returns:
        Extracted text content or None if not found

    Example:
        >>> mcp_result = await mcp_atlassian.call_tool(...)
        >>> text = extract_text_content(mcp_result)
    """
    if not mcp_result:
        return None

    # Try to extract from .content attribute (list of content items)
    if hasattr(mcp_result, 'content'):
        for content_item in mcp_result.content:
            if hasattr(content_item, 'text'):
                return content_item.text

    # Fallback: convert to string
    return str(mcp_result) if mcp_result else None
