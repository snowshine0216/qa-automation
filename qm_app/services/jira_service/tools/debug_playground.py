"""
Debug Playground for Jira Tools.

This file provides a sandbox environment for manually debugging and testing
the Jira tools with REAL Jira data. Use this file to:
1. Set breakpoints and step through tool execution in the IDE debugger
2. Test tools with actual Jira API calls against your Jira instance
3. Verify behavior for both happy paths and edge cases with real data

Per AGENTS.md Section 3: "The 'Sandbox' Requirement"
- Contains a main function that can be run with "Debug" in the IDE
- Uses real Jira API calls - no mocks
- Covers happy path and corner cases

Prerequisites:
    - Jira credentials configured in environment (.env or environment variables)
    - Valid Jira project and issue keys accessible with your credentials

Usage:
    1. Update the REAL_JIRA_* placeholders below with your actual Jira data
    2. Set breakpoints in the tool files or this file
    3. Run this file with debugger (F5 or "Debug Python File")
    4. Step through the code to inspect variables and flow

Author: Quality Tools Team
Created: 2026-01-24
"""

import asyncio


from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql,
    batch_extract_jira_content,
    extract_issue_key_from_jira_url,
)


# =============================================================================
# REAL JIRA PLACEHOLDERS - UPDATE WITH YOUR ACTUAL DATA
# =============================================================================

# Example: "https://your-company.atlassian.net/browse/PROJ-123"
REAL_JIRA_ISSUE_URL = "https://strategyagile.atlassian.net/browse/BCIN-6637"

# Example: "PROJ-123"
REAL_ISSUE_KEY_1 = "BCIN-6587"
REAL_ISSUE_KEY_2 = "BCIN-6700"

# Example: "project = PROJ AND status = 'In Progress'"
REAL_JQL_QUERY = "project = BCIN AND parent = \"BCIN-6637\""

# Example: "project = PROJ AND assignee = currentUser() ORDER BY created DESC"
REAL_JQL_WITH_ORDER = "reporter = currentUser() ORDER BY created DESC"


# =============================================================================
# TEST SCENARIOS - REAL API CALLS
# =============================================================================


async def scenario_jql_search_real():
    """
    Scenario 1: JQL Search - Real API Call

    Tests the real JQL search flow against your Jira instance.
    Update REAL_JQL_QUERY before running.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 1: JQL Search - Real API Call")
    print("=" * 70)
    print(f"\nUsing JQL: {REAL_JQL_QUERY}")

    result = await fetch_issue_keys_by_jql(
        jql=REAL_JQL_QUERY,
        max_results=10  # Limit for testing
    )

    print(f"\nSuccess: {result.success}")
    if result.success:
        print(f"Issue Keys Found: {result.issue_keys}")
        print(f"Total Matching: {result.total}")
        print(f"Truncated: {result.truncated}")
        print(f"JQL Used: {result.jql_query}")
    else:
        print(f"Error: {result.error_message}")

    return result


async def scenario_jql_search_with_max_results():
    """
    Scenario 2: JQL Search - With Max Results Limit

    Tests that max_results parameter correctly limits results.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 2: JQL Search - With Max Results Limit")
    print("=" * 70)
    print(f"\nUsing JQL: {REAL_JQL_WITH_ORDER}")
    print("Limiting to 3 results")

    result = await fetch_issue_keys_by_jql(
        jql=REAL_JQL_WITH_ORDER,
        max_results=3
    )

    print(f"\nSuccess: {result.success}")
    if result.success:
        print(f"Issue Keys (max 3): {result.issue_keys}")
        print(f"Total Matching: {result.total}")
        print(f"Truncated: {result.truncated}")
    else:
        print(f"Error: {result.error_message}")

    return result


