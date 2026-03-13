"""
Confluence Content Tool - Fetch and extract Confluence page content for LLM agents.

This module provides OpenAI Agent SDK tools for fetching and extracting
Confluence page content with automatic chunking for large pages.

Tools:
    - fetch_confluence_content_tool: Single page extraction
    - fetch_confluence_contents_batch_tool: Batch page extraction

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Section 6
"""

import asyncio
from datetime import datetime, timezone
from typing import List

from agents import function_tool

from qm_app.utils.circuit_breaker import (
    confluence_breaker,
    async_circuit_breaker,
    CircuitBreakerOpenError,
)
from qm_app.utils.retry import api_retry
from qm_app.services.shared.text_chunker import (
    TextContentChunker,
    ChunkingConfig,
    OversizedContentStrategy,
)
from qm_app.utils.logger import app_logger as logger
from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionRequest,
)
from qm_app.services.confluence_service.utils.url_parser import (
    extract_page_id_from_url,
    validate_confluence_url,
)
from qm_app.services.confluence_service.tools.models import (
    ConfluenceContentResult,
    ConfluenceContentChunk,
    ConfluenceTableInfo,
    ConfluenceUrlInfo,
    ConfluenceImageInfo,
    ConfluenceBatchContentResult,
)
from qm_app.services.confluence_service.tools.content_adapter import (
    ChunkableConfluenceContent,
)


# =============================================================================
# Configuration
# =============================================================================


DEFAULT_CONFLUENCE_CHUNKING_CONFIG = ChunkingConfig(
    max_chunk_tokens=8000,
    overlap_tokens=200,
    include_header_in_each_chunk=True,
    oversized_strategy=OversizedContentStrategy.TRUNCATE,
    oversized_context_chars=500,
)


# =============================================================================
# Pure Helper Functions
# =============================================================================


def _extract_page_id(page_identifier: str) -> str:
    """
    Extract page ID from identifier (URL or ID).

    Pure function.

    Args:
        page_identifier: Page URL or numeric ID

    Returns:
        Page ID string
    """
    identifier = page_identifier.strip()

    if validate_confluence_url(identifier):
        extracted_id = extract_page_id_from_url(identifier)
        return extracted_id or identifier

    return identifier


def _build_table_info(table) -> ConfluenceTableInfo:
    """
    Convert ExtractedTable to ConfluenceTableInfo.

    Pure function.
    """
    return ConfluenceTableInfo(
        headers=list(table.headers) if table.headers else [],
        row_count=len(table.rows) if table.rows else 0,
        raw_json=table.raw_json or "",
    )


def _build_url_info(url) -> ConfluenceUrlInfo:
    """
    Convert ExtractedUrl to ConfluenceUrlInfo.

    Pure function.
    """
    return ConfluenceUrlInfo(
        url=url.url,
        text=url.text,
        url_type=url.url_type,
    )


def _build_image_info(image) -> ConfluenceImageInfo:
    """
    Convert ExtractedImage to ConfluenceImageInfo.

    Pure function. Copies all fields including storage info.
    """
    return ConfluenceImageInfo(
        source_url=image.source_url,
        filename=image.filename,
        alt_text=image.alt_text,
        content_type=image.content_type,
        # Storage fields
        minio_url=image.minio_url,
        base64_data_uri=image.base64_data_uri,
        object_key=image.object_key,
        stored_at=image.stored_at,
        expires_at=image.expires_at,
        # Size and status
        size_bytes=image.size_bytes,
        skip_reason=image.skip_reason,
    )


def _build_content_chunks(
    chunks: List[str],
    chunker: TextContentChunker,
) -> List[ConfluenceContentChunk]:
    """
    Convert text chunks to ConfluenceContentChunk objects.

    Pure function.
    """
    total = len(chunks)
    return [
        ConfluenceContentChunk(
            chunk_index=i + 1,
            total_chunks=total,
            content=chunk,
            token_count=chunker.count_tokens(chunk),
        )
        for i, chunk in enumerate(chunks)
    ]


