"""
Figma Design Metadata Tool - Fetch Figma design structure for LLM agents.

This tool wraps FigmaService.fetch_design_complete() with lazy_mode=True
to provide design structure without downloading all images upfront.

Design Reference: docs/FIGMA_TOOLS_TDD_PLAN.md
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


# =============================================================================
# PURE HELPER FUNCTIONS
# =============================================================================


def _flatten_nodes(nodes: List[FigmaNode]) -> List[FigmaNode]:
    """
    Flatten nested node tree into a flat list.

    Pure function - no side effects.

    Args:
        nodes: List of FigmaNode with nested children

    Returns:
        Flat list of all nodes
    """
    result: List[FigmaNode] = []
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


# =============================================================================
# TOOL DEFINITION
# =============================================================================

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
            lazy_mode=True,  # Always use lazy mode for metadata tool
            skip_cache=skip_cache,
        )
        return _build_metadata_result(result)

    except Exception as e:
        return _build_error_result(e)
