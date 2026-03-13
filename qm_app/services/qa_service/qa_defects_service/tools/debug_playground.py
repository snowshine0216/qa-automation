"""
Debug Playground for QA Defects Service - Standard Tools

This script provides real-world verification of the Phase 2 tools.
Run this with actual Jira/GitHub credentials to test the tools end-to-end.

Usage:
    source .venv/bin/activate
    python qm_app/services/qa_service/qa_defects_service/tools/debug_playground.py

Note: Requires valid Jira and GitHub credentials configured in the environment.
"""

import asyncio
import json
from typing import Optional

TO_EXTRACT_ISSUES = ['BCIN-6931', 'BCIN-6925', 'BCIN-6923', 'BCIN-6920', 'BCIN-6919', 'BCIN-6918', 'BCIN-6914', 'BCIN-6913', 'BCIN-6912', 'BCIN-6909', 'BCIN-6890', 'BCVE-6363', 'BCVE-6349', 'BCIN-6670', 'BCIN-6646', 'BCIN-6627',
                     'BCIN-6611', 'BCIN-6577', 'BCIN-6572', 'BCIN-6571', 'BCIN-6561', 'BCIN-6557', 'BCIN-6250', 'BCIN-6011', 'BCIN-5966', 'BCIN-5766', 'BCIN-5284', 'BCIN-3743', 'BCIN-5685', 'BCIN-3840', 'BCIN-5272']

ALL_RRS = ['https://github.com/mstr-kiai/quality-tool-suite/pull/153']


async def test_extract_issue_key():
    """Test extract_issue_key_from_jira_url_tool with various URL formats."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        extract_issue_key_from_jira_url_tool,
    )

    print("\n" + "=" * 60)
    print("Testing: extract_issue_key_from_jira_url_tool")
    print("=" * 60)

    test_urls = [
        "https://strategyagile.atlassian.net/browse/BCDA-7997",
        "https://jira.example.com/issues/PROJ-123",
        "https://jira.example.com/board?selectedIssue=TEST-456",
        "https://jira.example.com/dashboard",  # Should fail
        "not-a-url",  # Should fail
    ]

    for url in test_urls:
        result = await extract_issue_key_from_jira_url_tool.on_invoke_tool(
            ctx=None, input=json.dumps({"url": url})
        )
        status = "✓" if result.success else "✗"
        print(f"  {status} {url}")
        if result.success:
            print(f"      → Issue Key: {result.issue_key}")
        else:
            print(f"      → Error: {result.error_message}")


async def test_jql_search(jql: Optional[str] = None):
    """Test fetch_issue_keys_by_jql_tool with a JQL query."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        fetch_issue_keys_by_jql_tool,
    )

    print("\n" + "=" * 60)
    print("Testing: fetch_issue_keys_by_jql_tool")
    print("=" * 60)

    if jql is None:
        jql = 'issuetype = Defect AND parent = "BCIN-6634" ORDER BY created DESC'

    print(f"  JQL: {jql}")
    print("  Fetching...")

    result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
        ctx=None, input=json.dumps({"jql": jql})
    )

    if result.success:
        print(f"  ✓ Found {result.total} issues (showing first {len(result.issue_keys)})")
        for key in result.issue_keys:
            print(f"      - {key}")
        if result.truncated:
            print(f"      ... (truncated, total: {result.total})")
    else:
        print(f"  ✗ Error: {result.error_message}")


