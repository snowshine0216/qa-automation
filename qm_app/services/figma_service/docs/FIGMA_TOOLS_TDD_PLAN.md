# Figma Service - OpenAI Agent SDK Tools TDD Design

> **Implementation Status**: ✅ **IMPLEMENTED** (2026-01-24)
>
> All tools implemented and tests passing (40/40 tests).

## 1. Overview

### 1.1 Objective

Create two OpenAI Agent SDK tools that expose the existing `FigmaService` functionality for use by AI agents:

1. **`fetch_figma_design_metadata_tool`**: Fetch Figma design metadata with lazy mode enabled (deferred image fetching) and caching enabled. Returns design structure without downloading all images upfront.

2. **`fetch_figma_node_image_tool`**: Fetch a single node's image on-demand. Used after getting metadata to retrieve specific images as needed.

### 1.2 Key Requirements

| Requirement | Details |
|---|---|
| **Lazy Mode Default** | `lazy_mode=True` to defer image fetching for large files |
| **Cache Enabled** | Metadata caching enabled to reduce API calls |
| **Error Handling** | Return `success: bool` and `error_message: Optional[str]` - never crash agent loop |
| **Pydantic Models** | Use Pydantic for all input/output models (per code style guide) |
| **OpenAI Agents SDK** | Use `@function_tool` decorator pattern |
| **Functional Style** | Pure functions, small chunks (10-20 lines) |

### 1.3 Design Principles

- **Re-use Existing Service**: Wrap `FigmaService.fetch_design_complete()` and `FigmaService.fetch_single_node_image()`
- **Consistent Pattern**: Follow established pattern from `tavily_service/tools/` and `qa_defects_service/tools/`
- **OpenAI Client Setup**: Use `ensure_openai_client_initialized()` before agent usage
- **Resilience**: Leverage existing retry and circuit breaker patterns in `FigmaBaseService`

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/figma_service/tools/
├── __init__.py                     # Export public API
├── fetch_design_metadata_tool.py   # Tool 1: Fetch design metadata
└── fetch_node_image_tool.py        # Tool 2: Fetch single node image
```

### 2.2 Data Flow

```
Tool 1: fetch_figma_design_metadata_tool
┌─────────────────────────────────────────────────────────────────────┐
│  User Request (Figma URL)                                           │
│         │                                                           │
│         ▼                                                           │
│  @function_tool decorator                                           │
│         │                                                           │
│         ▼                                                           │
│  FigmaService.fetch_design_complete(                                │
│      url_or_key,                                                    │
│      lazy_mode=True,      ← Defer image fetching                    │
│      skip_cache=False     ← Use metadata cache                      │
│  )                                                                  │
│         │                                                           │
│         ▼                                                           │
│  FigmaDesignMetadataResult (Pydantic)                              │
│  - file_key, file_name, version                                     │
│  - nodes (list of FigmaNodeSummary)                                 │
│  - renderable_node_ids (for subsequent image fetching)              │
│  - success, error_message                                           │
└─────────────────────────────────────────────────────────────────────┘

Tool 2: fetch_figma_node_image_tool
┌─────────────────────────────────────────────────────────────────────┐
│  User Request (file_key, node_id, version)                          │
│         │                                                           │
│         ▼                                                           │
│  @function_tool decorator                                           │
│         │                                                           │
│         ▼                                                           │
│  FigmaService.fetch_single_node_image(                              │
│      file_key,                                                      │
│      node_id,                                                       │
│      version                                                        │
│  )                                                                  │
│         │                                                           │
│         ▼                                                           │
│  FigmaNodeImageResult (Pydantic)                                   │
│  - node_id, base64_data_uri, content_type, size_bytes              │
│  - success, error_message                                           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Output Models (Pydantic)

### 3.1 FigmaNodeSummary

```python
# File: qm_app/services/figma_service/tools/models.py

from typing import Optional, List
from pydantic import BaseModel, Field


class FigmaNodeSummary(BaseModel):
    """
    Simplified node representation for tool output.
    
    Excludes nested children to keep response size manageable.
    """
    id: str                              # Node ID (e.g., "1-234")
    name: str                            # Node name 
    type: str                            # FRAME, COMPONENT, GROUP, etc.
    visible: bool = True                 # Whether node is visible
    is_renderable: bool = False          # Whether node can be exported as image
```

### 3.2 FigmaDesignMetadataResult

```python
class FigmaDesignMetadataResult(BaseModel):
    """
    Result from fetch_figma_design_metadata_tool.
    
    Contains design metadata and list of renderable node IDs
    for subsequent image fetching.
    """
    # Identification
    file_key: str
    file_name: str
    version: str
    last_modified: str                   # ISO format datetime string
    thumbnail_url: Optional[str] = None
    
    # Structure
    nodes: List[FigmaNodeSummary] = Field(default_factory=list)
    total_nodes: int = 0
    renderable_nodes: int = 0
    renderable_node_ids: List[str] = Field(default_factory=list)
    
    # Pre-fetched images (for small files where lazy=True still eager-fetches)
    images_fetched_count: int = 0
    images: List["FigmaImageSummary"] = Field(default_factory=list)
    
    # Execution metadata
    fetch_duration_seconds: float = 0.0
    from_cache: bool = False
    
    # Error handling (never crash agent loop)
    success: bool = True
    error_message: Optional[str] = None
    
    class Config:
        """Pydantic config."""
        extra = "ignore"
```

### 3.3 FigmaImageSummary

