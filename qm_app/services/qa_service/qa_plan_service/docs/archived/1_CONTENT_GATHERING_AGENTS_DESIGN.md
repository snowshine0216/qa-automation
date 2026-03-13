# Content Gathering Agents Design

## 1. Overview

This document defines the architecture for **Content Gathering Agents** in the QA Plan Service. These agents are responsible for fetching context from various sources (web, Figma, Atlassian, GitHub) to support QA Plan synthesis.

### 1.1 Design Principles

1. **Agent Separation**: Split heavy toolkits into specialized agents for better modularity and parallel execution
2. **Async-First**: All data fetching is async with `asyncio.gather()` for parallel execution
3. **REST API First**: Use direct REST APIs instead of stdio MCP for Docker/production compatibility
4. **Functional Style**: Pure functions for data transformation, side effects isolated to boundaries
5. **Reusability**: Leverage existing services (`JiraContentService`, `GitHubPRService`, `ConfluenceContentService`, etc.)

### 1.2 Agent Architecture

Due to the heavy toolkit requirements, we split content gathering into **3 specialized agents**:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Python Orchestrator Layer                        │
│                  (ContentGatheringOrchestrator)                     │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────────────┐
        │                        │                                │
        ▼                        ▼                                ▼
┌───────────────────┐  ┌───────────────────────┐  ┌──────────────────────┐
│ WebResearchAgent  │  │ DesignDocContextAgent │  │ DevContextAgent      │
│ (Tavily SDK)      │  │ (REST APIs)           │  │ (Function Tools)     │
├───────────────────┤  ├───────────────────────┤  ├──────────────────────┤
│ • tavily_search   │  │ • fetch_figma_design  │  │ • batch_extract_jira │
│   _tool           │  │   _tool (REST API)    │  │   _tool              │
│ • fetch_url       │  │ • fetch_confluence    │  │ • fetch_multiple_prs │
│   _content_tool   │  │   _page_tool (REST)   │  │   _tool              │
└───────────────────┘  └───────────────────────┘  └──────────────────────┘
```

---

## 2. Agent Definitions

### 2.1 WebResearchAgent

**Purpose**: Search the web for relevant context using web search capabilities.

**Toolkit Options** (Choose one based on requirements):

| Option | Tool                              | Pros                                | Cons                             | Recommendation                 |
| ------ | --------------------------------- | ----------------------------------- | -------------------------------- | ------------------------------ |
| **A**  | `WebSearchTool` (OpenAI built-in) | Zero setup, hosted                  | OpenAI models only, less control | ✅ Simple projects             |
| **B**  | Tavily SDK (`TavilySearchTool`)   | High-quality results, AI-optimized  | API key required, cost per query | ✅ **Recommended for QA Plan** |
| **C**  | Firecrawl                         | Full page scraping, structured data | Higher latency, more expensive   | Complex research               |

**Recommended Approach: Tavily SDK**

```python
# Option B: Tavily Integration (Recommended)
from agents import Agent, function_tool
from tavily import TavilyClient

@function_tool
async def tavily_search_tool(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic",  # "basic" or "advanced"
) -> WebSearchResult:
    """
    Search the web using Tavily's AI-optimized search API.

    Tavily provides accurate, relevant results optimized for LLM consumption.
    Use this tool when you need to research a topic on the web.

    Args:
        query: Search query string
        max_results: Maximum number of results (1-20)
        search_depth: "basic" for speed, "advanced" for comprehensive results

    Returns:
        WebSearchResult with ranked search results
    """
    client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
    response = await asyncio.to_thread(
        client.search,
        query=query,
        max_results=max_results,
        search_depth=search_depth,
    )
    return WebSearchResult(
        query=query,
        results=[
            SearchResultItem(
                title=r["title"],
                url=r["url"],
                content=r["content"],
                relevance_score=r.get("score", 0.0),
            )
            for r in response.get("results", [])
        ],
        success=True,
    )


