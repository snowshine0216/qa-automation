#!/usr/bin/env python
"""
Debug Playground for Confluence Service.

Interactive testing sandbox for real Confluence API operations:
- Fetching pages by ID, URL, or title
- Creating, updating, and deleting pages
- Extracting content and images
- Batch operations
- Cache behavior

IMPORTANT: This script makes REAL API calls to Confluence.
           Ensure your credentials are configured in Django settings.

Usage:
    cd /path/to/qanalyst
    source .venv/bin/activate
    python qm_app/services/confluence_service/tests/debug_playground_confluence_service.py

Or from project root with module:
    source .venv/bin/activate
    python -m qm_app.services.confluence_service.tests.debug_playground_confluence_service

Environment Variables (optional):
    CONFLUENCE_TEST_PAGE_ID   - Page ID to test fetching (e.g., "123456789")
    CONFLUENCE_TEST_URL       - Confluence URL to test fetching
    CONFLUENCE_TEST_SPACE_KEY - Space key for create/update tests (e.g., "TEAM")
    CONFLUENCE_TEST_READONLY  - Set to "1" to skip write operations (default)
"""

import asyncio
import os
import sys
from pathlib import Path
from pprint import pprint
from typing import Optional

# Setup Django Environment
project_root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(project_root))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

import django

django.setup()


# ============================================================================
# Configuration
# ============================================================================

# Test page ID - Replace with a real page ID from your Confluence
TEST_PAGE_ID: Optional[str] = os.getenv("CONFLUENCE_TEST_PAGE_ID", "5745017152")

# Test URL - Replace with a real Confluence page URL
TEST_URL: Optional[str] = os.getenv(
    "CONFLUENCE_TEST_URL",
    "https://microstrategy.atlassian.net/wiki/spaces/TECCLIENTSMOBILECTCiOSANA/pages/5517640238/BCDA-770+Add+Maximize+Button+for+Visualizations+in+Panel+Stacks",
    # Example: "https://company.atlassian.net/wiki/spaces/TEAM/pages/123456789/Test-Page"
)

# Space key for write operations
TEST_SPACE_KEY: Optional[str] = os.getenv("CONFLUENCE_TEST_SPACE_KEY", "CQT")

# Readonly mode - Skip write operations by default for safety
READONLY_MODE: bool = os.getenv("CONFLUENCE_TEST_READONLY", "1") == "1"


# ============================================================================
# Demo Functions
# ============================================================================


async def demo_get_page_by_id(service) -> None:
    """
    Test fetching a page by ID.
    """
    print("\n" + "=" * 60)
    print("TEST: Get Page by ID")
    print("=" * 60)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        print("  Example: export CONFLUENCE_TEST_PAGE_ID='123456789'")
        return

    print(f"Fetching page ID: {TEST_PAGE_ID}")

    try:
        page = await service.get_page_by_id_async(
            page_id=TEST_PAGE_ID,
            expand=["body.storage", "version", "space"],
            use_cache=False,  # Force fresh fetch for testing
        )

        if page:
            print(f"\n✓ Page fetched successfully!")
            print(f"  Title: {page.title}")
            print(f"  Space: {page.space_key} ({page.space_name})")
            print(f"  Version: {page.version_number}")
            print(f"  Status: {page.status}")
            print(f"  Type: {page.type}")
            content_preview = (
                (page.body_storage[:200] + "...")
                if page.body_storage and len(page.body_storage) > 200
                else page.body_storage
            )
            print(f"  Content (preview): {content_preview}")
        else:
            print(f"✗ Page not found: {TEST_PAGE_ID}")

    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")


async def demo_get_page_by_url(service) -> None:
    """
    Test fetching a page by URL.
    """
    print("\n" + "=" * 60)
    print("TEST: Get Page by URL")
    print("=" * 60)

    if not TEST_URL:
        print("⚠ Skipped: Set CONFLUENCE_TEST_URL environment variable")
        print(
            "  Example: export CONFLUENCE_TEST_URL='https://company.atlassian.net/wiki/spaces/TEAM/pages/123/Title'"
        )
        return

    print(f"Fetching URL: {TEST_URL}")

    try:
        page = await service.get_page_by_url_async(
            url=TEST_URL, expand=["body.storage", "version"]
        )

        if page:
            print(f"\n✓ Page fetched successfully!")
            print(f"  ID: {page.id}")
            print(f"  Title: {page.title}")
            print(f"  Space: {page.space_key}")
            print(f"  Version: {page.version_number}")
        else:
            print(f"✗ Page not found or invalid URL")

    except ValueError as e:
        print(f"✗ Invalid URL: {e}")
    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")


