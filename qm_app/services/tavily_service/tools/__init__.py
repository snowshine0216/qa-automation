"""
Tavily Tools - Tool wrappers for OpenAI Agent SDK.

These functions are designed to be used in two ways:
1. Direct async calls: await tavily_search(query="AI news")
2. Agent tools: Import tool wrappers from individual modules

Each function has:
- Clear docstring describing purpose and parameters
- Simple parameter interface (JSON-serializable)
- Returns Pydantic model (auto-serializable)
"""

# Import base functions only (no tool wrappers to avoid eager function_tool creation)
from qm_app.services.tavily_service.tools.crawl_tool import tavily_crawl
from qm_app.services.tavily_service.tools.extract_tool import tavily_extract
from qm_app.services.tavily_service.tools.map_tool import tavily_map
from qm_app.services.tavily_service.tools.research_tool import tavily_research
from qm_app.services.tavily_service.tools.search_tool import tavily_search

__all__ = [
    # Base functions (for direct calls and tests)
    "tavily_search",
    "tavily_extract",
    "tavily_crawl",
    "tavily_map",
    "tavily_research",
]