def _build_success_result(
    page_id: str,
    page,
    extracted,
    plain_text: str,
    tables: List[ConfluenceTableInfo],
    urls: List[ConfluenceUrlInfo],
    images: List[ConfluenceImageInfo],
    is_chunked: bool,
    chunks: List[ConfluenceContentChunk],
    total_tokens: int,
) -> ConfluenceContentResult:
    """
    Build a successful ConfluenceContentResult.

    Pure function.
    """
    return ConfluenceContentResult(
        page_id=page_id,
        page_title=page.title if page else None,
        page_url=getattr(page, '_original_url', None) or page.web_ui_url if page else None,
        space_key=page.space_key if page else None,
        plain_text=plain_text,
        tables=tables,
        urls=urls,
        images=images,
        is_chunked=is_chunked,
        chunks=chunks,
        total_tokens=total_tokens,
        extraction_timestamp=extracted.extraction_timestamp if extracted else datetime.now(timezone.utc).isoformat(),
        char_count=len(plain_text),
        table_count=len(tables),
        url_count=len(urls),
        image_count=len(images),
        success=True,
        error_message=None,
    )


# =============================================================================
# Core Fetch Function (with circuit breaker and retry)
# =============================================================================


@async_circuit_breaker(confluence_breaker)
@api_retry
async def _fetch_content_with_resilience(
    service: ConfluenceService,
    page_id: str,
    extract_plain_text: bool,
    extract_tables: bool,
    extract_urls: bool,
    use_cache: bool,
):
    """
    Fetch content with circuit breaker and retry protection.

    This inner function is wrapped with resilience decorators.
    """
    request = ContentExtractionRequest(
        page_id=page_id,
        extract_plain_text=extract_plain_text,
        extract_images=True,  # Images are not needed for LLM text consumption
        extract_urls=extract_urls,
        extract_tables=extract_tables,
        use_cache=use_cache,
    )

    page = await service.get_page_by_id_async(
        page_id=page_id,
        use_cache=use_cache,
        extract_content=False,
    )

    if not page:
        return None, None

    extracted = await service.extract_content_async(request, page=page)

    return page, extracted


# =============================================================================
# Tool Implementations
# =============================================================================


async def fetch_confluence_content(
    page_identifier: str,
    extract_plain_text: bool = True,
    extract_tables: bool = True,
    extract_urls: bool = True,
    use_cache: bool = True,
    max_chunk_tokens: int = 8000,
) -> ConfluenceContentResult:
    """
    Fetch and extract content from a Confluence page for LLM consumption.

    Use this tool to get the content of a Confluence page in a format
    optimized for LLM processing. Returns plain text, tables as JSON,
    and extracted URLs. Large pages are automatically chunked.

    Args:
        page_identifier: Confluence page ID or full page URL
        extract_plain_text: Whether to extract plain text (default: True)
        extract_tables: Whether to extract tables as JSON (default: True)
        extract_urls: Whether to extract URLs (default: True)
        use_cache: Whether to use cached results (default: True)
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)

    Returns:
        ConfluenceContentResult with extracted content, optionally chunked
    """
    try:
        # Validate and extract page ID
        page_id = _extract_page_id(page_identifier)

        if not page_id:
            return ConfluenceContentResult.create_error_result(
                page_id="unknown",
                error_message="Invalid page identifier: empty or could not extract page ID",
            )

        logger.info(f"Fetching Confluence content for page: {page_id}")

        # Get service instance
        service = ConfluenceService()

        # Fetch with resilience (circuit breaker + retry)
        page, extracted = await _fetch_content_with_resilience(
            service=service,
            page_id=page_id,
            extract_plain_text=extract_plain_text,
            extract_tables=extract_tables,
            extract_urls=extract_urls,
            use_cache=use_cache,
        )

        if page is None:
            return ConfluenceContentResult.create_error_result(
                page_id=page_id,
                error_message=f"Page not found: {page_id}",
            )

        if extracted is None:
            return ConfluenceContentResult.create_error_result(
                page_id=page_id,
                error_message=f"Failed to extract content from page: {page_id}",
            )

        # Build output models
        tables = [_build_table_info(t) for t in (extracted.tables or [])]
        urls = [_build_url_info(u) for u in (extracted.urls or [])]
        images = [_build_image_info(img) for img in (extracted.images or [])]
        plain_text = extracted.plain_text or ""

        # Check if chunking is needed
        config = ChunkingConfig(
            max_chunk_tokens=max_chunk_tokens,
            overlap_tokens=200,
            include_header_in_each_chunk=True,
        )
        chunker = TextContentChunker(config=config)

        # Build chunkable content
        chunkable = ChunkableConfluenceContent(
            page_id=page_id,
            page_title=page.title or "",
            page_url=page.web_ui_url or "",
            space_key=page.space_key or "",
            extracted=extracted,
        )

        # Chunk content
        chunks, total_tokens = chunker.chunk(chunkable)

        is_chunked = len(chunks) > 1
        content_chunks = _build_content_chunks(chunks, chunker) if is_chunked else []

        logger.info(
            f"Confluence content fetched: page={page_id}, tokens={total_tokens}, "
            f"chunks={len(chunks)}, tables={len(tables)}, urls={len(urls)}, images={len(images)}"
        )

        return _build_success_result(
            page_id=page_id,
            page=page,
            extracted=extracted,
            plain_text=plain_text,
            tables=tables,
            urls=urls,
            images=images,
            is_chunked=is_chunked,
            chunks=content_chunks,
            total_tokens=total_tokens,
        )

    except CircuitBreakerOpenError as e:
        logger.error(f"Circuit breaker open for Confluence: {e}")
        return ConfluenceContentResult.create_error_result(
            page_id=page_identifier,
            error_message=f"Service temporarily unavailable: {e.breaker_name}",
        )

    except Exception as e:
        logger.error(f"Error fetching Confluence content: {e}", exc_info=True)
        return ConfluenceContentResult.create_error_result(
            page_id=page_identifier,
            error_message=f"Failed to fetch content: {str(e)}",
        )


