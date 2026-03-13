"""
Real-world integration tests for JiraActivitySummaryService and Celery tasks.

These tests connect to actual Jira API and test the integration layer.
They are marked as skip by default and are useful for validating the service
works correctly with real data during development and debugging.

To run these tests via pytest:
    ENABLE_REAL_JIRA_TESTS=1 pytest qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py -v

To run directly from IDE for debugging:
    python qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py

Prerequisites:
- Valid Jira credentials in Django settings (JIRA_SERVER, JIRA_EMAIL, JIRA_API_TOKEN)
- Network access to Jira server
- config/jira_service.yaml and config/team_owner.yaml configured
- For Celery tests: Redis running (optional - Celery tests can mock task state)
"""

import os
import sys
import pytest
from datetime import datetime, timedelta
from pathlib import Path
from typing import List
from unittest.mock import patch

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
class TestRealWorldJiraActivitySummaryService:
    """Real-world integration tests for JiraActivitySummaryService."""

    @pytest.fixture
    def service(self):
        """Create a real JiraActivitySummaryService instance."""
        from qm_app.services.jira_service.jira_activity_summary_service import (
            JiraActivitySummaryService
        )
        return JiraActivitySummaryService()

    @pytest.fixture
    def sample_request(self):
        """Create a sample request for testing."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest
        )
        return JiraActivitySummaryRequest(
            user_list=[TEST_USER_EMAIL],
            timezone=TEST_TIMEZONE
        )

    def test_service_initialization(self, service):
        """Test that service initializes correctly."""
        assert service is not None
        assert service._config is not None
        assert service._fetch_service is not None
        print(f"\nService initialized successfully")
        print(f"  Default timezone: {service._config.time.default_timezone}")
        print(f"  Max concurrent requests: {service._config.fetching.max_concurrent_requests}")

    def test_summarize_activity_single_user_sync(self, service, sample_request):
        """Test sync summarization for a single user."""
        print(f"\nSummarizing activity for {TEST_USER_EMAIL} (sync)...")

        response = service.summarize_activity(sample_request)

        print(f"\nResults:")
        print(f"  Total users: {response.total_users}")
        print(f"  Total non-customer issues: {response.total_non_customer_issues}")
        print(f"  Total customer issues: {response.total_customer_issues}")
        print(f"  Success: {response.success}")

        if response.user_summaries:
            summary = response.user_summaries[0]
            print(f"\nUser Summary for {summary.user_email}:")
            print(f"  Non-customer: {summary.non_customer_count}")
            print(f"  Customer: {summary.customer_count}")
            print(f"  RCA customer: {summary.rca_customer_count}")
            print(f"  Reported issues: {summary.reported_issue_count}")
            print(f"  Closed issues: {summary.closed_issue_count}")

        assert response is not None
        assert response.total_users == 1
        assert response.success is True

    @pytest.mark.asyncio
    async def test_summarize_activity_single_user_async(self, service, sample_request):
        """Test async summarization for a single user."""
        print(f"\nSummarizing activity for {TEST_USER_EMAIL} (async)...")

        response = await service.summarize_activity_async(sample_request)

        print(f"\nAsync Results:")
        print(f"  Total users: {response.total_users}")
        print(f"  Success: {response.success}")

        assert response is not None
        assert response.total_users == 1

    def test_summarize_activity_with_progress_callback(self, service, sample_request):
        """Test summarization with progress callback tracking."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            ProgressUpdate,
            ProgressStage
        )

        progress_updates: List[ProgressUpdate] = []

        def progress_callback(update: ProgressUpdate) -> None:
            """Collect progress updates for verification."""
            progress_updates.append(update)
            print(f"  [{update.stage.value}] {update.progress_percent:.1f}% - {update.message}")

        print(f"\nSummarizing with progress tracking...")
        response = service.summarize_activity(sample_request, on_progress=progress_callback)

        print(f"\nProgress stages received:")
        stages_received = [u.stage for u in progress_updates]
        for stage in stages_received:
            print(f"  - {stage.value}")

        # Verify we received expected stages
        assert ProgressStage.STARTED in stages_received
        assert ProgressStage.SUMMARIZING in stages_received
        assert ProgressStage.COMPLETED in stages_received

        # Verify response is valid
        assert response is not None
        assert response.success is True

    def test_summarize_activity_multiple_users(self, service):
        """Test summarization for multiple users from TeamOwnerService."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest
        )

        # Use default user list from TeamOwnerService
        request = JiraActivitySummaryRequest(
            timezone=TEST_TIMEZONE
            # user_list omitted - will load from TeamOwnerService
        )

        print(f"\nSummarizing activity for all team members...")

        response = service.summarize_activity(request)

        print(f"\nResults for {response.total_users} users:")
        print(f"  Total non-customer issues: {response.total_non_customer_issues}")
        print(f"  Total customer issues: {response.total_customer_issues}")
        print(f"  Success: {response.success}")

        if response.user_summaries:
            print(f"\nPer-user summary:")
            for summary in response.user_summaries:
                total = summary.non_customer_count + summary.customer_count
                print(f"  {summary.user_email}: {total} issues")

        assert response is not None
        assert response.total_users >= 0  # May be 0 if no team members configured

    def test_summarize_activity_past_week(self, service):
        """Test summarization for the past week."""
        from zoneinfo import ZoneInfo
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest
        )

        tz = ZoneInfo(TEST_TIMEZONE)
        end_time = datetime.now(tz)
        start_time = end_time - timedelta(days=7)

        request = JiraActivitySummaryRequest(
            start_time=start_time,
            end_time=end_time,
            user_list=[TEST_USER_EMAIL],
            timezone=TEST_TIMEZONE
        )

        print(f"\nSummarizing past week: {start_time.date()} to {end_time.date()}")

        response = service.summarize_activity(request)

        print(f"\nResults:")
        print(f"  Non-customer issues: {response.total_non_customer_issues}")
        print(f"  Customer issues: {response.total_customer_issues}")

        assert response is not None
        assert response.success is True

    def test_response_serialization(self, service, sample_request):
        """Test response serialization to dict and JSON."""
        response = service.summarize_activity(sample_request)

        # Test to_dict
        response_dict = response.to_dict()
        print(f"\nResponse dict keys: {list(response_dict.keys())}")

        assert 'request_params' in response_dict
        assert 'user_summaries' in response_dict
        assert 'total_users' in response_dict
        assert 'cost_metrics' in response_dict
        assert 'generated_at' in response_dict
        assert 'success' in response_dict

        # Test to_json
        response_json = response.to_json()
        print(f"JSON length: {len(response_json)} chars")

        assert response_json is not None
        assert len(response_json) > 0


# @pytest.mark.skipif(SKIP_REAL_TESTS, reason=SKIP_REASON)
class TestRealWorldCeleryTaskIntegration:
    """Test Celery task integration with mocked task state."""

    def test_celery_task_with_mocked_state(self):
        """Test Celery task execution with mocked task state updates."""
        from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            ProgressStage
        )

        # Collect state updates
        state_updates = []

        def mock_update_state(state, meta):
            """Mock update_state to capture progress updates."""
            state_updates.append({'state': state, 'meta': meta})
            print(f"  State update: {state} - {meta.get('message', '')}")

        # Prepare request
        request_dict = {
            'user_list': [TEST_USER_EMAIL],
            'timezone': TEST_TIMEZONE
        }

        print(f"\nExecuting Celery task with mocked state...")

        # Execute task function directly (not via Celery)
        # Use Celery's push_request to set up task context, then patch update_state
        summarize_jira_activity_task.push_request(id='test-task-id')
        try:
            with patch.object(summarize_jira_activity_task, 'update_state', mock_update_state):
                # Call the underlying function - __wrapped__ doesn't include 'self' param
                # because bind=True injects self at runtime
                result = summarize_jira_activity_task(
                    request_dict,
                    notify_on_complete=True
                )
        finally:
            summarize_jira_activity_task.pop_request()

        print(f"\nState updates received: {len(state_updates)}")
        for update in state_updates:
            print(f"  - {update['state']}")

        # Verify result
        assert result is not None
        assert 'total_users' in result
        assert 'success' in result

        # Verify state progression
        states = [u['state'] for u in state_updates]
        assert 'STARTED' in states
        assert 'SUMMARIZING' in states
        # Note: COMPLETED maps to SUCCESS in Celery

    def test_celery_task_request_parsing(self):
        """Test Celery task request parsing with various formats."""
        from qm_app.tasks.jira_activity_tasks import _parse_request

        # Test with full parameters
        request_dict = {
            'start_time': '2026-01-01T00:00:00',
            'end_time': '2026-01-10T23:59:59',
            'user_list': ['user@example.com'],
            'timezone': 'America/New_York'
        }

        request = _parse_request(request_dict)

        assert request.start_time == datetime(2026, 1, 1, 0, 0, 0)
        assert request.end_time == datetime(2026, 1, 10, 23, 59, 59)
        assert request.user_list == ['user@example.com']
        assert request.timezone == 'America/New_York'

        print(f"\nParsed request:")
        print(f"  Start: {request.start_time}")
        print(f"  End: {request.end_time}")
        print(f"  Users: {request.user_list}")
        print(f"  Timezone: {request.timezone}")

        # Test with minimal parameters (uses defaults)
        minimal_request = _parse_request({})

        assert minimal_request.start_time is None
        assert minimal_request.end_time is None
        assert minimal_request.user_list is None
        assert minimal_request.timezone == 'UTC'

        print(f"\nMinimal request parsed with defaults successfully")


# @pytest.mark.skipif(SKIP_REAL_TESTS, reason=SKIP_REASON)
class TestRealWorldProgressModels:
    """Test progress models with real data."""

    def test_progress_update_factories(self):
        """Test ProgressUpdate factory methods."""
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            ProgressUpdate,
            ProgressStage
        )

        # Test started factory
        started = ProgressUpdate.started(10, "Starting test")
        assert started.stage == ProgressStage.STARTED
        assert started.total_items == 10
        assert started.progress_percent == 0.0
        print(f"\nSTARTED: {started.to_dict()}")

        # Test fetching factory
        fetching = ProgressUpdate.fetching(3, 10, "user@example.com")
        assert fetching.stage == ProgressStage.FETCHING
        assert fetching.current_item == 3
        assert fetching.progress_percent == 15.0  # 3/10 * 50%
        print(f"FETCHING: {fetching.to_dict()}")

        # Test summarizing factory
        summarizing = ProgressUpdate.summarizing(5, 10, "user@example.com")
        assert summarizing.stage == ProgressStage.SUMMARIZING
        assert summarizing.progress_percent == 75.0  # 50 + 5/10 * 50%
        print(f"SUMMARIZING: {summarizing.to_dict()}")

        # Test completed factory
        completed = ProgressUpdate.completed(10, {'extra': 'data'})
        assert completed.stage == ProgressStage.COMPLETED
        assert completed.progress_percent == 100.0
        print(f"COMPLETED: {completed.to_dict()}")

        # Test failed factory
        failed = ProgressUpdate.failed("Test error", "user@example.com")
        assert failed.stage == ProgressStage.FAILED
        assert failed.error == "Test error"
        print(f"FAILED: {failed.to_dict()}")

    def test_progress_callback_exception_handling(self):
        """Test that callback exceptions don't interrupt processing."""
        from qm_app.services.jira_service.jira_activity_summary_service import (
            JiraActivitySummaryService
        )
        from qm_app.services.jira_service.models.jira_activity_summary_models import (
            JiraActivitySummaryRequest,
            ProgressUpdate
        )

        # Callback that raises exception
        def failing_callback(update: ProgressUpdate) -> None:
            raise RuntimeError("Intentional test error")

        service = JiraActivitySummaryService()
        request = JiraActivitySummaryRequest(
            user_list=[TEST_USER_EMAIL],
            timezone=TEST_TIMEZONE
        )

        print(f"\nTesting callback exception handling...")

        # Should complete without raising despite callback failure
        response = service.summarize_activity(request, on_progress=failing_callback)

        assert response is not None
        assert response.success is True
        print(f"Service completed successfully despite callback exceptions")


