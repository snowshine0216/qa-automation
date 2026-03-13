"""
Tavily Search - Web search for LLM agents.
"""

from typing import List, Optional

from qm_app.services.tavily_service.models.tavily_input_models import SearchInput
from qm_app.services.tavily_service.models.tavily_response_models import SearchResponse
from qm_app.services.tavily_service.tavily_service import get_tavily_service


async def tavily_search(
    query: str,
    search_depth: str = "basic",
    max_results: int = 10,
    include_answer: bool = True,
    include_images: bool = False,
    include_domains: Optional[List[str]] = None,
    exclude_domains: Optional[List[str]] = None,
    time_range: Optional[str] = None,
) -> SearchResponse:
    """
    Search the web for information using Tavily.

    Usage:
        - Direct: await tavily_search(query="AI news")
        - As tool: tavily_search_tool = function_tool(tavily_search)

    Useful to find current information, news, or answers to questions
    that require up-to-date web data.

    Args:
        query: The search query (what you want to find)
        search_depth: 'basic' for quick search, 'advanced' for thorough search
        max_results: Maximum number of results to return (1-20)
        include_answer: Whether to include an AI-generated answer
        include_images: Whether to include relevant images
        include_domains: Only search these domains (e.g., ["wikipedia.org"])
        exclude_domains: Exclude these domains from search
        time_range: Filter by time ('day', 'week', 'month', 'year')

    Returns:
        SearchResponse with answer, results, and metadata
    """
    service = get_tavily_service()

    input_model = SearchInput(
        query=query,
        search_depth=search_depth,
        max_results=min(max_results, 20),  # Cap at 20
        include_answer=include_answer,
        include_images=include_images,
        include_domains=include_domains or [],
        exclude_domains=exclude_domains or [],
        time_range=time_range,
    )

    return await service.search_with_options(input_model)


# =============================================================================
# Tool Wrapper Factory for OpenAI Agent SDK
# =============================================================================

def get_tavily_search_tool():
    """Create function_tool wrapper for tavily_search. Call only when needed."""
    from agents import function_tool
    return function_tool(tavily_search)


__all__ = [
    "tavily_search",
    "get_tavily_search_tool",
]
