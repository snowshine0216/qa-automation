"""
Confluence Tools - OpenAI Agent SDK tools for Confluence content extraction.

This module exposes Confluence service functions as tools for LLM agents.

Tools:
    - fetch_confluence_content_tool: Fetch and extract content from a single page
    - fetch_confluence_contents_batch_tool: Fetch content from multiple pages

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md
"""

from qm_app.services.confluence_service.tools.fetch_content_tool import (
    fetch_confluence_content_tool,
    fetch_confluence_contents_batch_tool,
)
from qm_app.services.confluence_service.tools.models import (
    ConfluenceUrlInfo,
    ConfluenceTableInfo,
    ConfluenceContentChunk,
    ConfluenceContentResult,
    ConfluenceBatchContentResult,
)

__all__ = [
    # Tools
    "fetch_confluence_content_tool",
    "fetch_confluence_contents_batch_tool",
    # Models
    "ConfluenceUrlInfo",
    "ConfluenceTableInfo",
    "ConfluenceContentChunk",
    "ConfluenceContentResult",
    "ConfluenceBatchContentResult",
]