# =============================================================================
# Standalone Test Runner for IDE Debugging
# =============================================================================

def main():
    """
    Main function for direct debugging without pytest.

    Usage:
        python qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py

    You can set breakpoints in any test method and debug directly.
    """
    import asyncio

    print("=" * 70)
    print("Jira Activity Summary Service - Real World Integration Tests")
    print("=" * 70)

    # Initialize services
    from qm_app.services.jira_service.jira_activity_summary_service import (
        JiraActivitySummaryService
    )
    from qm_app.services.jira_service.models.jira_activity_summary_models import (
        JiraActivitySummaryRequest,
    )

    service = JiraActivitySummaryService()

    # Create test fixtures
    sample_request = JiraActivitySummaryRequest(
        user_list=[TEST_USER_EMAIL],
        timezone=TEST_TIMEZONE,
        start_time=datetime.now() - timedelta(days=7),
        end_time=datetime.now()
    )

    # Run tests in order
    test_instance = TestRealWorldJiraActivitySummaryService()

    # print("\n[1] Testing service initialization...")
    # test_instance.test_service_initialization(service)

    # print("\n[2] Testing sync summarization for single user...")
    # test_instance.test_summarize_activity_single_user_sync(service, sample_request)

    # print("\n[3] Testing summarization with progress callback...")
    # test_instance.test_summarize_activity_with_progress_callback(service, sample_request)

    # print("\n[4] Testing summarization for past week...")
    # test_instance.test_summarize_activity_past_week(service)

    # print("\n[5] Testing response serialization...")
    # test_instance.test_response_serialization(service, sample_request)

    # Async tests
    print("\n[6] Testing async summarization...")
    asyncio.run(test_instance.test_summarize_activity_single_user_async(service, sample_request))

    # Celery task tests
    celery_test = TestRealWorldCeleryTaskIntegration()

    print("\n[7] Testing Celery task request parsing...")
    celery_test.test_celery_task_request_parsing()

    print("\n[8] Testing Celery task with mocked state...")
    celery_test.test_celery_task_with_mocked_state()

    # Progress model tests
    progress_test = TestRealWorldProgressModels()

    print("\n[9] Testing progress update factories...")
    progress_test.test_progress_update_factories()

    print("\n[10] Testing callback exception handling...")
    progress_test.test_progress_callback_exception_handling()

    print("\n" + "=" * 70)
    print("All tests completed successfully!")
    print("=" * 70)


