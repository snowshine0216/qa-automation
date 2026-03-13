"""
Unit tests for MCP configuration models.

Tests for MCPServerConfig, AgentModelsConfig, and MCPConfig dataclasses
defined in mcp_config.py.

Design Reference: docs/1_1_PROJECT_CONFIG_SETUP_TDD_DESIGN.md
"""

import pytest
from dataclasses import FrozenInstanceError
from unittest.mock import MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    MCPServerConfig,
    AgentModelsConfig,
    MCPConfig,
)


# =============================================================================
# TestMCPServerConfig
# =============================================================================

class TestMCPServerConfig:
    """Tests for MCPServerConfig dataclass."""

    def test_from_dict_happy_path(self):
        """Valid dict -> MCPServerConfig with all fields populated."""
        data = {
            "command": "uvx",
            "args": ["mcp-atlassian", "--enabled-tools", "jira_get_issue"],
            "env_keys": ["JIRA_URL", "JIRA_API_TOKEN"],
        }
        config = MCPServerConfig.from_dict("atlassian", data)

        assert config.name == "atlassian"
        assert config.command == "uvx"
        assert config.args == ("mcp-atlassian", "--enabled-tools", "jira_get_issue")
        assert config.env_keys == ("JIRA_URL", "JIRA_API_TOKEN")

    def test_from_dict_empty_defaults(self):
        """Empty dict -> empty defaults for all optional fields."""
        config = MCPServerConfig.from_dict("test", {})

        assert config.name == "test"
        assert config.command == ""
        assert config.args == ()
        assert config.env_keys == ()

    def test_from_dict_partial_fields(self):
        """Partial dict -> provided values + defaults for missing."""
        data = {
            "command": "github-mcp-server",
            # args and env_keys missing
        }
        config = MCPServerConfig.from_dict("github", data)

        assert config.name == "github"
        assert config.command == "github-mcp-server"
        assert config.args == ()
        assert config.env_keys == ()

    def test_immutability(self):
        """Frozen dataclass -> AttributeError on mutation attempt."""
        config = MCPServerConfig.from_dict("test", {"command": "uvx"})

        with pytest.raises(FrozenInstanceError):
            config.command = "changed"

    def test_args_is_tuple(self):
        """Args should be converted to immutable tuple."""
        data = {"args": ["arg1", "arg2"]}
        config = MCPServerConfig.from_dict("test", data)

        assert isinstance(config.args, tuple)
        assert config.args == ("arg1", "arg2")

    def test_env_keys_is_tuple(self):
        """Env keys should be converted to immutable tuple."""
        data = {"env_keys": ["KEY1", "KEY2"]}
        config = MCPServerConfig.from_dict("test", data)

        assert isinstance(config.env_keys, tuple)
        assert config.env_keys == ("KEY1", "KEY2")

    def test_resolve_env_from_settings(self):
        """Test environment variable resolution from Django settings."""
        config = MCPServerConfig(
            name="test",
            command="cmd",
            args=(),
            env_keys=("TEST_KEY_1", "TEST_KEY_2", "MISSING_KEY")
        )

        # Create a simple object to simulate Django settings
        class MockSettings:
            TEST_KEY_1 = "value1"
            TEST_KEY_2 = "value2"
            # MISSING_KEY intentionally not defined

        with patch(
            'qm_app.services.qa_service.qa_plan_service.config.mcp_config.settings',
            MockSettings()
        ):
            resolved = config.resolve_env()

            assert resolved["TEST_KEY_1"] == "value1"
            assert resolved["TEST_KEY_2"] == "value2"
            assert resolved["MISSING_KEY"] == ""  # Default for missing

    def test_resolve_env_none_value(self):
        """Test that None values are converted to empty string."""
        config = MCPServerConfig(
            name="test",
            command="cmd",
            args=(),
            env_keys=("NULL_KEY",)
        )

        with patch(
            'qm_app.services.qa_service.qa_plan_service.config.mcp_config.settings'
        ) as mock_settings:
            mock_settings.NULL_KEY = None

            resolved = config.resolve_env()
            assert resolved["NULL_KEY"] == ""

    def test_to_mcp_server_params(self):
        """Test conversion to MCP server params format."""
        config = MCPServerConfig(
            name="test",
            command="uvx",
            args=("mcp-atlassian",),
            env_keys=("JIRA_URL",)
        )

        with patch(
            'qm_app.services.qa_service.qa_plan_service.config.mcp_config.settings'
        ) as mock_settings:
            mock_settings.JIRA_URL = "https://test.atlassian.net"

            params = config.to_mcp_server_params()

            assert params["command"] == "uvx"
            assert params["args"] == ["mcp-atlassian"]  # Converted to list
            assert params["env"]["JIRA_URL"] == "https://test.atlassian.net"