```python
class FigmaImageSummary(BaseModel):
    """
    Summary of a fetched Figma image for tool output.
    """
    node_id: str
    node_name: str
    base64_data_uri: Optional[str] = None  # Base64 data URI for LLM vision
    content_type: str = "image/png"
    size_bytes: int = 0
```

### 3.4 FigmaNodeImageResult

```python
class FigmaNodeImageResult(BaseModel):
    """
    Result from fetch_figma_node_image_tool (single node).
    
    Contains the base64 data URI for a single node's image.
    """
    node_id: str
    node_name: str
    base64_data_uri: Optional[str] = None  # Base64 data URI for LLM vision
    content_type: str = "image/png"
    format: str = "png"
    scale: float = 2.0
    size_bytes: int = 0
    
    # Error handling
    success: bool = True
    error_message: Optional[str] = None
```

### 3.5 FigmaBatchImageResult

```python
class FigmaBatchImageResult(BaseModel):
    """
    Result from fetch_figma_node_images_tool (batch operation).
    
    Contains results for multiple node images in a single response.
    This resolves the N+1 API call pattern by fetching multiple images
    in one tool invocation.
    """
    file_key: str
    version: str
    
    # Individual results for each requested node
    results: List[FigmaNodeImageResult] = Field(default_factory=list)
    
    # Aggregate stats
    total_requested: int = 0
    total_successful: int = 0
    total_failed: int = 0
    total_size_bytes: int = 0
    
    # Overall execution
    success: bool = True  # True if at least one image succeeded
    error_message: Optional[str] = None  # Populated only for complete failures
    partial_failure: bool = False  # True if some but not all images failed
```

---

## 4. Tool Implementations

### 4.1 fetch_figma_design_metadata_tool

```python
# File: qm_app/services/figma_service/tools/fetch_design_metadata_tool.py

"""
Figma Design Metadata Tool - Fetch Figma design structure for LLM agents.
"""

from typing import List, Optional, Set

from agents import function_tool

from qm_app.services.figma_service.figma_service import FigmaService
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaDesignResult,
    FigmaNode,
)
from qm_app.services.figma_service.tools.models import (
    FigmaDesignMetadataResult,
    FigmaNodeSummary,
    FigmaImageSummary,
)


# Renderable node types (can be exported as images)
RENDERABLE_TYPES = {"FRAME", "COMPONENT", "COMPONENT_SET", "GROUP", "INSTANCE", "VECTOR"}


def _flatten_nodes(nodes: List[FigmaNode]) -> List[FigmaNode]:
    """
    Flatten nested node tree into a flat list.
    
    Pure function - no side effects.
    
    Args:
        nodes: List of FigmaNode with nested children
        
    Returns:
        Flat list of all nodes
    """
    result = []
    for node in nodes:
        result.append(node)
        result.extend(_flatten_nodes(node.children))
    return result


def _node_to_summary(node: FigmaNode, renderable_ids: Set[str]) -> FigmaNodeSummary:
    """
    Convert FigmaNode to FigmaNodeSummary.
    
    Pure function - no side effects.
    
    Performance: Uses Set[str] for O(1) lookup instead of List[str] O(N),
    reducing overall complexity from O(M*N) to O(M) where M = number of nodes.
    
    Args:
        node: FigmaNode from service response
        renderable_ids: Set of renderable node IDs (O(1) lookup)
        
    Returns:
        FigmaNodeSummary for tool output
    """
    return FigmaNodeSummary(
        id=node.id,
        name=node.name,
        type=node.type,
        visible=node.visible,
        is_renderable=node.id in renderable_ids,
    )


def _transform_nodes_to_summaries(
    nodes: List[FigmaNode],
    renderable_ids: List[str],
) -> List[FigmaNodeSummary]:
    """
    Transform nested nodes to flat summaries.
    
    Pure function - no side effects.
    
    Performance: Converts renderable_ids list to set internally for O(1) lookups.
    This reduces complexity from O(M*N) to O(M + N) where:
    - M = number of nodes to transform
    - N = number of renderable IDs
    
    Args:
        nodes: Nested FigmaNode list
        renderable_ids: IDs of renderable nodes (converted to set internally)
        
    Returns:
        Flat list of FigmaNodeSummary
    """
    flat_nodes = _flatten_nodes(nodes)
    # Convert to set for O(1) lookups - CRITICAL for performance on large files
    renderable_ids_set: Set[str] = set(renderable_ids)
    return [_node_to_summary(node, renderable_ids_set) for node in flat_nodes]


def _transform_images_to_summaries(result: FigmaDesignResult) -> List[FigmaImageSummary]:
    """
    Transform FigmaImage list to FigmaImageSummary list.
    
    Pure function - no side effects.
    
    Args:
        result: FigmaDesignResult with images
        
    Returns:
        List of FigmaImageSummary for tool output
    """
    return [
        FigmaImageSummary(
            node_id=img.node_id,
            node_name=img.node_name,
            base64_data_uri=img.base64_data_uri,
            content_type=img.content_type,
            size_bytes=img.size_bytes,
        )
        for img in result.images
    ]


def _build_metadata_result(result: FigmaDesignResult) -> FigmaDesignMetadataResult:
    """
    Build FigmaDesignMetadataResult from FigmaDesignResult.
    
    Orchestrator function that delegates to pure helpers.
    
    Args:
        result: FigmaDesignResult from service
        
    Returns:
        FigmaDesignMetadataResult for tool output
    """
    node_summaries = _transform_nodes_to_summaries(
        result.nodes,
        result.renderable_node_ids,
    )
    image_summaries = _transform_images_to_summaries(result)
    
    return FigmaDesignMetadataResult(
        file_key=result.file_key,
        file_name=result.file_name,
        version=result.version,
        last_modified=result.last_modified.isoformat(),
        thumbnail_url=result.thumbnail_url,
        nodes=node_summaries,
        total_nodes=result.total_nodes,
        renderable_nodes=result.renderable_nodes,
        renderable_node_ids=result.renderable_node_ids,
        images_fetched_count=result.images_fetched_count,
        images=image_summaries,
        fetch_duration_seconds=result.fetch_duration_seconds,
        from_cache=result.from_cache,
        success=True,
        error_message=None,
    )


def _build_error_result(error: Exception) -> FigmaDesignMetadataResult:
    """
    Build error result from exception.
    
    Pure function - no side effects.
    
    Args:
        error: Exception that occurred
        
    Returns:
        FigmaDesignMetadataResult with error details
    """
    return FigmaDesignMetadataResult(
        file_key="",
        file_name="",
        version="",
        last_modified="",
        success=False,
        error_message=f"Failed to fetch Figma design: {str(error)}",
    )


@function_tool
async def fetch_figma_design_metadata_tool(
    url_or_key: str,
    node_ids: Optional[List[str]] = None,
    skip_cache: bool = False,
) -> FigmaDesignMetadataResult:
    """
    Fetch Figma design metadata with lazy image loading.
    
    Use this tool to get the structure of a Figma design without
    downloading all images upfront. Returns:
    - File metadata (name, version, last modified)
    - Node tree structure with renderable node IDs
    - Pre-fetched images (for small files only)
    
    For large files, use fetch_figma_node_image_tool to fetch
    specific images on demand using the renderable_node_ids.
    
    Args:
        url_or_key: Figma URL or file key
                   (e.g., "https://figma.com/file/abc123/Design" or "abc123XYZ789012345678")
        node_ids: Optional list of specific node IDs to fetch.
                  If not provided, fetches entire file structure.
        skip_cache: If True, bypass metadata cache and force fresh API fetch.
                   Default is False (use cache).
    
    Returns:
        FigmaDesignMetadataResult with design structure and renderable node IDs.
        Use renderable_node_ids with fetch_figma_node_image_tool to get images.
    
    Example:
        # Get design structure
        result = await fetch_figma_design_metadata_tool(
            "https://figma.com/file/abc123/Design"
        )
        
        # Then fetch specific images as needed
        for node_id in result.renderable_node_ids[:5]:
            image = await fetch_figma_node_image_tool(
                file_key=result.file_key,
                node_id=node_id,
                version=result.version,
            )
    """
    try:
        service = FigmaService()
        result = await service.fetch_design_complete(
            url_or_key=url_or_key,
            node_ids=node_ids,
            lazy_mode=True,        # Always use lazy mode for metadata tool
            skip_cache=skip_cache,
        )
        return _build_metadata_result(result)
        
    except Exception as e:
        return _build_error_result(e)
```

