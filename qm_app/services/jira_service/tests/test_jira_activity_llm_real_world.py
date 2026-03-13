"""
Real-world integration tests for Jira Activity LLM Summary Service.

This file contains tests that can be run directly against live services.
Use with caution in production environments due to API costs.

Usage:
    # Run all tests
    python -m pytest qm_app/services/jira_service/tests/test_jira_activity_llm_real_world.py -v

    # Run main function directly (for IDE debugging)
    python qm_app/services/jira_service/tests/test_jira_activity_llm_real_world.py

Configuration:
    Set the following in the test to match your environment:
    - TEST_USER_EMAIL: A valid Jira user email
    - TEST_TIMEZONE: Your preferred timezone
"""

import asyncio
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path for standalone execution
project_root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(project_root))

# Django setup for standalone execution
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

# Now import project modules
from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService,
    get_jira_activity_summary_service
)
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    JiraIssueActivity,
    ProgressUpdate,
    ProgressStage
)
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

# =============================================================================
# Test Configuration - MODIFY THESE FOR YOUR ENVIRONMENT
# =============================================================================

# Replace with a valid Jira user email for testing
TEST_USER_EMAIL = "xuyin@microstrategy.com"  # PLACEHOLDER - replace with actual email

# Timezone for the test
TEST_TIMEZONE = "Asia/Shanghai"


# =============================================================================
# Test Functions
# =============================================================================

def test_llm_context_priority():
    """
    Test that LLM context uses latest_update + comments priority.

    This test verifies the key design requirement:
    - When latest_update AND user_comments exist, description should be skipped
    """
    print("\n" + "=" * 60)
    print("TEST: LLM Context Priority")
    print("=" * 60)

    # Create activity with both latest_update and comments
    issue_with_both = JiraIssueActivity(
        issue_key="TEST-1",
        summary="Test issue with priority context",
        description="This description should NOT appear in LLM context",
        latest_update="This is the latest update that SHOULD appear",
        user_comments=("User comment 1", "User comment 2")
    )

    context = issue_with_both.to_llm_context()

    print(f"\nIssue Context Output:")
    print("-" * 40)
    print(context)
    print("-" * 40)

    # Verify latest_update is in context
    assert "latest update that SHOULD appear" in context, \
        "ERROR: latest_update should be in context"
    print("✓ latest_update is in context")

    # Verify description is NOT in context
    assert "description should NOT appear" not in context, \
        "ERROR: description should NOT be in context when latest_update exists"
    print("✓ description is correctly excluded")

    # Verify user comments are in context
    assert "User comment 1" in context, "ERROR: user_comments should be in context"
    print("✓ user_comments are in context")

    print("\n✅ LLM Context Priority Test PASSED")


def test_object_based_batching():
    """
    Test that object-based batching handles issues with newlines correctly.

    This verifies the critical fix - text-based splitting would corrupt data.
    """
    print("\n" + "=" * 60)
    print("TEST: Object-Based Batching")
    print("=" * 60)

    service = JiraActivitySummaryService()

    # Create issues with newlines in their content
    issues = tuple([
        JiraIssueActivity(
            issue_key="PROJ-1",
            summary="Issue with newlines",
            description="This issue has\n\nmultiple paragraphs\n\nwith newlines",
            latest_update="Update also has\n\nnewlines in it"
        ),
        JiraIssueActivity(
            issue_key="PROJ-2",
            summary="Another issue with newlines",
            description="Description\n\nwith\n\nmany\n\nnewlines"
        ),
    ])

    # Force batching with low token limit
    batches = service._split_issues_into_batches(issues, effective_limit=100)

    print(f"\nNumber of batches created: {len(batches)}")

    # Verify issues are intact
    all_issues = [issue for batch in batches for issue in batch]
    print(f"Total issues preserved: {len(all_issues)}")

    assert len(all_issues) == 2, "All issues should be preserved"

    # Verify content integrity
    issue1 = next(i for i in all_issues if i.issue_key == "PROJ-1")
    assert "\n\nmultiple paragraphs" in issue1.description, \
        "Newlines should be preserved in issue content"
    print("✓ Issue content with newlines preserved")

    print("\n✅ Object-Based Batching Test PASSED")


