"""
Figma Node Image Tool - Fetch single or multiple node images for LLM agents.

This tool wraps FigmaService.fetch_single_node_image() to fetch images
on-demand after getting metadata.

Includes:
- fetch_figma_node_image_tool: Single node image fetch
- fetch_figma_node_images_tool: Batch image fetch (recommended for multiple images)

Design Reference: docs/FIGMA_TOOLS_TDD_PLAN.md
"""

import asyncio
from typing import List

from agents import function_tool


from qm_app.services.figma_service.figma_service import FigmaService
from qm_app.services.figma_service.models.figma_response_models import FigmaImage
from qm_app.services.figma_service.tools.models import (
    FigmaNodeImageResult,
    FigmaBatchImageResult,
)


# =============================================================================
# PURE HELPER FUNCTIONS
# =============================================================================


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
        error_message=(
            f"Failed to fetch image for node {node_id}. "
            "The node may not be renderable or may not exist."
        ),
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


# =============================================================================
# SINGLE IMAGE TOOL
# =============================================================================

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
# BATCH IMAGE FETCHING (Resolves N+1 API Call Pattern)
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

    # Determine overall success and partial failure status
    has_success = len(successful) > 0
    has_failure = len(failed) > 0

    return FigmaBatchImageResult(
        file_key=file_key,
        version=version,
        results=results,
        total_requested=len(results),
        total_successful=len(successful),
        total_failed=len(failed),
        total_size_bytes=total_size,
        success=has_success,
        partial_failure=has_failure and has_success,
        error_message=None if has_success else "All image fetches failed",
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
    # Handle empty list edge case
    if not node_ids:
        return FigmaBatchImageResult(
            file_key=file_key,
            version=version,
            results=[],
            total_requested=0,
            total_successful=0,
            total_failed=0,
            total_size_bytes=0,
            success=True,  # Empty request is technically successful
            error_message=None,
        )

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