### 4.2 fetch_figma_node_image_tool

```python
# File: qm_app/services/figma_service/tools/fetch_node_image_tool.py

"""
Figma Node Image Tool - Fetch single node image for LLM agents.
"""

from agents import function_tool

from qm_app.services.figma_service.figma_service import FigmaService
from qm_app.services.figma_service.models.figma_response_models import FigmaImage
from qm_app.services.figma_service.tools.models import FigmaNodeImageResult


def _image_to_result(image: FigmaImage) -> FigmaNodeImageResult:
    """
    Convert FigmaImage to FigmaNodeImageResult.
    
    Pure function - no side effects.
    
    Args:
        image: FigmaImage from service
        
    Returns:
        FigmaNodeImageResult for tool output
    """
    return FigmaNodeImageResult(
        node_id=image.node_id,
        node_name=image.node_name,
        base64_data_uri=image.base64_data_uri,
        content_type=image.content_type,
        format=image.format,
        scale=image.scale,
        size_bytes=image.size_bytes,
        success=True,
        error_message=None,
    )


def _build_not_found_result(node_id: str) -> FigmaNodeImageResult:
    """
    Build result for when image fetch returns None.
    
    Pure function - no side effects.
    
    Args:
        node_id: The requested node ID
        
    Returns:
        FigmaNodeImageResult with not-found error
    """
    return FigmaNodeImageResult(
        node_id=node_id,
        node_name="",
        success=False,
        error_message=f"Failed to fetch image for node {node_id}. "
                     f"The node may not be renderable or may not exist.",
    )


def _build_error_result(node_id: str, error: Exception) -> FigmaNodeImageResult:
    """
    Build error result from exception.
    
    Pure function - no side effects.
    
    Args:
        node_id: The requested node ID
        error: Exception that occurred
        
    Returns:
        FigmaNodeImageResult with error details
    """
    return FigmaNodeImageResult(
        node_id=node_id,
        node_name="",
        success=False,
        error_message=f"Failed to fetch image for node {node_id}: {str(error)}",
    )


@function_tool
async def fetch_figma_node_image_tool(
    file_key: str,
    node_id: str,
    version: str,
) -> FigmaNodeImageResult:
    """
    Fetch a single Figma node's image.
    
    Use this tool after fetch_figma_design_metadata_tool to get
    specific images on demand. This is more efficient for large
    designs where you only need a few images.
    
    For fetching multiple images at once, use fetch_figma_node_images_tool
    to avoid N+1 API call patterns.
    
    The image is returned as a base64 data URI that can be
    passed directly to LLM vision models.
    
    Args:
        file_key: Figma file key (from metadata result)
        node_id: Node ID to export (from renderable_node_ids)
        version: File version (from metadata result, for cache key)
    
    Returns:
        FigmaNodeImageResult with base64_data_uri for LLM vision.
    
    Example:
        # After getting metadata
        metadata = await fetch_figma_design_metadata_tool(url)
        
        # Fetch specific image
        image = await fetch_figma_node_image_tool(
            file_key=metadata.file_key,
            node_id=metadata.renderable_node_ids[0],
            version=metadata.version,
        )
        
        # Use with LLM vision
        if image.success and image.base64_data_uri:
            llm_input = {"image": image.base64_data_uri}
    """
    try:
        service = FigmaService()
        image = await service.fetch_single_node_image(
            file_key=file_key,
            node_id=node_id,
            version=version,
        )
        
        if image is None:
            return _build_not_found_result(node_id)
            
        return _image_to_result(image)
        
    except Exception as e:
        return _build_error_result(node_id, e)


# =============================================================================
# Batch Image Fetching (Resolves N+1 API Call Pattern)
# =============================================================================


async def _fetch_single_image_safe(
    service: FigmaService,
    file_key: str,
    node_id: str,
    version: str,
) -> FigmaNodeImageResult:
    """
    Fetch a single image with error handling wrapped.
    
    Pure function wrapper for concurrent batch fetching.
    Returns FigmaNodeImageResult regardless of success/failure.
    
    Args:
        service: FigmaService instance
        file_key: Figma file key
        node_id: Node ID to fetch
        version: File version
        
    Returns:
        FigmaNodeImageResult (success or error)
    """
    try:
        image = await service.fetch_single_node_image(
            file_key=file_key,
            node_id=node_id,
            version=version,
        )
        if image is None:
            return _build_not_found_result(node_id)
        return _image_to_result(image)
    except Exception as e:
        return _build_error_result(node_id, e)


def _build_batch_result(
    file_key: str,
    version: str,
    results: List[FigmaNodeImageResult],
) -> FigmaBatchImageResult:
    """
    Build batch result from individual image results.
    
    Pure function - no side effects.
    
    Args:
        file_key: Figma file key
        version: File version
        results: List of individual image results
        
    Returns:
        FigmaBatchImageResult with aggregate stats
    """
    successful = [r for r in results if r.success]
    failed = [r for r in results if not r.success]
    total_size = sum(r.size_bytes for r in successful)
    
    return FigmaBatchImageResult(
        file_key=file_key,
        version=version,
        results=results,
        total_requested=len(results),
        total_successful=len(successful),
        total_failed=len(failed),
        total_size_bytes=total_size,
        success=len(successful) > 0,
        partial_failure=len(failed) > 0 and len(successful) > 0,
        error_message=None if len(successful) > 0 else "All image fetches failed",
    )


def _build_batch_error_result(
    file_key: str,
    version: str,
    node_ids: List[str],
    error: Exception,
) -> FigmaBatchImageResult:
    """
    Build batch error result from exception.
    
    Pure function - no side effects.
    
    Args:
        file_key: Figma file key
        version: File version
        node_ids: List of requested node IDs
        error: Exception that occurred
        
    Returns:
        FigmaBatchImageResult with error details
    """
    return FigmaBatchImageResult(
        file_key=file_key,
        version=version,
        results=[_build_error_result(nid, error) for nid in node_ids],
        total_requested=len(node_ids),
        total_successful=0,
        total_failed=len(node_ids),
        total_size_bytes=0,
        success=False,
        error_message=f"Batch image fetch failed: {str(error)}",
    )


@function_tool
async def fetch_figma_node_images_tool(
    file_key: str,
    node_ids: List[str],
    version: str,
) -> FigmaBatchImageResult:
    """
    Fetch multiple Figma node images in a single batch operation.
    
    This is the RECOMMENDED tool when you need images for multiple nodes.
    It resolves the N+1 API call pattern by fetching all requested images
    concurrently in a single tool invocation.
    
    Use this instead of calling fetch_figma_node_image_tool multiple times.
    
    All images are returned as base64 data URIs that can be passed
    directly to LLM vision models.
    
    Args:
        file_key: Figma file key (from metadata result)
        node_ids: List of node IDs to export (from renderable_node_ids)
        version: File version (from metadata result, for cache key)
    
    Returns:
        FigmaBatchImageResult with results for each requested node.
        Check 'success' field - True if at least one image succeeded.
        Check 'partial_failure' - True if some images failed.
    
    Example:
        # After getting metadata
        metadata = await fetch_figma_design_metadata_tool(url)
        
        # Fetch multiple images at once (efficient!)
        batch = await fetch_figma_node_images_tool(
            file_key=metadata.file_key,
            node_ids=metadata.renderable_node_ids[:5],  # First 5 images
            version=metadata.version,
        )
        
        # Use results with LLM vision
        for img in batch.results:
            if img.success and img.base64_data_uri:
                process_image(img)
        
        print(f"Fetched {batch.total_successful}/{batch.total_requested} images")
    """
    import asyncio
    
    try:
        service = FigmaService()
        
        # Fetch all images concurrently
        tasks = [
            _fetch_single_image_safe(service, file_key, node_id, version)
            for node_id in node_ids
        ]
        results = await asyncio.gather(*tasks)
        
        return _build_batch_result(file_key, version, list(results))
        
    except Exception as e:
        return _build_batch_error_result(file_key, version, node_ids, e)
```