# =============================================================================
# TestAgentModelsConfig
# =============================================================================

class TestAgentModelsConfig:
    """Tests for AgentModelsConfig dataclass."""

    def test_from_dict_happy_path(self):
        """Valid dict -> AgentModelsConfig with all fields provided."""
        data = {
            "guardrail": "gpt-4o-mini",
            "draft": "o1-preview",
            "eval": "gpt-4o",
            "refactor": "claude-sonnet-4.5",
            "publish": "gpt-4o-mini",
        }
        config = AgentModelsConfig.from_dict(data)

        assert config.guardrail == "gpt-4o-mini"
        assert config.draft == "o1-preview"
        assert config.eval == "gpt-4o"
        assert config.refactor == "claude-sonnet-4.5"
        assert config.publish == "gpt-4o-mini"

    def test_from_dict_partial_with_defaults(self):
        """Partial dict -> provided values + defaults for missing."""
        data = {"draft": "o1-preview", "eval": "gpt-4o"}
        config = AgentModelsConfig.from_dict(data)

        assert config.guardrail == "gpt-4o-mini"  # default
        assert config.draft == "o1-preview"
        assert config.eval == "gpt-4o"
        assert config.refactor == "gpt-4o"  # default
        assert config.publish == "gpt-4o-mini"  # default

    def test_from_dict_all_defaults(self):
        """Empty dict -> all defaults applied."""
        config = AgentModelsConfig.from_dict({})

        assert config.guardrail == "gpt-4o-mini"  # default
        assert config.draft == "gpt-4o"
        assert config.eval == "gpt-4o-mini"
        assert config.refactor == "gpt-4o"
        assert config.publish == "gpt-4o-mini"

    def test_guardrail_default(self):
        """Guardrail field defaults to gpt-4o-mini."""
        config = AgentModelsConfig.from_dict({})
        assert config.guardrail == "gpt-4o-mini"

    def test_guardrail_custom_value(self):
        """Guardrail field accepts custom model."""
        data = {"guardrail": "custom-guardrail-model"}
        config = AgentModelsConfig.from_dict(data)
        assert config.guardrail == "custom-guardrail-model"

    def test_immutability(self):
        """Frozen dataclass -> AttributeError on mutation attempt."""
        config = AgentModelsConfig.from_dict({})

        with pytest.raises(FrozenInstanceError):
            config.draft = "changed"


# =============================================================================
# TestMCPConfig
# =============================================================================