async def test_batch_extract(issue_keys: Optional[list] = None):
    """Test batch_extract_jira_content_tool with issue keys."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        batch_extract_jira_content_tool,
    )

    print("\n" + "=" * 60)
    print("Testing: batch_extract_jira_content_tool")
    print("=" * 60)

    if issue_keys is None:
        # Use a sample issue key (adjust for your environment)
        issue_keys = ["BCDA-7997"]

    print(f"  Issue Keys: {issue_keys}")
    print("  Extracting...")

    result = await batch_extract_jira_content_tool.on_invoke_tool(
        ctx=None, input=json.dumps({"issue_keys": issue_keys})
    )

    if result.success:
        print(f"  ✓ Extracted {result.successful_count}/{result.total_requested} issues")
        for item in result.items:
            status = "✓" if item.success else "✗"
            print(f"      {status} {item.issue_key}: {item.summary[:50]}...")
            if item.pr_urls:
                print(f"          PRs: {item.pr_urls}")
        if result.all_pr_urls:
            print(f"  All PR URLs found: {result.all_pr_urls}")
    else:
        print(f"  ✗ Error: {result.error_message}")


async def test_fetch_prs(pr_urls: Optional[list] = None):
    """Test fetch_multiple_prs_tool with PR URLs.

    Enhanced to display:
    - File change summaries (from FileChangeData.to_llm_summary())
    - Commit summaries (from CommitActivityData.get_llm_summary())
    - Author exclusion status
    """
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        fetch_multiple_prs_tool,
    )

    print("\n" + "=" * 60)
    print("Testing: fetch_multiple_prs_tool (Enhanced)")
    print("=" * 60)

    if pr_urls is None:
        print("  No PR URLs provided. Skipping test.")
        return

    print(f"  PR URLs: {len(pr_urls)} URLs provided")
    print("  Fetching with FileChangesFetchConfig...")

    result = await fetch_multiple_prs_tool.on_invoke_tool(
        ctx=None, input=json.dumps({"pr_urls": pr_urls})
    )

    if result.success:
        print(f"  ✓ Fetched {result.successful_count}/{result.total_requested} PRs")
        for item in result.items:
            status = "✓" if item.success else "✗"
            print(f"\n      {status} {item.pr_url}")
            if item.success:
                print(f"          Title: {item.title}")
                print(f"          State: {item.state} | Merged: {item.merged}")
                print(f"          Changes: +{item.additions}/-{item.deletions} ({item.changed_files} files)")
                print(f"          Excluded: {item.excluded}")

                # Display file change summaries
                if item.changed_files_details:
                    print(f"          File Changes ({len(item.changed_files_details)}):")
                    for fc in item.changed_files_details[:3]:  # Show first 3
                        print(f"            {fc.split(chr(10))[0]}")  # First line only
                    if len(item.changed_files_details) > 3:
                        print(f"            ... and {len(item.changed_files_details) - 3} more")

                # Display commit summaries
                if item.commits_summary:
                    print(f"          Commits ({len(item.commits_summary)}):")
                    for cs in item.commits_summary[:3]:  # Show first 3
                        print(f"            {cs.split(chr(10))[0]}")  # First line only
                    if len(item.commits_summary) > 3:
                        print(f"            ... and {len(item.commits_summary) - 3} more")
            else:
                print(f"          Error: {item.error_message}")
    else:
        print(f"  ✗ Error: {result.error_message}")


async def run_full_pipeline():
    """Run a full pipeline test: JQL → Extract → PRs."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        fetch_issue_keys_by_jql_tool,
        batch_extract_jira_content_tool,
        fetch_multiple_prs_tool,
    )

    print("\n" + "=" * 60)
    print("Full Pipeline Test")
    print("=" * 60)

    # Step 1: Search for issues
    jql = 'project = BCDA AND issuetype = Defect ORDER BY created DESC'
    print(f"\n1. Searching: {jql}")

    search_result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
        ctx=None, input=json.dumps({"jql": jql, "max_results": 3})
    )

    if not search_result.success:
        print(f"   ✗ Search failed: {search_result.error_message}")
        return

    print(f"   ✓ Found {len(search_result.issue_keys)} issues")
    if not search_result.issue_keys:
        print("   No issues to process")
        return

    # Step 2: Extract content
    print(f"\n2. Extracting content for: {search_result.issue_keys}")

    extract_result = await batch_extract_jira_content_tool.on_invoke_tool(
        ctx=None, input=json.dumps({"issue_keys": search_result.issue_keys})
    )

    if not extract_result.success:
        print(f"   ✗ Extraction failed: {extract_result.error_message}")
        return

    print(f"   ✓ Extracted {extract_result.successful_count} issues")
    for item in extract_result.items:
        print(f"      - {item.issue_key}: {item.summary[:40]}...")

    # Step 3: Fetch PRs if any
    if extract_result.all_pr_urls:
        print(f"\n3. Fetching PRs: {extract_result.all_pr_urls}")

        pr_result = await fetch_multiple_prs_tool.on_invoke_tool(
            ctx=None, input=json.dumps({"pr_urls": extract_result.all_pr_urls})
        )

        if pr_result.success:
            print(f"   ✓ Fetched {pr_result.successful_count} PRs")
            for pr in pr_result.items:
                if pr.success:
                    print(f"      - {pr.title}: +{pr.additions}/-{pr.deletions}")
        else:
            print(f"   ✗ PR fetch failed: {pr_result.error_message}")
    else:
        print("\n3. No PRs found in issues")

    print("\n✓ Pipeline complete!")