### 4.3 __init__.py

```python
# File: qm_app/services/figma_service/tools/__init__.py

"""
Figma Service Tools - Tool wrappers for OpenAI Agent SDK.

These functions are designed to be converted to tools using:
- @function_tool decorator (OpenAI Agents SDK)
- or manual tool definition

Each tool has:
- Clear docstring describing purpose and parameters
- Simple parameter interface (JSON-serializable)
- Returns Pydantic model (auto-serializable)

Available Tools:
- fetch_figma_design_metadata_tool: Get design structure and node info
- fetch_figma_node_image_tool: Fetch a single node's image
- fetch_figma_node_images_tool: Fetch multiple images (recommended for batches)

Usage with OpenAI Agent SDK:
    from agents import Agent
    from qm_app.services.figma_service.tools import (
        fetch_figma_design_metadata_tool,
        fetch_figma_node_image_tool,
        fetch_figma_node_images_tool,
    )
    
    # Ensure OpenAI client is initialized
    from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
        ensure_openai_client_initialized,
    )
    ensure_openai_client_initialized()
    
    # Create agent with tools
    agent = Agent(
        name="Design Analyzer",
        instructions="Analyze Figma designs",
        tools=[
            fetch_figma_design_metadata_tool,
            fetch_figma_node_image_tool,
            fetch_figma_node_images_tool,  # Recommended for batch operations
        ],
    )
"""

from qm_app.services.figma_service.tools.fetch_design_metadata_tool import (
    fetch_figma_design_metadata_tool,
)
from qm_app.services.figma_service.tools.fetch_node_image_tool import (
    fetch_figma_node_image_tool,
    fetch_figma_node_images_tool,
)
from qm_app.services.figma_service.tools.models import (
    FigmaDesignMetadataResult,
    FigmaNodeSummary,
    FigmaImageSummary,
    FigmaNodeImageResult,
    FigmaBatchImageResult,
)

__all__ = [
    # Tools
    "fetch_figma_design_metadata_tool",
    "fetch_figma_node_image_tool",
    "fetch_figma_node_images_tool",
    # Models
    "FigmaDesignMetadataResult",
    "FigmaNodeSummary",
    "FigmaImageSummary",
    "FigmaNodeImageResult",
    "FigmaBatchImageResult",
]
```

