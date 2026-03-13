"""
Real-world integration tests for JiraFetchService.

These tests connect to actual Jira API and are marked as skip by default.
They are useful for validating the service works correctly with real data
during development and debugging.

To run these tests, set the ENABLE_REAL_JIRA_TESTS environment variable:
    ENABLE_REAL_JIRA_TESTS=1 pytest qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py -v

Prerequisites:
- Valid Jira credentials in Django settings (JIRA_SERVER, JIRA_EMAIL, JIRA_API_TOKEN)
- Network access to Jira server
- config/jira_service.yaml and config/team_owner.yaml configs configured

Run tests:
    pytest qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py -v -s
"""

import os
import sys
import pytest
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path for imports
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()


# Skip marker for real-world tests
SKIP_REAL_TESTS = not os.environ.get('ENABLE_REAL_JIRA_TESTS', '').lower() in ('1', 'true', 'yes')
SKIP_REASON = (
    "Real-world Jira tests are disabled by default. "
    "Set ENABLE_REAL_JIRA_TESTS=1 to run them."
)

# Test configuration - update these values for your environment
TEST_USER_EMAIL = "xuyin@microstrategy.com"  # Replace with a valid user email
TEST_TIMEZONE = "Asia/Shanghai"


# @pytest.mark.skipif(SKIP_REAL_TESTS, reason=SKIP_REASON)
class TestRealWorldJiraFetchService:
    """Real-world integration tests for JiraFetchService."""

    @pytest.fixture
    def service(self):
        """Create a real JiraFetchService instance."""
        from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
        return JiraFetchService()

    def test_service_initialization(self, service):
        """Test that service initializes and connects to Jira."""
        assert service is not None
        assert service._config is not None
        # Verify Jira connection is working
        server_info = service.get_jira_server_info()
        print(f"Connected to Jira server: {server_info.get('serverTitle', 'Unknown')}")
        print(f"Jira version: {server_info.get('version', 'Unknown')}")

    def test_build_jql_queries(self, service):
        """Test JQL query building with real templates."""
        start_date = "2026-01-01"
        end_date = "2026-01-10"

        non_customer_jql = service._build_non_customer_jql(
            user_email=TEST_USER_EMAIL,
            start_date=start_date,
            end_date=end_date
        )
        customer_jql = service._build_customer_jql(
            user_email=TEST_USER_EMAIL,
            start_date=start_date,
            end_date=end_date
        )

        print(f"\nNon-customer JQL:\n{non_customer_jql}")
        print(f"\nCustomer JQL:\n{customer_jql}")

        assert TEST_USER_EMAIL in non_customer_jql
        assert TEST_USER_EMAIL in customer_jql

    def test_fetch_user_activity_today(self, service):
        """Test fetching user activity for today."""
        from qm_app.utils.timezone_utils import (
            get_today_bounds_in_timezone
        )

        start_time, end_time = get_today_bounds_in_timezone(TEST_TIMEZONE)

        print(f"\nFetching activity for {TEST_USER_EMAIL}")
        print(f"Time range: {start_time} to {end_time}")

        activity = service.fetch_user_activity(
            user_email=TEST_USER_EMAIL,
            start_time=start_time,
            end_time=end_time,
            timezone=TEST_TIMEZONE
        )

        print(f"\nResults:")
        print(f"  Non-customer issues: {activity.non_customer_count}")
        print(f"  Customer issues: {activity.customer_count}")
        print(f"  Total issues: {activity.total_issues}")

        # Print some issue details if available
        if activity.non_customer_issues:
            issue = activity.non_customer_issues[0]
            print(f"\n  Sample non-customer issue:")
            print(f"    Key: {issue.issue_key}")
            print(f"    Summary: {issue.summary[:50]}..." if len(issue.summary) > 50 else f"    Summary: {issue.summary}")
            print(f"    Status: {issue.status} (Closed: {issue.is_closed})")

        assert activity is not None
        assert isinstance(activity.non_customer_count, int)
        assert isinstance(activity.customer_count, int)

    def test_fetch_user_activity_past_week(self, service):
        """Test fetching user activity for the past week."""
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(TEST_TIMEZONE)
        end_time = datetime.now(tz)
        start_time = end_time - timedelta(days=7)

        print(f"\nFetching activity for past week: {start_time.date()} to {end_time.date()}")

        activity = service.fetch_user_activity(
            user_email=TEST_USER_EMAIL,
            start_time=start_time,
            end_time=end_time,
            timezone=TEST_TIMEZONE
        )
        print(f"\nResults:")
        print(f"  Total Non-customer issues: {activity.non_customer_count}")
        print(f"  Total Customer issues: {activity.customer_count}")
        print(f"  RCA customer issues: {activity.rca_customer_count}")
        print(f"  Reported issues: {activity.reported_issue_count}")
        print(f"  Closed issues: {activity.closed_issue_count}")

        assert activity is not None

    @pytest.mark.asyncio
    async def test_fetch_user_activity_async(self, service):
        """Test async fetching of user activity."""
        from qm_app.utils.timezone_utils import (
            get_today_bounds_in_timezone
        )

        start_time, end_time = get_today_bounds_in_timezone(TEST_TIMEZONE)

        print(f"\nAsync fetching activity for {TEST_USER_EMAIL}")

        activity = await service.fetch_user_activity_async(
            user_email=TEST_USER_EMAIL,
            start_time=start_time,
            end_time=end_time,
            timezone=TEST_TIMEZONE
        )

        print(f"\nAsync Results:")
        print(f"  Total issues: {activity.total_issues}")

        assert activity is not None

    @pytest.mark.asyncio
    async def test_fetch_multiple_users_activity(self, service):
        """Test fetching activity for multiple users."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest
        )

        request = JiraActivitySummaryRequest(
            timezone=TEST_TIMEZONE
            # user_list will be loaded from TeamOwnerService
        )

        print(f"\nFetching activity for all team members...")

        activities = await service.fetch_multiple_users_activity_async(request)

        print(f"\nFetched activity for {len(activities)} users:")
        for activity in activities:
            print(f"  {activity.user_email}: {activity.total_issues} issues")

        assert activities is not None
        assert isinstance(activities, list)

    def test_llm_context_generation(self, service):
        """Test generating LLM context from fetched issues."""
        from qm_app.utils.timezone_utils import (
            get_today_bounds_in_timezone
        )

        start_time, end_time = get_today_bounds_in_timezone(TEST_TIMEZONE)

        activity = service.fetch_user_activity(
            user_email=TEST_USER_EMAIL,
            start_time=start_time,
            end_time=end_time,
            timezone=TEST_TIMEZONE
        )

        print(f"\nLLM Context for {TEST_USER_EMAIL}:")
        print("=" * 60)

        if activity.non_customer_issues:
            print("\nNon-customer issues:")
            for issue in activity.non_customer_issues[:3]:  # Limit to 3
                context = issue.to_llm_context()
                print(context)
                print("-" * 40)

        if activity.customer_issues:
            print("\nCustomer issues:")
            for issue in activity.customer_issues[:3]:  # Limit to 3
                context = issue.to_llm_context()
                print(context)
                print("-" * 40)

    def test_activity_serialization(self, service):
        """Test activity serialization to dict."""
        from qm_app.utils.timezone_utils import (
            get_today_bounds_in_timezone
        )

        start_time, end_time = get_today_bounds_in_timezone(TEST_TIMEZONE)

        activity = service.fetch_user_activity(
            user_email=TEST_USER_EMAIL,
            start_time=start_time,
            end_time=end_time,
            timezone=TEST_TIMEZONE
        )

        # Serialize to dict
        activity_dict = activity.to_dict()

        print(f"\nSerialized activity dict keys:")
        for key in activity_dict.keys():
            value = activity_dict[key]
            if isinstance(value, list):
                print(f"  {key}: list with {len(value)} items")
            elif isinstance(value, dict):
                print(f"  {key}: dict with keys {list(value.keys())}")
            else:
                print(f"  {key}: {value}")

        assert 'user_email' in activity_dict
        assert 'time_range' in activity_dict
        assert 'non_customer_issues' in activity_dict
        assert 'customer_issues' in activity_dict


# @pytest.mark.skipif(SKIP_REAL_TESTS, reason=SKIP_REASON)
class TestRealWorldTeamOwnerIntegration:
    """Test integration with TeamOwnerService."""

    def test_get_default_users(self):
        """Test getting default users from TeamOwnerService."""
        from qm_app.services.jira_service.jira_fetch_service import JiraFetchService

        service = JiraFetchService()
        users = service._get_default_users()

        print(f"\nDefault users from TeamOwnerService:")
        for user in users:
            print(f"  - {user}")

        assert users is not None
        assert isinstance(users, list)
        # There should be at least some users configured
        # assert len(users) > 0  # Uncomment when team_owner.yaml is configured

    def test_get_user_display_name(self):
        """Test getting user display name from TeamOwnerService."""
        from qm_app.services.jira_service.jira_fetch_service import JiraFetchService

        service = JiraFetchService()
        display_name = service._get_user_display_name(TEST_USER_EMAIL)

        print(f"\nDisplay name for {TEST_USER_EMAIL}: {display_name}")

        # display_name may be None if user is not in TeamOwnerService
        # Just verify the method works without errors


# @pytest.mark.skipif(SKIP_REAL_TESTS, reason=SKIP_REASON)
class TestRealWorldConfigurationLoading:
    """Test configuration loading from YAML files."""

    def test_config_loads_from_yaml(self):
        """Test that configuration loads correctly from YAML."""
        from qm_app.services.jira_service.models.jira_activity_config_models import (
            JiraActivitySummaryConfig
        )
        from qm_app.services.configuration_service import get_config_service

        config_service = get_config_service()
        config = JiraActivitySummaryConfig.from_config(config_service)

        print(f"\nConfiguration from jira_service.yaml:")
        print(f"  Default timezone: {config.time.default_timezone}")
        print(f"  Closed statuses: {config.status.closed_statuses}")
        print(f"  Max comments per issue: {config.fetching.max_comments_per_issue}")
        print(f"  Max description length: {config.fetching.max_description_length}")
        print(f"  Max concurrent requests: {config.fetching.max_concurrent_requests}")
        print(f"  LLM model: {config.llm.model}")

        assert config is not None
        assert config.time.default_timezone is not None
        assert len(config.status.closed_statuses) > 0


# Standalone test runner for quick testing
def main():
    """
    Main function for direct debugging without pytest.

    Usage:
        python qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py

    You can set breakpoints in any test method and debug directly.
    """
    import asyncio

    print("=" * 70)
    print("Jira Fetch Service - Real World Integration Tests")
    print("=" * 70)

    # Initialize the service
    from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
    service = JiraFetchService()

    # Create test instance
    test_instance = TestRealWorldJiraFetchService()

    # Run tests in order - comment/uncomment as needed for debugging
    print("\n[1] Testing service initialization...")
    test_instance.test_service_initialization(service)

    print("\n[2] Testing JQL query building...")
    test_instance.test_build_jql_queries(service)

    print("\n[3] Testing fetch user activity today...")
    test_instance.test_fetch_user_activity_today(service)

    print("\n[4] Testing fetch user activity past week...")
    test_instance.test_fetch_user_activity_past_week(service)

    print("\n[5] Testing LLM context generation...")
    test_instance.test_llm_context_generation(service)

    print("\n[6] Testing activity serialization...")
    test_instance.test_activity_serialization(service)

    # Async tests
    print("\n[7] Testing async fetch user activity...")
    asyncio.run(test_instance.test_fetch_user_activity_async(service))

    print("\n[8] Testing fetch multiple users activity...")
    asyncio.run(test_instance.test_fetch_multiple_users_activity(service))

    # Team owner integration tests
    print("\n[9] Testing TeamOwnerService integration...")
    team_test = TestRealWorldTeamOwnerIntegration()
    team_test.test_get_default_users()
    team_test.test_get_user_display_name()

    # Configuration loading tests
    print("\n[10] Testing configuration loading...")
    config_test = TestRealWorldConfigurationLoading()
    config_test.test_config_loads_from_yaml()

    print("\n" + "=" * 70)
    print("All tests completed successfully!")
    print("=" * 70)


def run_single_test(test_name: str | None = None):
    """
    Run a single test for focused debugging.

    Args:
        test_name: Name of the test to run. Options:
            - 'init': test_service_initialization
            - 'jql': test_build_jql_queries
            - 'today': test_fetch_user_activity_today
            - 'week': test_fetch_user_activity_past_week
            - 'async': test_fetch_user_activity_async
            - 'multi': test_fetch_multiple_users_activity
            - 'llm': test_llm_context_generation
            - 'serialize': test_activity_serialization
            - 'users': test_get_default_users
            - 'config': test_config_loads_from_yaml
    """
    import asyncio
    from qm_app.services.jira_service.jira_fetch_service import JiraFetchService

    service = JiraFetchService()
    test_instance = TestRealWorldJiraFetchService()

    test_map = {
        'init': lambda: test_instance.test_service_initialization(service),
        'jql': lambda: test_instance.test_build_jql_queries(service),
        'today': lambda: test_instance.test_fetch_user_activity_today(service),
        'week': lambda: test_instance.test_fetch_user_activity_past_week(service),
        'async': lambda: asyncio.run(test_instance.test_fetch_user_activity_async(service)),
        'multi': lambda: asyncio.run(test_instance.test_fetch_multiple_users_activity(service)),
        'llm': lambda: test_instance.test_llm_context_generation(service),
        'serialize': lambda: test_instance.test_activity_serialization(service),
        'users': lambda: TestRealWorldTeamOwnerIntegration().test_get_default_users(),
        'config': lambda: TestRealWorldConfigurationLoading().test_config_loads_from_yaml(),
    }

    if test_name and test_name in test_map:
        print(f"Running single test: {test_name}")
        test_map[test_name]()
    else:
        print(f"Available tests: {list(test_map.keys())}")
        print("Usage: run_single_test('week')")


if __name__ == "__main__":
    # Enable real tests for direct execution
    os.environ['ENABLE_REAL_JIRA_TESTS'] = '1'

    # # Option 1: Run all tests
    # main()

    # Option 2: Run a single test(uncomment and modify as needed)
    run_single_test('week')

    # Option 3: Run via pytest (original behavior)
    # pytest.main([
    #     __file__,
    #     '-v',
    #     '-s',
    #     '--tb=short',
    #     '-k', 'test_service_initialization or test_fetch_user_activity_today'
    # ])