@function_tool
async def fetch_url_content_tool(
    url: str,
    extract_text: bool = True,
) -> URLContentResult:
    """
    Fetch and extract content from a URL.

    Use this after web search to get full page content for relevant URLs.
    Supports HTML pages and extracts clean text content.

    Args:
        url: The URL to fetch
        extract_text: If True, extract clean text from HTML

    Returns:
        URLContentResult with page content
    """
    # Reuse existing WebScraper
    from qm_app.services.scraping.web_scraper import WebScraper

    async with WebScraper() as scraper:
        html = await scraper.fetch_page(url)
        if html is None or isinstance(html, int):
            return URLContentResult(url=url, success=False, error=f"Failed to fetch")

        if extract_text:
            soup = await scraper.parse_html(html)
            # Extract main content, remove scripts/styles
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            content = soup.get_text(separator="\n", strip=True)
        else:
            content = html

        return URLContentResult(
            url=url,
            content=content[:MAX_CONTENT_LENGTH],
            success=True,
        )


# Agent Definition
web_research_agent = Agent(
    name="WebResearchAgent",
    instructions="""You are a research assistant that searches the web for relevant information.

Your workflow:
1. Generate 3-5 targeted search queries based on the research topic
2. Execute searches using tavily_search_tool
3. Evaluate results for relevance
4. Fetch full content from the most relevant URLs using fetch_url_content_tool
5. Synthesize findings into a structured research summary

Focus on:
- Official documentation
- Industry best practices
- Recent updates and changes
- Technical specifications
""",
    tools=[tavily_search_tool, fetch_url_content_tool],
    model="meta-llama/llama-3.3-70b-instruct",
)
```

**Alternative: OpenAI WebSearchTool (Simpler)**

```python
# Option A: OpenAI Built-in WebSearchTool (simpler, OpenAI models only)
from agents import Agent, WebSearchTool

web_research_agent = Agent(
    name="WebResearchAgent",
    instructions="Search the web for relevant context about the topic.",
    tools=[WebSearchTool()],
    model="gpt-4o",  # Must use OpenAI model for WebSearchTool
)
```

---

### 2.2 DesignDocContextAgent

**Purpose**: Fetch design documents from Figma and Confluence using REST APIs.

> **Note**: We use direct REST APIs instead of stdio-based MCP servers for Docker/production compatibility.
> stdio MCP requires subprocess spawning which is problematic in containerized environments.

**REST API Tools**:

```python
from agents import Agent, function_tool
from typing import List, Optional
import httpx
import os

from qm_app.services.confluence_service import ConfluenceContentService


# ============================================================================
# Figma REST API Tool
# ============================================================================

@function_tool
async def fetch_figma_design_tool(
    file_key: str,
    node_ids: Optional[List[str]] = None,
    include_images: bool = True,
) -> FigmaDesignResult:
    """
    Fetch Figma file information and design nodes via REST API.

    Use this tool to extract design specifications, components, and visual
    requirements from Figma files. The tool fetches file metadata, node
    structure, and optionally exports images.

    Args:
        file_key: The Figma file key (from URL: figma.com/file/{file_key}/...)
        node_ids: Optional list of specific node IDs to fetch
        include_images: If True, export images for design nodes

    Returns:
        FigmaDesignResult with file info, components, and design notes
    """
    access_token = os.getenv("FIGMA_ACCESS_TOKEN")
    if not access_token:
        return FigmaDesignResult(
            file_key=file_key,
            success=False,
            error="FIGMA_ACCESS_TOKEN not configured",
        )

    headers = {"X-Figma-Token": access_token}
    base_url = "https://api.figma.com/v1"

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # Fetch file metadata
            file_response = await client.get(
                f"{base_url}/files/{file_key}",
                headers=headers,
            )
            file_response.raise_for_status()
            file_data = file_response.json()

            # Extract components and design structure
            components = extract_components_from_file(file_data)
            design_notes = extract_comments_from_file(file_data)

            # Optionally fetch node images
            images = []
            if include_images and node_ids:
                image_response = await client.get(
                    f"{base_url}/images/{file_key}",
                    headers=headers,
                    params={"ids": ",".join(node_ids), "format": "png"},
                )
                if image_response.status_code == 200:
                    images = list(image_response.json().get("images", {}).values())

            return FigmaDesignResult(
                file_key=file_key,
                file_name=file_data.get("name", ""),
                components=components,
                design_notes=design_notes,
                images=images,
                success=True,
            )

        except httpx.HTTPStatusError as e:
            return FigmaDesignResult(
                file_key=file_key,
                success=False,
                error=f"Figma API error: {e.response.status_code}",
            )
        except Exception as e:
            return FigmaDesignResult(
                file_key=file_key,
                success=False,
                error=f"Failed to fetch Figma file: {str(e)}",
            )


