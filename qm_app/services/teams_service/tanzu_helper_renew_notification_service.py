# File: qm_app/services/teams_service/tanzu_helper_renew_notification_service.py
"""
Tanzu Helper Renewal Notification Service

Service for sending Tanzu environment renewal PR notifications to Microsoft Teams.

Features:
    - Consumes /api/tanzu-renewal/trigger response
    - Sends success PRs to tanzu_helper channel
    - Sends failures to default webhook with @mention
    - Conditionally tags approvers
    - Skips notification in dry_run mode
"""

import logging
from typing import Optional

from qm_app.services.teams_service.teams_base_service import TeamsBaseService
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
    TanzuNotificationResult,
    RenewalDetailItem,
)
from qm_app.services.teams_service.models.tanzu_notification_config import (
    load_tanzu_notification_config,
)
from qm_app.services.teams_service.models import MentionEntity
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock,
    Column,
    ColumnSet,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Main Service Class
# =============================================================================


class TanzuHelperRenewNotificationService:
    """
    Service for sending Tanzu renewal notifications to Teams.

    Follows the same pattern as CustomerDefectNotificationService.
    """

    # GitHub repository URL for the "View All PRs" button
    GITHUB_REPO_URL = "https://github.com/mstr-kiai/tanzu-whitelist/pulls"

    def __init__(self):
        """Initialize the notification service."""
        self._teams_service = TeamsBaseService()
        self._config = load_tanzu_notification_config()
        logger.info("TanzuHelperRenewNotificationService initialized")

    # =========================================================================
    # Public API
    # =========================================================================

    async def send_renewal_notification(
        self,
        trigger_response: TanzuRenewalTriggerResponse,
        force_send: bool = False,
    ) -> TanzuNotificationResult:
        """
        Send renewal notification to Teams.

        Args:
            trigger_response: Response from /api/tanzu-renewal/trigger
            force_send: Force send even in dry_run mode (for testing)

        Returns:
            TanzuNotificationResult with success/failure details
        """
        # Check if we should skip
        should_skip, skip_reason = self._should_skip_notification(
            trigger_response, force_send
        )
        if should_skip:
            logger.info(f"Skipping notification: {skip_reason}")
            return TanzuNotificationResult(
                success=True,
                message=skip_reason,
                skipped_dry_run=trigger_response.is_dry_run() and not force_send,
            )

        errors: list[str] = []
        success_cards_sent = 0
        failure_cards_sent = 0
        prs_notified = 0
        failures_notified = 0

        # Send success card for distinct PRs
        distinct_prs = trigger_response.get_distinct_prs()
        if distinct_prs:
            try:
                card_body = self._build_success_card_body(
                    distinct_prs, trigger_response.triggered_at
                )
                card_actions = self._build_success_card_actions()
                msteams_entities = self._build_all_mention_entities() if self._config.should_tag_users() else None

                posted = await self._post_success_card(
                    card_body, card_actions, msteams_entities
                )
                if posted:
                    success_cards_sent += 1
                    prs_notified = len(distinct_prs)
                else:
                    errors.append("Failed to post success card")
            except Exception as e:
                logger.exception("Error posting success card")
                errors.append(f"Success card error: {str(e)}")

        # Send failure card
        failed_renewals = trigger_response.get_failed_renewals()
        if failed_renewals:
            try:
                card_body = self._build_failure_card_body(
                    failed_renewals, trigger_response.triggered_at
                )
                notifier_block, notifier_entities = self._build_notifier_mention()
                card_body.append(notifier_block)

                posted = await self._post_failure_card(card_body, notifier_entities)
                if posted:
                    failure_cards_sent += 1
                    failures_notified = len(failed_renewals)
                else:
                    errors.append("Failed to post failure card")
            except Exception as e:
                logger.exception("Error posting failure card")
                errors.append(f"Failure card error: {str(e)}")

        message = self._build_result_message(
            success_cards_sent, failure_cards_sent, prs_notified, failures_notified
        )

        return TanzuNotificationResult(
            success=len(errors) == 0,
            success_cards_sent=success_cards_sent,
            failure_cards_sent=failure_cards_sent,
            prs_notified=prs_notified,
            failures_notified=failures_notified,
            message=message,
            errors=errors,
        )

    # =========================================================================
    # Private: Result Message Building
    # =========================================================================

    def _build_result_message(
        self,
        success_cards: int,
        failure_cards: int,
        prs: int,
        failures: int,
    ) -> str:
        """Build human-readable result message."""
        parts = []
        if success_cards > 0:
            parts.append(f"Sent {success_cards} success card with {prs} PRs")
        if failure_cards > 0:
            parts.append(f"Sent {failure_cards} failure card with {failures} failures")
        if not parts:
            return "No cards sent"
        return "; ".join(parts)

    # =========================================================================
    # Private: Notification Decision Logic
    # =========================================================================

    def _should_skip_notification(
        self,
        trigger_response: TanzuRenewalTriggerResponse,
        force_send: bool,
    ) -> tuple[bool, str]:
        """
        Determine if notification should be skipped.

        Returns:
            Tuple of (should_skip, reason)
        """
        if not self._is_notification_enabled():
            return True, "Notifications disabled in configuration"

        if trigger_response.is_dry_run() and not force_send:
            return True, "Dry run mode - notification skipped"

        if not trigger_response.has_successful_prs() and not trigger_response.has_failures():
            return True, "No PRs or failures to notify"

        return False, ""

    def _is_notification_enabled(self) -> bool:
        """Check if notifications are enabled in configuration."""
        return self._config.enabled

    # =========================================================================
    # Private: Card Building - Success
    # =========================================================================

    def _build_success_card_body(
        self,
        successful_prs: list[RenewalDetailItem],
        triggered_at: str,
    ) -> list[dict]:
        """
        Build Adaptive Card body for successful PR notifications.

        Args:
            successful_prs: List of successfully created PRs (already distinct)
            triggered_at: Timestamp when renewal was triggered

        Returns:
            List of Adaptive Card body elements
        """
        card_body = []

        # Header
        card_body.append(
            TextBlock("🔔 Tanzu Renewal PRs Waiting for Merge")
            .bold()
            .large()
            .accent()
            .build()
        )

        # Subtitle with metadata
        triggered_date = triggered_at[:10] if len(triggered_at) >= 10 else triggered_at
        subtitle = f"Triggered: {triggered_date} | Renewals: {len(successful_prs)} PRs"
        card_body.append(
            TextBlock(subtitle).small().subtle().build()
        )

        # Separator
        card_body.append({"type": "TextBlock", "text": " ", "spacing": "Medium"})

        # Header
        card_body.append(self._build_table_header())

        # PR rows
        for pr_detail in successful_prs:
            pr_row = self._build_pr_row(pr_detail)
            card_body.append(pr_row)

        # Separator before footer
        card_body.append({"type": "TextBlock", "text": "─" * 40, "spacing": "Medium"})

        # Reviewer section: "Please Approve"
        reviewer_section = self._build_reviewer_section()
        card_body.append(reviewer_section)

        # Admin section: "Please Merge After Approved"
        admin_section = self._build_admin_section()
        card_body.append(admin_section)

        return card_body

    def _build_table_header(self) -> dict:
        """
        Build table header for PR list.
        Uses same column weights as _build_pr_row.
        """
        row = (
            ColumnSet()
            .add_column(
                Column()
                .width("5")
                .add_item(TextBlock("Environment").bold().build())
            )
            .add_column(
                Column()
                .width("2")
                .add_item(TextBlock("Renewal PR").bold().build())
            )
            .add_column(
                Column()
                .width("3")
                .add_item(TextBlock("New Expiry").bold().build())
            )
        )
        return row.build()

    def _build_pr_row(
        self,
        pr_detail: RenewalDetailItem,
    ) -> dict:
        """
        Build a single PR row for the card.

        Uses green color for success status.
        """
        pr_link = pr_detail.get_pr_link_markdown()
        new_expiry = pr_detail.new_expiry or "—"

        row = (
            ColumnSet()
            .add_column(
                Column()
                .width("5")
                .add_item(TextBlock(pr_detail.environment_name).build())
            )
            .add_column(
                Column()
                .width("2")
                .add_item(TextBlock(pr_link).good().build())
            )
            .add_column(
                Column()
                .width("3")
                .add_item(TextBlock(new_expiry).subtle().build())
            )
        )

        return row.build()

    def _build_reviewer_section(self) -> dict:
        """
        Build reviewer 'Please Approve' section.

        Returns:
            TextBlock dict with reviewer names/mentions.
            Example: "✅ Please Approve: @Lizhu, @Jiazhang"
        """
        reviewers = self._config.reviewers
        if not reviewers:
            return TextBlock("✅ Please Approve: Not configured").subtle().build()

        if self._config.should_tag_users():
            reviewer_tags = ", ".join(
                f"<at>{self._email_to_name(email)}</at>" for email in reviewers
            )
            text = f"✅ Please Approve: {reviewer_tags}"
        else:
            reviewer_names = ", ".join(
                self._email_to_name(email) for email in reviewers
            )
            text = f"✅ Please Approve: {reviewer_names}"

        return TextBlock(text).build()

    def _build_admin_section(self) -> dict:
        """
        Build admin 'Please Merge After Approved' section.

        Returns:
            TextBlock dict with admin names/mentions.
            Example: "🔀 Please Merge After Approved: @Jmao, @Daoli, ..."
        """
        admins = self._config.admins
        if not admins:
            return TextBlock("🔀 Please Merge After Approved: Not configured").subtle().build()

        if self._config.should_tag_users():
            admin_tags = ", ".join(
                f"<at>{self._email_to_name(email)}</at>" for email in admins
            )
            text = f"🔀 Please Merge After Approved: {admin_tags}"
        else:
            admin_names = ", ".join(
                self._email_to_name(email) for email in admins
            )
            text = f"🔀 Please Merge After Approved: {admin_names}"

        return TextBlock(text).build()

    def _email_to_name(self, email: str) -> str:
        """
        Convert email to display name.

        Examples:
            jmao@microstrategy.com -> Jian Mao
            daoli@microstrategy.com -> Daoli
        """
        username = email.split("@")[0]
        # Simple capitalization for display
        return username.title()

    def _build_all_mention_entities(self) -> list[dict]:
        """Build msteams.entities for all reviewer + admin @mentions."""
        entities = []
        for email in self._config.reviewers:
            name = self._email_to_name(email)
            entities.append(MentionEntity.from_owner(name, email).build())
        for email in self._config.admins:
            name = self._email_to_name(email)
            entities.append(MentionEntity.from_owner(name, email).build())
        return entities

    def _build_success_card_actions(self) -> list[dict]:
        """Build action buttons for success card."""
        return [
            {
                "type": "Action.OpenUrl",
                "title": "View All PRs in GitHub",
                "url": self.GITHUB_REPO_URL,
            }
        ]

    # =========================================================================
    # Private: Card Building - Failure
    # =========================================================================

    def _build_failure_card_body(
        self,
        failed_renewals: list[RenewalDetailItem],
        triggered_at: str,
    ) -> list[dict]:
        """
        Build Adaptive Card body for failure notifications.

        Args:
            failed_renewals: List of failed renewal attempts
            triggered_at: Timestamp when renewal was triggered

        Returns:
            List of Adaptive Card body elements (red-styled)
        """
        card_body = []

        # Header (red/attention style)
        card_body.append(
            TextBlock("⚠️ Tanzu Renewal Failures")
            .bold()
            .large()
            .attention()
            .build()
        )

        # Subtitle
        triggered_date = triggered_at[:10] if len(triggered_at) >= 10 else triggered_at
        subtitle = f"Triggered: {triggered_date} | Failures: {len(failed_renewals)}"
        card_body.append(
            TextBlock(subtitle).small().subtle().build()
        )

        # Separator
        card_body.append({"type": "TextBlock", "text": " ", "spacing": "Medium"})

        # Failure rows
        for failure in failed_renewals:
            failure_row = self._build_failure_row(failure)
            card_body.append(failure_row)

        # Separator before notifier
        card_body.append({"type": "TextBlock", "text": "─" * 40, "spacing": "Medium"})

        return card_body

    def _build_failure_row(
        self,
        failure_detail: RenewalDetailItem,
    ) -> dict:
        """
        Build a single failure row for the card.

        Uses red color for failure status.
        """
        error = failure_detail.error_message or "Unknown error"

        row = (
            ColumnSet()
            .add_column(
                Column()
                .width("1")
                .add_item(TextBlock(failure_detail.environment_name).build())
            )
            .add_column(
                Column()
                .width("2")
                .add_item(TextBlock(error).attention().build())
            )
        )

        return row.build()

    def _build_notifier_mention(self) -> tuple[dict, list[dict]]:
        """
        Build @mention for default_notifier.

        Returns:
            Tuple of (TextBlock dict, msteams.entities list)
        """
        notifier_email = self._config.default_notifier
        if not notifier_email:
            return (
                TextBlock("🔔 No notifier configured").subtle().build(),
                [],
            )

        notifier_name = self._email_to_name(notifier_email)
        text_block = TextBlock(f"🔔 <at>{notifier_name}</at>").build()

        entities = [
            MentionEntity.from_owner(notifier_name, notifier_email).build()
        ]

        return text_block, entities

    # =========================================================================
    # Private: Webhook Posting
    # =========================================================================

    # Note: _post_success_card and _post_failure_card are very similar. They could
    # technically be merged into a generic _post_card(body, actions, entities, webhook_url),
    # but keeping them separate allows for distinct logging contexts ("success" vs "failure"),
    # which is valuable operationally.
    async def _post_success_card(
        self,
        card_body: list[dict],
        card_actions: list[dict],
        msteams_entities: Optional[list[dict]] = None,
    ) -> bool:
        """Post success notification to tanzu_helper webhook."""
        webhook_url = self._config.get_success_webhook_url()
        if not webhook_url:
            logger.error("No webhook URL configured for success notification")
            return False

        logger.info(
            "Posting success card to tanzu_helper channel",
            extra={"webhook": webhook_url[:50] + "..."},
        )

        return await self._teams_service.post_adaptive_card(
            webhook_url=webhook_url,
            card_body=card_body,
            card_actions=card_actions,
            msteams_entities=msteams_entities,
        )

    async def _post_failure_card(
        self,
        card_body: list[dict],
        msteams_entities: list[dict],
    ) -> bool:
        """Post failure notification to default webhook with @mention."""
        webhook_url = self._config.get_failure_webhook_url()
        if not webhook_url:
            logger.error("No default webhook URL configured for failure notification")
            return False

        logger.warning(
            "Posting failure card with @mention",
            extra={"webhook": webhook_url[:50] + "..."},
        )

        return await self._teams_service.post_adaptive_card(
            webhook_url=webhook_url,
            card_body=card_body,
            card_actions=[],
            msteams_entities=msteams_entities,
        )

    # =========================================================================
    # Configuration
    # =========================================================================

    def reload_config(self) -> None:
        """Reload configuration from YAML file."""
        self._config = load_tanzu_notification_config()
        logger.info("TanzuHelperRenewNotificationService configuration reloaded")


# =============================================================================
# Module-level Singleton
# =============================================================================

_notification_service: Optional[TanzuHelperRenewNotificationService] = None


def get_tanzu_helper_notification_service() -> TanzuHelperRenewNotificationService:
    """
    Get the global TanzuHelperRenewNotificationService instance.

    Returns:
        TanzuHelperRenewNotificationService singleton instance
    """
    global _notification_service
    if _notification_service is None:
        _notification_service = TanzuHelperRenewNotificationService()
    return _notification_service
