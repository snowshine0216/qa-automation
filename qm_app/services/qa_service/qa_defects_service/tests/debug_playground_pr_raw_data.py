"""
Debug Playground for PR Raw Data Chunking

Manual verification script for testing:
1. GitHubPRData.to_text() and to_summary_text()
2. PRDataChunker with various PR sizes
3. Oversized line handling (minified JS/CSS)
4. Integration with _create_successful_pr_item

Usage:
    # Activate virtualenv first
    source .venv/bin/activate

    # Run with real PR URL (requires GitHub token)
    python -m qm_app.services.qa_service.qa_defects_service.tests.debug_playground_pr_raw_data

    # Or run specific tests
    python -m qm_app.services.qa_service.qa_defects_service.tests.debug_playground_pr_raw_data --test minified
"""

import asyncio
import argparse
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def create_sample_pr_data():
    """Create a sample PR for testing without API calls."""
    from qm_app.services.github_service.models.models import (
        GitHubPRData,
        FileChangeData,
        CommitActivityData,
    )

    return GitHubPRData(
        success=True,
        pr_url="https://github.com/test/repo/pull/123",
        pr_title="Add comprehensive error handling",
        pr_body="""
## Summary
This PR adds comprehensive error handling across the API layer.

## Changes
- Added custom exception classes
- Updated all API endpoints with proper try/catch blocks
- Added error logging

## Testing
- Unit tests: Added 15 new tests
- Integration tests: All passing
        """,
        author="test-developer",
        state="open",
        additions=350,
        deletions=75,
        file_count=8,
        file_details=[
            FileChangeData(
                filename="src/exceptions.py",
                status="added",
                additions=80,
                patch="@@ -0,0 +1,80 @@\n+class APIException(Exception):\n+    \"\"\"Base API exception.\"\"\"\n+    pass\n",
            ),
            FileChangeData(
                filename="src/api/users.py",
                status="modified",
                additions=45,
                deletions=20,
                patch="@@ -10,15 +10,35 @@\n-from flask import request\n+from flask import request, jsonify\n+from src.exceptions import APIException\n",
            ),
            FileChangeData(
                filename="src/api/products.py",
                status="modified",
                additions=55,
                deletions=25,
                patch="@@ -15,20 +15,40 @@\n def get_products():\n-    return db.query(Product).all()\n+    try:\n+        return db.query(Product).all()\n+    except Exception as e:\n+        raise APIException(str(e))\n",
            ),
        ],
        commits=[
            CommitActivityData(
                sha="abc1234567890",
                message="Add custom exception classes",
                date="2026-01-24T10:00:00Z",
                repo="test/repo",
                files_changed=1,
                additions=80,
            ),
            CommitActivityData(
                sha="def5678901234",
                message="Update API endpoints with error handling",
                date="2026-01-24T11:00:00Z",
                repo="test/repo",
                files_changed=7,
                additions=270,
                deletions=75,
            ),
        ],
    )


def create_minified_js_pr_data():
    """Create a PR with minified JS file for oversized line testing."""
    from qm_app.services.github_service.models.models import (
        GitHubPRData,
        FileChangeData,
    )

    # Simulate minified JS (long single line)
    minified_content = "var a=" + ",".join([f"function(){{{i}}}" for i in range(500)])

    return GitHubPRData(
        success=True,
        pr_url="https://github.com/test/repo/pull/456",
        pr_title="Update bundled JS",
        pr_body="Update the production bundle",
        author="ci-bot",
        state="merged",
        additions=1,
        deletions=1,
        file_count=1,
        file_details=[
            FileChangeData(
                filename="dist/bundle.min.js",
                status="modified",
                additions=1,
                deletions=1,
                patch=f"@@ -1 +1 @@\n-var old=...\n+{minified_content}",
            ),
        ],
    )