def extract_file_key_from_url(url: str) -> Optional[str]:
    """Extract Figma file key from URL.

    Examples:
        https://www.figma.com/file/abc123/My-Design -> abc123
        https://www.figma.com/design/xyz789/Project -> xyz789
    """
    import re
    pattern = r"figma\.com/(?:file|design)/([a-zA-Z0-9]+)"
    match = re.search(pattern, url)
    return match.group(1) if match else None


def extract_components_from_file(file_data: dict) -> List[str]:
    """Extract component names from Figma file data."""
    components = []
    document = file_data.get("document", {})

    def traverse_nodes(node: dict):
        if node.get("type") == "COMPONENT":
            components.append(node.get("name", "Unnamed"))
        for child in node.get("children", []):
            traverse_nodes(child)

    traverse_nodes(document)
    return components


def extract_comments_from_file(file_data: dict) -> List[str]:
    """Extract design notes/comments from Figma file."""
    # Note: Comments require a separate API call to /v1/files/{key}/comments
    # For now, extract from node names that include notes
    return []


# ============================================================================
# Confluence REST API Tool (reuses existing service)
# ============================================================================

@function_tool
async def fetch_confluence_page_tool(
    page_id: str,
    include_children: bool = False,
) -> ConfluencePageResult:
    """
    Fetch Confluence page content via existing ConfluenceContentService.

    Use this tool to read documentation, requirements, and specifications
    from Confluence pages. Reuses the existing service for consistency.

    Args:
        page_id: The Confluence page ID
        include_children: If True, also fetch child page summaries

    Returns:
        ConfluencePageResult with page content and metadata
    """
    try:
        service = ConfluenceContentService()
        content = await service.get_page_content(page_id)

        child_pages = []
        if include_children:
            children = await service.get_child_pages(page_id)
            child_pages = [c.get("title", "") for c in children]

        return ConfluencePageResult(
            page_id=page_id,
            title=content.get("title", ""),
            content=content.get("body", ""),
            attachments=content.get("attachments", []),
            child_pages=child_pages,
            success=True,
        )

    except Exception as e:
        return ConfluencePageResult(
            page_id=page_id,
            success=False,
            error=f"Failed to fetch Confluence page: {str(e)}",
        )


def extract_page_id_from_url(url: str) -> Optional[str]:
    """Extract Confluence page ID from URL.

    Examples:
        https://company.atlassian.net/wiki/spaces/PROJ/pages/12345/Title -> 12345
    """
    import re
    pattern = r"/pages/(\d+)"
    match = re.search(pattern, url)
    return match.group(1) if match else None


# ============================================================================
# Agent Definition
# ============================================================================

design_doc_agent = Agent(
    name="DesignDocContextAgent",
    instructions="""You are a design document specialist that fetches context from Figma and Confluence.

Your responsibilities:
1. For Figma URLs: Extract design specifications, components, and visual requirements
2. For Confluence URLs: Read documentation, requirements, and specifications

When processing Figma:
- Extract the file key from the URL first
- Get file overview and component information
- Note any design comments or annotations

When processing Confluence:
- Extract the page ID from the URL first
- Read full page content
- Include child pages if they contain relevant context

Return structured summaries suitable for QA plan generation.
""",
    tools=[fetch_figma_design_tool, fetch_confluence_page_tool],
    model="meta-llama/llama-3.3-70b-instruct",
)
```

**Usage**:

```python
from agents import Runner


async def fetch_design_context(
    figma_urls: List[str],
    confluence_urls: List[str],
) -> DesignContextResult:
    """Fetch design context from Figma and Confluence via REST APIs."""
    # Extract IDs from URLs
    figma_keys = [extract_file_key_from_url(url) for url in figma_urls]
    page_ids = [extract_page_id_from_url(url) for url in confluence_urls]

    prompt = f"""Fetch and summarize the following design documents:

Figma Files (use fetch_figma_design_tool with these file keys):
{chr(10).join(f'- {key}' for key in figma_keys if key)}

Confluence Pages (use fetch_confluence_page_tool with these page IDs):
{chr(10).join(f'- {pid}' for pid in page_ids if pid)}

Provide a structured summary including:
1. Design specifications and components
2. Requirements and acceptance criteria
3. Any notes or comments from designers
"""
    result = await Runner.run(design_doc_agent, prompt)
    return DesignContextResult(
        figma_context=extract_figma_context(result.final_output),
        confluence_context=extract_confluence_context(result.final_output),
        success=True,
    )