async def fetch_confluence_contents_batch(
    page_identifiers: List[str],
    extract_plain_text: bool = True,
    extract_tables: bool = True,
    extract_urls: bool = True,
    use_cache: bool = True,
    max_chunk_tokens: int = 8000,
    max_concurrent: int = 5,
) -> ConfluenceBatchContentResult:
    """
    Fetch and extract content from multiple Confluence pages.

    Use this tool to batch-fetch content from multiple pages efficiently.
    Pages are fetched concurrently with rate limiting.

    Args:
        page_identifiers: List of page IDs or URLs (max 20)
        extract_plain_text: Whether to extract plain text (default: True)
        extract_tables: Whether to extract tables (default: True)
        extract_urls: Whether to extract URLs (default: True)
        use_cache: Whether to use cached results (default: True)
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        max_concurrent: Maximum concurrent requests (default: 5)

    Returns:
        ConfluenceBatchContentResult with all page results
    """
    try:
        if not page_identifiers:
            return ConfluenceBatchContentResult(
                total_requested=0,
                successful=0,
                failed=0,
                results=[],
                success=True,
            )

        # Limit to prevent abuse
        limited_identifiers = page_identifiers[:20]
        if len(page_identifiers) > 20:
            logger.warning(
                f"Batch request limited to 20 pages (requested {len(page_identifiers)})"
            )

        logger.info(f"Starting batch fetch of {len(limited_identifiers)} Confluence pages")

        # Fetch pages concurrently with semaphore
        semaphore = asyncio.Semaphore(max_concurrent)

        async def fetch_single(identifier: str) -> ConfluenceContentResult:
            async with semaphore:
                # Use the single page tool (without @function_tool decorator directly)
                return await _fetch_single_page(
                    page_identifier=identifier,
                    extract_plain_text=extract_plain_text,
                    extract_tables=extract_tables,
                    extract_urls=extract_urls,
                    use_cache=use_cache,
                    max_chunk_tokens=max_chunk_tokens,
                )

        # Gather all results
        results = await asyncio.gather(
            *[fetch_single(id) for id in limited_identifiers],
            return_exceptions=True,
        )

        # Process results
        successful_results: List[ConfluenceContentResult] = []
        failed_count = 0

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                failed_count += 1
                successful_results.append(
                    ConfluenceContentResult.create_error_result(
                        page_id=limited_identifiers[i],
                        error_message=str(result),
                    )
                )
            elif not result.success:
                failed_count += 1
                successful_results.append(result)
            else:
                successful_results.append(result)

        total_tokens = sum(r.total_tokens for r in successful_results if r.success)
        total_chars = sum(r.char_count for r in successful_results if r.success)

        logger.info(
            f"Batch fetch completed: {len(limited_identifiers) - failed_count}/"
            f"{len(limited_identifiers)} successful"
        )

        return ConfluenceBatchContentResult(
            total_requested=len(limited_identifiers),
            successful=len(limited_identifiers) - failed_count,
            failed=failed_count,
            results=successful_results,
            total_tokens=total_tokens,
            total_chars=total_chars,
            success=failed_count == 0,
            error_message=None if failed_count == 0 else f"{failed_count} pages failed",
        )

    except Exception as e:
        logger.error(f"Batch fetch error: {e}", exc_info=True)
        return ConfluenceBatchContentResult.create_error_result(
            total_requested=len(page_identifiers),
            error_message=f"Batch fetch failed: {str(e)}",
        )


