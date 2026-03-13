#!/usr/bin/env python
"""
Example script to test ReadyForTestService methods.

This script demonstrates how to use the main service methods:
- search_ready_defects_async()
- analyze_defect_async()
- analyze_defects_batch_async()
- mark_defects_done_batch_async()
- reopen_defects_batch_async()

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service

Or run specific functions:
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test search
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test analyze --issue BCVE-5106
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_ready_for_test_service --test analyze_batch --issues BCVE-5106,BCVE-5107
"""

import os
import sys
import asyncio
import argparse
import django
from pathlib import Path


# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
sys.path.append(str(project_root))
# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.jira_service.ready_for_test_service import ReadyForTestService


async def test_search_ready_defects_async(
    assignee: str = None,
    ready_state: str = 'Yes',
    use_cache: bool = True
):
    """
    Test search_ready_defects_async() method.

    Searches for defects that are ready for test.
    """
    print("\n" + "=" * 60)
    print("Testing: search_ready_defects_async()")
    print("=" * 60)
    print(f"Parameters:")
    print(f"  - assignee: {assignee or 'currentUser()'}")
    print(f"  - ready_state: {ready_state}")
    print(f"  - use_cache: {use_cache}")

    try:
        service = ReadyForTestService()
        result = await service.search_ready_defects_async(
            assignee=assignee,
            ready_state=ready_state,
            use_cache=use_cache
        )

        print(f"\nSearch Results:")
        print("-" * 40)
        print(f"Total Count: {result.total_count}")
        print(f"JQL Query: {result.jql_query}")
        print(f"Cache Hit: {result.cache_hit}")
        print(f"Search Timestamp: {result.search_timestamp}")

        print(f"\nDefects Found ({len(result.defects)}):")
        print("-" * 40)
        return result

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def test_analyze_defect_async(issue_key: str, use_cache: bool = True):
    """
    Test analyze_defect_async() method.

    Analyzes a single defect using LLM to extract fix details and test suggestions.
    """
    print("\n" + "=" * 60)
    print(f"Testing: analyze_defect_async('{issue_key}')")
    print("=" * 60)
    print(f"Parameters:")
    print(f"  - use_cache: {use_cache}")

    try:
        service = ReadyForTestService()
        analysis = await service.analyze_defect_async(
            issue_key=issue_key,
            use_cache=use_cache
        )

        print(f"\nAnalysis Results for {issue_key}:")
        print("-" * 40)
        print(f"Success: {analysis.success}")

        if analysis.error_message:
            print(f"Error: {analysis.error_message}")
            return analysis

        print(f"Summary: {analysis.summary}")
        print(f"PR Count: {analysis.pr_count}")
        print(f"Comment Count: {analysis.comment_count}")

        print(f"\nFix Summary:")
        print(f"  {analysis.fix_summary}")

        if analysis.fix_details:
            print(f"\nFix Details:")
            for detail in analysis.fix_details:
                print(f"  - {detail}")

        print(f"\nInfluence Summary:")
        print(f"  {analysis.influence_summary}")

        if analysis.influenced_areas:
            print(f"\nInfluenced Areas:")
            for area in analysis.influenced_areas:
                print(f"  - {area}")

        if analysis.test_suggestions:
            print(f"\nTest Suggestions:")
            for suggestion in analysis.test_suggestions:
                print(f"  - {suggestion}")

        if analysis.test_focus_areas:
            print(f"\nTest Focus Areas:")
            for area in analysis.test_focus_areas:
                print(f"  - {area}")

        return analysis

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def test_analyze_defects_batch_async(issue_keys: list, use_cache: bool = True):
    """
    Test analyze_defects_batch_async() method.

    Analyzes multiple defects in parallel.
    """
    print("\n" + "=" * 60)
    print(f"Testing: analyze_defects_batch_async({issue_keys})")
    print("=" * 60)

    try:
        service = ReadyForTestService()
        analyses = await service.analyze_defects_batch_async(
            issue_keys=issue_keys,
            use_cache=use_cache
        )

        print(f"\nBatch Analysis Results ({len(analyses)} defects):")
        print("-" * 40)

        for analysis in analyses:
            print(f"\n{analysis.issue_key}:")
            print(f"  Success: {analysis.success}")
            if analysis.success:
                print(f"  Fix Summary: {analysis.fix_summary[:80]}...")
                print(f"  Test Suggestions: {len(analysis.test_suggestions)} items")
            else:
                print(f"  Error: {analysis.error_message}")

        return analyses

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def test_mark_defects_done_batch_async(updates: list):
    """
    Test mark_defects_done_batch_async() method.

    Marks multiple defects as Done.
    WARNING: This will actually update the issues!
    """
    print("\n" + "=" * 60)
    print("Testing: mark_defects_done_batch_async()")
    print("=" * 60)
    print("\n*** WARNING: This will actually mark issues as Done! ***")

    print("\nUpdates to apply:")
    for update in updates:
        print(f"  - {update['issue_key']}: {update.get('test_summary', 'N/A')[:40]}...")

    confirm = input("\nAre you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    try:
        service = ReadyForTestService()
        result = await service.mark_defects_done_batch_async(updates)

        print(f"\nBatch Mark Done Results:")
        print("-" * 40)
        print(f"Total: {result.total_count}")
        print(f"Successful: {result.successful_count}")
        print(f"Failed: {result.failed_count}")
        print(f"Processing Time: {result.processing_time_seconds:.2f}s")

        for r in result.results:
            status = "✓" if r.success else "✗"
            print(f"  {status} {r.issue_key}: {r.error_message or 'OK'}")

        return result

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def test_reopen_defects_batch_async(updates: list):
    """
    Test reopen_defects_batch_async() method.

    Reopens multiple defects.
    WARNING: This will actually update the issues!
    """
    print("\n" + "=" * 60)
    print("Testing: reopen_defects_batch_async()")
    print("=" * 60)
    print("\n*** WARNING: This will actually reopen issues! ***")

    print("\nUpdates to apply:")
    for update in updates:
        print(f"  - {update['issue_key']}: {update.get('reason', 'N/A')[:40]}...")

    confirm = input("\nAre you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    try:
        service = ReadyForTestService()
        result = await service.reopen_defects_batch_async(updates)

        print(f"\nBatch Reopen Results:")
        print("-" * 40)
        print(f"Total: {result.total_count}")
        print(f"Successful: {result.successful_count}")
        print(f"Failed: {result.failed_count}")
        print(f"Processing Time: {result.processing_time_seconds:.2f}s")

        for r in result.results:
            status = "✓" if r.success else "✗"
            print(f"  {status} {r.issue_key}: {r.error_message or 'OK'}")

        return result

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def run_all_tests(issue_key: str = None):
    """Run all read-only tests."""
    print("\n" + "#" * 60)
    print("# Running All ReadyForTestService Tests (Read-Only)")
    print("#" * 60)

    # Test search
    result = await test_search_ready_defects_async(use_cache=False)

    # Test analyze if issue_key provided or use first from search
    if issue_key:
        await test_analyze_defect_async(issue_key, use_cache=False)
    elif result and result.defects:
        first_key = result.defects[0].issue_key
        print(f"\nUsing first search result for analysis: {first_key}")
        await test_analyze_defect_async(first_key, use_cache=False)
    else:
        print("\nNo issue_key provided and no defects found. Skipping analysis test.")


def main():
    parser = argparse.ArgumentParser(description='Test ReadyForTestService methods')
    parser.add_argument(
        '--test',
        choices=['search', 'analyze', 'analyze_batch', 'mark_done_batch', 'reopen_batch', 'all'],
        default='all',
        help='Which test to run'
    )
    parser.add_argument(
        '--issue',
        type=str,
        default=None,
        help='Jira issue key (e.g., BCVE-5106)'
    )
    parser.add_argument(
        '--issues',
        type=str,
        default=None,
        help='Comma-separated list of issue keys for batch operations'
    )
    parser.add_argument(
        '--assignee',
        type=str,
        default=None,
        help='Assignee for search (default: currentUser())'
    )
    parser.add_argument(
        '--ready-state',
        type=str,
        default='Yes',
        help='Ready state for search (default: Yes)'
    )
    parser.add_argument(
        '--no-cache',
        action='store_true',
        help='Disable cache'
    )

    args = parser.parse_args()
    use_cache = not args.no_cache

    if args.test == 'search':
        asyncio.run(test_search_ready_defects_async(
            assignee=args.assignee,
            ready_state=args.ready_state,
            use_cache=use_cache
        ))
    elif args.test == 'analyze':
        if not args.issue:
            print("ERROR: --issue is required for analyze test")
            sys.exit(1)
        asyncio.run(test_analyze_defect_async(args.issue, use_cache=use_cache))
    elif args.test == 'analyze_batch':
        if not args.issues:
            print("ERROR: --issues is required for analyze_batch test")
            sys.exit(1)
        issue_keys = [k.strip() for k in args.issues.split(',')]
        asyncio.run(test_analyze_defects_batch_async(issue_keys, use_cache=use_cache))
    elif args.test == 'mark_done_batch':
        if not args.issues:
            print("ERROR: --issues is required for mark_done_batch test")
            sys.exit(1)
        issue_keys = [k.strip() for k in args.issues.split(',')]
        updates = [
            {
                'issue_key': key,
                'test_summary': 'Automated test execution',
                'test_results': 'All tests passed'
            }
            for key in issue_keys
        ]
        asyncio.run(test_mark_defects_done_batch_async(updates))
    elif args.test == 'reopen_batch':
        if not args.issues:
            print("ERROR: --issues is required for reopen_batch test")
            sys.exit(1)
        issue_keys = [k.strip() for k in args.issues.split(',')]
        updates = [
            {
                'issue_key': key,
                'reason': 'Test revealed additional issues',
                'next_steps': 'Please review and fix'
            }
            for key in issue_keys
        ]
        asyncio.run(test_reopen_defects_batch_async(updates))
    else:
        asyncio.run(run_all_tests(issue_key=args.issue))


def main_example():
    asyncio.run(test_search_ready_defects_async(assignee='Shuang Wang', use_cache=True))
    asyncio.run(test_analyze_defect_async('BCDA-6788'))
    asyncio.run(test_analyze_defects_batch_async(['BCDA-6788', 'BCDA-6789']))
    asyncio.run(test_mark_defects_done_batch_async([{'issue_key': 'BCDA-6788', 'test_summary': 'Automated test execution', 'test_results': 'All tests passed'}]))
    asyncio.run(test_reopen_defects_batch_async([{'issue_key': 'BCDA-6788', 'reason': 'Test revealed additional issues', 'next_steps': 'Please review and fix'}]))


if __name__ == '__main__':
    main_example()