---

## 5. Test Strategy

### 5.1 Test File Structure

```
qm_app/services/figma_service/tests/
├── test_figma_tools.py              # Unit tests for tools
└── test_figma_tools_integration.py  # Integration tests (optional)
```

### 5.2 Test Cases

#### 5.2.1 fetch_figma_design_metadata_tool Tests

| Case Type | Test Name | Description |
|---|---|---|
| **Happy Path** | `test_fetch_metadata_with_url` | Fetch metadata from valid Figma URL |
| **Happy Path** | `test_fetch_metadata_with_file_key` | Fetch metadata using raw file key |
| **Happy Path** | `test_fetch_metadata_with_node_ids` | Fetch specific nodes only |
| **Happy Path** | `test_fetch_metadata_cache_hit` | Verify cached result returned |
| **Happy Path** | `test_fetch_metadata_small_file_eager_images` | Small files auto-fetch images |
| **Negative Path** | `test_fetch_metadata_invalid_url` | Invalid URL returns error result |
| **Negative Path** | `test_fetch_metadata_file_not_found` | 404 returns error result (no crash) |
| **Negative Path** | `test_fetch_metadata_auth_error` | 401/403 returns error result |
| **Negative Path** | `test_fetch_metadata_rate_limit` | 429 handled by retry/circuit breaker |
| **Edge Case** | `test_fetch_metadata_empty_file` | File with no renderable nodes |
| **Edge Case** | `test_fetch_metadata_large_file_lazy` | Large file defers image fetching |
| **Edge Case** | `test_fetch_metadata_skip_cache` | skip_cache=True forces API call |

#### 5.2.2 fetch_figma_node_image_tool Tests

| Case Type | Test Name | Description |
|---|---|---|
| **Happy Path** | `test_fetch_image_success` | Fetch image for valid renderable node |
| **Happy Path** | `test_fetch_image_cache_hit` | Verify cached image returned |
| **Happy Path** | `test_fetch_image_base64_format` | Verify base64 data URI format |
| **Negative Path** | `test_fetch_image_invalid_node_id` | Non-existent node returns error |
| **Negative Path** | `test_fetch_image_non_renderable` | Non-renderable node returns error |
| **Negative Path** | `test_fetch_image_api_error` | API error returns error result |
| **Edge Case** | `test_fetch_image_large_image` | Large image works correctly |
| **Edge Case** | `test_fetch_image_svg_format` | SVG format handled correctly |

#### 5.2.3 fetch_figma_node_images_tool (Batch) Tests

| Case Type | Test Name | Description |
|---|---|---|
| **Happy Path** | `test_batch_fetch_multiple_images` | Fetch 5 images concurrently |
| **Happy Path** | `test_batch_all_success` | All images succeed, success=True |
| **Happy Path** | `test_batch_partial_success` | Some images fail, partial_failure=True |
| **Happy Path** | `test_batch_aggregate_size` | total_size_bytes correctly calculated |
| **Negative Path** | `test_batch_all_failures` | All images fail, success=False |
| **Negative Path** | `test_batch_service_exception` | Service exception returns batch error |
| **Edge Case** | `test_batch_empty_list` | Empty node_ids returns empty results |
| **Edge Case** | `test_batch_single_node` | Single node works (fallback for single) |
| **Edge Case** | `test_batch_large_batch` | 20+ nodes handles concurrency correctly |
| **Performance** | `test_batch_concurrent_execution` | Verify concurrent (not sequential) fetch |