async def demo_extract_images(service) -> None:
    """
    Test extracting image attachments from a page.
    """
    print("\n" + "=" * 60)
    print("TEST: Extract Images from Page")
    print("=" * 60)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    print(f"Extracting images from page ID: {TEST_PAGE_ID}")

    try:
        images = await service.extract_images_from_page_async(
            page_id=TEST_PAGE_ID, limit=10
        )

        if images:
            print(f"\n✓ Found {len(images)} images:")
            for i, img in enumerate(images, 1):
                print(f"\n  Image {i}:")
                print(f"    Filename: {img.filename}")
                print(f"    URL: {img.source_url[:80]}..." if len(img.source_url) > 80 else f"    URL: {img.source_url}")
                print(f"    Content Type: {img.content_type}")
                print(f"    Alt Text: {img.alt_text}")
        else:
            print("\n  No images found on this page")

    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")


async def demo_batch_get_pages(service) -> None:
    """
    Test batch fetching multiple pages.
    """
    print("\n" + "=" * 60)
    print("TEST: Batch Get Pages")
    print("=" * 60)

    # Build test identifiers from available config
    page_identifiers = []
    if TEST_PAGE_ID:
        page_identifiers.append(TEST_PAGE_ID)
    if TEST_URL:
        page_identifiers.append(TEST_URL)

    if not page_identifiers:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID or CONFLUENCE_TEST_URL")
        return

    print(f"Batch fetching {len(page_identifiers)} pages")
    for identifier in page_identifiers:
        print(f"  - {identifier[:60]}..." if len(identifier) > 60 else f"  - {identifier}")

    try:
        pages = await service.batch_get_pages_async(
            page_identifiers=page_identifiers,
            expand=["body.storage", "version"],
            batch_size=10,
        )

        print(f"\n✓ Fetched {len(pages)} pages successfully:")
        for page in pages:
            print(f"  - ID: {page.id}, Title: '{page.title}', Version: {page.version_number}")

    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")


async def demo_cache_behavior(service) -> None:
    """
    Test cache hit/miss behavior.
    """
    print("\n" + "=" * 60)
    print("TEST: Cache Behavior")
    print("=" * 60)

    if not TEST_PAGE_ID:
        print("⚠ Skipped: Set CONFLUENCE_TEST_PAGE_ID environment variable")
        return

    print(f"Testing cache for page ID: {TEST_PAGE_ID}")

    try:
        # First fetch - should miss cache
        print("\n1. First fetch (cache miss expected):")
        service.cache_service.invalidate_page(TEST_PAGE_ID)  # Clear cache first
        page1 = await service.get_page_by_id_async(
            page_id=TEST_PAGE_ID, use_cache=True
        )
        if page1:
            print(f"   ✓ Fetched: {page1.title}")

        # Second fetch - should hit cache
        print("\n2. Second fetch (cache hit expected):")
        page2 = await service.get_page_by_id_async(
            page_id=TEST_PAGE_ID, use_cache=True
        )
        if page2:
            print(f"   ✓ Fetched from cache: {page2.title}")

        # Third fetch - bypass cache
        print("\n3. Third fetch (cache bypassed):")
        page3 = await service.get_page_by_id_async(
            page_id=TEST_PAGE_ID, use_cache=False
        )
        if page3:
            print(f"   ✓ Fetched fresh: {page3.title}")

    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")


async def demo_create_update_delete(service) -> None:
    """
    Test page create, update, and delete operations.
    WARNING: This creates real pages in Confluence!
    """
    print("\n" + "=" * 60)
    print("TEST: Create/Update/Delete Page")
    print("=" * 60)

    if READONLY_MODE:
        print("⚠ Skipped: READONLY mode enabled (set CONFLUENCE_TEST_READONLY=0 to enable)")
        return

    if not TEST_SPACE_KEY:
        print("⚠ Skipped: Set CONFLUENCE_TEST_SPACE_KEY environment variable")
        print("  Example: export CONFLUENCE_TEST_SPACE_KEY='TEAM'")
        return

    import time

    test_title = f"Debug Test Page - {int(time.time())}"
    test_content = "<p>This is a test page created by debug_playground_confluence_service.py</p>"
    created_page = None

    try:
        # Create
        print(f"\n1. Creating page '{test_title}' in space '{TEST_SPACE_KEY}'...")
        created_page = await service.create_page_async(
            space_key=TEST_SPACE_KEY,
            title=test_title,
            body=test_content,
        )

        if created_page:
            print(f"   ✓ Created: ID={created_page.id}, Version={created_page.version_number}")
        else:
            print("   ✗ Failed to create page")
            return

        # Update
        print(f"\n2. Updating page {created_page.id}...")
        updated_content = test_content + "<p>Updated content!</p>"
        updated_page = await service.update_page_async(
            page_id=created_page.id,
            body=updated_content,
        )

        if updated_page:
            print(f"   ✓ Updated: Version={updated_page.version_number}")
        else:
            print("   ✗ Failed to update page")

        # Delete
        print(f"\n3. Deleting page {created_page.id}...")
        result = await service.delete_page_async(page_id=created_page.id)

        if result:
            print(f"   ✓ Deleted successfully")
        else:
            print("   ✗ Failed to delete page")

    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")
        if created_page:
            print(f"\n   ⚠ Attempting cleanup: deleting page {created_page.id}...")
            try:
                await service.delete_page_async(page_id=created_page.id)
                print("   ✓ Cleanup successful")
            except Exception:
                print(f"   ✗ Cleanup failed - manual deletion may be required")