```

---

### 2.3 DevContextAgent

**Purpose**: Fetch development context from Jira and GitHub using function tools.

**Reuses Existing Tools** from QA Defects Service:

```python
from agents import Agent, function_tool
from typing import List, Optional

# Import existing tools (reuse from qa_defects_service)
from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
    batch_extract_jira_content_tool,
    fetch_multiple_prs_tool,
)


@function_tool
async def fetch_jira_issues_tool(
    issue_keys: List[str],
) -> BatchJiraContentResult:
    """
    Fetch content from multiple Jira issues in parallel.

    Reuses batch_extract_jira_content_tool from qa_defects_service.

    Args:
        issue_keys: List of Jira issue keys (e.g., ["PROJ-123", "PROJ-456"])

    Returns:
        BatchJiraContentResult with issue summaries, descriptions, and PR URLs
    """
    return await batch_extract_jira_content_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"issue_keys": issue_keys})
    )


@function_tool
async def fetch_github_prs_tool(
    pr_urls: List[str],
) -> BatchPRResult:
    """
    Fetch details from multiple GitHub Pull Requests in parallel.

    Reuses fetch_multiple_prs_tool from qa_defects_service.

    Args:
        pr_urls: List of GitHub PR URLs

    Returns:
        BatchPRResult with PR titles, descriptions, file changes, and commits
    """
    return await fetch_multiple_prs_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"pr_urls": pr_urls})
    )


@function_tool
async def extract_jira_key_from_url_tool(
    url: str,
) -> IssueKeyExtractResult:
    """
    Extract Jira issue key from a URL.

    Args:
        url: Jira URL (e.g., "https://company.atlassian.net/browse/PROJ-123")

    Returns:
        IssueKeyExtractResult with extracted issue key
    """
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        extract_issue_key_from_jira_url_tool,
    )
    return await extract_issue_key_from_jira_url_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"url": url})
    )


# Agent Definition
dev_context_agent = Agent(
    name="DevContextAgent",
    instructions="""You are a development context specialist that fetches information from Jira and GitHub.

Your responsibilities:
1. For Jira issues: Extract requirements, acceptance criteria, and linked PRs
2. For GitHub PRs: Extract code changes, file modifications, and commit history

Workflow:
1. If given Jira URLs, extract issue keys first
2. Fetch Jira content in batch
3. Identify linked PRs from Jira content
4. Fetch PR details in batch
5. Synthesize into development context summary

Focus on:
- What the feature/fix does
- Key implementation details
- Files modified
- Testing implications
""",
    tools=[
        fetch_jira_issues_tool,
        fetch_github_prs_tool,
        extract_jira_key_from_url_tool,
    ],
    model="meta-llama/llama-3.3-70b-instruct",
)
```

---

## 3. ContentGatheringOrchestrator

**Python Orchestrator** that coordinates all agents in parallel:

```python
from dataclasses import dataclass
from typing import List, Optional
import asyncio

from pydantic import BaseModel


class MaterialURLs(BaseModel):
    """Categorized URLs from user input."""
    figma_urls: List[str] = []
    confluence_urls: List[str] = []
    jira_urls: List[str] = []
    github_urls: List[str] = []
    external_urls: List[str] = []
    research_topics: List[str] = []


class UnifiedContext(BaseModel):
    """Unified context from all gathering agents."""
    web_research: Optional[str] = None
    design_context: Optional[str] = None
    dev_context: Optional[str] = None
    errors: List[str] = []


