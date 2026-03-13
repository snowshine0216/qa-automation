"""
Tavily Extract - Web content extraction for LLM agents.
"""

from typing import List

from qm_app.services.tavily_service.models.tavily_input_models import ExtractInput
from qm_app.services.tavily_service.models.tavily_response_models import ExtractResponse
from qm_app.services.tavily_service.tavily_service import get_tavily_service


async def tavily_extract(
    urls: List[str],
    extract_depth: str = "basic",
    format: str = "markdown",
    include_images: bool = False,
) -> ExtractResponse:
    """
    Extract content from web pages using Tavily.

    Usage:
        - Direct: await tavily_extract(urls=["https://example.com"])
        - As tool: tavily_extract_tool = function_tool(tavily_extract)

    Useful when you have URLs from search results and need their content.

    Args:
        urls: List of URLs to extract content from (max 10)
        extract_depth: 'basic' for fast extraction, 'advanced' for complete content
        format: Output format ('markdown' or 'text')
        include_images: Whether to extract image URLs

    Returns:
        ExtractResponse with extracted content and any failures
    """
    service = get_tavily_service()

    # Limit to 10 URLs to prevent abuse
    limited_urls = urls[:10]

    input_model = ExtractInput(
        urls=limited_urls,
        extract_depth=extract_depth,
        format=format,
        include_images=include_images,
    )

    return await service.extract_with_options(input_model)


# =============================================================================
# Tool Wrapper Factory for OpenAI Agent SDK
# =============================================================================

def get_tavily_extract_tool():
    """Create function_tool wrapper for tavily_extract. Call only when needed."""
    from agents import function_tool
    return function_tool(tavily_extract)


__all__ = [
    "tavily_extract",
    "get_tavily_extract_tool",
]
