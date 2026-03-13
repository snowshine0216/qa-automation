"""
Tests for MCP Server Factory Module.

Tests cover:
- Environment variable building from Django settings
- Factory function behavior
- Generic factory routing
- Stdio redirect context manager
- MCPServerParams Pydantic model

Design Reference: docs/MCP_SERVER_SETUP_TDD_DESIGN.md
"""

import sys
from io import StringIO
from unittest.mock import patch

import pytest

from qm_app.services.shared.mcp_servers import (
    _build_github_env,
    _build_atlassian_env,
    _build_github_params,
    _build_atlassian_params,
    create_github_mcp,
    create_atlassian_mcp,
    get_mcp_server,
    StdioRedirectContext,
    _GITHUB_MCP_TOOLS,
)
from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerType,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_github_settings():
    """Mock Django settings with valid GitHub credentials."""
    with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
        mock_settings.GITHUB_TOKEN = "ghp_test_token_123"
        yield mock_settings


@pytest.fixture
def mock_atlassian_settings():
    """Mock Django settings with valid Atlassian credentials."""
    with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
        mock_settings.JIRA_SERVER = "https://test.atlassian.net"
        mock_settings.JIRA_EMAIL = "test@example.com"
        mock_settings.JIRA_API_TOKEN = "test_jira_token"
        mock_settings.CONFLUENCE_SERVER = "https://test.atlassian.net/wiki"
        mock_settings.CONFLUENCE_EMAIL = "test@example.com"
        mock_settings.CONFLUENCE_API_TOKEN = "test_jira_token"
        yield mock_settings


@pytest.fixture
def mock_all_settings():
    """Mock Django settings with all credentials."""
    with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
        # GitHub
        mock_settings.GITHUB_TOKEN = "ghp_test_token_123"
        # Atlassian
        mock_settings.JIRA_SERVER = "https://test.atlassian.net"
        mock_settings.JIRA_EMAIL = "test@example.com"
        mock_settings.JIRA_API_TOKEN = "test_jira_token"
        mock_settings.CONFLUENCE_SERVER = "https://test.atlassian.net/wiki"
        mock_settings.CONFLUENCE_EMAIL = "test@example.com"
        mock_settings.CONFLUENCE_API_TOKEN = "test_jira_token"
        yield mock_settings


# =============================================================================
# MCPServerParams Tests
# =============================================================================


class TestMCPServerParams:
    """Tests for MCPServerParams Pydantic model."""

    def test_to_mcp_params_dict(self):
        """MCPServerParams → dict conversion."""
        params = MCPServerParams(
            command="uvx",
            args=["mcp-atlassian"],
            env={"JIRA_URL": "https://example.com"},
        )

        result = params.to_mcp_params_dict()

        assert result == {
            "command": "uvx",
            "args": ["mcp-atlassian"],
            "env": {"JIRA_URL": "https://example.com"},
        }

    def test_params_immutable(self):
        """MCPServerParams is immutable (frozen=True)."""
        params = MCPServerParams(
            command="uvx",
            args=["mcp-atlassian"],
            env={"KEY": "value"},
        )

        # Pydantic v2 frozen models raise ValidationError on mutation
        with pytest.raises(Exception):  # ValidationError or TypeError
            params.command = "new_command"

    def test_default_values(self):
        """MCPServerParams uses correct defaults."""
        params = MCPServerParams(command="test")

        assert params.args == []
        assert params.env == {}


# =============================================================================
# GitHub Environment Builder Tests
# =============================================================================


class TestBuildGitHubEnv:
    """Tests for _build_github_env function."""

    def test_happy_path(self, mock_github_settings):
        """Valid GitHub settings → env dict."""
        env = _build_github_env()

        assert env["GITHUB_PERSONAL_ACCESS_TOKEN"] == "ghp_test_token_123"
        assert env["GITHUB_TOOLS"] == _GITHUB_MCP_TOOLS

    def test_missing_token(self):
        """Missing GITHUB_TOKEN → ValueError."""
        with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
            mock_settings.GITHUB_TOKEN = None

            with pytest.raises(ValueError, match="GITHUB_TOKEN is not configured"):
                _build_github_env()

    def test_empty_string_token(self):
        """Empty string GITHUB_TOKEN → ValueError."""
        with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
            mock_settings.GITHUB_TOKEN = ""

            with pytest.raises(ValueError, match="GITHUB_TOKEN is not configured"):
                _build_github_env()


