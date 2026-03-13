#!/usr/bin/env python
"""
Example script to test JiraBaseService methods.

This script demonstrates how to use the newly added methods in JiraBaseService:
- search_user()
- get_assignee_history()
- get_previous_assignee_identifier()
- reassign_issue()

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service

Or run specific functions:
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test search_user --query john.doe@microstrategy.com
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test search_user --query jdoe
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test get_history
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test get_previous
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_jira_base_service --test reassign
"""

import os
import sys
import argparse
import django
from pathlib import Path


# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
sys.path.append(str(project_root))
# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser


def test_search_user(query: str):
    """
    Test search_user() method.

    Searches for a Jira user by email address or username.
    Compatible with both Jira Cloud (accountId) and Server/DC (username).
    """
    print("\n" + "=" * 60)
    print(f"Testing: search_user('{query}')")
    print("=" * 60)

    try:
        service = JiraBaseService()
        user = service.search_user(query)

        if user:
            print(f"\nFound user:")
            print("-" * 40)
            print(f"Display Name: {user.display_name}")
            print(f"Account ID: {user.account_id or 'N/A'}")
            print(f"Username: {user.username or 'N/A'}")
            print(f"Email: {user.email_address or 'N/A'}")
            print(f"JQL Identifier: {user.identifier_for_jql}")
            print()
        else:
            print(f"\nNo user found with query: {query}")

        return user

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def test_get_assignee_history(issue_key: str):
    """
    Test get_assignee_history() method.

    Retrieves the chronological history of assignee changes for an issue.
    """
    print("\n" + "=" * 60)
    print(f"Testing: get_assignee_history('{issue_key}')")
    print("=" * 60)

    try:
        service = JiraBaseService()
        history = service.get_assignee_history(issue_key)

        print(f"\nAssignee history for {issue_key}:")
        print("-" * 40)

        if not history:
            print("No assignee changes found in history.")
        else:
            for i, change in enumerate(history, 1):
                print(f"{i}. {change['when']}")
                print(f"   From: {change['from'] or '(Unassigned)'}")
                print(f"   To: {change['to'] or '(Unassigned)'}")
                print()

        return history

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def test_get_previous_assignee_identifier(issue_key: str):
    """
    Test get_previous_assignee_identifier() method.

    Gets the previous assignee as a JiraUser object (the person before the current one).
    Handles cases where assignments may have None values.
    """
    print("\n" + "=" * 60)
    print(f"Testing: get_previous_assignee_identifier('{issue_key}')")
    print("=" * 60)

    try:
        service = JiraBaseService()
        prev_assignee = service.get_previous_assignee_identifier(issue_key)

        print(f"\nPrevious assignee for {issue_key}:")
        print("-" * 40)

        if prev_assignee:
            print(f"Display Name: {prev_assignee.display_name}")
            print(f"Account ID: {prev_assignee.account_id or 'N/A'}")
            print(f"Username: {prev_assignee.username or 'N/A'}")
            print(f"Email: {prev_assignee.email_address or 'N/A'}")
            print(f"JQL Identifier: {prev_assignee.identifier_for_jql}")
        else:
            print("No previous assignee found (first assignment or no history)")

        return prev_assignee

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def test_reassign_issue(issue_key: str, assignee: str):
    """
    Test reassign_issue() method.

    Reassigns an issue to a specific user.
    WARNING: This will actually reassign the issue!
    """
    print("\n" + "=" * 60)
    print(f"Testing: reassign_issue('{issue_key}', '{assignee}')")
    print("=" * 60)
    print("\n*** WARNING: This will actually reassign the issue! ***")

    confirm = input("Are you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    try:
        service = JiraBaseService()
        user_to_reassign = service.search_user(assignee)
        if user_to_reassign:
            result = service.reassign_issue(issue_key, user_to_reassign.identifier_for_jql)
        else:
            print(f"ERROR: User not found: {assignee}")
            return None

        print(f"\nReassignment result for {issue_key}:")
        print("-" * 40)

        if result:
            print(f"SUCCESS: Issue reassigned to {assignee}")
        else:
            print("FAILED: Could not reassign issue")

        return result

    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def run_all_tests(issue_key: str = None, query: str = None):
    """Run all tests (except reassign which requires confirmation)."""
    print("\n" + "#" * 60)
    print("# Running All JiraBaseService Tests")
    print("#" * 60)

    # Test search_user
    if query:
        test_search_user(query)
    else:
        print("\nSkipping user search test - no query provided")
        print("Usage: --query john.doe@microstrategy.com or --query jdoe")

    # Test get_assignee_history
    if issue_key:
        test_get_assignee_history(issue_key)
        test_get_previous_assignee_identifier(issue_key)
    else:
        print("\nSkipping history tests - no issue_key provided")
        print("Usage: --issue BCVE-5106")


def main():
    parser = argparse.ArgumentParser(description='Test JiraBaseService methods')
    parser.add_argument(
        '--test',
        choices=['search_user', 'get_history', 'get_previous', 'reassign', 'all'],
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
        '--assignee',
        type=str,
        default=None,
        help='Assignee identifier for reassign test'
    )
    parser.add_argument(
        '--query',
        type=str,
        default=None,
        help='Email address or username for user search (e.g., john.doe@microstrategy.com or jdoe)'
    )

    args = parser.parse_args()

    if args.test == 'search_user':
        if not args.query:
            print("ERROR: --query is required for search_user test")
            sys.exit(1)
        test_search_user(args.query)
    elif args.test == 'get_history':
        if not args.issue:
            print("ERROR: --issue is required for get_history test")
            sys.exit(1)
        test_get_assignee_history(args.issue)
    elif args.test == 'get_previous':
        if not args.issue:
            print("ERROR: --issue is required for get_previous test")
            sys.exit(1)
        test_get_previous_assignee_identifier(args.issue)
    elif args.test == 'reassign':
        if not args.issue or not args.assignee:
            print("ERROR: --issue and --assignee are required for reassign test")
            sys.exit(1)
        test_reassign_issue(args.issue, args.assignee)
    else:
        run_all_tests(issue_key=args.issue, query=args.query)


def main_example():
    test_search_user('Qiong Wu')
    test_get_assignee_history('BCVE-5106')
    test_get_previous_assignee_identifier('BCVE-5106')
    test_reassign_issue('BCVE-5106', 'Qiong Wu')  # Commented out to avoid accidental reassignment


if __name__ == '__main__':
    main_example()
