# File: qm_app/services/teams_service/tests/test_tanzu_renewal_notification_model.py
"""
Unit Tests for Tanzu Renewal Notification Pydantic Models

Tests for RenewalDetailItem, TanzuRenewalTriggerResponse, and helper methods.
"""

import pytest
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    RenewalDetailItem,
    RenewalStatus,
    TanzuRenewalTriggerResponse,
    TanzuNotifyRequest,
    TanzuNotificationResult,
)


# =============================================================================
# Test RenewalDetailItem
# =============================================================================


class TestRenewalDetailItem:
    """Test RenewalDetailItem Pydantic model."""

    def test_get_pr_link_markdown_with_valid_pr(self):
        """
        GIVEN: RenewalDetailItem with pr_url and pr_number
        WHEN: Calling get_pr_link_markdown()
        THEN: Returns markdown formatted link "[#124](https://...)"
        """
        detail = RenewalDetailItem(
            environment_name="mci-test-dev",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
            pr_number=124,
        )

        result = detail.get_pr_link_markdown()

        assert result == "[#124](https://github.com/mstr-kiai/tanzu-whitelist/pull/124)"

    def test_get_pr_link_markdown_without_pr(self):
        """
        GIVEN: RenewalDetailItem without pr_url
        WHEN: Calling get_pr_link_markdown()
        THEN: Returns "—" dash
        """
        detail = RenewalDetailItem(
            environment_name="mci-test-dev",
            success=False,
            status=RenewalStatus.FAILED,
        )

        result = detail.get_pr_link_markdown()

        assert result == "—"

    def test_is_pr_created_success(self):
        """
        GIVEN: RenewalDetailItem with status=PR_CREATED and success=True
        WHEN: Calling is_pr_created()
        THEN: Returns True
        """
        detail = RenewalDetailItem(
            environment_name="mci-test-dev",
            success=True,
            status=RenewalStatus.PR_CREATED,
        )

        assert detail.is_pr_created() is True

    def test_is_pr_created_failed(self):
        """
        GIVEN: RenewalDetailItem with status=FAILED
        WHEN: Calling is_pr_created()
        THEN: Returns False
        """
        detail = RenewalDetailItem(
            environment_name="mci-test-dev",
            success=False,
            status=RenewalStatus.FAILED,
        )

        assert detail.is_pr_created() is False

    def test_is_pr_created_false_when_success_false(self):
        """
        GIVEN: RenewalDetailItem with status=PR_CREATED but success=False
        WHEN: Calling is_pr_created()
        THEN: Returns False (both conditions must be met)
        """
        detail = RenewalDetailItem(
            environment_name="mci-test-dev",
            success=False,
            status=RenewalStatus.PR_CREATED,
        )

        assert detail.is_pr_created() is False


# =============================================================================
# Test TanzuRenewalTriggerResponse
# =============================================================================