# =============================================================================
# GitHub Params Builder Tests
# =============================================================================


class TestBuildGitHubParams:
    """Tests for _build_github_params function."""

    def test_returns_mcp_server_params(self, mock_github_settings):
        """Returns MCPServerParams with correct values."""
        params = _build_github_params()

        assert isinstance(params, MCPServerParams)
        assert params.command == "github-mcp-server"
        assert params.args == ["stdio"]
        assert "GITHUB_PERSONAL_ACCESS_TOKEN" in params.env


# =============================================================================
# Atlassian Environment Builder Tests
# =============================================================================


class TestBuildAtlassianEnv:
    """Tests for _build_atlassian_env function."""

    def test_happy_path(self, mock_atlassian_settings):
        """Valid Atlassian settings → env dict."""
        env = _build_atlassian_env()

        assert env["JIRA_URL"] == "https://test.atlassian.net"
        assert env["JIRA_USERNAME"] == "test@example.com"
        assert env["JIRA_API_TOKEN"] == "test_jira_token"
        assert env["CONFLUENCE_URL"] == "https://test.atlassian.net/wiki"
        assert env["CONFLUENCE_USERNAME"] == "test@example.com"
        assert env["CONFLUENCE_API_TOKEN"] == "test_jira_token"

    def test_missing_jira_server(self):
        """Missing JIRA_SERVER → ValueError."""
        with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
            mock_settings.JIRA_SERVER = None
            mock_settings.JIRA_EMAIL = "test@example.com"
            mock_settings.JIRA_API_TOKEN = "token"
            mock_settings.CONFLUENCE_SERVER = "https://test.atlassian.net/wiki"

            with pytest.raises(ValueError, match="JIRA_SERVER"):
                _build_atlassian_env()

    def test_missing_jira_email(self):
        """Missing JIRA_EMAIL → ValueError."""
        with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
            mock_settings.JIRA_SERVER = "https://test.atlassian.net"
            mock_settings.JIRA_EMAIL = None
            mock_settings.JIRA_API_TOKEN = "token"
            mock_settings.CONFLUENCE_SERVER = "https://test.atlassian.net/wiki"

            with pytest.raises(ValueError, match="JIRA_EMAIL"):
                _build_atlassian_env()

    def test_missing_multiple_credentials(self):
        """Multiple missing credentials → ValueError with all listed."""
        with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
            mock_settings.JIRA_SERVER = None
            mock_settings.JIRA_EMAIL = None
            mock_settings.JIRA_API_TOKEN = "token"
            mock_settings.CONFLUENCE_SERVER = None

            with pytest.raises(ValueError) as exc_info:
                _build_atlassian_env()

            error_msg = str(exc_info.value)
            assert "JIRA_SERVER" in error_msg
            assert "JIRA_EMAIL" in error_msg
            assert "CONFLUENCE_SERVER" in error_msg


# =============================================================================
# Atlassian Params Builder Tests
# =============================================================================


class TestBuildAtlassianParams:
    """Tests for _build_atlassian_params function."""

    def test_returns_mcp_server_params(self, mock_atlassian_settings):
        """Returns MCPServerParams with correct values."""
        params = _build_atlassian_params()

        assert isinstance(params, MCPServerParams)
        assert params.command == "uvx"
        assert "mcp-atlassian" in params.args
        assert "--enabled-tools" in params.args
        assert "JIRA_URL" in params.env


# =============================================================================
# Factory Function Tests
# =============================================================================


class TestCreateGitHubMcp:
    """Tests for create_github_mcp factory."""

    def test_returns_mcp_server_stdio(self, mock_github_settings):
        """Factory returns MCPServerStdio instance."""
        from agents.mcp import MCPServerStdio

        server = create_github_mcp()

        assert isinstance(server, MCPServerStdio)

    def test_custom_timeout(self, mock_github_settings):
        """Custom timeout is applied."""
        server = create_github_mcp(timeout_seconds=120.0)

        # MCPServerStdio stores timeout in client_session_timeout_seconds
        assert server.client_session_timeout_seconds == 120.0

    def test_default_timeout(self, mock_github_settings):
        """Default timeout is 60.0 seconds."""
        server = create_github_mcp()

        assert server.client_session_timeout_seconds == 60.0

    def test_server_name_is_github(self, mock_github_settings):
        """Server name is 'GitHub'."""
        server = create_github_mcp()

        assert server.name == "GitHub"