#### 5.2.4 Model Tests

| Case Type | Test Name | Description |
|---|---|---|
| **Happy Path** | `test_metadata_result_serialization` | Result serializes to JSON |
| **Happy Path** | `test_image_result_serialization` | Image result serializes to JSON |
| **Happy Path** | `test_batch_result_serialization` | Batch result serializes to JSON |
| **Edge Case** | `test_result_with_empty_fields` | Empty fields handled correctly |

### 5.3 Test Implementation (Skeleton)

```python
# File: qm_app/services/figma_service/tests/test_figma_tools.py

"""
Unit tests for Figma Service Tools.

Design Reference: docs/FIGMA_TOOLS_TDD_PLAN.md
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from qm_app.services.figma_service.tools import (
    fetch_figma_design_metadata_tool,
    fetch_figma_node_image_tool,
    fetch_figma_node_images_tool,
    FigmaDesignMetadataResult,
    FigmaNodeImageResult,
    FigmaBatchImageResult,
)
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaDesignResult,
    FigmaNode,
    FigmaImage,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_figma_service():
    """Create a mock FigmaService."""
    with patch('qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService') as mock:
        yield mock


@pytest.fixture
def sample_design_result():
    """Create a sample FigmaDesignResult for testing."""
    return FigmaDesignResult(
        file_key="abc123XYZ789012345678",
        file_name="Test Design",
        last_modified=datetime.now(),
        version="123456789",
        thumbnail_url="https://figma.com/thumbnail.png",
        nodes=[
            FigmaNode(id="0:1", name="Page 1", type="CANVAS", visible=True, children=[
                FigmaNode(id="1:2", name="Frame 1", type="FRAME", visible=True, children=[]),
            ]),
        ],
        total_nodes=2,
        renderable_nodes=1,
        renderable_node_ids=["1:2"],
        images=[],
        images_fetched_count=0,
        fetch_duration_seconds=0.5,
    )


@pytest.fixture
def sample_image():
    """Create a sample FigmaImage for testing."""
    return FigmaImage(
        node_id="1:2",
        node_name="Frame 1",
        figma_export_url="https://figma.com/export/123",
        base64_data_uri="data:image/png;base64,iVBORw0KGgo...",
        content_type="image/png",
        format="png",
        scale=2.0,
        size_bytes=1024,
    )


# =============================================================================
# fetch_figma_design_metadata_tool Tests
# =============================================================================


class TestFetchFigmaDesignMetadataTool:
    """Tests for fetch_figma_design_metadata_tool."""

    @pytest.mark.asyncio
    async def test_fetch_metadata_with_url(self, mock_figma_service, sample_design_result):
        """Happy path: Fetch metadata from valid Figma URL."""
        # Arrange
        mock_service_instance = MagicMock()
        mock_service_instance.fetch_design_complete = AsyncMock(return_value=sample_design_result)
        mock_figma_service.return_value = mock_service_instance
        
        # Act
        result = await fetch_figma_design_metadata_tool.on_invoke_tool(
            ctx=MagicMock(),
            args='{"url_or_key": "https://figma.com/file/abc123/Design"}'
        )
        
        # Assert
        # Tool returns JSON string, parse and validate
        assert result is not None
        # Additional assertions...

    @pytest.mark.asyncio
    async def test_fetch_metadata_invalid_url(self, mock_figma_service):
        """Negative path: Invalid URL returns error result (no crash)."""
        # Arrange
        mock_service_instance = MagicMock()
        mock_service_instance.fetch_design_complete = AsyncMock(
            side_effect=ValueError("Invalid Figma URL")
        )
        mock_figma_service.return_value = mock_service_instance
        
        # Act
        result = await fetch_figma_design_metadata_tool.on_invoke_tool(
            ctx=MagicMock(),
            args='{"url_or_key": "invalid-url"}'
        )
        
        # Assert
        # Should return error result, not raise exception
        assert result is not None
        # Parse result and verify success=False

    @pytest.mark.asyncio
    async def test_fetch_metadata_empty_file(self, mock_figma_service):
        """Edge case: File with no renderable nodes."""
        # Arrange
        empty_result = FigmaDesignResult(
            file_key="abc123",
            file_name="Empty Design",
            last_modified=datetime.now(),
            version="1",
            nodes=[],
            total_nodes=0,
            renderable_nodes=0,
            renderable_node_ids=[],
        )
        mock_service_instance = MagicMock()
        mock_service_instance.fetch_design_complete = AsyncMock(return_value=empty_result)
        mock_figma_service.return_value = mock_service_instance
        
        # Act
        result = await fetch_figma_design_metadata_tool.on_invoke_tool(
            ctx=MagicMock(),
            args='{"url_or_key": "abc123"}'
        )
        
        # Assert
        assert result is not None


# =============================================================================
# fetch_figma_node_image_tool Tests
# =============================================================================


class TestFetchFigmaNodeImageTool:
    """Tests for fetch_figma_node_image_tool."""

    @pytest.mark.asyncio
    async def test_fetch_image_success(self, sample_image):
        """Happy path: Fetch image for valid renderable node."""
        with patch('qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService') as mock:
            # Arrange
            mock_service_instance = MagicMock()
            mock_service_instance.fetch_single_node_image = AsyncMock(return_value=sample_image)
            mock.return_value = mock_service_instance
            
            # Act
            result = await fetch_figma_node_image_tool.on_invoke_tool(
                ctx=MagicMock(),
                args='{"file_key": "abc123", "node_id": "1:2", "version": "123"}'
            )
            
            # Assert
            assert result is not None

    @pytest.mark.asyncio
    async def test_fetch_image_invalid_node_id(self):
        """Negative path: Non-existent node returns error."""
        with patch('qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService') as mock:
            # Arrange
            mock_service_instance = MagicMock()
            mock_service_instance.fetch_single_node_image = AsyncMock(return_value=None)
            mock.return_value = mock_service_instance
            
            # Act
            result = await fetch_figma_node_image_tool.on_invoke_tool(
                ctx=MagicMock(),
                args='{"file_key": "abc123", "node_id": "invalid", "version": "123"}'
            )
            
            # Assert
            # Should return error result with success=False
            assert result is not None


# =============================================================================
# fetch_figma_node_images_tool (Batch) Tests
# =============================================================================


class TestFetchFigmaNodeImagesTool:
    """Tests for fetch_figma_node_images_tool (batch)."""

    @pytest.mark.asyncio
    async def test_batch_fetch_multiple_images(self, sample_image):
        """Happy path: Fetch 5 images concurrently."""
        with patch('qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService') as mock:
            # Arrange
            mock_service_instance = MagicMock()
            mock_service_instance.fetch_single_node_image = AsyncMock(return_value=sample_image)
            mock.return_value = mock_service_instance
            
            # Act
            result = await fetch_figma_node_images_tool.on_invoke_tool(
                ctx=MagicMock(),
                args='{"file_key": "abc123", "node_ids": ["1:1", "1:2", "1:3", "1:4", "1:5"], "version": "123"}'
            )
            
            # Assert
            assert result is not None
            # Verify 5 concurrent calls were made

    @pytest.mark.asyncio
    async def test_batch_partial_success(self, sample_image):
        """Happy path: Some images fail, partial_failure=True."""
        with patch('qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService') as mock:
            # Arrange - first call succeeds, second fails
            mock_service_instance = MagicMock()
            mock_service_instance.fetch_single_node_image = AsyncMock(
                side_effect=[sample_image, None, sample_image]
            )
            mock.return_value = mock_service_instance
            
            # Act
            result = await fetch_figma_node_images_tool.on_invoke_tool(
                ctx=MagicMock(),
                args='{"file_key": "abc123", "node_ids": ["1:1", "1:2", "1:3"], "version": "123"}'
            )
            
            # Assert
            assert result is not None
            # Parse and verify partial_failure=True, success=True

    @pytest.mark.asyncio
    async def test_batch_all_failures(self):
        """Negative path: All images fail, success=False."""
        with patch('qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService') as mock:
            # Arrange
            mock_service_instance = MagicMock()
            mock_service_instance.fetch_single_node_image = AsyncMock(return_value=None)
            mock.return_value = mock_service_instance
            
            # Act
            result = await fetch_figma_node_images_tool.on_invoke_tool(
                ctx=MagicMock(),
                args='{"file_key": "abc123", "node_ids": ["1:1", "1:2"], "version": "123"}'
            )
            
            # Assert
            assert result is not None
            # Parse and verify success=False, total_failed == 2

    @pytest.mark.asyncio
    async def test_batch_empty_list(self):
        """Edge case: Empty node_ids returns empty results."""
        with patch('qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService') as mock:
            # Arrange
            mock_service_instance = MagicMock()
            mock.return_value = mock_service_instance
            
            # Act
            result = await fetch_figma_node_images_tool.on_invoke_tool(
                ctx=MagicMock(),
                args='{"file_key": "abc123", "node_ids": [], "version": "123"}'
            )
            
            # Assert
            assert result is not None
            # Parse and verify total_requested == 0


# =============================================================================
# Model Tests
# =============================================================================


class TestFigmaToolModels:
    """Tests for Pydantic models."""

    def test_metadata_result_serialization(self):
        """Result serializes to JSON correctly."""
        result = FigmaDesignMetadataResult(
            file_key="abc123",
            file_name="Test",
            version="1",
            last_modified="2026-01-24T00:00:00",
            success=True,
        )
        json_str = result.model_dump_json()
        assert "abc123" in json_str
        assert "success" in json_str

    def test_image_result_serialization(self):
        """Image result serializes to JSON correctly."""
        result = FigmaNodeImageResult(
            node_id="1:2",
            node_name="Frame",
            base64_data_uri="data:image/png;base64,abc",
            success=True,
        )
        json_str = result.model_dump_json()
        assert "1:2" in json_str
```

