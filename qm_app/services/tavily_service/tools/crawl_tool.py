"""
Tavily Crawl - Website crawling for LLM agents.
"""

from typing import List, Optional

from qm_app.services.tavily_service.models.tavily_input_models import CrawlInput
from qm_app.services.tavily_service.models.tavily_response_models import CrawlResponse
from qm_app.services.tavily_service.tavily_service import get_tavily_service


async def tavily_crawl(
    url: str,
    instructions: Optional[str] = None,
    max_depth: int = 2,
    max_breadth: int = 20,
    limit: int = 50,
    select_paths: Optional[List[str]] = None,
    exclude_paths: Optional[List[str]] = None,
) -> CrawlResponse:
    """
    Crawl a website to extract content from multiple pages.

    Usage:
        - Direct: await tavily_crawl(url="https://docs.example.com")
        - As tool: tavily_crawl_tool = function_tool(tavily_crawl)

    Useful for documentation sites, blogs, or any multi-page content.

    Args:
        url: Root URL to start crawling (e.g., "docs.example.com")
        instructions: Natural language guidance (e.g., "Find all API docs")
        max_depth: How deep to crawl (1-5, default 2)
        max_breadth: Links per page to follow (default 20)
        limit: Total pages to crawl (default 50, max 200)
        select_paths: Only crawl URLs matching these patterns (regex)
        exclude_paths: Skip URLs matching these patterns (regex)

    Returns:
        CrawlResponse with crawled pages and their content
    """
    service = get_tavily_service()

    input_model = CrawlInput(
        url=url,
        instructions=instructions,
        max_depth=min(max_depth, 5),  # Cap at 5
        max_breadth=max_breadth,
        limit=min(limit, 200),  # Cap at 200
        select_paths=select_paths or [],
        exclude_paths=exclude_paths or [],
    )

    return await service.crawl_with_options(input_model)


# =============================================================================
# Tool Wrapper Factory for OpenAI Agent SDK
# =============================================================================

def get_tavily_crawl_tool():
    """Create function_tool wrapper for tavily_crawl. Call only when needed."""
    from agents import function_tool
    return function_tool(tavily_crawl)


__all__ = [
    "tavily_crawl",
    "get_tavily_crawl_tool",
]
