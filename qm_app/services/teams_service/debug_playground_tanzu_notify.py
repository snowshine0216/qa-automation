# File: qm_app/services/teams_service/debug_playground_tanzu_notify.py
"""
Playground script for testing Tanzu Helper Renewal Notifications.

This script allows testing the notification service with customized
fake responses without triggering actual Tanzu renewals.

Usage:
    # Activate virtual environment
    source .venv/bin/activate
    
    # Run from project root
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    python -m qm_app.services.teams_service.debug_playground_tanzu_notify
"""

import asyncio
import logging
import sys
import os
from datetime import datetime

# Add project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Setup Django (if running standalone)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
import django
django.setup()

from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    get_tanzu_helper_notification_service,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
    RenewalDetailItem,
    RenewalStatus,
)

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


# =============================================================================
# Fake Response Generators
# =============================================================================

def create_fake_success_response(pr_count: int = 2) -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with successful PRs.

    Args:
        pr_count: Number of successful PRs to include

    Returns:
        TanzuRenewalTriggerResponse with fake data and distinct PRs

    Note:
        Each PR has a unique environment name, cluster ID, and PR number
        to demonstrate the distinct PR feature clearly.
    """
    # Define distinctly different environment configurations
    environments = [
        {
            "name": "mci-u6btx-dev",
            "pr_number": 124,
            "expiry": "2026-04-08",
        },
        {
            "name": "mci-ac4b2-prod",
            "pr_number": 127,
            "expiry": "2026-04-15",
        },
        {
            "name": "mci-k9x3m-staging",
            "pr_number": 131,
            "expiry": "2026-04-22",
        },
        {
            "name": "mci-p7w2n-dev",
            "pr_number": 135,
            "expiry": "2026-05-01",
        },
    ]

    # Use only the requested number of environments
    selected = environments[:pr_count]

    details = [
        RenewalDetailItem(
            environment_name=env["name"],
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url=f"https://github.com/mstr-kiai/tanzu-whitelist/pull/{env['pr_number']}",
            pr_number=env["pr_number"],
            new_expiry=env["expiry"],
            error_message=None,
            skipped=False,
            skip_reason=None,
        )
        for env in selected
    ]

    return TanzuRenewalTriggerResponse(
        success=True,
        triggered_at=datetime.now().isoformat(),
        environments_checked=len(selected),
        renewals_triggered=len(selected),
        dry_run=False,
        details=details,
    )


def create_fake_failure_response(failure_count: int = 1) -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with failures.

    Args:
        failure_count: Number of failures to include

    Returns:
        TanzuRenewalTriggerResponse with fake failure data
    """
    details = [
        RenewalDetailItem(
            environment_name=f"mci-fail{i}-dev",
            success=False,
            status=RenewalStatus.FAILED,
            pr_url=None,
            pr_number=None,
            new_expiry=None,
            error_message=f"Test error {i}: GitHub API rate limit exceeded",
            skipped=False,
            skip_reason=None,
        )
        for i in range(failure_count)
    ]

    return TanzuRenewalTriggerResponse(
        success=False,
        triggered_at=datetime.now().isoformat(),
        environments_checked=failure_count,
        renewals_triggered=0,
        dry_run=False,
        details=details,
    )


def create_fake_mixed_response(
    success_count: int = 2,
    failure_count: int = 1
) -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with both successes and failures.

    Args:
        success_count: Number of successful PRs
        failure_count: Number of failures

    Returns:
        TanzuRenewalTriggerResponse with mixed data
    """
    success_details = [
        RenewalDetailItem(
            environment_name=f"mci-ok{i}-dev",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url=f"https://github.com/mstr-kiai/tanzu-whitelist/pull/{200 + i}",
            pr_number=200 + i,
            new_expiry="2026-04-08",
            error_message=None,
            skipped=False,
            skip_reason=None,
        )
        for i in range(success_count)
    ]

    failure_details = [
        RenewalDetailItem(
            environment_name=f"mci-err{i}-dev",
            success=False,
            status=RenewalStatus.FAILED,
            pr_url=None,
            pr_number=None,
            new_expiry=None,
            error_message=f"Test error: Connection timeout",
            skipped=False,
            skip_reason=None,
        )
        for i in range(failure_count)
    ]

    all_details = success_details + failure_details

    return TanzuRenewalTriggerResponse(
        success=failure_count == 0,
        triggered_at=datetime.now().isoformat(),
        environments_checked=len(all_details),
        renewals_triggered=success_count,
        dry_run=False,
        details=all_details,
    )


def create_dry_run_response() -> TanzuRenewalTriggerResponse:
    """
    Create a fake dry_run trigger response.

    Returns:
        TanzuRenewalTriggerResponse with dry_run=True
    """
    return TanzuRenewalTriggerResponse(
        success=True,
        triggered_at=datetime.now().isoformat(),
        environments_checked=2,
        renewals_triggered=0,
        dry_run=True,
        details=[
            RenewalDetailItem(
                environment_name="mci-dry1-dev",
                success=True,
                status=RenewalStatus.DRY_RUN,
                pr_url=None,
                pr_number=None,
                new_expiry="2026-04-08",
                error_message=None,
                skipped=True,
                skip_reason="Dry run mode",
            )
        ],
    )


def create_fake_duplicate_pr_response() -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with duplicate PRs (same PR URL for different environments).

    This simulates a scenario where multiple environments were renewed together
    in a single PR. The service should deduplicate and show only distinct PRs.

    Returns:
        TanzuRenewalTriggerResponse with 3 environments but only 2 distinct PRs
    """
    details = [
        # PR #124 covers env1 and env2 (duplicate)
        RenewalDetailItem(
            environment_name="mci-u6btx-dev",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
            pr_number=124,
            new_expiry="2026-04-08",
            error_message=None,
            skipped=False,
            skip_reason=None,
        ),
        RenewalDetailItem(
            environment_name="mci-u6btx-staging",  # Same PR as above!
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/124",  # Duplicate URL
            pr_number=124,
            new_expiry="2026-04-08",
            error_message=None,
            skipped=False,
            skip_reason=None,
        ),
        # PR #127 is unique
        RenewalDetailItem(
            environment_name="mci-ac4b2-prod",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/127",
            pr_number=127,
            new_expiry="2026-04-15",
            error_message=None,
            skipped=False,
            skip_reason=None,
        ),
    ]

    return TanzuRenewalTriggerResponse(
        success=True,
        triggered_at=datetime.now().isoformat(),
        environments_checked=3,
        renewals_triggered=3,
        dry_run=False,
        details=details,
    )


