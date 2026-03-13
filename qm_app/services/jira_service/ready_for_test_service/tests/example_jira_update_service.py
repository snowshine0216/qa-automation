#!/usr/bin/env python
"""
Example script to test JiraUpdateService methods.

This script demonstrates how to use the newly added methods in JiraUpdateService:
- mark_defect_done_async()
- reopen_defect_async()

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service

Or run specific functions:
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --test find_transition --issue BCVE-5106
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --test mark_done --issue BCVE-5106
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_update_service --test reopen --issue BCVE-5106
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

from qm_app.services.jira_service.jira_update_service import JiraUpdateService


async def test_mark_defect_done_async(
    issue_key: str,
    test_summary: str = 'Automated test execution',
    test_results: str = 'All tests passed successfully'
):
    """
    Test mark_defect_done_async() method.

    Marks a defect as Done by adding a comment and updating the resolution field directly.
    WARNING: This will actually update the issue!
    """
    print("\n" + "=" * 60)
    print(f"Testing: mark_defect_done_async('{issue_key}')")
    print("=" * 60)
    print("\n*** WARNING: This will actually mark the issue as Done! ***")
    print(f"Test Summary: {test_summary}")
    print(f"Test Results: {test_results}")

    confirm = input("\nAre you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    try:
        service = JiraUpdateService()
        result = await service.mark_defect_done_async(
            issue_key=issue_key,
            test_summary=test_summary,
            test_results=test_results
        )

        print(f"\nMark Done result for {issue_key}:")
        print("-" * 40)
        print(f"Success: {result.success}")
        print(f"Status Updated: {result.status_updated}")
        print(f"Comment Added: {result.comment_added}")
        if result.error_message:
            print(f"Error: {result.error_message}")

        return result

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def test_reopen_defect_async(
    issue_key: str,
    reason: str = 'Test revealed additional issues',
    next_steps: str = 'Please review the attached test results and fix the remaining issues'
):
    """
    Test reopen_defect_async() method.

    Reopens a defect by setting Ready State to No and reassigning to previous assignee.
    WARNING: This will actually update the issue!
    """
    print("\n" + "=" * 60)
    print(f"Testing: reopen_defect_async('{issue_key}')")
    print("=" * 60)
    print("\n*** WARNING: This will actually reopen the issue! ***")
    print(f"Reason: {reason}")
    print(f"Next Steps: {next_steps}")

    confirm = input("\nAre you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    try:
        service = JiraUpdateService()
        result = await service.reopen_defect_async(
            issue_key=issue_key,
            reason=reason,
            next_steps=next_steps,
            reassign_to_previous=True
        )

        print(f"\nReopen result for {issue_key}:")
        print("-" * 40)
        print(f"Success: {result.success}")
        print(f"Ready State Updated: {result.ready_state_updated}")
        print(f"Comment Added: {result.comment_added}")
        print(f"Assignee Updated: {result.assignee_updated}")
        if result.error_message:
            print(f"Error: {result.error_message}")

        return result

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def run_all_tests(issue_key: str = None):
    """Run all read-only tests."""
    print("\n" + "#" * 60)
    print("# Running All JiraUpdateService Tests (Read-Only)")
    print("#" * 60)

    if issue_key:
        # Only run read-only test

        print("\n" + "-" * 60)
        print("NOTE: mark_done and reopen tests are not run automatically")
        print("because they modify issues. Run them individually:")
        print(f"  --test mark_done --issue {issue_key}")
        print(f"  --test reopen --issue {issue_key}")
    else:
        print("\nNo issue_key provided. Usage:")
        print("  --issue BCVE-5106")


def main():
    parser = argparse.ArgumentParser(description='Test JiraUpdateService methods')
    parser.add_argument(
        '--test',
        choices=['find_transition', 'mark_done', 'reopen', 'all'],
        default='all',
        help='Which test to run'
    )
    parser.add_argument(
        '--issue',
        type=str,
        required=True,
        help='Jira issue key (e.g., BCVE-5106)'
    )
    parser.add_argument(
        '--transition',
        type=str,
        default='Done',
        help='Transition name to search for (default: Done)'
    )
    parser.add_argument(
        '--test-summary',
        type=str,
        default='Automated test execution',
        help='Test summary for mark_done'
    )
    parser.add_argument(
        '--test-results',
        type=str,
        default='All tests passed successfully',
        help='Test results for mark_done'
    )
    parser.add_argument(
        '--reason',
        type=str,
        default='Test revealed additional issues',
        help='Reason for reopening'
    )
    parser.add_argument(
        '--next-steps',
        type=str,
        default='Please review and fix',
        help='Next steps for reopening'
    )

    args = parser.parse_args()

    if args.test == 'find_transition':
        pass
    elif args.test == 'mark_done':
        asyncio.run(test_mark_defect_done_async(
            args.issue,
            args.test_summary,
            args.test_results
        ))
    elif args.test == 'reopen':
        asyncio.run(test_reopen_defect_async(
            args.issue,
            args.reason,
            args.next_steps
        ))
    else:
        run_all_tests(issue_key=args.issue)


def main_example():
    issue_key = 'BCED-1018'
    asyncio.run(test_mark_defect_done_async(issue_key, 'Automated test execution', 'All tests passed successfully'))
    asyncio.run(test_reopen_defect_async(issue_key, 'Test revealed additional issues', 'Please review the attached test results and fix the remaining issues'))


if __name__ == '__main__':
    main_example()
