"""
Unit tests for Agent Model Configuration module.

Tests for AgentConfigProfile, AgentModelBundle, and YAML loading functions.

Design Reference: docs/3_LITELLM_MODEL_ENHANCEMENT_TDD_DESIGN.md
"""

import pytest
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch, MagicMock

from qm_app.services.shared.models.agent_model_config import (
    AgentConfigProfile,
    AgentModelBundle,
    load_agent_config,
    _resolve_setting_value,
    _parse_models_list,
    _extract_profile_section,
    _resolve_base_url,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_yaml_content():
    """Sample YAML content for testing."""
    return """
default: litellm

litellm:
  provider: openrouter
  base_url: https://openrouter.ai/api/v1
  api_key_setting: OPENROUTER_API_KEY
  default_model: meta-llama/llama-3.3-70b-instruct
  include_usage: true
  temperature: 0.0
  models:
    - draft: meta-llama/llama-3.3-70b-instruct
    - guardrail: anthropic/claude-sonnet-4.5
    - eval: openai/gpt-5.2

openai:
  base_url: OPENAI_BASE_URL
  api_key_setting: OPENAI_API_KEY
  default_model: gpt-4o-mini
  temperature: 0.0
  override_default_setup: true
"""


@pytest.fixture
def temp_config_file(sample_yaml_content):
    """Create a temporary config file for testing."""
    with NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(sample_yaml_content)
        f.flush()
        yield Path(f.name)


# =============================================================================
# Test AgentConfigProfile
# =============================================================================


class TestAgentConfigProfile:
    """Tests for AgentConfigProfile dataclass."""

    def test_creation_with_all_fields(self):
        """Create profile with all fields populated."""
        profile = AgentConfigProfile(
            provider="openrouter",
            base_url="https://openrouter.ai/api/v1",
            api_key="test-key",
            default_model="gpt-4o",
            include_usage=True,
            temperature=0.5,
            override_default_setup=False,
            models={"draft": "model-a", "eval": "model-b"},
        )

        assert profile.provider == "openrouter"
        assert profile.base_url == "https://openrouter.ai/api/v1"
        assert profile.api_key == "test-key"
        assert profile.default_model == "gpt-4o"
        assert profile.include_usage is True
        assert profile.temperature == 0.5
        assert profile.override_default_setup is False
        assert profile.models == {"draft": "model-a", "eval": "model-b"}

    def test_creation_with_none_optional_fields(self):
        """Create profile with None for optional fields."""
        profile = AgentConfigProfile(
            provider=None,
            base_url=None,
            api_key=None,
            default_model="gpt-4o",
            include_usage=True,
            temperature=0.0,
            override_default_setup=False,
            models={},
        )

        assert profile.provider is None
        assert profile.base_url is None
        assert profile.api_key is None

    def test_immutability(self):
        """Profile should be immutable (frozen dataclass)."""
        profile = AgentConfigProfile(
            provider="openrouter",
            base_url=None,
            api_key=None,
            default_model="gpt-4o",
            include_usage=True,
            temperature=0.0,
            override_default_setup=False,
            models={},
        )

        with pytest.raises(FrozenInstanceError):
            profile.provider = "changed"


# =============================================================================
# Test AgentModelBundle
# =============================================================================


class TestAgentModelBundle:
    """Tests for AgentModelBundle dataclass."""

    def test_creation(self):
        """Create bundle with model and settings."""
        mock_model = MagicMock()
        bundle = AgentModelBundle(
            model=mock_model,
            temperature=0.7,
            include_usage=True,
        )

        assert bundle.model is mock_model
        assert bundle.temperature == 0.7
        assert bundle.include_usage is True

    def test_immutability(self):
        """Bundle should be immutable (frozen dataclass)."""
        mock_model = MagicMock()
        bundle = AgentModelBundle(
            model=mock_model,
            temperature=0.0,
            include_usage=True,
        )

        with pytest.raises(FrozenInstanceError):
            bundle.temperature = 0.5


# =============================================================================
# Test Helper Functions
# =============================================================================


class TestParseModelsList:
    """Tests for _parse_models_list function."""

    def test_parse_valid_list(self):
        """Parse list of single-key dicts to flat dict."""
        models_list = [
            {"draft": "model-a"},
            {"eval": "model-b"},
            {"guardrail": "model-c"},
        ]

        result = _parse_models_list(models_list)

        assert result == {
            "draft": "model-a",
            "eval": "model-b",
            "guardrail": "model-c",
        }

    def test_parse_empty_list(self):
        """Parse empty list returns empty dict."""
        result = _parse_models_list([])
        assert result == {}

    def test_parse_multi_key_dict(self):
        """Parse items with multiple keys (edge case)."""
        models_list = [
            {"draft": "model-a", "eval": "model-b"},
        ]

        result = _parse_models_list(models_list)

        # Both keys should be extracted
        assert result == {"draft": "model-a", "eval": "model-b"}


class TestExtractProfileSection:
    """Tests for _extract_profile_section function."""

    def test_extract_existing_section(self):
        """Extract existing profile section."""
        config = {
            "default": "litellm",
            "litellm": {"provider": "openrouter"},
            "openai": {"default_model": "gpt-4o"},
        }

        section = _extract_profile_section(config, "litellm")

        assert section == {"provider": "openrouter"}

    def test_extract_missing_section(self):
        """Raise ValueError for missing section."""
        config = {"default": "litellm"}

        with pytest.raises(ValueError, match="Profile 'missing' not found"):
            _extract_profile_section(config, "missing")


class TestResolveBaseUrl:
    """Tests for _resolve_base_url function."""

    def test_resolve_literal_url(self):
        """Literal URL starting with http is returned as-is."""
        section = {"base_url": "https://openrouter.ai/api/v1"}

        result = _resolve_base_url(section)

        assert result == "https://openrouter.ai/api/v1"

    def test_resolve_settings_attribute(self):
        """Settings attribute name is resolved via Django settings."""
        section = {"base_url": "OPENAI_BASE_URL"}

        with patch(
            'qm_app.services.shared.models.agent_model_config.settings'
        ) as mock_settings:
            mock_settings.OPENAI_BASE_URL = "https://api.openai.com/v1"

            result = _resolve_base_url(section)

            assert result == "https://api.openai.com/v1"

    def test_resolve_missing_base_url(self):
        """Missing base_url returns None."""
        section = {}

        result = _resolve_base_url(section)

        assert result is None

    def test_resolve_none_base_url(self):
        """None base_url returns None."""
        section = {"base_url": None}

        result = _resolve_base_url(section)

        assert result is None


class TestResolveSettingValue:
    """Tests for _resolve_setting_value function."""

    def test_resolve_existing_setting(self):
        """Resolve existing Django setting."""
        with patch(
            'qm_app.services.shared.models.agent_model_config.settings'
        ) as mock_settings:
            mock_settings.TEST_KEY = "test_value"

            result = _resolve_setting_value("TEST_KEY")

            assert result == "test_value"

    def test_resolve_missing_setting(self):
        """Resolve missing setting returns None."""
        with patch(
            'qm_app.services.shared.models.agent_model_config.settings'
        ) as mock_settings:
            # Attribute doesn't exist
            del mock_settings.MISSING_KEY

            result = _resolve_setting_value("MISSING_KEY")

            assert result is None

    def test_resolve_none_setting_name(self):
        """None setting name returns None."""
        result = _resolve_setting_value(None)
        assert result is None

    def test_resolve_empty_setting_name(self):
        """Empty setting name returns None."""
        result = _resolve_setting_value("")
        assert result is None


# =============================================================================
# Test load_agent_config
# =============================================================================


class TestLoadAgentConfig:
    """Tests for load_agent_config function."""

    def test_load_from_temp_file(self, temp_config_file):
        """Load configuration from temporary file."""
        with patch(
            'qm_app.services.shared.models.agent_model_config.settings'
        ) as mock_settings:
            mock_settings.OPENROUTER_API_KEY = "test-api-key"

            config = load_agent_config(temp_config_file)

            assert config.provider == "openrouter"
            assert config.base_url == "https://openrouter.ai/api/v1"
            assert config.api_key == "test-api-key"
            assert config.default_model == "meta-llama/llama-3.3-70b-instruct"
            assert config.include_usage is True
            assert config.temperature == 0.0
            assert config.override_default_setup is False
            assert config.models == {
                "draft": "meta-llama/llama-3.3-70b-instruct",
                "guardrail": "anthropic/claude-sonnet-4.5",
                "eval": "openai/gpt-5.2",
            }

    def test_load_missing_file(self):
        """Raise FileNotFoundError for missing config file."""
        with pytest.raises(FileNotFoundError):
            load_agent_config(Path("/nonexistent/config.yaml"))

    def test_load_with_openai_profile(self):
        """Load configuration with openai as default profile."""
        yaml_content = """
default: openai

openai:
  base_url: OPENAI_BASE_URL
  api_key_setting: OPENAI_API_KEY
  default_model: gpt-4o-mini
  temperature: 0.7
  override_default_setup: true
"""
        with NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config_path = Path(f.name)

        with patch(
            'qm_app.services.shared.models.agent_model_config.settings'
        ) as mock_settings:
            mock_settings.OPENAI_BASE_URL = "https://api.openai.com/v1"
            mock_settings.OPENAI_API_KEY = "sk-test"

            config = load_agent_config(config_path)

            assert config.provider is None
            assert config.base_url == "https://api.openai.com/v1"
            assert config.api_key == "sk-test"
            assert config.default_model == "gpt-4o-mini"
            assert config.temperature == 0.7
            assert config.override_default_setup is True

    def test_load_with_missing_models(self):
        """Load configuration with no models list."""
        yaml_content = """
default: litellm

litellm:
  provider: openrouter
  base_url: https://openrouter.ai/api/v1
  api_key_setting: OPENROUTER_API_KEY
  default_model: gpt-4o
"""
        with NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config_path = Path(f.name)

        with patch(
            'qm_app.services.shared.models.agent_model_config.settings'
        ) as mock_settings:
            mock_settings.OPENROUTER_API_KEY = "test-key"

            config = load_agent_config(config_path)

            assert config.models == {}
            assert config.default_model == "gpt-4o"


# =============================================================================
# Integration Tests
# =============================================================================


class TestLoadAgentConfigIntegration:
    """Integration tests for loading real config file."""

    def test_load_from_real_config(self):
        """Load from actual config/openai_agent_config.yaml."""
        # This test loads the real config file
        config = load_agent_config()

        # Verify basic structure
        assert config.default_model is not None
        assert isinstance(config.models, dict)
        assert isinstance(config.temperature, float)
        assert isinstance(config.include_usage, bool)
