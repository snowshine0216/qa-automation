# File: qm_app/services/teams_service/models/tanzu_notification_config.py
"""
Configuration dataclass for Tanzu Helper Renewal Notification.

Uses dataclass for internal configuration as per project convention.
"""

from dataclasses import dataclass, field
from typing import List
from qm_app.services.configuration_service import get_config_service


@dataclass(frozen=True)
class TanzuNotificationConfig:
    """
    Configuration for Tanzu renewal notifications.

    Loaded from config/teams_service.yaml via ConfigurationService.
    Uses frozen=True for immutability.
    """
    enabled: bool = False
    notify_owner: bool = False
    webhook_url: str = ""
    reviewers: List[str] = field(default_factory=list)
    admins: List[str] = field(default_factory=list)
    default_webhook_url: str = ""
    default_notifier: str = ""

    def should_tag_users(self) -> bool:
        """Check if reviewers/admins should be @mentioned (single toggle)."""
        return self.notify_owner

    def get_success_webhook_url(self) -> str:
        """Get webhook URL for success notifications."""
        return self.webhook_url or self.default_webhook_url

    def get_failure_webhook_url(self) -> str:
        """Get webhook URL for failure notifications (always default)."""
        return self.default_webhook_url


def load_tanzu_notification_config() -> TanzuNotificationConfig:
    """
    Load Tanzu notification configuration from YAML.

    Returns:
        TanzuNotificationConfig instance with settings from teams_service.yaml
    """
    config_service = get_config_service()
    config_name = "teams_service"
    prefix = "teams.tanzu_helper_renew_notification"

    return TanzuNotificationConfig(
        enabled=config_service.get_value(config_name, f"{prefix}.enabled", default=False),
        notify_owner=config_service.get_value(config_name, f"{prefix}.notify_owner", default=False),
        webhook_url=config_service.get_value(config_name, f"{prefix}.webhook_url", default=""),
        reviewers=config_service.get_value(config_name, f"{prefix}.reviewer", default=[]),
        admins=config_service.get_value(config_name, f"{prefix}.admin", default=[]),
        default_webhook_url=config_service.get_value(config_name, "teams.default_webhook_url", default=""),
        default_notifier=config_service.get_value(config_name, "teams.default_notifier", default=""),
    )