class TestMCPConfig:
    """Tests for MCPConfig aggregate dataclass."""

    def test_from_config_happy_path(self):
        """Load from mock ConfigurationService with complete config."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {
            "qa_plan": {
                "mcp_servers": {
                    "atlassian": {
                        "command": "uvx",
                        "args": ["mcp-atlassian"],
                        "env_keys": ["JIRA_URL"],
                    },
                    "github": {
                        "command": "github-mcp-server",
                        "args": ["stdio"],
                        "env_keys": ["GITHUB_PERSONAL_ACCESS_TOKEN"],
                    },
                },
                "agent_models": {
                    "draft": "o1-preview",
                    "eval": "gpt-4o",
                    "refactor": "gpt-4o",
                    "publish": "gpt-4o-mini",
                },
            },
        }

        config = MCPConfig.from_config(mock_service)

        # Verify Atlassian config
        assert config.atlassian.name == "atlassian"
        assert config.atlassian.command == "uvx"
        assert config.atlassian.args == ("mcp-atlassian",)
        assert config.atlassian.env_keys == ("JIRA_URL",)

        # Verify GitHub config
        assert config.github.name == "github"
        assert config.github.command == "github-mcp-server"
        assert config.github.args == ("stdio",)

        # Verify agent models
        assert config.agent_models.draft == "o1-preview"
        assert config.agent_models.eval == "gpt-4o"

    def test_from_config_missing_sections(self):
        """Missing sections -> empty defaults for all."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {}

        config = MCPConfig.from_config(mock_service)

        # Verify defaults
        assert config.atlassian.command == ""
        assert config.github.command == ""
        assert config.agent_models.draft == "gpt-4o"

    def test_from_config_partial_sections(self):
        """Partial sections -> provided + defaults for missing."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {
            "qa_plan": {
                "mcp_servers": {
                    "atlassian": {"command": "uvx"},
                    # github missing
                },
                # agent_models missing
            },
        }

        config = MCPConfig.from_config(mock_service)

        assert config.atlassian.command == "uvx"
        assert config.github.command == ""  # default
        assert config.agent_models.draft == "gpt-4o"  # default

    def test_from_config_none_return(self):
        """get_config returns None -> empty defaults for all."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = None

        config = MCPConfig.from_config(mock_service)

        assert config.atlassian.command == ""
        assert config.github.command == ""
        assert config.agent_models.draft == "gpt-4o"

    def test_get_server_by_name(self):
        """Test server lookup by name."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {
            "qa_plan": {
                "mcp_servers": {
                    "atlassian": {"command": "uvx"},
                    "github": {"command": "github-mcp-server"},
                },
            },
        }

        config = MCPConfig.from_config(mock_service)

        atlassian = config.get_server_by_name("atlassian")
        assert atlassian is not None
        assert atlassian.command == "uvx"

        github = config.get_server_by_name("github")
        assert github is not None
        assert github.command == "github-mcp-server"

        unknown = config.get_server_by_name("unknown")
        assert unknown is None

    def test_list_server_names(self):
        """Test listing all server names."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {}

        config = MCPConfig.from_config(mock_service)

        names = config.list_server_names()
        assert names == ("atlassian", "github")

    def test_immutability(self):
        """Frozen dataclass -> AttributeError on mutation attempt."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {}

        config = MCPConfig.from_config(mock_service)

        with pytest.raises(FrozenInstanceError):
            config.atlassian = None


# =============================================================================
# Integration Tests
# =============================================================================

class TestMCPConfigIntegration:
    """Integration tests that verify config loading from actual YAML."""

    def test_load_from_real_config_service(self):
        """
        Integration test: Load MCP config from real qa_plan_service.yaml.

        This test verifies that the configuration can be loaded from
        the actual YAML file using the real ConfigurationService.
        """
        from qm_app.services.configuration_service import get_config_service

        config_service = get_config_service()
        config = MCPConfig.from_config(config_service)

        # Verify Atlassian config loaded from YAML
        assert config.atlassian.name == "atlassian"
        assert config.atlassian.command == "uvx"
        assert "mcp-atlassian" in config.atlassian.args
        assert "JIRA_URL" in config.atlassian.env_keys

        # Verify GitHub config loaded from YAML
        assert config.github.name == "github"
        assert config.github.command == "github-mcp-server"
        assert "stdio" in config.github.args

        # Verify agent models loaded from YAML
        assert config.agent_models.draft in ("gpt-4o", "o1-preview", "claude-sonnet-4.5")
        assert config.agent_models.eval is not None
