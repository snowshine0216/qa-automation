# File: qm_app/services/teams_service/customer_defect_notification_service.py
"""
Customer Defect Notification Service

Service for sending customer defect workflow notifications to Microsoft Teams
using the TeamsBaseService.

Features:
    - Transforms API response to streamlined format
    - Builds rich Adaptive Cards for defect display (tabular format)
    - Optional @mention for proposed owners via TeamOwnerService
    - Configuration-driven behavior
    - Batch splitting for large defect lists

Usage:
    from qm_app.services.teams_service.customer_defect_notification_service import (
        CustomerDefectNotificationService
    )

    service = CustomerDefectNotificationService()
    result = await service.send_defect_notification(api_response)

Configuration:
    Settings are loaded from config/teams_service.yaml under:
    teams.customer_defect_notification

See Also:
    - CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md
    - TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

from qm_app.services.teams_service.teams_base_service import TeamsBaseService
from qm_app.services.configuration_service import get_config_service
from qm_app.services.team_owner import get_team_owner_service
from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.teams_service.models.teams_defect_model import (
    TeamsDefectItem,
    TeamsDefectNotification,
)
from qm_app.services.teams_service.models import MentionEntity
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock,
    Column,
    ColumnSet,
    Container,
    Spacing,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Result Data Class
# =============================================================================


@dataclass
class NotificationResult:
    """Result of a notification attempt."""
    success: bool
    cards_sent: int = 0
    defects_notified: int = 0
    message: str = ""
    errors: List[str] = field(default_factory=list)


# =============================================================================
# CustomerDefectNotificationService
# =============================================================================


class CustomerDefectNotificationService:
    """
    Service for sending customer defect notifications to Teams.

    Attributes:
        _teams_service: TeamsBaseService instance for HTTP operations
        _team_owner_service: TeamOwnerService for looking up owner emails
        _jira_service: JiraBaseService for getting Jira server info (base URL)
        _config: Configuration settings from teams_service.yaml

    Example:
        service = CustomerDefectNotificationService()

        # Transform and send notification
        api_response = {
            "success": True,
            "total": 5,
            "job_id": "job-123",
            "defects": [...]
        }

        result = await service.send_defect_notification(api_response)
        if result.success:
            print(f"Sent {result.cards_sent} cards")
    """

    # Configuration keys
    CONFIG_NAME = "teams_service"
    CONFIG_PREFIX = "teams.customer_defect_notification"

    # Default settings
    DEFAULT_MAX_DEFECTS_PER_CARD = 10
    DEFAULT_SUMMARY_MAX_LENGTH = 100  # Increased for stacked layout

    def __init__(self):
        """
        Initialize the notification service.

        Sets up:
            - TeamsBaseService for HTTP operations
            - TeamOwnerService for owner email lookup
            - JiraBaseService for getting Jira base URL
            - Configuration from teams_service.yaml
        """
        self._teams_service = TeamsBaseService()
        self._team_owner_service = get_team_owner_service()
        self._jira_service = JiraBaseService()
        self._config = self._load_configuration()
        self._jira_base_url_cache: Optional[str] = None

        logger.info("CustomerDefectNotificationService initialized")

    def _load_configuration(self) -> Dict[str, Any]:
        """
        Load notification configuration from teams_service.yaml.

        Returns:
            Dict with notification settings
        """
        config_service = get_config_service()

        return {
            'enabled': config_service.get_value(
                self.CONFIG_NAME,
                f'{self.CONFIG_PREFIX}.enabled',
                default=False
            ),
            'notify_owner': config_service.get_value(
                self.CONFIG_NAME,
                f'{self.CONFIG_PREFIX}.notify_owner',
                default=False
            ),
            'webhook_url': config_service.get_value(
                self.CONFIG_NAME,
                f'{self.CONFIG_PREFIX}.webhook_url',
                default=''
            ),
            'max_defects_per_card': config_service.get_value(
                self.CONFIG_NAME,
                f'{self.CONFIG_PREFIX}.max_defects_per_card',
                default=self.DEFAULT_MAX_DEFECTS_PER_CARD
            ),
            'notify_categories': config_service.get_value(
                self.CONFIG_NAME,
                f'{self.CONFIG_PREFIX}.notify_categories',
                default=[]
            ),
            'default_webhook_url': config_service.get_value(
                self.CONFIG_NAME,
                'teams.default_webhook_url',
                default=''
            ),
            'card_style': config_service.get_value(
                self.CONFIG_NAME,
                f'{self.CONFIG_PREFIX}.card_style',
                default={
                    'critical_color': '#FF0000',
                    'high_color': '#FF6600',
                    'medium_color': '#FFCC00',
                    'low_color': '#00CC00',
                    'default_color': '#0078D4',
                }
            ),
        }

    def _is_notification_enabled(self) -> bool:
        """
        Check if notifications are enabled in configuration.

        Returns:
            True if enabled, False otherwise
        """
        return self._config.get('enabled', False)

    def _should_notify_owner(self) -> bool:
        """
        Check if owner tagging is enabled in configuration.

        Returns:
            True if @mention should be used, False for plain text
        """
        return self._config.get('notify_owner', False)

    def _get_webhook_url(self) -> str:
        """
        Get effective webhook URL for notifications.

        Returns:
            Webhook URL (notification-specific or default fallback)
        """
        notification_url = self._config.get('webhook_url', '')
        if notification_url:
            return notification_url

        return self._config.get('default_webhook_url', '')

    def _get_jira_base_url(self) -> str:
        """
        Get Jira base URL for generating clickable issue links.

        Uses JiraBaseService.get_jira_server_info() to dynamically retrieve
        the Jira server base URL from the API.

        Returns:
            Base URL (e.g., "https://strategyagile.atlassian.net")

        Note:
            Issue URLs are generated as: {base_url}/browse/{issue_key}
            Example: https://strategyagile.atlassian.net/browse/BCDA-6788
        """
        if self._jira_base_url_cache:
            return self._jira_base_url_cache

        try:
            server_info = self._jira_service.get_jira_server_info()
            self._jira_base_url_cache = server_info.get('baseUrl', '')
            return self._jira_base_url_cache
        except Exception as e:
            logger.warning(f"Failed to get Jira server info: {e}")
            return ''

    def _is_category_allowed(self, category: str) -> bool:
        """
        Check if the given category should trigger notifications.

        Args:
            category: Defect category (e.g., 'unscheduled')

        Returns:
            True if category is in allowed list (or list is empty)
        """
        allowed_categories = self._config.get('notify_categories', [])

        # Empty list means all categories allowed
        if not allowed_categories:
            return True

        return category.lower() in [c.lower() for c in allowed_categories]

    def transform_api_response(
        self,
        api_response: Dict[str, Any]
    ) -> TeamsDefectNotification:
        """
        Transform API response to notification format.

        Removes 'description' field and creates streamlined data model.

        Args:
            api_response: Full JSON response from defect details API

        Returns:
            TeamsDefectNotification instance
        """
        return TeamsDefectNotification.from_api_response(api_response)

    def build_defect_card(
        self,
        notification: TeamsDefectNotification,
        include_owner_mention: bool = None,
    ) -> List[Dict[str, Any]]:
        """
        Build Adaptive Card body for defect notification.

        Creates a tabular format card with:
        - Header with notification title and metadata
        - Table with columns: Issue, Summary, Priority, Owner

        Args:
            notification: Streamlined notification data
            include_owner_mention: Whether to use @mention for owner
                                   (defaults to config setting)

        Returns:
            List of Adaptive Card body elements
        """
        if include_owner_mention is None:
            include_owner_mention = self._should_notify_owner()

        jira_base_url = self._get_jira_base_url()
        today = datetime.now().strftime("%Y-%m-%d")

        card_body = []

        # Header
        card_body.append({
            "type": "TextBlock",
            "text": "🔔 Customer Defects Notification",
            "weight": "Bolder",
            "size": "Large",
            "color": "Accent"
        })

        # Subtitle with metadata
        subtitle = f"Category: {notification.category.title()} | Total: {notification.total} defects | {today}"
        card_body.append({
            "type": "TextBlock",
            "text": subtitle,
            "size": "Small",
            "isSubtle": True
        })

        # Separator
        card_body.append({
            "type": "TextBlock",
            "text": " ",
            "spacing": "Medium"
        })

        # Build table-like layout using ColumnSet (supports mentions)
        table_rows = self._build_defect_table(
            notification.defects,
            jira_base_url,
            include_owner_mention
        )
        card_body.extend(table_rows)

        return card_body

    def _build_defect_table(
        self,
        defects: List[TeamsDefectItem],
        jira_base_url: str,
        include_owner_mention: bool
    ) -> List[Dict[str, Any]]:
        """
        Build a stacked layout for defects.

        Uses Container with two ColumnSets per defect to optimize space usage.
        Row 1: Issue (Auto) | Summary (Stretch) | Priority (Auto)
        Row 2: Customer (Weight 1) | Owner (Weight 1)

        Args:
            defects: List of defect items
            jira_base_url: Jira base URL for links
            include_owner_mention: Whether to use @mention

        Returns:
            List of Container elements (one per defect)
        """
        elements = []

        # We can add a subtle header or just rely on the layout.
        # Given "Option 1" suggestion implies a clean card list, we'll skip the main table header
        # and rely on the content structure.

        for index, defect in enumerate(defects):
            # Issue link
            issue_link = defect.get_key_as_link(jira_base_url)

            # Truncated summary
            summary = self._truncate_summary(defect.summary)

            # Customer (with fallback to dash for empty/None)
            customer = defect.affected_customers or "—"

            # Priority with emoji
            priority_text = defect.get_formatted_priority()

            # Owner (with or without @mention)
            owner = defect.get_effective_owner() or "Unassigned"
            owner_text = self._format_owner_mention(owner) if include_owner_mention else owner

            # Build priority TextBlock builder (color logic applied)
            # We want to display "**Priority:** 🔴 High" in Row 2
            priority_full_text = f"**Priority:** {priority_text}"
            priority_block_builder = self._build_priority_text_block(priority_full_text, defect.priority)

            # Row 1: Issue | Summary | Owner
            row1 = (
                ColumnSet()
                .add_column(
                    Column()
                    .auto_width()
                    .add_item(TextBlock(issue_link).build())
                )
                .add_column(
                    Column()
                    .width("stretch")
                    .add_item(TextBlock(summary).build())
                )
                .add_column(
                    Column()
                    .auto_width()
                    .add_item(TextBlock(owner_text).build())
                )
            )

            # Row 2: Customer | Priority
            row2 = (
                ColumnSet()
                .with_spacing(Spacing.NONE)  # Tight spacing with row 1
                .add_column(
                    Column()
                    .width("1")
                    .add_item(TextBlock(f"**Customer:** {customer}").subtle().small().build())
                )
                .add_column(
                    Column()
                    .width("1")
                    .add_item(priority_block_builder.subtle().small().build())
                )
            )

            # Container for the defect
            container = Container().add_item(row1.build()).add_item(row2.build())

            # Add spacing between defects
            if index > 0:
                container.with_spacing(Spacing.LARGE)

            elements.append(container.build())

        return elements

    def _build_priority_text_block(self, priority_text: str, priority: str) -> TextBlock:
        """
        Build a TextBlock builder for priority with appropriate color styling.

        Args:
            priority_text: Formatted priority text with emoji
            priority: Raw priority string for color determination

        Returns:
            TextBlock builder with color styling applied (call .build() to get dict)
        """
        text_block = TextBlock(priority_text)
        priority_lower = (priority or '').lower()

        if priority_lower in ('critical', 'highest', 'high'):
            text_block.attention()  # Red
        elif priority_lower in ('medium', 'normal'):
            text_block.warning()  # Yellow/Orange
        else:
            text_block.good()  # Green

        return text_block

    def _truncate_summary(self, summary: str) -> str:
        """
        Truncate summary to fit in card.

        Args:
            summary: Full summary text

        Returns:
            Truncated summary with ellipsis if needed
        """
        max_length = self.DEFAULT_SUMMARY_MAX_LENGTH
        if len(summary) <= max_length:
            return summary
        return summary[:max_length - 3] + "..."

    def build_defect_card_actions(
        self,
        notification: TeamsDefectNotification,
    ) -> List[Dict[str, Any]]:
        """
        Build Adaptive Card actions (buttons) for defect notification.

        Args:
            notification: Streamlined notification data

        Returns:
            List of Adaptive Card action elements
        """
        jira_base_url = self._get_jira_base_url()

        # Build JQL URL for viewing all customer defects
        jql = "labels=customer-defect"
        view_all_url = f"{jira_base_url}/issues/?jql={jql}"

        return [
            {
                "type": "Action.OpenUrl",
                "title": "View All in Jira",
                "url": view_all_url
            }
        ]

    def _format_owner_mention(self, owner_name: str) -> str:
        """
        Format owner name as Teams @mention if tagging is enabled.

        Uses TeamOwnerService to look up the owner's email address,
        which is required for Teams @mention functionality.

        Args:
            owner_name: Plain text owner name (e.g., 'Shuai, Xiong')

        Returns:
            Formatted mention string with email, or plain text if:
            - Owner not found in TeamOwnerService
            - Owner tagging is disabled
        """
        if not self._should_notify_owner():
            return owner_name

        if owner_name == "Unassigned":
            return owner_name

        email = self._lookup_owner_email(owner_name)
        if email:
            # Per Microsoft docs, <at> tag should contain the display name,
            # not the email. The email is used in msteams.entities.mentioned.id
            return f"<at>{owner_name}</at>"

        return owner_name

    def _lookup_owner_email(self, owner_name: str) -> Optional[str]:
        """
        Look up owner email using TeamOwnerService.

        Args:
            owner_name: Owner name as it appears in proposed_owner field

        Returns:
            Owner's email address if found, None otherwise
        """
        try:
            # Try exact match first
            owner = self._team_owner_service.get_owner_by_name(owner_name)
            if owner:
                return owner.email

            # Try search
            results = self._team_owner_service.search_owners(owner_name)
            if len(results) == 1:
                return results[0].email

            return None
        except Exception as e:
            logger.warning(f"Error looking up owner email for '{owner_name}': {e}")
            return None

    def _split_into_batches(
        self,
        defects: List[TeamsDefectItem],
        batch_size: int = None,
    ) -> List[List[TeamsDefectItem]]:
        """
        Split defects into batches for multiple cards.

        Args:
            defects: List of all defects
            batch_size: Maximum defects per card (uses config default if None)

        Returns:
            List of defect batches
        """
        if batch_size is None:
            batch_size = self._config.get(
                'max_defects_per_card',
                self.DEFAULT_MAX_DEFECTS_PER_CARD
            )

        batches = []
        for i in range(0, len(defects), batch_size):
            batches.append(defects[i:i + batch_size])

        return batches

    def _build_msteams_entities(
        self,
        notification: TeamsDefectNotification
    ) -> List[Dict[str, Any]]:
        """
        Build msteams.entities array for @mentions using MentionEntity dataclass.

        Uses MentionEntity for type-safe entity construction. Required for
        Teams to resolve @mentions to actual users.

        Args:
            notification: Notification with defects

        Returns:
            List of mention entity objects
        """
        if not self._should_notify_owner():
            return []

        entities = []
        seen_emails = set()

        for defect in notification.defects:
            owner_name = defect.get_effective_owner()
            if not owner_name:
                continue

            email = self._lookup_owner_email(owner_name)
            if not email or email in seen_emails:
                continue

            seen_emails.add(email)
            # Using MentionEntity dataclass instead of raw dict
            # This ensures correct structure per Microsoft docs:
            # - 'text' field uses display name in <at> tags
            # - 'mentioned.id' uses email (UPN)
            entities.append(
                MentionEntity.from_owner(owner_name, email).build()
            )

        return entities

    async def send_defect_notification(
        self,
        api_response: Dict[str, Any],
        webhook_url: Optional[str] = None,
    ) -> NotificationResult:
        """
        Send defect notification to Teams.

        This is the main entry point for the notification workflow.

        Args:
            api_response: Full JSON response from defect details API
            webhook_url: Optional override for webhook URL

        Returns:
            NotificationResult with success/failure details
        """
        # Check if notifications are enabled
        if not self._is_notification_enabled():
            logger.info("Customer defect notifications are disabled")
            return NotificationResult(
                success=True,
                message="Notifications disabled in configuration"
            )

        # Transform response
        notification = self.transform_api_response(api_response)

        # Check if there are any defects
        if not notification.defects:
            logger.info("No defects to notify")
            return NotificationResult(
                success=True,
                message="No defects to notify"
            )

        # Check category
        if notification.defects and not self._is_category_allowed(notification.category):
            logger.info(f"Category '{notification.category}' not in allowed list")
            return NotificationResult(
                success=True,
                message=f"Category '{notification.category}' not in allowed list"
            )

        # Get webhook URL
        effective_webhook = webhook_url or self._get_webhook_url()
        if not effective_webhook:
            logger.error("No webhook URL configured")
            return NotificationResult(
                success=False,
                message="No webhook URL configured",
                errors=["No webhook URL configured"]
            )

        # Split into batches if needed
        batches = self._split_into_batches(notification.defects)
        total_batches = len(batches)

        cards_sent = 0
        defects_notified = 0
        errors = []

        for batch_index, batch in enumerate(batches):
            try:
                # Create a notification for this batch
                batch_notification = TeamsDefectNotification(
                    job_id=notification.job_id,
                    category=notification.category,
                    total=len(batch),
                    defects=batch,
                    generated_at=datetime.now().isoformat()
                )

                # Build card
                card_body = self.build_defect_card(batch_notification)
                card_actions = self.build_defect_card_actions(batch_notification)

                # Build msteams entities for mentions
                entities = self._build_msteams_entities(batch_notification)

                # Post to Teams
                # post_adaptive_card returns bool (True on success)
                # Raises TeamsWebhookPostError on failure
                result = await self._teams_service.post_adaptive_card(
                    webhook_url=effective_webhook,
                    card_body=card_body,
                    card_actions=card_actions,
                    msteams_entities=entities if entities else None
                )

                if result:
                    cards_sent += 1
                    defects_notified += len(batch)
                    logger.info(
                        f"Posted batch {batch_index + 1}/{total_batches} "
                        f"with {len(batch)} defects"
                    )
                else:
                    # This branch shouldn't be reached as post_adaptive_card
                    # raises an exception on failure, but handle it just in case
                    errors.append(f"Batch {batch_index + 1}: Post returned False")
                    logger.error(f"Failed to post batch {batch_index + 1}: Post returned False")

            except Exception as e:
                error_msg = str(e)
                errors.append(f"Batch {batch_index + 1}: {error_msg}")
                logger.exception(f"Exception posting batch {batch_index + 1}")

        return NotificationResult(
            success=len(errors) == 0,
            cards_sent=cards_sent,
            defects_notified=defects_notified,
            message=f"Sent {cards_sent}/{total_batches} cards",
            errors=errors
        )

    def reload_config(self) -> None:
        """Reload configuration from YAML file."""
        self._config = self._load_configuration()
        self._jira_base_url_cache = None
        logger.info("CustomerDefectNotificationService configuration reloaded")


# =============================================================================
# Module-level helper function
# =============================================================================

_notification_service: Optional[CustomerDefectNotificationService] = None


def get_customer_defect_notification_service() -> CustomerDefectNotificationService:
    """
    Get the global CustomerDefectNotificationService instance.

    Returns:
        CustomerDefectNotificationService singleton instance
    """
    global _notification_service
    if _notification_service is None:
        _notification_service = CustomerDefectNotificationService()
    return _notification_service