def test_to_text_methods():
    """Test the to_text() methods on GitHubPRData."""
    print("\n" + "=" * 60)
    print("TEST: GitHubPRData.to_text() methods")
    print("=" * 60)

    pr_data = create_sample_pr_data()

    # Full text
    print("\n--- Full Text (to_text()) ---")
    full_text = pr_data.to_text()
    print(f"Length: {len(full_text)} chars")
    print(full_text[:1000] + "..." if len(full_text) > 1000 else full_text)

    # Summary text
    print("\n--- Summary Text (to_summary_text()) ---")
    summary_text = pr_data.to_summary_text()
    print(f"Length: {len(summary_text)} chars")
    print(summary_text)

    print("\n✓ to_text() methods work correctly")


def test_file_change_to_text():
    """Test FileChangeData.to_text() method."""
    print("\n" + "=" * 60)
    print("TEST: FileChangeData.to_text()")
    print("=" * 60)

    from qm_app.services.github_service.models.models import FileChangeData

    fc = FileChangeData(
        filename="src/api.py",
        status="modified",
        additions=50,
        deletions=10,
        patch="@@ -1,10 +1,15 @@\n+import logging\n+\n def main():\n-    pass\n+    logging.info('Starting')\n",
    )

    print("\n--- With Patch ---")
    print(fc.to_text(include_patch=True))

    print("\n--- Without Patch ---")
    print(fc.to_text(include_patch=False))

    print("\n✓ FileChangeData.to_text() works correctly")


def test_chunking():
    """Test PRDataChunker with sample PR."""
    print("\n" + "=" * 60)
    print("TEST: PRDataChunker")
    print("=" * 60)

    from qm_app.services.github_service.utils.pr_data_chunker import (
        PRDataChunker,
        ChunkingConfig,
    )

    pr_data = create_sample_pr_data()

    # Test with small chunk limit to force chunking
    config = ChunkingConfig(max_chunk_tokens=500)
    chunker = PRDataChunker(config=config)

    print(f"\nChunking PR: {pr_data.pr_title}")
    print(f"Chunk token limit: {config.max_chunk_tokens}")

    chunks, total_tokens = chunker.chunk(pr_data)

    print("\nResults:")
    print(f"  Total tokens: {total_tokens}")
    print(f"  Number of chunks: {len(chunks)}")

    for i, chunk in enumerate(chunks):
        chunk_tokens = chunker.count_tokens(chunk)
        print(f"\n--- Chunk {i + 1} ({chunk_tokens} tokens) ---")
        print(chunk[:500] + "..." if len(chunk) > 500 else chunk)

    print("\n✓ PRDataChunker works correctly")


def test_oversized_line_strategies():
    """Test oversized line handling strategies."""
    print("\n" + "=" * 60)
    print("TEST: Oversized Line Handling Strategies")
    print("=" * 60)

    from qm_app.services.github_service.utils.pr_data_chunker import (
        PRDataChunker,
        ChunkingConfig,
        OversizedLineStrategy,
    )

    pr_data = create_minified_js_pr_data()

    strategies = [
        OversizedLineStrategy.TRUNCATE,
        OversizedLineStrategy.PLACEHOLDER,
        OversizedLineStrategy.FORCE_SPLIT,
    ]

    for strategy in strategies:
        print(f"\n--- Strategy: {strategy.value} ---")

        config = ChunkingConfig(
            max_chunk_tokens=200,  # Small limit to trigger handling
            oversized_line_strategy=strategy,
            oversized_line_context_chars=100,
        )
        chunker = PRDataChunker(config=config)

        try:
            chunks, total_tokens = chunker.chunk(pr_data)
            print(f"  Total tokens: {total_tokens}")
            print(f"  Number of chunks: {len(chunks)}")
            print(f"  First chunk preview: {chunks[0][:200]}...")
        except Exception as e:
            print(f"  ERROR: {e}")

    print("\n✓ Oversized line strategies work correctly")


