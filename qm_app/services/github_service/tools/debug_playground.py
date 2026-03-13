"""
Debug Playground for GitHub Tools Migration.

This file provides a real-world verification script for the migrated
fetch_multiple_prs_tool. NO MOCKS - uses actual GitHub API.

Usage:
    python -m qm_app.services.github_service.tools.debug_playground

Replace the PR URLs below with actual PR URLs from your repositories.
"""

import asyncio

from qm_app.services.github_service.tools import (
    fetch_multiple_prs,
    BatchPRResult,
)


async def test_single_pr() -> None:
    """Test fetching a single PR."""
    print("\n" + "=" * 60)
    print("TEST: Single PR Fetch")
    print("=" * 60)

    # Replace with an actual PR URL from your repository
    pr_urls = [
        "https://github.com/mstr-kiai/mojojs/pull/8314",
        "https://github.com/mstr-kiai/quality-tool-suite/pull/153"
    ]

    result: BatchPRResult = await fetch_multiple_prs(pr_urls=pr_urls)

    print(f"Success: {result.success}")
    print(f"Total Requested: {result.total_requested}")
    print(f"Successful Count: {result.successful_count}")
    print(f"Failed Count: {result.failed_count}")
    print(f"Excluded Count: {result.excluded_count}")

    if result.items:
        for item in result.items:
            print(f"\n--- PR: {item.pr_url} ---")
            print(f"  Title: {item.title}")
            print(f"  State: {item.state}")
            print(f"  Additions: {item.additions}")
            print(f"  Deletions: {item.deletions}")
            print(f"  Changed Files: {item.changed_files}")
            print(f"  Success: {item.success}")
            if item.error_message:
                print(f"  Error: {item.error_message}")


async def test_empty_list() -> None:
    """Test with empty PR list."""
    print("\n" + "=" * 60)
    print("TEST: Empty PR List")
    print("=" * 60)

    result: BatchPRResult = await fetch_multiple_prs(pr_urls=[])

    print(f"Success: {result.success}")
    print(f"Total Requested: {result.total_requested}")
    print(f"Items Count: {len(result.items)}")
    assert result.success is True
    assert result.total_requested == 0
    print("✓ Empty list test passed!")


async def test_import_paths() -> None:
    """Verify both import paths work."""
    print("\n" + "=" * 60)
    print("TEST: Import Paths Verification")
    print("=" * 60)

    # Test new import path
    from qm_app.services.github_service.tools import (
        fetch_multiple_prs_tool as new_tool,
        GitHubPRItem as NewItem,
        BatchPRResult as NewResult,
    )
    print("✓ New import path (github_service/tools) works!")

    # Test backward compatibility import path
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        fetch_multiple_prs_tool as old_tool,
        GitHubPRItem as OldItem,
        BatchPRResult as OldResult,
    )
    print("✓ Backward compatibility import path (standard_tools) works!")

    # Verify they're the same (re-exported)
    assert new_tool is old_tool, "Tools should be the same object"
    assert NewItem is OldItem, "GitHubPRItem should be the same class"
    assert NewResult is OldResult, "BatchPRResult should be the same class"
    print("✓ Both paths point to the same objects!")


async def main() -> None:
    """Run all tests."""
    print("GitHub Tools Migration - Debug Playground")
    print("=" * 60)

    # await test_import_paths()
    # await test_empty_list()

    # Uncomment the following line to test with a real PR
    await test_single_pr()

    print("\n" + "=" * 60)
    print("All tests completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
