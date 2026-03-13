#!/usr/bin/env python
"""
Debug Playground for Enriched Page Retrieval (get_page_by_id_async with extract_content)

Interactive testing sandbox for verifying the refactored get_page_by_id_async functionality
with content extraction integration.

Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 7

IMPORTANT: This script makes REAL API calls to Confluence.
           Ensure your credentials are configured in Django settings.

Usage:
    cd /path/to/qanalyst
    source .venv/bin/activate
    python qm_app/services/confluence_service/tests/debug_playground_enriched_page.py

Or from project root with module:
    source .venv/bin/activate
    python -m qm_app.services.confluence_service.tests.debug_playground_enriched_page

Environment Variables (optional):
    CONFLUENCE_TEST_PAGE_ID   - Page ID to test fetching (e.g., "123456789")
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Optional

# Setup Django Environment
project_root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(project_root))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

import django

django.setup()

from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionOptions,
)


# ============================================================================
# Configuration
# ============================================================================

# Test page ID - Replace with a real page ID from your Confluence
TEST_PAGE_ID: Optional[str] = os.getenv("CONFLUENCE_TEST_PAGE_ID", "5745017152")


# ============================================================================
# Demo Functions
# ============================================================================


async def demo_basic_enriched_page(service: ConfluenceService) -> None:
    """
    Demo 1: Basic page retrieval with content extraction.

    This demonstrates the primary use case: fetching a page and extracting
    all content (plain text, images, URLs, tables) in a single call.
    """
    print("\n" + "=" * 70)
    print("Demo 1: Basic Enriched Page (extract_content=True)")
    print("=" * 70)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    print(f"Fetching page ID: {TEST_PAGE_ID} with content extraction...")

    page = await service.get_page_by_id_async(
        TEST_PAGE_ID,
        extract_content=True,
    )

    if page:
        print("\n✓ Page fetched successfully!")
        print(f"  Title: {page.title}")
        print(f"  Space: {page.space_key}")
        print(f"  Has Extracted Content: {page.has_extracted_content}")

        if page.extracted_content:
            print("\n  Extraction Results:")
            # Plain text preview
            plain_text_preview = (
                page.plain_text[:200] + "..."
                if page.plain_text and len(page.plain_text) > 200
                else page.plain_text or "(empty)"
            )
            print(f"    Plain Text (preview): {plain_text_preview}")
            print(f"    Images: {len(page.extracted_content.images)}")
            for i, img in enumerate(page.extracted_content.images[:3]):
                print(f"      [{i + 1}] {img.filename or '(unnamed)'} - {img.source_url[:60]}...")

            print(f"    URLs: {len(page.extracted_content.urls)}")
            for i, url in enumerate(page.extracted_content.urls[:3]):
                print(f"      [{i + 1}] {url.url_type}: {url.text[:40]}... -> {url.url[:50]}...")

            print(f"    Tables: {len(page.extracted_content.tables)}")
            for i, table in enumerate(page.extracted_content.tables[:2]):
                print(f"      [{i + 1}] Headers: {table.headers}, Rows: {len(table.rows)}")

            print(f"    Extraction Timestamp: {page.extracted_content.extraction_timestamp}")
        else:
            print("  ✗ No extracted content available")
    else:
        print(f"✗ Page not found: {TEST_PAGE_ID}")


async def demo_custom_extraction_options(service: ConfluenceService) -> None:
    """
    Demo 2: Page retrieval with custom extraction options.

    This demonstrates how to use ContentExtractionOptions to selectively
    extract only the content you need (e.g., only plain text and tables).
    """
    print("\n" + "=" * 70)
    print("Demo 2: Custom Extraction Options (text + tables only)")
    print("=" * 70)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    # Only extract plain text and tables (skip images and URLs)
    options = ContentExtractionOptions(
        extract_plain_text=True,
        extract_images=False,
        extract_urls=False,
        extract_tables=True,
    )

    print(f"Fetching page ID: {TEST_PAGE_ID}")
    print(f"  Options: text={options.extract_plain_text}, images={options.extract_images}, "
          f"urls={options.extract_urls}, tables={options.extract_tables}")

    page = await service.get_page_by_id_async(
        TEST_PAGE_ID,
        extract_content=True,
        extraction_options=options,
    )

    if page and page.extracted_content:
        print(f"\n✓ Page: {page.title}")
        print(f"  Plain Text Length: {len(page.plain_text) if page.plain_text else 0} chars")
        print(f"  Images: {len(page.extracted_content.images)} (should be 0)")
        print(f"  URLs: {len(page.extracted_content.urls)} (should be 0)")
        print(f"  Tables: {len(page.extracted_content.tables)}")
    else:
        print("✗ Failed to fetch page or extract content")


async def demo_backward_compatibility(service: ConfluenceService) -> None:
    """
    Demo 3: Backward compatibility - no extraction.

    This demonstrates that existing code works unchanged: calling
    get_page_by_id_async without extract_content returns a page
    without extracted_content.
    """
    print("\n" + "=" * 70)
    print("Demo 3: Backward Compatibility (No Extraction)")
    print("=" * 70)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    print(f"Fetching page ID: {TEST_PAGE_ID} (backward compatible call)")

    # Original API - no extract_content parameter
    page = await service.get_page_by_id_async(TEST_PAGE_ID)

    if page:
        print(f"\n✓ Page: {page.title}")
        print(f"  Has Extracted Content: {page.has_extracted_content}")
        print(f"  plain_text accessor: {page.plain_text}")  # Should be None
        print(f"  body_storage available: {'Yes' if page.body_storage else 'No'}")
    else:
        print(f"✗ Page not found: {TEST_PAGE_ID}")


async def demo_convenience_accessors(service: ConfluenceService) -> None:
    """
    Demo 4: Using convenience accessors.

    This demonstrates the convenience accessors added to ConfluencePage
    for easier access to common extracted content.
    """
    print("\n" + "=" * 70)
    print("Demo 4: Convenience Accessors")
    print("=" * 70)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    page = await service.get_page_by_id_async(
        TEST_PAGE_ID,
        extract_content=True,
    )

    if page:
        print(f"\n✓ Page: {page.title}")

        # Using convenience accessors
        print(f"\n  Accessor: page.has_extracted_content = {page.has_extracted_content}")
        print(f"  Accessor: page.plain_text = {page.plain_text[:100] if page.plain_text else None}...")

        # Compare to explicit path
        if page.extracted_content:
            print(f"\n  Explicit: page.extracted_content.plain_text = "
                  f"{page.extracted_content.plain_text[:100] if page.extracted_content.plain_text else None}...")
    else:
        print(f"✗ Page not found: {TEST_PAGE_ID}")


async def demo_to_dict_serialization(service: ConfluenceService) -> None:
    """
    Demo 5: Serialization with to_dict().

    This demonstrates that to_dict() properly includes extracted_content
    when present, enabling JSON serialization of enriched pages.
    """
    print("\n" + "=" * 70)
    print("Demo 5: to_dict() Serialization with Extracted Content")
    print("=" * 70)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    page = await service.get_page_by_id_async(
        TEST_PAGE_ID,
        extract_content=True,
    )

    if page:
        page_dict = page.to_dict()

        print("\n✓ Page serialized to dict")
        print(f"  Keys: {list(page_dict.keys())}")
        print(f"  extracted_content present: {'extracted_content' in page_dict}")

        if page_dict.get('extracted_content'):
            ec = page_dict['extracted_content']
            print("\n  extracted_content structure:")
            print(f"    page_id: {ec.get('page_id')}")
            print(f"    plain_text length: {len(ec.get('plain_text', ''))}")
            print(f"    images count: {len(ec.get('images', []))}")
            print(f"    urls count: {len(ec.get('urls', []))}")
            print(f"    tables count: {len(ec.get('tables', []))}")
            print(f"    extraction_timestamp: {ec.get('extraction_timestamp')}")
    else:
        print(f"✗ Page not found: {TEST_PAGE_ID}")


async def demo_immutability(service: ConfluenceService) -> None:
    """
    Demo 6: Immutability of with_extracted_content().

    This demonstrates that with_extracted_content() returns a new instance
    without mutating the original page.
    """
    print("\n" + "=" * 70)
    print("Demo 6: Immutability Verification")
    print("=" * 70)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    # First, get a page without extraction
    original_page = await service.get_page_by_id_async(TEST_PAGE_ID, extract_content=False)

    if not original_page:
        print(f"✗ Page not found: {TEST_PAGE_ID}")
        return

    print(f"✓ Original page fetched: {original_page.title}")
    print(f"  Original has_extracted_content: {original_page.has_extracted_content}")
    print(f"  Original ID: {id(original_page)}")

    # Now get the same page with extraction
    enriched_page = await service.get_page_by_id_async(TEST_PAGE_ID, extract_content=True)

    if enriched_page:
        print(f"\n✓ Enriched page fetched: {enriched_page.title}")
        print(f"  Enriched has_extracted_content: {enriched_page.has_extracted_content}")
        print(f"  Enriched ID: {id(enriched_page)}")

        # Verify they are different objects
        print(f"\n  Are they the same object? {original_page is enriched_page}")
        print(f"  Original still unchanged? {original_page.has_extracted_content is False}")


async def main() -> None:
    """
    Main entry point for debug playground.
    """
    print("=" * 70)
    print("Enriched Page Retrieval - Debug Playground")
    print("=" * 70)
    print("\nConfiguration:")
    print(f"  Test Page ID: {TEST_PAGE_ID or '(not set)'}")
    print("\nTo configure, set environment variable:")
    print("  export CONFLUENCE_TEST_PAGE_ID='your_page_id'")

    # Initialize service
    print("\n" + "=" * 70)
    print("Initializing Confluence Service...")
    print("=" * 70)

    try:
        service = ConfluenceService()
        print("✓ Service initialized successfully")
        print(f"  Connected to: {service._confluence.url}")
    except Exception as e:
        print(f"✗ Failed to initialize service: {type(e).__name__}: {e}")
        print("\nEnsure Django settings have:")
        print("  - CONFLUENCE_SERVER")
        print("  - CONFLUENCE_EMAIL")
        print("  - CONFLUENCE_API_TOKEN")
        return

    try:
        # Run demo tests
        await demo_basic_enriched_page(service)
        await demo_custom_extraction_options(service)
        await demo_backward_compatibility(service)
        await demo_convenience_accessors(service)
        await demo_to_dict_serialization(service)
        await demo_immutability(service)

    finally:
        # Cleanup
        print("\n" + "=" * 70)
        print("Cleanup")
        print("=" * 70)
        service.close()
        print("✓ Service closed")

    print("\n" + "=" * 70)
    print("Debug Playground Complete!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