# =============================================================================
# Internal Helper (for batch without duplicate @function_tool)
# =============================================================================


async def _fetch_single_page(
    page_identifier: str,
    extract_plain_text: bool = True,
    extract_tables: bool = True,
    extract_urls: bool = True,
    use_cache: bool = True,
    max_chunk_tokens: int = 8000,
) -> ConfluenceContentResult:
    """
    Internal function for single page fetch (without @function_tool decorator).

    Used by batch tool to avoid duplicate tool registration.
    """
    try:
        page_id = _extract_page_id(page_identifier)

        if not page_id:
            return ConfluenceContentResult.create_error_result(
                page_id="unknown",
                error_message="Invalid page identifier: empty or could not extract page ID",
            )

        service = ConfluenceService()

        page, extracted = await _fetch_content_with_resilience(
            service=service,
            page_id=page_id,
            extract_plain_text=extract_plain_text,
            extract_tables=extract_tables,
            extract_urls=extract_urls,
            use_cache=use_cache,
        )

        if page is None:
            return ConfluenceContentResult.create_error_result(
                page_id=page_id,
                error_message=f"Page not found: {page_id}",
            )

        if extracted is None:
            return ConfluenceContentResult.create_error_result(
                page_id=page_id,
                error_message=f"Failed to extract content from page: {page_id}",
            )

        tables = [_build_table_info(t) for t in (extracted.tables or [])]
        urls = [_build_url_info(u) for u in (extracted.urls or [])]
        images = [_build_image_info(img) for img in (extracted.images or [])]
        plain_text = extracted.plain_text or ""

        config = ChunkingConfig(
            max_chunk_tokens=max_chunk_tokens,
            overlap_tokens=200,
            include_header_in_each_chunk=True,
        )
        chunker = TextContentChunker(config=config)

        chunkable = ChunkableConfluenceContent(
            page_id=page_id,
            page_title=page.title or "",
            page_url=page.web_ui_url or "",
            space_key=page.space_key or "",
            extracted=extracted,
        )

        chunks, total_tokens = chunker.chunk(chunkable)
        is_chunked = len(chunks) > 1
        content_chunks = _build_content_chunks(chunks, chunker) if is_chunked else []

        return _build_success_result(
            page_id=page_id,
            page=page,
            extracted=extracted,
            plain_text=plain_text,
            tables=tables,
            urls=urls,
            images=images,
            is_chunked=is_chunked,
            chunks=content_chunks,
            total_tokens=total_tokens,
        )

    except CircuitBreakerOpenError as e:
        return ConfluenceContentResult.create_error_result(
            page_id=page_identifier,
            error_message=f"Service temporarily unavailable: {e.breaker_name}",
        )

    except Exception as e:
        return ConfluenceContentResult.create_error_result(
            page_id=page_identifier,
            error_message=f"Failed to fetch content: {str(e)}",
        )

fetch_confluence_content_tool = function_tool(fetch_confluence_content)
fetch_confluence_contents_batch_tool = function_tool(fetch_confluence_contents_batch)
__all__ = [
    "fetch_confluence_content",
    "fetch_confluence_contents_batch",
    "fetch_confluence_content_tool",
    "fetch_confluence_contents_batch_tool",
    "DEFAULT_CONFLUENCE_CHUNKING_CONFIG",
]
