# File: qm_app/services/teams_service/tests/test_tanzu_helper_notification_service.py
"""
Unit Tests for TanzuHelperRenewNotificationService

Tests for notification skip logic, success/failure card building, and full flow.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    TanzuHelperRenewNotificationService,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
    RenewalDetailItem,
    RenewalStatus,
)
from qm_app.services.teams_service.models.tanzu_notification_config import (
    TanzuNotificationConfig,
)


# =============================================================================
# Fixtures / Helpers
# =============================================================================

def _make_config(**overrides) -> TanzuNotificationConfig:
    """Create a TanzuNotificationConfig with sensible test defaults."""
    defaults = dict(
        enabled=True,
        notify_owner=False,
        webhook_url="https://test-tanzu.webhook/success",
        reviewers=["reviewer1@example.com", "reviewer2@example.com"],
        admins=["admin1@example.com", "admin2@example.com", "admin3@example.com"],
        default_webhook_url="https://test-default.webhook/failure",
        default_notifier="notifier@example.com",
    )
    defaults.update(overrides)
    return TanzuNotificationConfig(**defaults)


def _make_service(config: TanzuNotificationConfig | None = None) -> TanzuHelperRenewNotificationService:
    """Create a service instance with mocked dependencies."""
    with patch.object(TanzuHelperRenewNotificationService, '__init__', lambda self: None):
        service = TanzuHelperRenewNotificationService()
    service._teams_service = MagicMock()
    service._teams_service.post_adaptive_card = AsyncMock(return_value=True)
    service._config = config or _make_config()
    return service


def _make_success_detail(env_name: str = "mci-test-dev", pr_number: int = 124) -> RenewalDetailItem:
    """Create a successful RenewalDetailItem."""
    return RenewalDetailItem(
        environment_name=env_name,
        success=True,
        status=RenewalStatus.PR_CREATED,
        pr_url=f"https://github.com/mstr-kiai/tanzu-whitelist/pull/{pr_number}",
        pr_number=pr_number,
        new_expiry="2026-04-08",
    )


def _make_failure_detail(env_name: str = "mci-fail-dev", error: str = "GitHub API rate limit exceeded") -> RenewalDetailItem:
    """Create a failed RenewalDetailItem."""
    return RenewalDetailItem(
        environment_name=env_name,
        success=False,
        status=RenewalStatus.FAILED,
        error_message=error,
    )


def _make_trigger_response(
    success_count: int = 0,
    failure_count: int = 0,
    dry_run: bool = False,
    skipped_count: int = 0,
) -> TanzuRenewalTriggerResponse:
    """Create a TanzuRenewalTriggerResponse with configurable counts."""
    details = []

    for i in range(success_count):
        details.append(_make_success_detail(f"mci-ok{i}-dev", pr_number=100 + i))

    for i in range(failure_count):
        details.append(_make_failure_detail(f"mci-fail{i}-dev", f"Error {i}"))

    for i in range(skipped_count):
        details.append(RenewalDetailItem(
            environment_name=f"mci-skip{i}-dev",
            success=True,
            status=RenewalStatus.SKIPPED,
            skipped=True,
            skip_reason="Not needed",
        ))

    return TanzuRenewalTriggerResponse(
        success=failure_count == 0,
        triggered_at="2026-02-08T10:00:00Z",
        environments_checked=len(details),
        renewals_triggered=success_count,
        dry_run=dry_run,
        details=details,
    )


# =============================================================================
# Test: Notification Skip Logic
# =============================================================================


class TestTanzuHelperNotificationServiceSkipLogic:
    """Test notification skip logic."""

    @pytest.mark.asyncio
    async def test_skips_notification_in_dry_run_mode(self):
        """
        GIVEN: Trigger response with dry_run=True
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with skipped_dry_run=True and no cards sent
        """
        service = _make_service()
        response = _make_trigger_response(success_count=2, dry_run=True)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.skipped_dry_run is True
        assert result.success_cards_sent == 0
        assert result.failure_cards_sent == 0
        assert "Dry run" in result.message

    @pytest.mark.asyncio
    async def test_force_send_overrides_dry_run(self):
        """
        GIVEN: Trigger response with dry_run=True and force_send=True
        WHEN: Calling send_renewal_notification()
        THEN: Sends notification despite dry_run
        """
        service = _make_service()
        response = _make_trigger_response(success_count=2, dry_run=True)

        result = await service.send_renewal_notification(response, force_send=True)

        # Should NOT be skipped — force_send overrides dry_run
        assert result.skipped_dry_run is False
        assert result.success_cards_sent == 1
        service._teams_service.post_adaptive_card.assert_called()

    @pytest.mark.asyncio
    async def test_skips_when_disabled_in_config(self):
        """
        GIVEN: Config with enabled=False
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with message about disabled
        """
        config = _make_config(enabled=False)
        service = _make_service(config)
        response = _make_trigger_response(success_count=2)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.success_cards_sent == 0
        assert "disabled" in result.message.lower()

    @pytest.mark.asyncio
    async def test_skips_when_no_prs_and_no_failures(self):
        """
        GIVEN: Trigger response with only skipped items
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with 0 cards sent
        """
        service = _make_service()
        response = _make_trigger_response(skipped_count=3)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.success_cards_sent == 0
        assert result.failure_cards_sent == 0
        assert "No PRs or failures" in result.message


# =============================================================================
# Test: Success Card Building
# =============================================================================


class TestTanzuHelperNotificationServiceSuccessCards:
    """Test success card building and posting."""

    @pytest.mark.asyncio
    async def test_sends_success_card_to_tanzu_helper_webhook(self):
        """
        GIVEN: Trigger response with 2 successful PRs
        WHEN: Calling send_renewal_notification()
        THEN: Posts card to tanzu_helper webhook_url
        """
        service = _make_service()
        response = _make_trigger_response(success_count=2)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.success_cards_sent == 1
        assert result.prs_notified == 2

        # Verify post_adaptive_card was called with the success webhook URL
        call_kwargs = service._teams_service.post_adaptive_card.call_args
        assert call_kwargs.kwargs['webhook_url'] == "https://test-tanzu.webhook/success"

    def test_build_success_card_includes_header(self):
        """
        GIVEN: List of successful PRs
        WHEN: Calling _build_success_card_body()
        THEN: Card contains header "Tanzu Renewal PRs Waiting for Merge"
        """
        service = _make_service()
        prs = [_make_success_detail()]

        card_body = service._build_success_card_body(prs, "2026-02-08T10:00:00Z")

        # First element should be the header TextBlock
        header = card_body[0]
        assert header["type"] == "TextBlock"
        assert "Tanzu Renewal PRs Waiting for Merge" in header["text"]

    def test_build_success_card_lists_all_prs(self):
        """
        GIVEN: List of 3 successful PRs
        WHEN: Calling _build_success_card_body()
        THEN: Card body contains PR rows (ColumnSets)
        """
        service = _make_service()
        prs = [
            _make_success_detail("env1", 101),
            _make_success_detail("env2", 102),
            _make_success_detail("env3", 103),
        ]

        card_body = service._build_success_card_body(prs, "2026-02-08T10:00:00Z")

        # Count ColumnSet elements (table header + 3 PR rows)
        column_sets = [el for el in card_body if el.get("type") == "ColumnSet"]
        # 1 header row + 3 PR data rows = 4 ColumnSets
        assert len(column_sets) == 4

    def test_build_pr_row_uses_green_color(self):
        """
        GIVEN: Successful PR detail
        WHEN: Calling _build_pr_row()
        THEN: Row uses "Good" color (green)
        """
        service = _make_service()
        pr = _make_success_detail()

        row = service._build_pr_row(pr)

        # The row is a ColumnSet with columns; the PR link column should have "Good" color
        assert row["type"] == "ColumnSet"
        # Find the column with the PR link (second column, index 1)
        pr_column = row["columns"][1]
        pr_text_block = pr_column["items"][0]
        assert pr_text_block.get("color") == "Good"

    def test_build_reviewer_section_shows_all_reviewers(self):
        """
        GIVEN: Config with 2 reviewers
        WHEN: Calling _build_reviewer_section()
        THEN: Section contains all 2 reviewer names
        """
        service = _make_service()

        section = service._build_reviewer_section()

        assert section["type"] == "TextBlock"
        assert "✅ Please Approve:" in section["text"]
        assert "Reviewer1" in section["text"]
        assert "Reviewer2" in section["text"]

    def test_build_admin_section_shows_all_admins(self):
        """
        GIVEN: Config with 3 admins
        WHEN: Calling _build_admin_section()
        THEN: Section contains all 3 admin names
        """
        service = _make_service()

        section = service._build_admin_section()

        assert section["type"] == "TextBlock"
        assert "🔀 Please Merge After Approved:" in section["text"]
        assert "Admin1" in section["text"]
        assert "Admin2" in section["text"]
        assert "Admin3" in section["text"]

    def test_build_reviewer_section_plain_text_when_notify_owner_false(self):
        """
        GIVEN: Config with notify_owner=False
        WHEN: Calling _build_reviewer_section()
        THEN: Reviewers shown as plain text (no @mention)
        """
        config = _make_config(notify_owner=False)
        service = _make_service(config)

        section = service._build_reviewer_section()

        assert "<at>" not in section["text"]
        assert "✅ Please Approve:" in section["text"]

    def test_build_admin_section_plain_text_when_notify_owner_false(self):
        """
        GIVEN: Config with notify_owner=False
        WHEN: Calling _build_admin_section()
        THEN: Admins shown as plain text (no @mention)
        """
        config = _make_config(notify_owner=False)
        service = _make_service(config)

        section = service._build_admin_section()

        assert "<at>" not in section["text"]
        assert "🔀 Please Merge After Approved:" in section["text"]

    def test_build_reviewer_section_with_mention_when_notify_owner_true(self):
        """
        GIVEN: Config with notify_owner=True
        WHEN: Calling _build_reviewer_section()
        THEN: Reviewers shown with <at> tags for @mention
        """
        config = _make_config(notify_owner=True)
        service = _make_service(config)

        section = service._build_reviewer_section()

        assert "<at>" in section["text"]
        assert "</at>" in section["text"]
        assert "✅ Please Approve:" in section["text"]

    def test_build_admin_section_with_mention_when_notify_owner_true(self):
        """
        GIVEN: Config with notify_owner=True
        WHEN: Calling _build_admin_section()
        THEN: Admins shown with <at> tags for @mention
        """
        config = _make_config(notify_owner=True)
        service = _make_service(config)

        section = service._build_admin_section()

        assert "<at>" in section["text"]
        assert "</at>" in section["text"]
        assert "🔀 Please Merge After Approved:" in section["text"]

    def test_build_reviewer_section_not_configured(self):
        """
        GIVEN: Config with no reviewers
        WHEN: Calling _build_reviewer_section()
        THEN: Shows "Not configured" message
        """
        config = _make_config(reviewers=[])
        service = _make_service(config)

        section = service._build_reviewer_section()

        assert "Not configured" in section["text"]

    def test_build_admin_section_not_configured(self):
        """
        GIVEN: Config with no admins
        WHEN: Calling _build_admin_section()
        THEN: Shows "Not configured" message
        """
        config = _make_config(admins=[])
        service = _make_service(config)

        section = service._build_admin_section()

        assert "Not configured" in section["text"]

    def test_build_reviewer_section_contains_please_approve(self):
        """
        GIVEN: Config with reviewers
        WHEN: Calling _build_reviewer_section()
        THEN: Text contains "✅ Please Approve:"
        """
        service = _make_service()

        section = service._build_reviewer_section()

        assert "✅ Please Approve:" in section["text"]

    def test_build_admin_section_contains_please_merge(self):
        """
        GIVEN: Config with admins
        WHEN: Calling _build_admin_section()
        THEN: Text contains "🔀 Please Merge After Approved:"
        """
        service = _make_service()

        section = service._build_admin_section()

        assert "🔀 Please Merge After Approved:" in section["text"]

    def test_build_success_card_actions(self):
        """
        GIVEN: Service instance
        WHEN: Calling _build_success_card_actions()
        THEN: Returns action with link to GitHub PRs
        """
        service = _make_service()

        actions = service._build_success_card_actions()

        assert len(actions) == 1
        assert actions[0]["type"] == "Action.OpenUrl"
        assert "github.com" in actions[0]["url"]
        assert actions[0]["title"] == "View All PRs in GitHub"

    def test_success_card_body_has_reviewer_and_admin_sections(self):
        """
        GIVEN: List of successful PRs
        WHEN: Calling _build_success_card_body()
        THEN: Card body contains both reviewer and admin sections
        """
        service = _make_service()
        prs = [_make_success_detail()]

        card_body = service._build_success_card_body(prs, "2026-02-08T10:00:00Z")

        # Convert card_body to string to search for both sections
        card_body_str = str(card_body)
        assert "✅ Please Approve:" in card_body_str
        assert "🔀 Please Merge After Approved:" in card_body_str

    def test_mention_entities_includes_both_reviewers_and_admins(self):
        """
        GIVEN: Config with 2 reviewers and 3 admins
        WHEN: Calling _build_all_mention_entities()
        THEN: Returns 5 total entities (2 + 3)
        """
        service = _make_service()

        entities = service._build_all_mention_entities()

        assert len(entities) == 5  # 2 reviewers + 3 admins
        for entity in entities:
            assert entity["type"] == "mention"


# =============================================================================
# Test: Failure Card Building
# =============================================================================


class TestTanzuHelperNotificationServiceFailureCards:
    """Test failure card building and posting."""

    @pytest.mark.asyncio
    async def test_sends_failure_card_to_default_webhook(self):
        """
        GIVEN: Trigger response with 1 failed renewal
        WHEN: Calling send_renewal_notification()
        THEN: Posts card to teams.default_webhook_url
        """
        service = _make_service()
        response = _make_trigger_response(failure_count=1)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.failure_cards_sent == 1
        assert result.failures_notified == 1

        # Verify post_adaptive_card was called with default webhook
        call_kwargs = service._teams_service.post_adaptive_card.call_args
        assert call_kwargs.kwargs['webhook_url'] == "https://test-default.webhook/failure"

    def test_build_failure_card_uses_red_color(self):
        """
        GIVEN: Failed renewal detail
        WHEN: Calling _build_failure_row()
        THEN: Row uses "Attention" color (red)
        """
        service = _make_service()
        failure = _make_failure_detail()

        row = service._build_failure_row(failure)

        assert row["type"] == "ColumnSet"
        # The error column (index 1) should have "Attention" color
        error_column = row["columns"][1]
        error_text_block = error_column["items"][0]
        assert error_text_block.get("color") == "Attention"

    def test_build_failure_card_includes_error_message(self):
        """
        GIVEN: Failed renewal with error_message
        WHEN: Calling _build_failure_row()
        THEN: Row includes the error message
        """
        service = _make_service()
        failure = _make_failure_detail(error="Connection refused")

        row = service._build_failure_row(failure)

        error_column = row["columns"][1]
        error_text = error_column["items"][0]["text"]
        assert "Connection refused" in error_text

    def test_build_failure_row_unknown_error_when_no_message(self):
        """
        GIVEN: Failed renewal with no error_message
        WHEN: Calling _build_failure_row()
        THEN: Row shows "Unknown error"
        """
        service = _make_service()
        failure = RenewalDetailItem(
            environment_name="mci-test-dev",
            success=False,
            status=RenewalStatus.FAILED,
            error_message=None,
        )

        row = service._build_failure_row(failure)

        error_column = row["columns"][1]
        error_text = error_column["items"][0]["text"]
        assert error_text == "Unknown error"

    def test_build_notifier_mention_creates_correct_entities(self):
        """
        GIVEN: Config with default_notifier
        WHEN: Calling _build_notifier_mention()
        THEN: Returns correct msteams.entities structure for @mention
        """
        service = _make_service()

        text_block, entities = service._build_notifier_mention()

        assert "<at>" in text_block["text"]
        assert len(entities) == 1
        assert entities[0]["type"] == "mention"

    def test_build_notifier_mention_no_notifier(self):
        """
        GIVEN: Config with no default_notifier
        WHEN: Calling _build_notifier_mention()
        THEN: Returns "No notifier configured" message and empty entities
        """
        config = _make_config(default_notifier="")
        service = _make_service(config)

        text_block, entities = service._build_notifier_mention()

        assert "No notifier configured" in text_block["text"]
        assert entities == []

    def test_build_failure_card_body_includes_header(self):
        """
        GIVEN: Failed renewals
        WHEN: Calling _build_failure_card_body()
        THEN: Card has attention-colored header
        """
        service = _make_service()
        failures = [_make_failure_detail()]

        card_body = service._build_failure_card_body(failures, "2026-02-08T10:00:00Z")

        header = card_body[0]
        assert "Tanzu Renewal Failures" in header["text"]
        assert header.get("color") == "Attention"


# =============================================================================
# Test: Email-to-Name Conversion
# =============================================================================


class TestEmailToName:
    """Test email to display name conversion."""

    def test_simple_username(self):
        service = _make_service()
        assert service._email_to_name("jmao@microstrategy.com") == "Jmao"

    def test_email_without_domain(self):
        service = _make_service()
        assert service._email_to_name("admin@example.com") == "Admin"


# =============================================================================
# Test: Result Message Building
# =============================================================================


class TestBuildResultMessage:
    """Test result message building."""

    def test_success_only(self):
        service = _make_service()
        msg = service._build_result_message(1, 0, 3, 0)
        assert "1 success card with 3 PRs" in msg

    def test_failure_only(self):
        service = _make_service()
        msg = service._build_result_message(0, 1, 0, 2)
        assert "1 failure card with 2 failures" in msg

    def test_both_success_and_failure(self):
        service = _make_service()
        msg = service._build_result_message(1, 1, 3, 2)
        assert "success card" in msg
        assert "failure card" in msg

    def test_no_cards(self):
        service = _make_service()
        msg = service._build_result_message(0, 0, 0, 0)
        assert msg == "No cards sent"


# =============================================================================
# Test: Integration / Full Flow
# =============================================================================


class TestTanzuHelperNotificationServiceIntegration:
    """Integration tests for full notification flow."""

    @pytest.mark.asyncio
    async def test_full_flow_with_both_success_and_failure(self):
        """
        GIVEN: Trigger response with 2 successes and 1 failure
        WHEN: Calling send_renewal_notification()
        THEN: Sends 1 success card and 1 failure card
        """
        service = _make_service()
        response = _make_trigger_response(success_count=2, failure_count=1)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.success_cards_sent == 1
        assert result.failure_cards_sent == 1
        assert result.prs_notified == 2
        assert result.failures_notified == 1
        # post_adaptive_card called twice: once for success, once for failure
        assert service._teams_service.post_adaptive_card.call_count == 2

    @pytest.mark.asyncio
    async def test_handles_webhook_failure_gracefully(self):
        """
        GIVEN: TeamsBaseService.post_adaptive_card returns False
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with errors list populated
        """
        service = _make_service()
        service._teams_service.post_adaptive_card = AsyncMock(return_value=False)
        response = _make_trigger_response(success_count=1)

        result = await service.send_renewal_notification(response)

        assert result.success is False
        assert result.success_cards_sent == 0
        assert len(result.errors) > 0
        assert "Failed to post success card" in result.errors[0]

    @pytest.mark.asyncio
    async def test_handles_webhook_exception_gracefully(self):
        """
        GIVEN: TeamsBaseService.post_adaptive_card raises exception
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with errors list populated, doesn't crash
        """
        service = _make_service()
        service._teams_service.post_adaptive_card = AsyncMock(
            side_effect=Exception("Network timeout")
        )
        response = _make_trigger_response(success_count=1)

        result = await service.send_renewal_notification(response)

        assert result.success is False
        assert len(result.errors) > 0
        assert "Network timeout" in result.errors[0]

    @pytest.mark.asyncio
    async def test_no_cards_sent_when_no_prs_and_no_failures(self):
        """
        GIVEN: Trigger response with all skipped (no PRs, no failures)
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with 0 cards sent
        """
        service = _make_service()
        response = _make_trigger_response(skipped_count=3)

        result = await service.send_renewal_notification(response)

        assert result.success is True
        assert result.success_cards_sent == 0
        assert result.failure_cards_sent == 0
        service._teams_service.post_adaptive_card.assert_not_called()

    @pytest.mark.asyncio
    async def test_success_only_does_not_post_failure_card(self):
        """
        GIVEN: Trigger response with only successes
        WHEN: Calling send_renewal_notification()
        THEN: Only posts success card, not failure card
        """
        service = _make_service()
        response = _make_trigger_response(success_count=3)

        result = await service.send_renewal_notification(response)

        assert result.success_cards_sent == 1
        assert result.failure_cards_sent == 0
        assert service._teams_service.post_adaptive_card.call_count == 1

    @pytest.mark.asyncio
    async def test_failure_only_does_not_post_success_card(self):
        """
        GIVEN: Trigger response with only failures
        WHEN: Calling send_renewal_notification()
        THEN: Only posts failure card, not success card
        """
        service = _make_service()
        response = _make_trigger_response(failure_count=2)

        result = await service.send_renewal_notification(response)

        assert result.success_cards_sent == 0
        assert result.failure_cards_sent == 1
        assert service._teams_service.post_adaptive_card.call_count == 1

    @pytest.mark.asyncio
    async def test_no_webhook_url_returns_error(self):
        """
        GIVEN: Config with no webhook URLs
        WHEN: Calling send_renewal_notification() with successes
        THEN: Returns error about missing webhook URL
        """
        config = _make_config(webhook_url="", default_webhook_url="")
        service = _make_service(config)
        response = _make_trigger_response(success_count=1)

        result = await service.send_renewal_notification(response)

        assert result.success is False
        assert len(result.errors) > 0

    @pytest.mark.asyncio
    async def test_mention_entities_built_when_notify_owner_true(self):
        """
        GIVEN: Config with notify_owner=True, 2 reviewers, and 3 admins
        WHEN: Calling send_renewal_notification() with successes
        THEN: post_adaptive_card receives msteams_entities for all users
        """
        config = _make_config(notify_owner=True)
        service = _make_service(config)
        response = _make_trigger_response(success_count=1)

        await service.send_renewal_notification(response)

        call_kwargs = service._teams_service.post_adaptive_card.call_args.kwargs
        entities = call_kwargs.get('msteams_entities')
        assert entities is not None
        assert len(entities) == 5  # 2 reviewers + 3 admins

    @pytest.mark.asyncio
    async def test_no_mention_entities_when_notify_owner_false(self):
        """
        GIVEN: Config with notify_owner=False
        WHEN: Calling send_renewal_notification() with successes
        THEN: post_adaptive_card receives None for msteams_entities
        """
        config = _make_config(notify_owner=False)
        service = _make_service(config)
        response = _make_trigger_response(success_count=1)

        await service.send_renewal_notification(response)

        call_kwargs = service._teams_service.post_adaptive_card.call_args.kwargs
        entities = call_kwargs.get('msteams_entities')
        assert entities is None

    @pytest.mark.asyncio
    async def test_reload_config(self):
        """
        GIVEN: Service with initial config
        WHEN: Calling reload_config()
        THEN: Config is refreshed from YAML
        """
        service = _make_service()
        old_config = service._config

        with patch(
            'qm_app.services.teams_service.tanzu_helper_renew_notification_service.load_tanzu_notification_config'
        ) as mock_load:
            new_config = _make_config(enabled=False)
            mock_load.return_value = new_config
            service.reload_config()

        assert service._config is not old_config
        assert service._config.enabled is False