# =============================================================================
# Test Functions
# =============================================================================

async def test_success_notification():
    """Test sending success notification with 2 PRs."""
    logger.info("=" * 60)
    logger.info("Testing SUCCESS notification")
    logger.info("=" * 60)

    service = get_tanzu_helper_notification_service()
    response = create_fake_success_response(pr_count=2)

    result = await service.send_renewal_notification(response)

    logger.info(f"Result: {result}")
    return result


async def test_failure_notification():
    """Test sending failure notification."""
    logger.info("=" * 60)
    logger.info("Testing FAILURE notification")
    logger.info("=" * 60)

    service = get_tanzu_helper_notification_service()
    response = create_fake_failure_response(failure_count=1)

    result = await service.send_renewal_notification(response)

    logger.info(f"Result: {result}")
    return result


async def test_mixed_notification():
    """Test sending both success and failure notifications."""
    logger.info("=" * 60)
    logger.info("Testing MIXED notification (success + failure)")
    logger.info("=" * 60)

    service = get_tanzu_helper_notification_service()
    response = create_fake_mixed_response(success_count=2, failure_count=1)

    result = await service.send_renewal_notification(response)

    logger.info(f"Result: {result}")
    return result


async def test_dry_run_skip():
    """Test that dry_run skips notification."""
    logger.info("=" * 60)
    logger.info("Testing DRY RUN skip")
    logger.info("=" * 60)

    service = get_tanzu_helper_notification_service()
    response = create_dry_run_response()

    result = await service.send_renewal_notification(response)

    logger.info(f"Result: {result}")
    assert result.skipped_dry_run, "Should be skipped in dry_run mode"
    return result


async def test_force_send_in_dry_run():
    """Test force_send overrides dry_run."""
    logger.info("=" * 60)
    logger.info("Testing FORCE SEND in dry_run mode")
    logger.info("=" * 60)

    service = get_tanzu_helper_notification_service()
    response = create_dry_run_response()

    result = await service.send_renewal_notification(response, force_send=True)

    logger.info(f"Result: {result}")
    return result


async def test_duplicate_pr_deduplication():
    """
    Test that duplicate PRs are deduplicated in the notification.

    This simulates a scenario where multiple environments are renewed
    in a single PR. The adaptive card should show only distinct PRs.
    """
    logger.info("=" * 60)
    logger.info("Testing DUPLICATE PR DEDUPLICATION")
    logger.info("=" * 60)

    response = create_fake_duplicate_pr_response()

    # Test the model method directly
    all_prs = response.get_successful_prs()
    distinct_prs = response.get_distinct_prs()

    logger.info(f"Total environments with PR_CREATED: {len(all_prs)}")
    logger.info(f"Distinct PRs (by URL): {len(distinct_prs)}")

    for i, pr in enumerate(distinct_prs):
        logger.info(f"  PR {i + 1}: #{pr.pr_number} - {pr.environment_name}")

    assert len(all_prs) == 3, f"Expected 3 total, got {len(all_prs)}"
    assert len(distinct_prs) == 2, f"Expected 2 distinct, got {len(distinct_prs)}"

    # Also test the full notification flow
    service = get_tanzu_helper_notification_service()
    result = await service.send_renewal_notification(response)

    logger.info(f"Result: {result}")
    assert result.prs_notified == 2, f"Should notify 2 distinct PRs, got {result.prs_notified}"

    return result


async def run_all_tests():
    """Run all playground tests."""
    logger.info("\n" + "=" * 60)
    logger.info(" TANZU NOTIFICATION PLAYGROUND")
    logger.info("=" * 60 + "\n")

    results = {}

    # Run tests
    results['dry_run_skip'] = await test_dry_run_skip()
    results['duplicate_dedup'] = await test_duplicate_pr_deduplication()

    # Uncomment these to send real Teams notifications (ensure webhooks are configured)
    # results['success'] = await test_success_notification()
    # results['failure'] = await test_failure_notification()
    # results['mixed'] = await test_mixed_notification()

    # Summary
    logger.info("\n" + "=" * 60)
    logger.info(" TEST SUMMARY")
    logger.info("=" * 60)

    for name, result in results.items():
        status = "✅" if result.success or result.skipped_dry_run else "❌"
        logger.info(f"{status} {name}: {result.message}")

    return results


# =============================================================================
# Entry Point
# =============================================================================

if __name__ == "__main__":
    asyncio.run(run_all_tests())