async def gather_all_context(
    materials: MaterialURLs,
) -> UnifiedContext:
    """
    Orchestrate all content gathering agents in parallel.

    This is the main entry point for content gathering.
    Each agent runs concurrently for maximum efficiency.

    Args:
        materials: Categorized URLs and research topics

    Returns:
        UnifiedContext with all gathered information
    """
    errors = []

    # Define async tasks for parallel execution
    async def run_web_research() -> Optional[str]:
        """Run WebResearchAgent if research topics exist."""
        if not materials.research_topics and not materials.external_urls:
            return None
        try:
            return await execute_web_research(
                topics=materials.research_topics,
                urls=materials.external_urls,
            )
        except Exception as e:
            errors.append(f"Web research failed: {str(e)}")
            return None

    async def run_design_fetch() -> Optional[str]:
        """Run DesignDocContextAgent if design URLs exist."""
        if not materials.figma_urls and not materials.confluence_urls:
            return None
        try:
            return await fetch_design_context(
                figma_urls=materials.figma_urls,
                confluence_urls=materials.confluence_urls,
            )
        except Exception as e:
            errors.append(f"Design context fetch failed: {str(e)}")
            return None

    async def run_dev_fetch() -> Optional[str]:
        """Run DevContextAgent if dev URLs exist."""
        if not materials.jira_urls and not materials.github_urls:
            return None
        try:
            return await fetch_dev_context(
                jira_urls=materials.jira_urls,
                github_urls=materials.github_urls,
            )
        except Exception as e:
            errors.append(f"Dev context fetch failed: {str(e)}")
            return None

    # Execute all agents in parallel
    web_result, design_result, dev_result = await asyncio.gather(
        run_web_research(),
        run_design_fetch(),
        run_dev_fetch(),
        return_exceptions=False,  # Exceptions already handled within tasks
    )

    return UnifiedContext(
        web_research=web_result,
        design_context=design_result,
        dev_context=dev_result,
        errors=errors,
    )
```

---

## 4. Data Models

```python
from pydantic import BaseModel
from typing import List, Optional


# Web Research Models
class SearchResultItem(BaseModel):
    """Single search result from web search."""
    title: str
    url: str
    content: str
    relevance_score: float = 0.0


class WebSearchResult(BaseModel):
    """Result from web search tool."""
    query: str
    results: List[SearchResultItem]
    success: bool
    error_message: Optional[str] = None


class URLContentResult(BaseModel):
    """Result from URL content fetch."""
    url: str
    content: Optional[str] = None
    content_type: str = "text/html"
    success: bool
    error: Optional[str] = None


# Design Context Models
class FigmaContext(BaseModel):
    """Extracted context from Figma."""
    file_key: str
    file_name: str
    components: List[str] = []
    design_notes: List[str] = []
    images: List[str] = []  # Base64 or URLs


class ConfluencePageContext(BaseModel):
    """Extracted context from Confluence page."""
    page_id: str
    title: str
    content: str
    attachments: List[str] = []
    child_pages: List[str] = []


class DesignContextResult(BaseModel):
    """Unified design context result."""
    figma_context: List[FigmaContext] = []
    confluence_context: List[ConfluencePageContext] = []
    success: bool
    error_message: Optional[str] = None


# Dev Context Models (reuse from qa_defects_service)
# JiraContentItem, BatchJiraContentResult, GitHubPRItem, BatchPRResult
# are imported from qa_defects_service/tools/qa_defects_tool_models.py
```

---

## 5. Configuration

```yaml
# config/qa_plan_service.yaml
qa_plan:
  content_gathering:
    # Web Research Configuration
    web_research:
      enabled: true
      provider: "tavily" # "tavily" | "openai_websearch"
      tavily:
        api_key_env: "TAVILY_API_KEY"
        max_results_per_query: 5
        search_depth: "basic" # "basic" | "advanced"
      url_fetch:
        max_content_length: 50000
        timeout_seconds: 30

    # Design Documents Configuration (REST API based)
    design_docs:
      enabled: true
      figma:
        api_base_url: "https://api.figma.com/v1"
        access_token_env: "FIGMA_ACCESS_TOKEN"
        timeout_seconds: 30
        max_retries: 3
      confluence:
        # Reuses existing ConfluenceContentService
        service_config_path: "config/confluence_service.yaml"

    # Dev Context Configuration
    dev_context:
      enabled: true
      jira:
        # Reuses config from qa_defects_service
        config_path: "config/qa_defects_service.yaml"
      github:
        # Reuses config from qa_defects_service
        config_path: "config/qa_defects_service.yaml"

    # Parallel Execution
    execution:
      timeout_seconds: 120
      max_concurrent_agents: 3
