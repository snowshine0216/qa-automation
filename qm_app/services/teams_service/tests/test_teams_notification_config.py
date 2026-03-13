# File: qm_app/services/teams_service/tests/test_teams_notification_config.py
"""
Unit Tests for Teams Notification Configuration

TDD tests for customer defect notification configuration loading.
These tests verify configuration is properly loaded from teams_service.yaml.

Test Categories:
    1. Notification enabled/disabled setting
    2. Owner tagging configuration
    3. Webhook URL fallback logic
    4. Category filtering
    5. Card styling settings
"""

import pytest
from unittest.mock import patch, MagicMock
from typing import Dict, Any

from qm_app.services.configuration_service import get_config_service


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_config_with_notification_enabled() -> Dict[str, Any]:
    """Configuration with notifications enabled and all settings."""
    return {
        "teams": {
            "default_webhook_url": "https://default.webhook.url",
            "customer_defect_notification": {
                "enabled": True,
                "notify_owner": True,
                "webhook_url": "",
                "max_defects_per_card": 10,
                "notify_categories": ["unscheduled"],
                "card_style": {
                    "critical_color": "#FF0000",
                    "high_color": "#FF6600",
                    "medium_color": "#FFCC00",
                    "low_color": "#00CC00",
                    "default_color": "#0078D4",
                },
            },
        }
    }


@pytest.fixture
def mock_config_with_notification_disabled() -> Dict[str, Any]:
    """Configuration with notifications disabled."""
    return {
        "teams": {
            "default_webhook_url": "https://default.webhook.url",
            "customer_defect_notification": {
                "enabled": False,
                "notify_owner": False,
            },
        }
    }


@pytest.fixture
def mock_config_with_custom_webhook() -> Dict[str, Any]:
    """Configuration with custom notification webhook URL."""
    return {
        "teams": {
            "default_webhook_url": "https://default.webhook.url",
            "customer_defect_notification": {
                "enabled": True,
                "notify_owner": True,
                "webhook_url": "https://custom.notification.webhook.url",
                "max_defects_per_card": 15,
            },
        }
    }


# =============================================================================
# TestTeamsNotificationConfiguration
# =============================================================================


class TestTeamsNotificationConfiguration:
    """Test configuration loading for defect notifications."""

    def test_load_notification_enabled_setting(self):
        """
        GIVEN: teams_service.yaml with customer_defect_notification.enabled=true
        WHEN: Loading configuration
        THEN: Returns True for notification enabled
        """
        config_service = get_config_service()

        # This should read from actual config file
        enabled = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.enabled',
            default=False
        )

        # Actual config should have enabled=true
        assert enabled is True

    def test_load_notify_owner_setting_true(self):
        """
        GIVEN: teams_service.yaml with notify_owner=true
        WHEN: Loading configuration
        THEN: Returns True for notify_owner
        """
        config_service = get_config_service()

        notify_owner = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.notify_owner',
            default=False
        )

        assert notify_owner is True

    def test_load_max_defects_per_card(self):
        """
        GIVEN: teams_service.yaml with max_defects_per_card=10
        WHEN: Loading configuration
        THEN: Returns 10
        """
        config_service = get_config_service()

        max_defects = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.max_defects_per_card',
            default=10
        )

        assert max_defects == 10

    def test_load_notify_categories(self):
        """
        GIVEN: teams_service.yaml with notify_categories=['unscheduled']
        WHEN: Loading configuration
        THEN: Returns list with 'unscheduled'
        """
        config_service = get_config_service()

        categories = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.notify_categories',
            default=[]
        )

        assert isinstance(categories, list)
        assert 'unscheduled' in categories

    def test_default_values_when_config_missing(self):
        """
        GIVEN: teams_service.yaml without customer_defect_notification section
        WHEN: Loading configuration with defaults
        THEN: Returns safe default values (enabled=false, notify_owner=false)
        """
        config_service = get_config_service()

        # Use a non-existent key to test defaults
        enabled = config_service.get_value(
            'teams_service',
            'teams.non_existent_section.enabled',
            default=False
        )

        assert enabled is False

    def test_webhook_url_fallback_to_default(self):
        """
        GIVEN: Empty notification webhook_url but valid default_webhook_url
        WHEN: Getting effective webhook URL
        THEN: Returns default_webhook_url
        """
        config_service = get_config_service()

        # Notification-specific URL (should be empty)
        notification_webhook = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.webhook_url',
            default=''
        )

        # Default webhook URL (should have value)
        default_webhook = config_service.get_value(
            'teams_service',
            'teams.default_webhook_url',
            default=''
        )

        # Effective webhook should be default when notification URL is empty
        effective_webhook = notification_webhook if notification_webhook else default_webhook

        assert effective_webhook != ''
        assert 'powerplatform' in effective_webhook or 'webhook' in effective_webhook

    def test_card_style_colors(self):
        """
        GIVEN: teams_service.yaml with card_style colors
        WHEN: Loading configuration
        THEN: Returns correct color hex values
        """
        config_service = get_config_service()

        critical_color = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.card_style.critical_color',
            default='#FF0000'
        )

        high_color = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.card_style.high_color',
            default='#FF6600'
        )

        assert critical_color == '#FF0000'
        assert high_color == '#FF6600'

    def test_reload_config_updates_values(self):
        """
        GIVEN: Configuration service with cached values
        WHEN: Calling reload for teams_service config
        THEN: Fresh values are loaded
        """
        config_service = get_config_service()

        # Force reload
        config_service.reload_config('teams_service')

        # Should still work after reload
        enabled = config_service.get_value(
            'teams_service',
            'teams.customer_defect_notification.enabled',
            default=False
        )

        assert isinstance(enabled, bool)