async def demo_usage_stats(service) -> None:
    """
    Display service usage statistics.
    """
    print("\n" + "=" * 60)
    print("Service Usage Statistics")
    print("=" * 60)

    stats = service.get_usage_stats()
    print(f"  Operations Count: {stats.get('operations_count', 'N/A')}")
    print(f"  Duration: {stats.get('duration_seconds', 0):.2f} seconds")
    print(f"  Ops/Second: {stats.get('operations_per_second', 0):.2f}")
    print(f"  Initialized: {stats.get('is_initialized', False)}")


def print_configuration() -> None:
    """
    Display current test configuration.
    """
    print("=" * 60)
    print("Confluence Service - Debug Playground")
    print("=" * 60)
    print("\nConfiguration:")
    print(f"  Test Page ID:   {TEST_PAGE_ID or '(not set)'}")
    print(f"  Test URL:       {TEST_URL[:50] + '...' if TEST_URL and len(TEST_URL) > 50 else TEST_URL or '(not set)'}")
    print(f"  Test Space Key: {TEST_SPACE_KEY or '(not set)'}")
    print(f"  Readonly Mode:  {READONLY_MODE}")
    print("\nTo configure tests, set environment variables:")
    print("  export CONFLUENCE_TEST_PAGE_ID='123456789'")
    print("  export CONFLUENCE_TEST_URL='https://company.atlassian.net/wiki/spaces/TEAM/pages/123'")
    print("  export CONFLUENCE_TEST_SPACE_KEY='TEAM'")
    print("  export CONFLUENCE_TEST_READONLY='0'  # Enable write operations")


async def main() -> None:
    """
    Main entry point for debug playground.
    """
    from qm_app.services.confluence_service.confluence_service import ConfluenceService

    print_configuration()

    # Initialize service
    print("\n" + "=" * 60)
    print("Initializing Confluence Service...")
    print("=" * 60)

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
        # await demo_get_page_by_id(service)
        await demo_get_page_by_url(service)
        # await demo_extract_images(service)
        # await demo_batch_get_pages(service)
        # await demo_cache_behavior(service)
        # await demo_create_update_delete(service)
        # await demo_usage_stats(service)

    finally:
        # Cleanup
        print("\n" + "=" * 60)
        print("Cleanup")
        print("=" * 60)
        service.close()
        print("✓ Service closed")

    print("\n" + "=" * 60)
    print("Debug Playground Complete!")
    print("=" * 60)


def interactive_mode() -> None:
    """
    Interactive mode for testing custom page IDs/URLs.
    (Uncomment in main() to enable)
    """
    from qm_app.services.confluence_service.confluence_service import ConfluenceService

    print("\n" + "=" * 60)
    print("Interactive Mode: Enter page IDs or URLs to fetch")
    print("Type 'quit' to exit, 'stats' for usage stats")
    print("=" * 60)

    service = ConfluenceService()

    async def fetch_page(identifier: str) -> None:
        """Fetch a single page by ID or URL."""
        # Detect if it's a URL or ID
        if identifier.startswith("http"):
            page = await service.get_page_by_url_async(identifier)
        else:
            page = await service.get_page_by_id_async(identifier)

        if page:
            print(f"\n✓ Page: {page.title}")
            print(f"  ID: {page.id}")
            print(f"  Space: {page.space_key}")
            print(f"  Version: {page.version_number}")
        else:
            print(f"\n✗ Page not found: {identifier}")

    while True:
        try:
            user_input = input("\n> ").strip()
            if user_input.lower() == "quit":
                break
            if user_input.lower() == "stats":
                pprint(service.get_usage_stats())
                continue
            if not user_input:
                continue

            asyncio.run(fetch_page(user_input))

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"✗ Error: {e}")

    service.close()
    print("\nGoodbye!")


if __name__ == "__main__":
    asyncio.run(main())

    # Uncomment below for interactive mode:
    # interactive_mode()