```

---

## 6. Web Browsing Options Comparison

| Feature                  | OpenAI WebSearchTool | Tavily SDK               | Firecrawl           | Custom WebScraper |
| ------------------------ | -------------------- | ------------------------ | ------------------- | ----------------- |
| **Setup**                | Zero config          | API key                  | API key             | Built-in          |
| **Model Support**        | OpenAI only          | Any model                | Any model           | Any model         |
| **Search Quality**       | Good                 | Excellent (AI-optimized) | N/A (scraping only) | N/A               |
| **Full Page Content**    | No                   | No (snippets only)       | Yes                 | Yes               |
| **Cost**                 | Included in API      | ~$0.01/search            | ~$0.0015/page       | Free              |
| **JavaScript Rendering** | N/A                  | N/A                      | Yes                 | No                |
| **Anti-bot Handling**    | N/A                  | N/A                      | Yes                 | No                |

**Recommendation for QA Plan Service**:

1. **Web Search**: Use **Tavily SDK** (`TavilySearchTool`)
   - High-quality, AI-optimized search results
   - Works with any model (LLaMA, etc.)
   - Reasonable cost

2. **URL Content Fetching**: Use **existing `WebScraper`** + fallback to **Firecrawl** for JS-heavy pages
   - `WebScraper` for simple pages (free, fast)
   - Firecrawl for complex SPA/JS-rendered pages (optional enhancement)

```python
@function_tool
async def fetch_url_content_tool(
    url: str,
    use_firecrawl: bool = False,
) -> URLContentResult:
    """Fetch URL content with fallback to Firecrawl for JS pages."""
    # Try simple scraper first
    result = await fetch_with_webscraper(url)

    # Fallback to Firecrawl if content is minimal (likely JS-rendered)
    if use_firecrawl and (not result.content or len(result.content) < 500):
        result = await fetch_with_firecrawl(url)

    return result
```

---

## 7. Implementation Checklist

### Phase 1: Core Infrastructure

- [ ] Create data models in `qa_plan_service/models/context_gathering_models.py`
- [ ] Create configuration dataclass `ContentGatheringConfig`
- [ ] Implement URL categorization utility

### Phase 2: Web Research Agent

- [ ] Add Tavily dependency to `requirements.txt`
- [ ] Implement `tavily_search_tool`
- [ ] Implement `fetch_url_content_tool`
- [ ] Create `WebResearchAgent`
- [ ] Unit tests for search and fetch tools

### Phase 3: Design Doc Agent

- [ ] Implement `fetch_figma_design_tool` with Figma REST API
- [ ] Implement `fetch_confluence_page_tool` using existing ConfluenceContentService
- [ ] Implement URL extraction helpers (file key, page ID)
- [ ] Create `DesignDocContextAgent` with REST API tools
- [ ] Unit tests for Figma API tool
- [ ] Integration tests for Confluence tool

### Phase 4: Dev Context Agent

- [ ] Refactor existing tools for reuse
- [ ] Create wrapper tools for qa_plan_service
- [ ] Create `DevContextAgent`
- [ ] Unit tests for tool wrappers

### Phase 5: Orchestrator

- [ ] Implement `ContentGatheringOrchestrator`
- [ ] Add parallel execution with `asyncio.gather()`
- [ ] Add error handling and partial results
- [ ] Integration tests for full orchestration

---

## 8. File Structure

```
qa_plan_service/
├── agents/
│   ├── __init__.py
│   ├── web_research_agent.py      # WebResearchAgent definition
│   ├── design_doc_agent.py        # DesignDocContextAgent with REST APIs
│   └── dev_context_agent.py       # DevContextAgent with function tools
├── tools/
│   ├── __init__.py
│   ├── web_tools.py               # tavily_search_tool, fetch_url_content_tool
│   ├── figma_tools.py             # fetch_figma_design_tool, URL extraction
│   ├── confluence_tools.py        # fetch_confluence_page_tool wrapper
│   └── dev_tools.py               # Wrappers for qa_defects_service tools
├── orchestrator/
│   ├── __init__.py
│   └── content_gathering.py       # ContentGatheringOrchestrator
├── models/
│   ├── __init__.py
│   └── context_gathering_models.py  # Pydantic models
├── config/
│   └── content_gathering_config.py  # Configuration dataclass
└── docs/
    └── 1_CONTENT_GATHERING_AGENTS_DESIGN.md  # This document
```

---

## 9. Changelog

| Date       | Change                                                                                              |
| ---------- | --------------------------------------------------------------------------------------------------- |
| 2026-01-22 | **Retired MCP**: Replaced stdio MCP servers with REST API tools for Docker/production compatibility |
| 2026-01-22 | Initial design document created                                                                     |
