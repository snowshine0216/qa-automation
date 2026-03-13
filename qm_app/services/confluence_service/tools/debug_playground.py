"""
Debug Playground for Confluence Content Tools.

Use this script to manually test and verify the Confluence content tools
with real Confluence pages. This is for development and debugging purposes.

Usage:
    1. Set CONFLUENCE_URL and CONFLUENCE_TOKEN environment variables
    2. Activate venv: source .venv/bin/activate
    3. Run: python -m qm_app.services.confluence_service.tools.debug_playground

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Section 9
"""

import asyncio
from datetime import datetime


from qm_app.services.confluence_service.tools.fetch_content_tool import (
    fetch_confluence_content,
    fetch_confluence_contents_batch,
    ConfluenceContentResult,
)


async def test_single_page_fetch() -> None:
    """Test fetching a single Confluence page."""
    print(f"\n{'=' * 60}")
    print("TEST: Single Page Fetch")
    print(f"{'=' * 60}")

    # REPLACE with actual Confluence Page URLs or IDs
    page_identifiers = [
        "https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation",
        # "123456789",
    ]

    # Get the underlying function if wrapped
    func = fetch_confluence_content
    if hasattr(func, "__wrapped__"):
        func = func.__wrapped__

    for identifier in page_identifiers:
        if "your-domain" in identifier:
            print(f"Skipping placeholder: {identifier}")
            continue

        print(f"\nFetching: {identifier}")
        start_time = datetime.now()

        result: ConfluenceContentResult = await func(identifier)

        elapsed = (datetime.now() - start_time).total_seconds()

        print("\nResult:")
        print(f"  - Success: {result.success}")
        print(f"  - Page ID: {result.page_id}")
        print(f"  - Page Title: {result.page_title}")
        print(f"  - Space Key: {result.space_key}")
        print(f"  - Is Chunked: {result.is_chunked}")
        print(f"  - Total Tokens: {result.total_tokens}")
        print(f"  - Char Count: {result.char_count}")
        print(f"  - Table Count: {result.table_count}")
        print(f"  - URL Count: {result.url_count}")
        print(f"  - Elapsed Time: {elapsed:.2f}s")

        if not result.success:
            print(f"\n  Error: {result.error_message}")
        else:
            print("\n  Plain Text Preview (first 500 chars):")
            print(f"  {result.plain_text[:500] if result.plain_text else '(empty)'}")

            if result.tables:
                print(f"\n  Tables ({len(result.tables)}):")
                for i, table in enumerate(result.tables[:3]):
                    print(f"    Table {i + 1}: {table.row_count} rows, headers: {table.headers}")

            if result.is_chunked:
                print(f"\n  Chunks: {len(result.chunks)}")
                for chunk in result.chunks[:3]:
                    print(f"    Chunk {chunk.chunk_index}/{chunk.total_chunks}: {chunk.token_count} tokens")


async def test_batch_fetch() -> None:
    """Test batch fetching multiple Confluence pages."""
    print(f"\n{'=' * 60}")
    print("TEST: Batch Page Fetch")
    print(f"{'=' * 60}")

    # REPLACE with actual Confluence Page URLs or IDs
    page_identifiers = [
        "https://microstrategy.atlassian.net/wiki/spaces/TPAC/pages/5578359311/BCIN-6637+Enhance+the+multi-form+attribute+support+in+modern+grid.",
        "https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation",
    ]

    valid_identifiers = [p for p in page_identifiers if "your-domain" not in p]

    if not valid_identifiers:
        print("No valid page identifiers provided for batch test.")
        return

    # Get the underlying function if wrapped
    func = fetch_confluence_contents_batch
    if hasattr(func, "__wrapped__"):
        func = func.__wrapped__

    print(f"Fetching {len(valid_identifiers)} pages...")
    start_time = datetime.now()

    result = await func(valid_identifiers)

    elapsed = (datetime.now() - start_time).total_seconds()

    print("\nBatch Result:")
    print(f"  - Success: {result.success}")
    print(f"  - Total Requested: {result.total_requested}")
    print(f"  - Successful: {result.successful}")
    print(f"  - Failed: {result.failed}")
    print(f"  - Total Tokens: {result.total_tokens}")
    print(f"  - Elapsed Time: {elapsed:.2f}s")

    if result.error_message:
        print(f"  - Error: {result.error_message}")

    print("\nIndividual Results:")
    for res in result.results:
        status = "✓" if res.success else "✗"
        print(
            f"  {status} {res.page_id}: {res.page_title or 'N/A'} "
            f"({res.total_tokens} tokens)"
        )
        if not res.success:
            print(f"      Error: {res.error_message}")


async def main() -> None:
    """Run tests."""
    print("Confluence Content Tools - Debug Playground")
    print("=" * 60)

    # Uncomment the tests you want to run

    await test_single_page_fetch()
    # await test_batch_fetch()

    print(f"\n{'=' * 60}")
    print("All tests completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