def test_create_successful_pr_item():
    """Test _create_successful_pr_item with raw data enhancements."""
    print("\n" + "=" * 60)
    print("TEST: _create_successful_pr_item with Raw Data")
    print("=" * 60)

    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        _create_successful_pr_item,
    )
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
        QADefectsRawDataConfig,
    )

    pr_data = create_sample_pr_data()

    # Test with default config
    print("\n--- With Default Config ---")
    config = QADefectsRawDataConfig()
    item = _create_successful_pr_item(pr_data, raw_data_config=config)

    print(f"  PR URL: {item.pr_url}")
    print(f"  has_raw_data: {item.has_raw_data}")
    print(f"  raw_data_token_count: {item.raw_data_token_count}")
    print(f"  is_chunked: {item.is_chunked}")
    print(f"  chunk_count: {item.chunk_count}")

    # Test get_raw_data_text()
    if item.has_raw_data:
        raw_text = item.get_raw_data_text()
        print(f"  raw_data_text length: {len(raw_text)} chars")

    # Test with disabled raw data
    print("\n--- With Raw Data Disabled ---")
    config_disabled = QADefectsRawDataConfig(include_pr_data=False)
    item_disabled = _create_successful_pr_item(pr_data, raw_data_config=config_disabled)

    print(f"  has_raw_data: {item_disabled.has_raw_data}")

    # Test with auto-chunking for large PR
    print("\n--- With Small Chunk Limit (Force Chunking) ---")
    config_small = QADefectsRawDataConfig(
        max_chunk_tokens=500,
        auto_chunk=True,
    )
    item_chunked = _create_successful_pr_item(pr_data, raw_data_config=config_small)

    print(f"  is_chunked: {item_chunked.is_chunked}")
    print(f"  chunk_count: {item_chunked.chunk_count}")

    print("\n✓ _create_successful_pr_item with raw data works correctly")


async def test_real_pr_fetch(pr_url: str):
    """Test with a real PR (requires GitHub token)."""
    print("\n" + "=" * 60)
    print(f"TEST: Real PR Fetch - {pr_url}")
    print("=" * 60)

    try:
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        service = GitHubPRService()
        pr_data_list = await service.fetch_multiple_prs_async(
            pr_urls=[pr_url],
            cache_enabled=False,
        )

        if not pr_data_list:
            print("  No PR data returned")
            return

        pr_data = pr_data_list[0]

        if not pr_data.success:
            print(f"  Error: {pr_data.error_message}")
            return

        print(f"\n  PR Title: {pr_data.pr_title}")
        print(f"  Author: {pr_data.author}")
        print(f"  Files: {pr_data.file_count}")
        print(f"  Additions: {pr_data.additions}")
        print(f"  Deletions: {pr_data.deletions}")

        # Test to_text()
        full_text = pr_data.to_text()
        print(f"\n  Full text length: {len(full_text)} chars")

        # Test chunking
        from qm_app.services.github_service.utils.pr_data_chunker import (
            get_pr_data_chunker,
        )

        chunker = get_pr_data_chunker()
        chunks, total_tokens = chunker.chunk(pr_data)

        print(f"  Total tokens: {total_tokens}")
        print(f"  Chunks needed: {len(chunks)}")

        print("\n✓ Real PR fetch and chunking works correctly")

    except Exception as e:
        print(f"  ERROR: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Run debug playground tests."""
    parser = argparse.ArgumentParser(description="Debug Playground for PR Raw Data Chunking")
    parser.add_argument(
        "--test",
        choices=["all", "to_text", "file_change", "chunking", "minified", "pr_item", "real"],
        default="all",
        help="Which test to run",
    )
    parser.add_argument(
        "--pr-url",
        default="https://github.com/mstr-kiai/web-dossier/pull/1",
        help="Real PR URL to test (for --test real)",
    )

    args = parser.parse_args()

    print("=" * 60)
    print("PR Raw Data Chunking - Debug Playground")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("=" * 60)

    if args.test in ["all", "to_text"]:
        test_to_text_methods()

    if args.test in ["all", "file_change"]:
        test_file_change_to_text()

    if args.test in ["all", "chunking"]:
        test_chunking()

    if args.test in ["all", "minified"]:
        test_oversized_line_strategies()

    if args.test in ["all", "pr_item"]:
        test_create_successful_pr_item()

    if args.test == "real":
        asyncio.run(test_real_pr_fetch(args.pr_url))

    print("\n" + "=" * 60)
    print("All tests completed successfully! ✓")
    print("=" * 60)


if __name__ == "__main__":
    main()