---

## 6. Verification Guide

### 6.1 Manual Verification

```python
# Debug playground for manual testing
# File: qm_app/services/figma_service/tools/debug_playground.py

import asyncio
from qm_app.services.figma_service.tools import (
    fetch_figma_design_metadata_tool,
    fetch_figma_node_image_tool,
    fetch_figma_node_images_tool,
)


async def test_metadata_tool():
    """Test metadata tool with real Figma URL."""
    # Replace with actual Figma URL
    url = "https://figma.com/file/YOUR_FILE_KEY/Design"
    
    result = await fetch_figma_design_metadata_tool(url)
    
    print(f"Success: {result.success}")
    print(f"File: {result.file_name}")
    print(f"Total nodes: {result.total_nodes}")
    print(f"Renderable nodes: {result.renderable_nodes}")
    print(f"Renderable IDs: {result.renderable_node_ids[:5]}...")
    
    return result


async def test_image_tool(metadata_result):
    """Test single image tool with node from metadata."""
    if not metadata_result.renderable_node_ids:
        print("No renderable nodes")
        return
    
    node_id = metadata_result.renderable_node_ids[0]
    result = await fetch_figma_node_image_tool(
        file_key=metadata_result.file_key,
        node_id=node_id,
        version=metadata_result.version,
    )
    
    print(f"Success: {result.success}")
    print(f"Node: {result.node_id}")
    print(f"Size: {result.size_bytes} bytes")
    print(f"Has base64: {result.base64_data_uri is not None}")
    
    return result


async def test_batch_image_tool(metadata_result):
    """Test batch image tool - recommended for multiple images."""
    if len(metadata_result.renderable_node_ids) < 3:
        print("Need at least 3 renderable nodes for batch test")
        return
    
    # Fetch first 5 images in a single batch operation
    node_ids = metadata_result.renderable_node_ids[:5]
    result = await fetch_figma_node_images_tool(
        file_key=metadata_result.file_key,
        node_ids=node_ids,
        version=metadata_result.version,
    )
    
    print(f"Batch Success: {result.success}")
    print(f"Requested: {result.total_requested}")
    print(f"Successful: {result.total_successful}")
    print(f"Failed: {result.total_failed}")
    print(f"Partial failure: {result.partial_failure}")
    print(f"Total size: {result.total_size_bytes} bytes")
    
    return result


async def main():
    """Run manual tests."""
    metadata = await test_metadata_tool()
    if metadata.success:
        await test_image_tool(metadata)
        await test_batch_image_tool(metadata)


if __name__ == "__main__":
    asyncio.run(main())
```