async def scenario_jql_error_too_long():
    """
    Scenario 3: JQL Search - Query Too Long (Validation Error)

    Tests error handling when JQL query exceeds max length (2000 chars).
    This scenario uses a programmatically generated long JQL - no API call made.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 3: JQL Search - Query Too Long")
    print("=" * 70)

    # Create a JQL that's too long (>2000 chars)
    long_jql = "project = TEST AND " + " OR ".join([f"key = TEST-{i}" for i in range(200)])

    print(f"\nJQL Length: {len(long_jql)} chars (max allowed: 2000)")

    result = await fetch_issue_keys_by_jql(jql=long_jql)

    print(f"\nSuccess: {result.success}")
    print(f"Error: {result.error_message}")

    assert result.success is False, "Expected failure for too-long JQL"
    assert "too long" in result.error_message, "Expected 'too long' in error message"
    print("✅ Validation correctly rejected too-long JQL")

    return result


async def scenario_content_extract_real():
    """
    Scenario 4: Content Extraction - Real API Call

    Tests extraction of content from real Jira issues.
    Update REAL_ISSUE_KEY_1 and REAL_ISSUE_KEY_2 before running.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 4: Content Extraction - Real API Call")
    print("=" * 70)

    issue_keys = [REAL_ISSUE_KEY_1, REAL_ISSUE_KEY_2]
    print(f"\nExtracting content for: {issue_keys}")

    result = await batch_extract_jira_content(issue_keys=issue_keys)

    print(f"\nSuccess: {result.success}")
    print(f"Total Requested: {result.total_requested}")
    print(f"Successful: {result.successful_count}")
    print(f"Failed: {result.failed_count}")

    if result.items:
        print("\nExtracted Issues:")
        for item in result.items:
            print(f"\n  📌 {item.issue_key}:")
            print(f"     Summary: {item.summary[:80]}..." if len(item.summary) > 80 else f"     Summary: {item.summary}")
            print(f"     Status: {item.status}")
            print(f"     Priority: {item.priority}")
            print(f"     Issue Type: {item.issue_type}")
            print(f"     Assignee: {item.assignee}")
            print(f"     Reporter: {item.reporter}")
            print(f"     Labels: {item.labels}")
            print(f"     Components: {item.components}")
            print(f"     PR URLs: {item.pr_urls}")
            print(f"     Link: {item.issue_link}")
            if item.comments:
                print(f"     Comments: {len(item.comments)} comment(s)")
            if not item.success:
                print(f"     ❌ Error: {item.error_message}")

    if result.all_pr_urls:
        print(f"\nAll PR URLs found: {result.all_pr_urls}")

    return result


async def scenario_content_extract_empty_input():
    """
    Scenario 5: Content Extraction - Empty Input

    Tests edge case of empty issue keys list.
    No API call made - handles locally.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 5: Content Extraction - Empty Input")
    print("=" * 70)

    result = await batch_extract_jira_content(issue_keys=[])

    print(f"\nSuccess: {result.success}")
    print(f"Total Requested: {result.total_requested}")
    print(f"Items: {result.items}")

    assert result.success is True, "Empty input should succeed"
    assert result.total_requested == 0, "Expected 0 requested"
    assert len(result.items) == 0, "Expected empty items"
    print("✅ Empty input handled correctly")

    return result


async def scenario_content_extract_single_issue():
    """
    Scenario 6: Content Extraction - Single Issue

    Tests extraction of content from a single Jira issue.
    Useful for detailed inspection of one issue's data.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 6: Content Extraction - Single Issue")
    print("=" * 70)

    print(f"\nExtracting content for: {REAL_ISSUE_KEY_1}")

    result = await batch_extract_jira_content(issue_keys=[REAL_ISSUE_KEY_1])

    print(f"\nSuccess: {result.success}")

    if result.success and result.items:
        item = result.items[0]
        print("\n📋 Full Issue Details:")
        print(f"   Issue Key: {item.issue_key}")
        print(f"   Summary: {item.summary}")
        print(f"   Description:\n{_indent_text(item.description, 6)}")
        print(f"   Status: {item.status}")
        print(f"   Priority: {item.priority}")
        print(f"   Issue Type: {item.issue_type}")
        print(f"   Assignee: {item.assignee}")
        print(f"   Reporter: {item.reporter}")
        print(f"   Fix Versions: {item.fix_versions}")
        print(f"   Labels: {item.labels}")
        print(f"   Resolution: {item.resolution}")
        print(f"   Components: {item.components}")
        print(f"   Issue Link: {item.issue_link}")
        print(f"   PR URLs: {item.pr_urls}")

        if item.comments:
            print(f"\n   💬 Comments ({len(item.comments)}):")
            for i, comment in enumerate(item.comments[:3], 1):  # Show first 3
                preview = comment[:100] + "..." if len(comment) > 100 else comment
                print(f"      {i}. {preview}")
            if len(item.comments) > 3:
                print(f"      ... and {len(item.comments) - 3} more comment(s)")
    else:
        print(f"Error: {result.error_message}")

    return result


def scenario_url_extract_real():
    """
    Scenario 7: URL Extraction - Real URL

    Tests extraction of issue key from a real Jira URL.
    Update REAL_JIRA_ISSUE_URL before running.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 7: URL Extraction - Real URL")
    print("=" * 70)

    print(f"\nExtracting from URL: {REAL_JIRA_ISSUE_URL}")

    result = extract_issue_key_from_jira_url(url=REAL_JIRA_ISSUE_URL)

    print(f"\nSuccess: {result.success}")
    print(f"Issue Key: {result.issue_key}")
    print(f"Original URL: {result.original_url}")
    if not result.success:
        print(f"Error: {result.error_message}")

    return result


def scenario_url_extract_various_formats():
    """
    Scenario 8: URL Extraction - Various URL Formats

    Tests extraction of issue key from different Jira URL patterns.
    These are pattern-based extractions - no API calls.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 8: URL Extraction - Various URL Formats")
    print("=" * 70)

    test_urls = [
        # Standard browse URL formats
        "https://company.atlassian.net/browse/PROJ-123",
        "https://jira.company.com/browse/ABC-456",
        "http://jira.internal/browse/TEST-789",

        # Browse URL with query params
        "https://jira.company.com/browse/XYZ-999?focusedCommentId=12345",

        # Issues URL format
        "http://jira.internal/issues/DEV-100",

        # URL with Jira context path
        "https://jira.company.com/jira/browse/TEAM-500",

        # Query parameter format
        "https://jira.company.com/secure/RapidBoard.jspa?selectedIssue=BOARD-123",
    ]

    results = []
    for url in test_urls:
        result = extract_issue_key_from_jira_url(url=url)
        results.append(result)

        status = "✅" if result.success else "❌"
        print(f"\n{status} URL: {url}")
        print(f"   Issue Key: {result.issue_key}")
        if not result.success:
            print(f"   Error: {result.error_message}")

    return results