async def test_generate_summary_async():
    """
    Test full LLM summary generation with real Jira data.

    NOTE: This test makes real API calls to Jira and LLM services.
    It will incur costs and should be run sparingly.
    """
    print("\n" + "=" * 60)
    print("TEST: LLM Summary Generation (Real-World)")
    print("=" * 60)

    # Progress callback for tracking
    def progress_callback(update: ProgressUpdate):
        print(f"  [{update.stage.value}] {update.progress_percent:.1f}% - {update.message}")

    service = JiraActivitySummaryService()

    # Create request for last 7 days
    request = JiraActivitySummaryRequest(
        # user_list=[TEST_USER_EMAIL],
        timezone=TEST_TIMEZONE,
        start_time=datetime.now() - timedelta(days=7),
        end_time=datetime.now()
    )

    print(f"\nGenerating summary for: {TEST_USER_EMAIL}")
    print(f"Time range: {request.start_time} to {request.end_time}")
    print(f"Timezone: {request.timezone}")
    print("-" * 40)

    try:
        response = await service.summarize_activity_async(
            request=request,
            on_progress=progress_callback
        )

        print(f"\n{'=' * 40}")
        print("RESULTS")
        print(f"{'=' * 40}")
        print(f"Success: {response.success}")
        print(f"Total Users: {response.total_users}")
        print(f"Total Non-Customer Issues: {response.total_non_customer_issues}")
        print(f"Total Customer Issues: {response.total_customer_issues}")

        if response.user_summaries:
            summary = response.user_summaries[0]
            print(f"\nUser Summary for {summary.user_email}:")
            print(f"  Non-Customer Issues: {summary.non_customer_count}")
            print(f"  Customer Issues: {summary.customer_count}")
            print(f"  Summary: {summary.summary[:200] if summary.summary else 'N/A'}...")
            print(f"  Key Activities: {summary.key_activities}")
            print(f"  Non-Customer Summary: {summary.non_customer_summary}")
            print(f"  Customer Summary: {summary.customer_summary}")

        print(f"\nCost Metrics:")
        metrics = response.cost_metrics
        print(f"  Prompt Tokens: {metrics.prompt_tokens}")
        print(f"  Completion Tokens: {metrics.completion_tokens}")
        print(f"  Total Tokens: {metrics.total_tokens}")
        print(f"  LLM Calls: {metrics.llm_calls_count}")
        print(f"  Response Time: {metrics.response_time_total_ms}ms")
        print(f"  Model: {metrics.model_used}")
        print(f"  Estimated Cost: ${metrics.estimated_cost_usd:.6f}")

        print("\n✅ LLM Summary Generation Test PASSED")
        return response

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        raise


def test_cost_metrics_aggregation():
    """Test that cost metrics aggregate correctly across multiple calls."""
    print("\n" + "=" * 60)
    print("TEST: Cost Metrics Aggregation")
    print("=" * 60)

    metrics1 = ActivitySummaryCostMetrics(
        prompt_tokens=1000,
        completion_tokens=500,
        total_tokens=1500,
        llm_calls_count=1,
        response_time_total_ms=2000,
        model_used="gpt-4o",
        estimated_cost_usd=0.005
    )

    metrics2 = ActivitySummaryCostMetrics(
        prompt_tokens=800,
        completion_tokens=400,
        total_tokens=1200,
        llm_calls_count=1,
        response_time_total_ms=1500,
        model_used="gpt-4o",
        estimated_cost_usd=0.004
    )

    metrics1.add_metrics(metrics2)

    print(f"Aggregated Metrics:")
    print(f"  Prompt Tokens: {metrics1.prompt_tokens} (expected: 1800)")
    print(f"  Completion Tokens: {metrics1.completion_tokens} (expected: 900)")
    print(f"  Total Tokens: {metrics1.total_tokens} (expected: 2700)")
    print(f"  LLM Calls: {metrics1.llm_calls_count} (expected: 2)")
    print(f"  Response Time: {metrics1.response_time_total_ms}ms (expected: 3500)")
    print(f"  Estimated Cost: ${metrics1.estimated_cost_usd:.6f} (expected: $0.009)")

    assert metrics1.prompt_tokens == 1800
    assert metrics1.completion_tokens == 900
    assert metrics1.total_tokens == 2700
    assert metrics1.llm_calls_count == 2
    assert metrics1.response_time_total_ms == 3500
    assert abs(metrics1.estimated_cost_usd - 0.009) < 0.0001

    print("\n✅ Cost Metrics Aggregation Test PASSED")


# =============================================================================
# Main Entry Point for IDE Debugging
# =============================================================================

def main():
    """
    Main function for running tests directly.

    Usage:
        python qm_app/services/jira_service/tests/test_jira_activity_llm_real_world.py
    """
    print("=" * 60)
    print("JIRA ACTIVITY LLM SUMMARY - Real World Tests")
    print("=" * 60)

    # Run synchronous tests first
    test_llm_context_priority()
    test_object_based_batching()
    test_cost_metrics_aggregation()

    # Run async test
    print("\n" + "=" * 60)
    print("Running Async LLM Test...")
    print("NOTE: This test makes real API calls and may incur costs.")
    print("=" * 60)

    # Ask for confirmation before running expensive test
    user_input = input("\nRun LLM test against real APIs? (y/N): ")
    if user_input.lower() == 'y':
        asyncio.run(test_generate_summary_async())
    else:
        print("Skipping LLM test.")

    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