async def main():
    """Main entry point for the debug playground."""
    print("=" * 60)
    print("QA Defects Service - Standard Tools Debug Playground")
    print("=" * 60)

    # Test 1: URL extraction (no external calls)
    # await test_extract_issue_key()

    # Test 2: JQL search (requires Jira credentials)
    # Uncomment to test with real Jira:
    # await test_jql_search()

    # Test 3: Batch extraction (requires Jira credentials)
    # Uncomment to test with real Jira:
    # await test_batch_extract(TO_EXTRACT_ISSUES)

    # Test 4: PR fetching (requires GitHub credentials)
    # Uncomment to test with real GitHub:
    await test_fetch_prs(ALL_RRS)

    # Test 5: Full pipeline (requires both)
    # Uncomment to test full pipeline:
    # await run_full_pipeline()

    # Test 6: Unified Context (requires both)
    # Uncomment to test unified context tool:
    # await test_unified_context_fetch(TO_EXTRACT_ISSUES[:10])  # Test first 10


async def test_unified_context_fetch(issue_keys: Optional[list] = None):
    """Test fetch_defect_context_tool with issue keys (UNIFIED)."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        fetch_defect_context_tool,
    )

    print("\n" + "=" * 60)
    print("Testing: fetch_defect_context_tool (Unified)")
    print("=" * 60)

    if issue_keys is None:
        issue_keys = ["BCDA-7997"]

    print(f"  Issue Keys: {issue_keys}")
    print("  Fetching Unified Context...")

    result = await fetch_defect_context_tool.on_invoke_tool(
        ctx=None, input=json.dumps({"issue_keys": issue_keys})
    )

    if result.success:
        print(f"  ✓ Fetched {result.successful_count}/{result.total_requested} contexts")
        print(f"    Total PR Associations: {result.total_pr_associations}")
        print(f"    Avg PRs/Issue: {result.avg_prs_per_issue}")

        for item in result.items:
            status = "✓" if item.success else "✗"
            print(f"\n      {status} {item.issue.issue_key}: {item.issue.summary[:50]}...")

            if item.success:
                print(f"          PR Count: {item.pr_count}")
                if item.has_prs:
                    print("          Related PRs:")
                    for pr in item.related_prs:
                        print(f"            - [{pr.state}] {pr.title} ({pr.pr_url})")
                        if pr.excluded:
                            print("              (EXCLUDED AUTHOR)")

                if item.has_failed_prs:
                    print(f"          Failed PR URLs: {item.failed_pr_urls}")
            else:
                print(f"          Error: {item.error_message}")
    else:
        print(f"  ✗ Error: {result.error_message}")

    print("\n" + "=" * 60)
    print("Debug playground complete!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
