"""
Teams Service Package

Provides services for Microsoft Teams integration via Power Automate webhooks.

Features:
    - Post text messages to Teams channels
    - Post rich Adaptive Cards with styling
    - Automatic retry with exponential backoff
    - Circuit breaker for fail-fast behavior
    - Rate limiting to prevent overwhelming endpoints
    - Automatic message splitting for oversized payloads
    - Customer defect notifications with tabular cards

Usage:
    from qm_app.services.teams_service import TeamsBaseService

    service = TeamsBaseService()
    await service.post_message(webhook_url="...", message="Hello!")

    # Or with Adaptive Cards
    from qm_app.services.teams_service import TextBlock, FactSet, ActionOpenUrl

    await service.post_adaptive_card(
        webhook_url="...",
        card_body=[
            TextBlock("Report Title").bold().large().build(),
            FactSet.from_dict({"Status": "Active"}).build(),
        ],
        card_actions=[
            ActionOpenUrl("View Details", "https://...").build(),
        ]
    )

    # Customer defect notifications
    from qm_app.services.teams_service import CustomerDefectNotificationService

    notification_service = CustomerDefectNotificationService()
    result = await notification_service.send_defect_notification(api_response)

See Also:
    - docs/TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md
    - docs/TEAMS_WEBHOOK_POSTING.md
    - customer_defect_service/docs/CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md
"""

from qm_app.services.teams_service.teams_base_service import (
    TeamsBaseService,
    TeamsWebhookError,
    TeamsWebhookValidationError,
    TeamsWebhookPostError,
)

from qm_app.services.teams_service.adaptive_card_elements import (
    # Enums
    TextWeight,
    TextSize,
    TextColor,
    ImageSize,
    HorizontalAlignment,
    Spacing,
    # Elements
    TextBlock,
    FactSet,
    ActionOpenUrl,
    Image,
    Column,
    ColumnSet,
    Container,
)

from qm_app.services.teams_service.rate_limiter import (
    RateLimiter,
    get_default_rate_limiter,
    reset_default_rate_limiter,
)

from qm_app.services.teams_service.customer_defect_notification_service import (
    CustomerDefectNotificationService,
    NotificationResult,
    get_customer_defect_notification_service,
)

from qm_app.services.teams_service.models import (
    TeamsDefectItem,
    TeamsDefectNotification,
    NotificationPriority,
)

__all__ = [
    # Service
    "TeamsBaseService",
    # Exceptions
    "TeamsWebhookError",
    "TeamsWebhookValidationError",
    "TeamsWebhookPostError",
    # Rate Limiter
    "RateLimiter",
    "get_default_rate_limiter",
    "reset_default_rate_limiter",
    # Enums
    "TextWeight",
    "TextSize",
    "TextColor",
    "ImageSize",
    "HorizontalAlignment",
    "Spacing",
    # Adaptive Card Elements
    "TextBlock",
    "FactSet",
    "ActionOpenUrl",
    "Image",
    "Column",
    "ColumnSet",
    "Container",
    # Customer Defect Notification
    "CustomerDefectNotificationService",
    "NotificationResult",
    "get_customer_defect_notification_service",
    # Notification Models
    "TeamsDefectItem",
    "TeamsDefectNotification",
    "NotificationPriority",
]
