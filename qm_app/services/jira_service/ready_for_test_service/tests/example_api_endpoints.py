#!/usr/bin/env python
"""
Example script to test Ready for Test API endpoints.

This script demonstrates how to call the API endpoints:
- GET  /api/jira/users/search
- GET  /api/jira/ready-for-test/search
- POST /api/jira/ready-for-test/analyze
- POST /api/jira/ready-for-test/analyze-batch
- POST /api/jira/ready-for-test/mark-done
- POST /api/jira/ready-for-test/reopen

Usage:
    # Make sure Django server is running first:
    python manage.py runserver

    # Then run the tests:
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints

Or run specific endpoints:
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test list_users --query john.doe@microstrategy.com
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test search
    python -m qm_app.services.jira_service.ready_for_test_service.tests.example_api_endpoints --test analyze --issue BCVE-5106
"""

import sys
import json
import argparse
import requests
from typing import Optional, Union

# Default base URL for Django development server
DEFAULT_BASE_URL = 'http://localhost:8000'


class APIClient:
    """Simple API client for testing endpoints."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()

    def get(self, endpoint: str, params: Optional[dict] = None) -> Union[dict, None]:
        """Make GET request."""
        url = f"{self.base_url}{endpoint}"
        print(f"GET {url}")
        if params:
            print(f"Params: {json.dumps(params, indent=2)}")

        response = self.session.get(url, params=params)
        return self._handle_response(response)

    def post(self, endpoint: str, data: dict) -> Union[dict, None]:
        """Make POST request."""
        url = f"{self.base_url}{endpoint}"
        print(f"POST {url}")
        print(f"Body: {json.dumps(data, indent=2)}")

        response = self.session.post(
            url,
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        return self._handle_response(response)

    def _handle_response(self, response: requests.Response) -> Union[dict, None]:
        """Handle API response. Returns dict, None (for null responses), or error dict."""
        print(f"\nStatus: {response.status_code}")

        try:
            data = response.json()
            # Handle null response (API returns null JSON)
            if data is None:
                return None
            return data
        except json.JSONDecodeError:
            print(f"Response (non-JSON): {response.text[:500]}")
            return {'error': 'Invalid JSON response', 'text': response.text}


def test_list_users(client: APIClient, query: Optional[str] = None):
    """
    Test GET /api/jira/users/search endpoint.

    Searches for a Jira user by email address or username.

    Args:
        query: Email address or username to search for.
               If not provided, will test with a sample email.
    """
    print("\n" + "=" * 60)
    print("Testing: GET /api/jira/users/search")
    print("=" * 60)

    # Use provided query or default test query
    if not query:
        query = 'xuyin@microstrategy.com'  # Default test query

    params = {'query': query}
    result = client.get('/api/jira/users/search', params=params)

    # Handle null response (user not found)
    if result is None:
        print(f"\nUser not found for query: {query}")
        return result

    # Handle error response
    if 'error' in result:
        print(f"Error: {result.get('error', 'Unknown error')}")
        return result

    # Handle successful user response
    if 'accountId' in result or 'username' in result:
        print(f"\nFound user:")
        print(f"  Display Name: {result.get('displayName', 'N/A')}")
        print(f"  Email: {result.get('emailAddress', 'N/A')}")
        print(f"  Account ID: {result.get('accountId', 'N/A')}")
        print(f"  Username: {result.get('username', 'N/A')}")
        print(f"  Identifier for JQL: {result.get('identifierForJql', 'N/A')}")
    else:
        print(f"Unexpected response format: {result}")

    return result


def test_search_ready_defects(
    client: APIClient,
    assignee: str = 'Shuang Wang',
    ready_state: str = 'Yes',
    use_cache: bool = True
):
    """
    Test GET /api/jira/ready-for-test/search endpoint.

    Searches for ready-for-test defects.
    """
    print("\n" + "=" * 60)
    print("Testing: GET /api/jira/ready-for-test/search")
    print("=" * 60)

    params = {
        'assignee': assignee,
        'ready_state': ready_state,
        'use_cache': str(use_cache).lower()
    }

    result = client.get('/api/jira/ready-for-test/search', params=params)

    if 'defects' in result:
        print(f"\nFound {result['total_count']} defects (cache_hit: {result['cache_hit']}):")
        for defect in result['defects'][:5]:
            print(f"  - {defect['issue_key']}: {defect['summary'][:50]}...")
        if result['total_count'] > 5:
            print(f"  ... and {result['total_count'] - 5} more")
    else:
        print(f"Error: {result.get('error', 'Unknown error')}")

    return result


def test_analyze_defect(
    client: APIClient,
    issue_key: str = 'BCDA-6788',
    use_cache: bool = True
):
    """
    Test POST /api/jira/ready-for-test/analyze endpoint.

    Analyzes a single defect.
    """
    print("\n" + "=" * 60)
    print("Testing: POST /api/jira/ready-for-test/analyze")
    print("=" * 60)

    data = {
        'issue_key': issue_key,
        'use_cache': use_cache
    }

    result = client.post('/api/jira/ready-for-test/analyze', data=data)

    if result.get('success'):
        print(f"\nAnalysis for {issue_key}:")
        print(f"  Fix Summary: {result.get('fix_summary', 'N/A')[:80]}...")
        print(f"  Test Suggestions: {len(result.get('test_suggestions', []))} items")
        print(f"  Test Focus Areas: {len(result.get('test_focus_areas', []))} items")
    else:
        print(f"Error: {result.get('error', result.get('error_message', 'Unknown error'))}")

    return result


def test_analyze_defects_batch(
    client: APIClient,
    issue_keys: list,
    use_cache: bool = True
):
    """
    Test POST /api/jira/ready-for-test/analyze-batch endpoint.

    Analyzes multiple defects in batch.
    """
    print("\n" + "=" * 60)
    print("Testing: POST /api/jira/ready-for-test/analyze-batch")
    print("=" * 60)

    data = {
        'issue_keys': issue_keys,
        'use_cache': use_cache
    }

    result = client.post('/api/jira/ready-for-test/analyze-batch', data=data)

    if 'analyses' in result:
        print(f"\nBatch Analysis Results ({len(result['analyses'])} defects):")
        for analysis in result['analyses']:
            status = "✓" if analysis.get('success') else "✗"
            print(f"  {status} {analysis.get('issue_key')}: {analysis.get('fix_summary', 'N/A')[:50]}...")
    else:
        print(f"Error: {result.get('error', 'Unknown error')}")

    return result


def test_mark_defect_done(
    client: APIClient,
    issue_key: str,
    test_summary: str = 'Automated test execution',
    test_results: str = 'All tests passed'
):
    """
    Test POST /api/jira/ready-for-test/mark-done endpoint.

    Marks a defect as Done.
    WARNING: This will actually update the issue!
    """
    print("\n" + "=" * 60)
    print("Testing: POST /api/jira/ready-for-test/mark-done")
    print("=" * 60)
    print("\n*** WARNING: This will actually mark the issue as Done! ***")

    confirm = input("Are you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    data = {
        'issue_key': issue_key,
        'test_summary': test_summary,
        'test_results': test_results
    }

    result = client.post('/api/jira/ready-for-test/mark-done', data=data)

    if result.get('success'):
        print(f"\nMark Done Result for {issue_key}:")
        print(f"  Success: {result.get('success')}")
        print(f"  Status Updated: {result.get('status_updated')}")
        print(f"  Comment Added: {result.get('comment_added')}")
    else:
        print(f"Error: {result.get('error', result.get('error_message', 'Unknown error'))}")

    return result


def test_reopen_defect(
    client: APIClient,
    issue_key: str,
    reason: str = 'Test revealed additional issues',
    next_steps: str = 'Please review and fix',
    reassign_to_previous: bool = True
):
    """
    Test POST /api/jira/ready-for-test/reopen endpoint.

    Reopens a defect.
    WARNING: This will actually update the issue!
    """
    print("\n" + "=" * 60)
    print("Testing: POST /api/jira/ready-for-test/reopen")
    print("=" * 60)
    print("\n*** WARNING: This will actually reopen the issue! ***")

    confirm = input("Are you sure you want to proceed? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Aborted.")
        return None

    data = {
        'issue_key': issue_key,
        'reason': reason,
        'next_steps': next_steps,
        'reassign_to_previous': reassign_to_previous
    }

    result = client.post('/api/jira/ready-for-test/reopen', data=data)

    if result.get('success'):
        print(f"\nReopen Result for {issue_key}:")
        print(f"  Success: {result.get('success')}")
        print(f"  Ready State Updated: {result.get('ready_state_updated')}")
        print(f"  Comment Added: {result.get('comment_added')}")
        print(f"  Assignee Updated: {result.get('assignee_updated')}")
    else:
        print(f"Error: {result.get('error', result.get('error_message', 'Unknown error'))}")

    return result


def run_all_tests(client: APIClient, issue_key: Optional[str] = None, query: Optional[str] = None):
    """Run all read-only API tests."""
    print("\n" + "#" * 60)
    print("# Running All API Endpoint Tests (Read-Only)")
    print("#" * 60)

    # Test search user
    test_list_users(client, query=query)

    # Test search
    search_result = test_search_ready_defects(client, use_cache=False)

    # Test analyze
    if issue_key:
        test_analyze_defect(client, issue_key, use_cache=False)
    elif search_result.get('defects'):
        first_key = search_result['defects'][0]['issue_key']
        print(f"\nUsing first search result for analysis: {first_key}")
        test_analyze_defect(client, first_key, use_cache=False)
    else:
        print("\nNo issue_key provided and no defects found. Skipping analysis test.")

    print("\n" + "-" * 60)
    print("NOTE: mark_done and reopen tests are not run automatically.")
    print("Run them individually with --test mark_done or --test reopen")


def main():
    parser = argparse.ArgumentParser(description='Test Ready for Test API endpoints')
    parser.add_argument(
        '--test',
        choices=['list_users', 'search', 'analyze', 'analyze_batch', 'mark_done', 'reopen', 'all'],
        default='all',
        help='Which endpoint to test'
    )
    parser.add_argument(
        '--base-url',
        type=str,
        default=DEFAULT_BASE_URL,
        help=f'Base URL for API (default: {DEFAULT_BASE_URL})'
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
        default='currentUser()',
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
    parser.add_argument(
        '--query',
        type=str,
        default=None,
        help='Query string for user search (email or username)'
    )

    args = parser.parse_args()
    client = APIClient(args.base_url)
    use_cache = not args.no_cache

    if args.test == 'list_users':
        test_list_users(client, query=args.query)
    elif args.test == 'search':
        test_search_ready_defects(client, args.assignee, args.ready_state, use_cache)
    elif args.test == 'analyze':
        if not args.issue:
            print("ERROR: --issue is required for analyze test")
            sys.exit(1)
        test_analyze_defect(client, args.issue, use_cache)
    elif args.test == 'analyze_batch':
        if not args.issues:
            print("ERROR: --issues is required for analyze_batch test")
            sys.exit(1)
        issue_keys = [k.strip() for k in args.issues.split(',')]
        test_analyze_defects_batch(client, issue_keys, use_cache)
    elif args.test == 'mark_done':
        if not args.issue:
            print("ERROR: --issue is required for mark_done test")
            sys.exit(1)
        test_mark_defect_done(client, args.issue)
    elif args.test == 'reopen':
        if not args.issue:
            print("ERROR: --issue is required for reopen test")
            sys.exit(1)
        test_reopen_defect(client, args.issue)
    else:
        run_all_tests(client, issue_key=args.issue, query=args.query)


def main_example():
    client = APIClient(DEFAULT_BASE_URL)
    # test_list_users(client, query='xuyin@microstrategy.com')
    # test_search_ready_defects(client, use_cache=False)
    # test_analyze_defect(client, issue_key='BCDA-6788', use_cache=False)
    # test_analyze_defects_batch(client, issue_keys=['BCDA-6788', 'BCDA-6789'], use_cache=False)
    test_mark_defect_done(client, issue_key='BCED-1018')
    test_reopen_defect(client, issue_key='BCED-1018')


if __name__ == '__main__':
    main_example()