def run_single_test(test_name: str | None = None):
    """
    Run a single test for focused debugging.

    Args:
        test_name: Name of the test to run. Options:
            - 'init': test_service_initialization
            - 'sync': test_summarize_activity_single_user_sync
            - 'async': test_summarize_activity_single_user_async
            - 'progress': test_summarize_activity_with_progress_callback
            - 'multi': test_summarize_activity_multiple_users
            - 'week': test_summarize_activity_past_week
            - 'serialize': test_response_serialization
            - 'celery': test_celery_task_with_mocked_state
            - 'parse': test_celery_task_request_parsing
            - 'factories': test_progress_update_factories
            - 'exception': test_progress_callback_exception_handling
    """
    import asyncio
    from qm_app.services.jira_service.jira_activity_summary_service import (
        JiraActivitySummaryService
    )
    from qm_app.services.jira_service.models.jira_activity_summary_models import (
        JiraActivitySummaryRequest
    )

    service = JiraActivitySummaryService()
    sample_request = JiraActivitySummaryRequest(
        user_list=[TEST_USER_EMAIL],
        timezone=TEST_TIMEZONE
    )

    test_instance = TestRealWorldJiraActivitySummaryService()
    celery_test = TestRealWorldCeleryTaskIntegration()
    progress_test = TestRealWorldProgressModels()

    test_map = {
        'init': lambda: test_instance.test_service_initialization(service),
        'sync': lambda: test_instance.test_summarize_activity_single_user_sync(service, sample_request),
        'async': lambda: asyncio.run(
            test_instance.test_summarize_activity_single_user_async(service, sample_request)
        ),
        'progress': lambda: test_instance.test_summarize_activity_with_progress_callback(
            service, sample_request
        ),
        'multi': lambda: test_instance.test_summarize_activity_multiple_users(service),
        'week': lambda: test_instance.test_summarize_activity_past_week(service),
        'serialize': lambda: test_instance.test_response_serialization(service, sample_request),
        'celery': lambda: celery_test.test_celery_task_with_mocked_state(),
        'parse': lambda: celery_test.test_celery_task_request_parsing(),
        'factories': lambda: progress_test.test_progress_update_factories(),
        'exception': lambda: progress_test.test_progress_callback_exception_handling(),
    }

    if test_name and test_name in test_map:
        print(f"Running single test: {test_name}")
        test_map[test_name]()
    else:
        print(f"Available tests: {list(test_map.keys())}")
        print("Usage: run_single_test('sync')")


if __name__ == "__main__":
    # Enable real tests for direct execution
    os.environ['ENABLE_REAL_JIRA_TESTS'] = '1'

    # # Option 1: Run all tests
    main()

    # Option 2: Run a single test (uncomment and modify as needed)
    # run_single_test('week')

    # Option 3: Run via pytest (original behavior)
    # pytest.main([
    #     __file__,
    #     '-v',
    #     '-s',
    #     '--tb=short',
    #     '-k', 'test_service_initialization'
    # ])
