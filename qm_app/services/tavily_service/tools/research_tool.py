"""
Tavily Research - AI-powered research for LLM agents.
"""

from typing import Any, Dict, Optional

from qm_app.services.tavily_service.models.tavily_input_models import ResearchInput
from qm_app.services.tavily_service.models.tavily_response_models import ResearchResponse
from qm_app.services.tavily_service.tavily_service import get_tavily_service


async def tavily_research(
    topic: str,
    model: str = "auto",
    output_schema: Optional[Dict[str, Any]] = None,
) -> ResearchResponse:
    """
    Perform comprehensive AI-powered research on a topic.

    Usage:
        - Direct: await tavily_research(topic="AI trends 2026")
        - As tool: tavily_research_tool = function_tool(tavily_research)

    Useful for in-depth research that requires multiple searches,
    source analysis, and synthesis into a coherent report.

    Args:
        topic: The research topic or question
        model: Research model ('mini' for quick, 'pro' for thorough, 'auto')
        output_schema: Optional JSON schema for structured output

    Returns:
        ResearchResponse with research report and sources
    """
    service = get_tavily_service()

    input_model = ResearchInput(
        input=topic,
        model=model,
        output_schema=output_schema,
    )

    return await service.research_with_options(input_model)


# =============================================================================
# Tool Wrapper Factory for OpenAI Agent SDK
# =============================================================================

def get_tavily_research_tool():
    """Create function_tool wrapper for tavily_research. Call only when needed."""
    from agents import function_tool
    return function_tool(tavily_research)


__all__ = [
    "tavily_research",
    "get_tavily_research_tool",
]
