"""
Unit tests for Tavily configuration models.

Tests the loading and validation of configuration dataclasses.
"""

import pytest
from unittest.mock import MagicMock, patch

from qm_app.services.tavily_service.models.tavily_config_models import (
    TavilyCircuitBreakerConfig,
    TavilyConfig,
    TavilyCrawlConfig,
    TavilyExtractConfig,
    TavilyMapConfig,
    TavilyResearchConfig,
    TavilySearchConfig,
)


class TestTavilyConfig:
    """Tests for TavilyConfig dataclass."""

    def test_from_config_happy_path(self):
        """CM-01: Load TavilyConfig from YAML."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "base_url": "https://api.tavily.com",
                "timeout_seconds": 60,
                "default_max_results": 10,
            }
        }

        with patch("django.conf.settings") as mock_settings:
            mock_settings.TAVILY_API_KEY = "test-api-key"

            config = TavilyConfig.from_config(mock_config_service)

            assert config.api_key == "test-api-key"
            assert config.base_url == "https://api.tavily.com"
            assert config.timeout_seconds == 60
            assert config.default_max_results == 10

    def test_from_config_with_secret_str(self):
        """Test loading API key from SecretStr."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {"tavily": {}}

        mock_secret = MagicMock()
        mock_secret.get_secret_value.return_value = "secret-api-key"

        with patch("django.conf.settings") as mock_settings:
            mock_settings.TAVILY_API_KEY = mock_secret

            config = TavilyConfig.from_config(mock_config_service)

            assert config.api_key == "secret-api-key"

    def test_from_config_missing_file(self):
        """CM-03: Handle missing config file gracefully."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = None

        with patch("django.conf.settings") as mock_settings:
            mock_settings.TAVILY_API_KEY = None

            config = TavilyConfig.from_config(mock_config_service)

            # Should use defaults
            assert config.api_key == ""
            assert config.base_url == "https://api.tavily.com"
            assert config.timeout_seconds == 60
            assert config.default_max_results == 10

    def test_from_config_default_values(self):
        """CM-04: Default values when keys missing."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {"tavily": {}}

        with patch("django.conf.settings") as mock_settings:
            mock_settings.TAVILY_API_KEY = ""

            config = TavilyConfig.from_config(mock_config_service)

            assert config.base_url == "https://api.tavily.com"
            assert config.timeout_seconds == 60
            assert config.default_max_results == 10


class TestTavilySearchConfig:
    """Tests for TavilySearchConfig dataclass."""

    def test_from_config_happy_path(self):
        """CM-02: Load search config from YAML."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "search": {
                    "default_search_depth": "advanced",
                    "default_include_answer": True,
                    "default_include_images": True,
                    "default_include_raw_content": True,
                }
            }
        }

        config = TavilySearchConfig.from_config(mock_config_service)

        assert config.default_search_depth == "advanced"
        assert config.default_include_answer is True
        assert config.default_include_images is True
        assert config.default_include_raw_content is True

    def test_from_config_defaults(self):
        """Test default values for search config."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {"tavily": {}}

        config = TavilySearchConfig.from_config(mock_config_service)

        assert config.default_search_depth == "basic"
        assert config.default_include_answer is False
        assert config.default_include_images is False
        assert config.default_include_raw_content is False


class TestTavilyExtractConfig:
    """Tests for TavilyExtractConfig dataclass."""

    def test_from_config_happy_path(self):
        """Test extract config loading."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "extract": {
                    "default_extract_depth": "advanced",
                    "default_format": "text",
                    "default_chunks_per_source": 5,
                }
            }
        }

        config = TavilyExtractConfig.from_config(mock_config_service)

        assert config.default_extract_depth == "advanced"
        assert config.default_format == "text"
        assert config.default_chunks_per_source == 5


class TestTavilyCrawlConfig:
    """Tests for TavilyCrawlConfig dataclass."""

    def test_from_config_happy_path(self):
        """Test crawl config loading."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "crawl": {
                    "default_max_depth": 3,
                    "default_max_breadth": 30,
                    "default_limit": 100,
                    "default_extract_depth": "advanced",
                }
            }
        }

        config = TavilyCrawlConfig.from_config(mock_config_service)

        assert config.default_max_depth == 3
        assert config.default_max_breadth == 30
        assert config.default_limit == 100
        assert config.default_extract_depth == "advanced"


class TestTavilyMapConfig:
    """Tests for TavilyMapConfig dataclass."""

    def test_from_config_happy_path(self):
        """Test map config loading."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "map": {
                    "default_max_depth": 2,
                    "default_max_breadth": 25,
                    "default_limit": 75,
                }
            }
        }

        config = TavilyMapConfig.from_config(mock_config_service)

        assert config.default_max_depth == 2
        assert config.default_max_breadth == 25
        assert config.default_limit == 75


class TestTavilyResearchConfig:
    """Tests for TavilyResearchConfig dataclass."""

    def test_from_config_happy_path(self):
        """Test research config loading."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "research": {
                    "default_model": "pro",
                }
            }
        }

        config = TavilyResearchConfig.from_config(mock_config_service)

        assert config.default_model == "pro"


class TestTavilyCircuitBreakerConfig:
    """Tests for TavilyCircuitBreakerConfig dataclass."""

    def test_from_config_happy_path(self):
        """Test circuit breaker config loading."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {
            "tavily": {
                "circuit_breaker": {
                    "fail_max": 10,
                    "reset_timeout": 60,
                }
            }
        }

        config = TavilyCircuitBreakerConfig.from_config(mock_config_service)

        assert config.fail_max == 10
        assert config.reset_timeout == 60

    def test_from_config_defaults(self):
        """Test default circuit breaker values."""
        mock_config_service = MagicMock()
        mock_config_service.get_config.return_value = {"tavily": {}}

        config = TavilyCircuitBreakerConfig.from_config(mock_config_service)

        assert config.fail_max == 5
        assert config.reset_timeout == 30
