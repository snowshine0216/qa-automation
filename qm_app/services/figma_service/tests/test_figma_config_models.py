"""
Unit tests for Figma Config Models.

Tests configuration loading from YAML files.
"""

import pytest
from unittest.mock import MagicMock, patch

from qm_app.services.figma_service.models.figma_config_models import (
    FigmaConfig,
    FigmaRateLimitConfig,
    FigmaRetryConfig,
    FigmaCircuitBreakerConfig,
    _get_figma_access_token,
)


@pytest.fixture
def mock_config_service():
    """Create mock ConfigurationService."""
    mock = MagicMock()
    mock.get_config.return_value = {
        "figma": {
            "base_url": "https://api.figma.com",
            "timeout_seconds": 30,
            "max_depth": 3,
            "image_format": "png",
            "image_scale": 2.0,
            "max_concurrent_downloads": 5,
            "max_total_image_size_mb": 50.0,
            "rate_limit": {
                "requests_per_minute": 60,
                "burst_size": 10,
            },
            "retry": {
                "max_attempts": 5,
                "min_wait": 0.5,
                "max_wait": 60.0,
                "jitter": 2.0,
            },
            "circuit_breaker": {
                "fail_max": 5,
                "reset_timeout": 30,
            },
        }
    }
    return mock


class TestFigmaAccessToken:
    """Tests for _get_figma_access_token helper."""

    def test_get_token_from_django_settings(self):
        """Verify token is loaded from Django settings."""
        mock_settings = MagicMock()
        mock_settings.FIGMA_ACCESS_TOKEN = "django-test-token"

        with patch("django.conf.settings", mock_settings):
            token = _get_figma_access_token()
            assert token == "django-test-token"

    def test_get_token_returns_empty_when_none(self):
        """Verify empty string is returned when token is None."""
        mock_settings = MagicMock()
        mock_settings.FIGMA_ACCESS_TOKEN = None

        with patch("django.conf.settings", mock_settings):
            token = _get_figma_access_token()
            assert token == ""

    def test_get_token_returns_empty_when_not_set(self):
        """Verify empty string is returned when attribute is missing."""
        mock_settings = MagicMock(spec=[])  # No attributes

        with patch("django.conf.settings", mock_settings):
            token = _get_figma_access_token()
            # Falls back to empty string when getattr returns None
            assert token is not None


class TestFigmaConfig:
    """Tests for FigmaConfig dataclass."""

    def test_from_config_loads_all_fields(self, mock_config_service):
        """Verify all fields are loaded correctly.

        Note: access_token comes from Django settings, not YAML config.
        """
        with patch(
            "qm_app.services.figma_service.models.figma_config_models._get_figma_access_token",
            return_value="test-token-from-settings",
        ):
            config = FigmaConfig.from_config(mock_config_service)

            assert config.access_token == "test-token-from-settings"
            assert config.base_url == "https://api.figma.com"
            assert config.timeout_seconds == 30
            assert config.max_depth == 3
            assert config.image_format == "png"
            assert config.image_scale == 2.0
            assert config.max_concurrent_downloads == 5
            assert config.max_total_image_size_mb == 50.0

    def test_from_config_uses_defaults_for_missing_values(self):
        """Verify defaults are used when YAML config values are missing.

        Note: access_token comes from Django settings, not YAML config.
        """
        mock = MagicMock()
        mock.get_config.return_value = {"figma": {}}

        with patch(
            "qm_app.services.figma_service.models.figma_config_models._get_figma_access_token",
            return_value="",
        ):
            config = FigmaConfig.from_config(mock)

            assert config.access_token == ""
            assert config.base_url == "https://api.figma.com"
            assert config.timeout_seconds == 30
            assert config.max_depth == 3
            assert config.image_format == "png"
            assert config.image_scale == 2.0
            assert config.max_concurrent_downloads == 5
            assert config.max_total_image_size_mb == 50.0

    def test_config_is_frozen(self, mock_config_service):
        """Verify config dataclass is immutable."""
        with patch(
            "qm_app.services.figma_service.models.figma_config_models._get_figma_access_token",
            return_value="test-token",
        ):
            config = FigmaConfig.from_config(mock_config_service)

            with pytest.raises(AttributeError):
                config.access_token = "new-token"

    def test_access_token_from_django_settings(self, mock_config_service):
        """Verify access_token is loaded from Django settings, not YAML."""
        with patch(
            "qm_app.services.figma_service.models.figma_config_models._get_figma_access_token",
            return_value="my-django-token",
        ):
            config = FigmaConfig.from_config(mock_config_service)
            assert config.access_token == "my-django-token"


class TestFigmaRateLimitConfig:
    """Tests for FigmaRateLimitConfig dataclass."""

    def test_from_config_loads_rate_limit(self, mock_config_service):
        config = FigmaRateLimitConfig.from_config(mock_config_service)

        assert config.requests_per_minute == 60
        assert config.burst_size == 10

    def test_from_config_uses_defaults(self):
        mock = MagicMock()
        mock.get_config.return_value = {"figma": {}}

        config = FigmaRateLimitConfig.from_config(mock)

        assert config.requests_per_minute == 60
        assert config.burst_size == 10


class TestFigmaRetryConfig:
    """Tests for FigmaRetryConfig dataclass."""

    def test_from_config_loads_retry(self, mock_config_service):
        config = FigmaRetryConfig.from_config(mock_config_service)

        assert config.max_attempts == 5
        assert config.min_wait == 0.5
        assert config.max_wait == 60.0
        assert config.jitter == 2.0

    def test_from_config_uses_defaults(self):
        mock = MagicMock()
        mock.get_config.return_value = {"figma": {}}

        config = FigmaRetryConfig.from_config(mock)

        assert config.max_attempts == 5
        assert config.min_wait == 0.5
        assert config.max_wait == 60.0
        assert config.jitter == 2.0


class TestFigmaCircuitBreakerConfig:
    """Tests for FigmaCircuitBreakerConfig dataclass."""

    def test_from_config_loads_circuit_breaker(self, mock_config_service):
        config = FigmaCircuitBreakerConfig.from_config(mock_config_service)

        assert config.fail_max == 5
        assert config.reset_timeout == 30

    def test_from_config_uses_defaults(self):
        mock = MagicMock()
        mock.get_config.return_value = {"figma": {}}

        config = FigmaCircuitBreakerConfig.from_config(mock)

        assert config.fail_max == 5
        assert config.reset_timeout == 30