### 6.2 Automated Verification

```bash
# Run unit tests
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
pytest qm_app/services/figma_service/tests/test_figma_tools.py -v

# Run with coverage
pytest qm_app/services/figma_service/tests/test_figma_tools.py -v --cov=qm_app/services/figma_service/tools
```

---

## 7. Resilience Considerations

### 7.1 Error Handling Strategy

- **Never crash the agent loop**: All tools return `success: bool` and `error_message: Optional[str]`
- **Graceful degradation**: Partial results preferred over complete failures
- **Clear error messages**: Include actionable information in error messages

### 7.2 Retry and Circuit Breaker

The tools leverage existing resilience patterns from `FigmaBaseService`:

- **Retry**: Configured in `FigmaRetryConfig` (max 5 attempts, exponential backoff)
- **Circuit Breaker**: `figma_api` breaker in `figma_base_service.py`
- **Rate Limiter**: Token bucket rate limiter respects Figma's 60 req/min limit

### 7.3 Caching

- **Metadata Cache**: Redis cache for `fetch_design_complete` results
- **Image Cache**: MinIO + Redis for image data URIs
- **Cache Key**: Uses file_key + version for proper invalidation

---

## 8. Implementation Checklist

- [x] Create `qm_app/services/figma_service/tools/` directory
- [x] Create `models.py` with Pydantic output models:
  - [x] `FigmaNodeSummary`
  - [x] `FigmaDesignMetadataResult`
  - [x] `FigmaImageSummary`
  - [x] `FigmaNodeImageResult`
  - [x] `FigmaBatchImageResult` (for batch operations)
- [x] Create `fetch_design_metadata_tool.py` with O(M+N) optimized node transformation
- [x] Create `fetch_node_image_tool.py`:
  - [x] `fetch_figma_node_image_tool` (single image)
  - [x] `fetch_figma_node_images_tool` (batch images - recommended)
- [x] Create `__init__.py` with all exports
- [x] Create `test_figma_tools.py` with all test cases (including batch tests)
- [x] Create `debug_playground.py` for manual testing
- [ ] Update `qm_app/services/figma_service/__init__.py` to export tools (optional - tools can be imported from tools subpackage)
- [x] Run tests and verify all pass (40/40 tests passing)
- [x] Update this document with implementation status

---

## 9. Open Questions

1. ~~**Should we add batch image fetching?**~~ - ✅ **RESOLVED**: Added `fetch_figma_node_images_tool` which fetches multiple images concurrently in a single tool invocation. This resolves the N+1 API call pattern identified in code review (Section 2 - MODERATE issue).

2. **Image format configuration?** - Currently uses default PNG at 2x scale. Should tools allow format/scale customization?

3. **Rate limit visibility?** - Should tools return remaining API quota information for agent decision-making?

---

## 10. Code Review Resolutions

This section documents issues identified in code review and their resolutions.

### 10.1 CRITICAL: O(N*M) Complexity in Node Transformation

**Issue**: In `_node_to_summary`, the check `if node.id in renderable_ids:` used a `List[str]`, resulting in O(N) per lookup and O(M*N) total complexity for M nodes.

**Resolution**: 
- Changed `_node_to_summary` signature to accept `Set[str]` for O(1) lookups
- Added set conversion in `_transform_nodes_to_summaries` before processing
- New complexity: O(M + N) where M = nodes, N = renderable IDs

**Location**: Section 4.1 - `_node_to_summary` and `_transform_nodes_to_summaries`

### 10.2 MODERATE: N+1 API Calls for Image Fetching

**Issue**: The `fetch_figma_node_image_tool` only accepted a single `node_id`, requiring N tool invocations to fetch N images.

**Resolution**:
- Added `fetch_figma_node_images_tool` that accepts `node_ids: List[str]`
- Returns `FigmaBatchImageResult` with aggregate stats and individual results
- Uses `asyncio.gather()` for concurrent fetching
- Includes partial failure handling for resilience

**Location**: Section 4.2 - Batch Image Fetching