class TestCreateAtlassianMcp:
    """Tests for create_atlassian_mcp factory."""

    def test_returns_mcp_server_stdio(self, mock_atlassian_settings):
        """Factory returns MCPServerStdio instance."""
        from agents.mcp import MCPServerStdio

        server = create_atlassian_mcp()

        assert isinstance(server, MCPServerStdio)

    def test_custom_timeout(self, mock_atlassian_settings):
        """Custom timeout is applied."""
        server = create_atlassian_mcp(timeout_seconds=120.0)

        assert server.client_session_timeout_seconds == 120.0

    def test_server_name_is_atlassian(self, mock_atlassian_settings):
        """Server name is 'Atlassian'."""
        server = create_atlassian_mcp()

        assert server.name == "Atlassian"


# =============================================================================
# Generic Factory Tests
# =============================================================================


class TestGetMcpServer:
    """Tests for get_mcp_server generic factory."""

    def test_github_type(self, mock_all_settings):
        """MCPServerType.GITHUB routes to GitHub factory."""
        from agents.mcp import MCPServerStdio

        server = get_mcp_server(MCPServerType.GITHUB)

        assert isinstance(server, MCPServerStdio)
        assert server.name == "GitHub"

    def test_atlassian_type(self, mock_all_settings):
        """MCPServerType.ATLASSIAN routes to Atlassian factory."""
        from agents.mcp import MCPServerStdio

        server = get_mcp_server(MCPServerType.ATLASSIAN)

        assert isinstance(server, MCPServerStdio)
        assert server.name == "Atlassian"

    def test_custom_timeout_passed(self, mock_all_settings):
        """Custom timeout is passed to factory."""
        server = get_mcp_server(MCPServerType.GITHUB, timeout_seconds=180.0)

        assert server.client_session_timeout_seconds == 180.0

    def test_invalid_type(self, mock_all_settings):
        """Invalid server type → ValueError."""
        with pytest.raises(ValueError, match="Unsupported MCP server type"):
            get_mcp_server("invalid_type")


# =============================================================================
# Stdio Redirect Context Tests
# =============================================================================


class TestStdioRedirectContext:
    """Tests for StdioRedirectContext context manager."""

    def test_redirects_stdout_to_stderr(self):
        """Print statements go to stderr, not stdout."""
        original_stdout = sys.stdout
        original_stderr = sys.stderr

        # Capture stderr
        captured_stderr = StringIO()
        sys.stderr = captured_stderr

        try:
            with StdioRedirectContext():
                print("This should go to stderr")

            output = captured_stderr.getvalue()
            assert "This should go to stderr" in output
        finally:
            sys.stdout = original_stdout
            sys.stderr = original_stderr

    def test_restores_stdout_after_context(self):
        """Stdout is restored after context exits."""
        original_stdout = sys.stdout

        with StdioRedirectContext():
            pass  # Do something

        assert sys.stdout is original_stdout

    def test_restores_stdout_on_exception(self):
        """Stdout is restored even if exception occurs."""
        original_stdout = sys.stdout

        try:
            with StdioRedirectContext():
                raise RuntimeError("Test exception")
        except RuntimeError:
            pass

        assert sys.stdout is original_stdout


# =============================================================================
# MCPServerType Enum Tests
# =============================================================================


class TestMCPServerType:
    """Tests for MCPServerType enum."""

    def test_github_value(self):
        """MCPServerType.GITHUB has value 'github'."""
        assert MCPServerType.GITHUB.value == "github"

    def test_atlassian_value(self):
        """MCPServerType.ATLASSIAN has value 'atlassian'."""
        assert MCPServerType.ATLASSIAN.value == "atlassian"

    def test_is_string_enum(self):
        """MCPServerType inherits from str."""
        assert isinstance(MCPServerType.GITHUB, str)
        assert MCPServerType.GITHUB == "github"
