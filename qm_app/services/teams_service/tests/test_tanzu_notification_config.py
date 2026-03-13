# File: qm_app/services/teams_service/tests/test_tanzu_notification_config.py
"""
Unit Tests for Tanzu Notification Configuration

Tests for TanzuNotificationConfig dataclass and configuration loading.
"""

import pytest
from unittest.mock import patch, MagicMock
from qm_app.services.teams_service.models.tanzu_notification_config import (
    TanzuNotificationConfig,
    load_tanzu_notification_config,
)


class TestTanzuNotificationConfig:
    """Test TanzuNotificationConfig dataclass."""

    def test_should_tag_users_returns_notify_owner_value(self):
        """
        GIVEN: Config with notify_owner=True
        WHEN: Calling should_tag_users()
        THEN: Returns True
        """
        config = TanzuNotificationConfig(
            enabled=True,
            notify_owner=True,
            webhook_url="https://test.webhook",
            reviewers=["reviewer1@example.com"],
            admins=["admin1@example.com"],
            default_webhook_url="https://default.webhook",
            default_notifier="notifier@example.com",
        )

        assert config.should_tag_users() is True

    def test_should_tag_users_returns_false_when_notify_owner_false(self):
        """
        GIVEN: Config with notify_owner=False
        WHEN: Calling should_tag_users()
        THEN: Returns False
        """
        config = TanzuNotificationConfig(
            enabled=True,
            notify_owner=False,
        )

        assert config.should_tag_users() is False

    def test_get_success_webhook_url_prefers_specific_url(self):
        """
        GIVEN: Config with specific webhook_url set
        WHEN: Calling get_success_webhook_url()
        THEN: Returns the specific URL (not default)
        """
        config = TanzuNotificationConfig(
            enabled=True,
            webhook_url="https://specific.webhook",
            default_webhook_url="https://default.webhook",
        )

        assert config.get_success_webhook_url() == "https://specific.webhook"

    def test_get_success_webhook_url_falls_back_to_default(self):
        """
        GIVEN: Config with empty webhook_url
        WHEN: Calling get_success_webhook_url()
        THEN: Returns default_webhook_url
        """
        config = TanzuNotificationConfig(
            enabled=True,
            webhook_url="",
            default_webhook_url="https://default.webhook",
        )

        assert config.get_success_webhook_url() == "https://default.webhook"

    def test_get_failure_webhook_url_always_returns_default(self):
        """
        GIVEN: Config with both webhook_url and default_webhook_url
        WHEN: Calling get_failure_webhook_url()
        THEN: Always returns default_webhook_url
        """
        config = TanzuNotificationConfig(
            enabled=True,
            webhook_url="https://specific.webhook",
            default_webhook_url="https://default.webhook",
        )

        assert config.get_failure_webhook_url() == "https://default.webhook"

    def test_config_is_frozen(self):
        """
        GIVEN: TanzuNotificationConfig instance
        WHEN: Trying to modify a field
        THEN: Raises FrozenInstanceError (immutable)
        """
        config = TanzuNotificationConfig(enabled=True)

        with pytest.raises(Exception):  # FrozenInstanceError
            config.enabled = False


class TestLoadTanzuNotificationConfig:
    """Test configuration loading from YAML."""

    def test_load_config_from_yaml(self):
        """
        GIVEN: Valid teams_service.yaml with tanzu_helper_renew_notification
        WHEN: Calling load_tanzu_notification_config()
        THEN: Returns correctly populated TanzuNotificationConfig
        """
        # This is an integration test that uses actual config
        config = load_tanzu_notification_config()

        assert isinstance(config, TanzuNotificationConfig)
        assert isinstance(config.enabled, bool)
        assert isinstance(config.notify_owner, bool)
        assert isinstance(config.webhook_url, str)
        assert isinstance(config.reviewers, list)
        assert isinstance(config.admins, list)

    @patch('qm_app.services.teams_service.models.tanzu_notification_config.get_config_service')
    def test_load_config_uses_defaults_for_missing_values(self, mock_get_config_service):
        """
        GIVEN: YAML with missing optional fields
        WHEN: Calling load_tanzu_notification_config()
        THEN: Uses default values for missing fields
        """
        mock_config_service = MagicMock()
        mock_get_config_service.return_value = mock_config_service

        # Mock get_value to return None for all fields
        mock_config_service.get_value.side_effect = lambda name, key, default=None: default

        config = load_tanzu_notification_config()

        assert config.enabled is False
        assert config.notify_owner is False
        assert config.webhook_url == ""
        assert config.reviewers == []
        assert config.admins == []
        assert config.default_webhook_url == ""
        assert config.default_notifier == ""

    def test_config_with_both_reviewers_and_admins(self):
        """
        GIVEN: Config with both reviewers and admins
        WHEN: Creating TanzuNotificationConfig
        THEN: Both lists are populated correctly
        """
        config = TanzuNotificationConfig(
            enabled=True,
            reviewers=["reviewer1@example.com", "reviewer2@example.com"],
            admins=["admin1@example.com", "admin2@example.com", "admin3@example.com"],
        )

        assert len(config.reviewers) == 2
        assert len(config.admins) == 3

    def test_config_with_empty_reviewers(self):
        """
        GIVEN: Config with empty reviewers list
        WHEN: Creating TanzuNotificationConfig
        THEN: reviewers is an empty list
        """
        config = TanzuNotificationConfig(
            enabled=True,
            reviewers=[],
            admins=["admin1@example.com"],
        )

        assert config.reviewers == []
        assert len(config.admins) == 1

    def test_config_with_empty_admins(self):
        """
        GIVEN: Config with empty admins list
        WHEN: Creating TanzuNotificationConfig
        THEN: admins is an empty list
        """
        config = TanzuNotificationConfig(
            enabled=True,
            reviewers=["reviewer1@example.com"],
            admins=[],
        )

        assert len(config.reviewers) == 1
        assert config.admins == []