class TestTanzuRenewalTriggerResponse:
    """Test TanzuRenewalTriggerResponse Pydantic model."""

    def test_get_successful_prs_filters_correctly(self):
        """
        GIVEN: Response with 2 success PRs and 1 failure
        WHEN: Calling get_successful_prs()
        THEN: Returns list with only 2 successful items
        """
        response = TanzuRenewalTriggerResponse(
            success=True,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=3,
            renewals_triggered=2,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",
                    pr_number=1,
                ),
                RenewalDetailItem(
                    environment_name="env2",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/2",
                    pr_number=2,
                ),
                RenewalDetailItem(
                    environment_name="env3",
                    success=False,
                    status=RenewalStatus.FAILED,
                ),
            ],
        )

        successful_prs = response.get_successful_prs()

        assert len(successful_prs) == 2
        assert all(pr.is_pr_created() for pr in successful_prs)

    def test_get_failed_renewals_excludes_skipped(self):
        """
        GIVEN: Response with 1 failure and 1 skipped
        WHEN: Calling get_failed_renewals()
        THEN: Returns list with only 1 failed item (excludes skipped)
        """
        response = TanzuRenewalTriggerResponse(
            success=False,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=2,
            renewals_triggered=0,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=False,
                    status=RenewalStatus.FAILED,
                    error_message="Error",
                ),
                RenewalDetailItem(
                    environment_name="env2",
                    success=True,
                    status=RenewalStatus.SKIPPED,
                    skipped=True,
                    skip_reason="Not needed",
                ),
            ],
        )

        failed = response.get_failed_renewals()

        assert len(failed) == 1
        assert failed[0].status == RenewalStatus.FAILED

    def test_is_dry_run_returns_correct_value(self):
        """
        GIVEN: Response with dry_run=True
        WHEN: Calling is_dry_run()
        THEN: Returns True
        """
        response = TanzuRenewalTriggerResponse(
            success=True,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=0,
            renewals_triggered=0,
            dry_run=True,
            details=[],
        )

        assert response.is_dry_run() is True

    def test_has_successful_prs_true_when_exists(self):
        """
        GIVEN: Response with at least one successful PR
        WHEN: Calling has_successful_prs()
        THEN: Returns True
        """
        response = TanzuRenewalTriggerResponse(
            success=True,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=1,
            renewals_triggered=1,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",
                    pr_number=1,
                ),
            ],
        )

        assert response.has_successful_prs() is True

    def test_has_successful_prs_false_when_empty(self):
        """
        GIVEN: Response with no successful PRs
        WHEN: Calling has_successful_prs()
        THEN: Returns False
        """
        response = TanzuRenewalTriggerResponse(
            success=False,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=1,
            renewals_triggered=0,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=False,
                    status=RenewalStatus.FAILED,
                ),
            ],
        )

        assert response.has_successful_prs() is False

    def test_get_distinct_prs_deduplicates_by_url(self):
        """
        GIVEN: Response with 2 environments pointing to same PR URL
        WHEN: Calling get_distinct_prs()
        THEN: Returns only 1 distinct PR
        """
        response = TanzuRenewalTriggerResponse(
            success=True,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=2,
            renewals_triggered=2,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",
                    pr_number=1,
                ),
                RenewalDetailItem(
                    environment_name="env2",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",  # Same URL!
                    pr_number=1,
                ),
            ],
        )

        distinct_prs = response.get_distinct_prs()

        assert len(distinct_prs) == 1
        assert distinct_prs[0].pr_url == "https://github.com/test/pr/1"

    def test_get_distinct_prs_returns_all_unique_prs(self):
        """
        GIVEN: Response with 3 environments each with different PR URLs
        WHEN: Calling get_distinct_prs()
        THEN: Returns all 3 distinct PRs
        """
        response = TanzuRenewalTriggerResponse(
            success=True,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=3,
            renewals_triggered=3,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",
                    pr_number=1,
                ),
                RenewalDetailItem(
                    environment_name="env2",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/2",
                    pr_number=2,
                ),
                RenewalDetailItem(
                    environment_name="env3",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/3",
                    pr_number=3,
                ),
            ],
        )

        distinct_prs = response.get_distinct_prs()

        assert len(distinct_prs) == 3

    def test_get_distinct_prs_preserves_order(self):
        """
        GIVEN: Response with multiple PRs including duplicates
        WHEN: Calling get_distinct_prs()
        THEN: Returns PRs in their original order (first occurrence kept)
        """
        response = TanzuRenewalTriggerResponse(
            success=True,
            triggered_at="2026-02-08T10:00:00Z",
            environments_checked=4,
            renewals_triggered=4,
            details=[
                RenewalDetailItem(
                    environment_name="env1",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",
                    pr_number=1,
                ),
                RenewalDetailItem(
                    environment_name="env2",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/2",
                    pr_number=2,
                ),
                RenewalDetailItem(
                    environment_name="env3",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/1",  # Duplicate of PR #1
                    pr_number=1,
                ),
                RenewalDetailItem(
                    environment_name="env4",
                    success=True,
                    status=RenewalStatus.PR_CREATED,
                    pr_url="https://github.com/test/pr/3",
                    pr_number=3,
                ),
            ],
        )

        distinct_prs = response.get_distinct_prs()

        assert len(distinct_prs) == 3
        assert distinct_prs[0].pr_number == 1
        assert distinct_prs[1].pr_number == 2
        assert distinct_prs[2].pr_number == 3
        assert distinct_prs[0].environment_name == "env1"  # First occurrence kept


# =============================================================================
# Test TanzuNotificationResult
# =============================================================================


class TestTanzuNotificationResult:
    """Test TanzuNotificationResult dataclass."""

    def test_result_initialization_with_defaults(self):
        """
        GIVEN: TanzuNotificationResult created with minimal args
        WHEN: Initializing with just success flag
        THEN: Uses default values for other fields
        """
        result = TanzuNotificationResult(success=True)

        assert result.success is True
        assert result.success_cards_sent == 0
        assert result.failure_cards_sent == 0
        assert result.prs_notified == 0
        assert result.failures_notified == 0
        assert result.message == ""
        assert result.errors == []
        assert result.skipped_dry_run is False