def scenario_url_extract_invalid_urls():
    """
    Scenario 9: URL Extraction - Invalid URLs

    Tests error handling when URL does not contain a valid issue key.
    """
    print("\n" + "=" * 70)
    print("SCENARIO 9: URL Extraction - Invalid URLs")
    print("=" * 70)

    invalid_urls = [
        "https://jira.company.com/dashboard",
        "https://jira.company.com/projects/PROJ",
        "https://github.com/company/repo",
        "https://confluence.company.com/wiki",
        "not-a-url-at-all",
        "",
    ]

    results = []
    for url in invalid_urls:
        result = extract_issue_key_from_jira_url(url=url)
        results.append(result)

        status = "✅" if not result.success else "❌ (unexpected success)"
        print(f"\n{status} URL: '{url}'")
        print(f"   Success: {result.success}")
        print(f"   Error: {result.error_message}")

    # Verify all invalid URLs failed
    all_failed = all(not r.success for r in results)
    if all_failed:
        print("\n✅ All invalid URLs correctly rejected")
    else:
        print("\n❌ Some invalid URLs unexpectedly succeeded")

    return results


def _indent_text(text: str, spaces: int = 4) -> str:
    """Helper to indent multi-line text."""
    if not text:
        return "(empty)"
    indent = " " * spaces
    lines = text.split("\n")
    # Limit to first 10 lines for readability
    if len(lines) > 10:
        lines = lines[:10] + ["...(truncated)"]
    return "\n".join(indent + line for line in lines)


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


async def main():
    """
    Main entry point for the playground.

    Run this file with the debugger to step through each scenario.
    Set breakpoints in the tool files to inspect the execution flow.

    IMPORTANT: Update the REAL_JIRA_* constants at the top of this file
    with your actual Jira project, issue keys, and URLs before running.
    """
    print("\n" + "=" * 70)
    print("JIRA TOOLS DEBUG PLAYGROUND")
    print("=" * 70)
    print("\n⚠️  This playground makes REAL API calls to your Jira instance.")
    print("    Make sure you have configured valid Jira credentials.")
    print("\n📝 Placeholders configured:")
    print(f"    REAL_JIRA_ISSUE_URL: {REAL_JIRA_ISSUE_URL}")
    print(f"    REAL_ISSUE_KEY_1: {REAL_ISSUE_KEY_1}")
    print(f"    REAL_ISSUE_KEY_2: {REAL_ISSUE_KEY_2}")
    print(f"    REAL_JQL_QUERY: {REAL_JQL_QUERY}")
    print("\n" + "=" * 70)

    try:
        # =================================================================
        # URL Extraction Scenarios (sync, no API calls)
        # =================================================================
        print("\n🔍 Running URL Extraction Scenarios (no API calls)...")
        scenario_url_extract_real()
        scenario_url_extract_various_formats()
        scenario_url_extract_invalid_urls()

        # =================================================================
        # Validation Scenarios (no API calls)
        # =================================================================
        print("\n✅ Running Validation Scenarios (no API calls)...")
        await scenario_jql_error_too_long()
        await scenario_content_extract_empty_input()

        # =================================================================
        # Real API Call Scenarios
        # =================================================================
        print("\n🌐 Running Real API Call Scenarios...")
        print("    (Set breakpoints in the tool files to debug)")

        await scenario_jql_search_real()
        await scenario_jql_search_with_max_results()
        await scenario_content_extract_real()
        await scenario_content_extract_single_issue()

        print("\n" + "=" * 70)
        print("✅ ALL SCENARIOS COMPLETED")
        print("=" * 70)

    except Exception as e:
        print("\n" + "=" * 70)
        print(f"❌ ERROR: {e}")
        print("=" * 70)
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    """
    Run the playground with Python debugger.

    In VS Code:
    1. Update REAL_JIRA_* placeholders at top of file
    2. Set breakpoints in tool files or this file
    3. Press F5 or click "Debug Python File"
    4. Step through the code to inspect execution

    Prerequisites:
    - JIRA_SERVER_URL environment variable
    - JIRA_AUTH_EMAIL and JIRA_AUTH_TOKEN (for Atlassian Cloud)
    - Or JIRA_AUTH_PAT (for Jira Data Center)
    """
    asyncio.run(main())
