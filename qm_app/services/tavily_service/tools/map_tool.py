"""
Tavily Map - Website structure mapping for LLM agents.
"""

from typing import List, Optional

from qm_app.services.tavily_service.models.tavily_input_models import MapInput
from qm_app.services.tavily_service.models.tavily_response_models import MapResponse
from qm_app.services.tavily_service.tavily_service import get_tavily_service


async def tavily_map(
    url: str,
    instructions: Optional[str] = None,
    max_depth: int = 1,
    limit: int = 50,
    select_paths: Optional[List[str]] = None,
) -> MapResponse:
    """
    Map a website's structure to discover available pages.

    Usage:
        - Direct: await tavily_map(url="https://docs.example.com")
        - As tool: tavily_map_tool = function_tool(tavily_map)

    Useful to understand what pages exist on a website before
    deciding which specific pages to extract or crawl.

    Args:
        url: Root URL to start mapping (e.g., "docs.example.com")
        instructions: Natural language guidance (e.g., "Find Python SDK pages")
        max_depth: How deep to map (1-5, default 1)
        limit: Maximum URLs to discover (default 50, max 100)
        select_paths: Only include URLs matching these patterns

    Returns:
        MapResponse with list of discovered URLs
    """
    service = get_tavily_service()

    input_model = MapInput(
        url=url,
        instructions=instructions,
        max_depth=min(max_depth, 5),  # Cap at 5
        limit=min(limit, 100),  # Cap at 100
        select_paths=select_paths or [],
    )

    return await service.map_with_options(input_model)


# =============================================================================
# Tool Wrapper Factory for OpenAI Agent SDK
# =============================================================================

def get_tavily_map_tool():
    """Create function_tool wrapper for tavily_map. Call only when needed."""
    from agents import function_tool
    return function_tool(tavily_map)


__all__ = [
    "tavily_map",
    "get_tavily_map_tool",
]
