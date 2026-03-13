"""
MCP Server Factory Module

Provides pre-configured MCP server instances for use across services.
All credentials are read from Django settings.

Usage:
    from qm_app.services.shared.mcp_servers import (
        create_github_mcp,
        create_atlassian_mcp,
        get_mcp_server,
        StdioRedirectContext,
    )

    # Create GitHub MCP server
    github_server = create_github_mcp()

    # Use with agent
    async with github_server as mcp_github:
        agent = Agent(
            name="GitHub Assistant",
            mcp_servers=[mcp_github],
        )
        with StdioRedirectContext():
            result = await Runner.run(agent, "List PRs")

Design Reference: docs/MCP_SERVER_SETUP_TDD_DESIGN.md
"""

import sys
from contextlib import contextmanager, redirect_stdout
from typing import Generator

from django.conf import settings
from agents.mcp import MCPServerStdio

from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerType,
)
from qm_app.utils.logger import LoggerManager


# =============================================================================
# Logger Setup
# =============================================================================

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Constants
# =============================================================================

# GitHub MCP Server Configuration
_GITHUB_MCP_NAME = "GitHub"
_GITHUB_MCP_COMMAND = "github-mcp-server"
_GITHUB_MCP_ARGS = ("stdio",)
_GITHUB_MCP_TOOLS = (
    "get_file_contents,pull_request_read,search_code,search_pull_requests,"
    "search_repositories,get_commit,list_branches,list_commits,list_pull_requests"
)

# Atlassian MCP Server Configuration
_ATLASSIAN_MCP_NAME = "Atlassian"
_ATLASSIAN_MCP_COMMAND = "uvx"
_ATLASSIAN_MCP_ARGS = (
    "--python=3.12",
    "mcp-atlassian",
    "--enabled-tools",
    "confluence_search,confluence_get_page,confluence_create_page,confluence_update_page,jira_get_issue,jira_search,jira_update_issue",
)

# Default timeout for MCP server client session
_DEFAULT_TIMEOUT_SECONDS = 60.0


# =============================================================================
# Stdio Redirect Context Manager
# =============================================================================


@contextmanager
def StdioRedirectContext() -> Generator[None, None, None]:
    """
    Context manager to redirect stdout to stderr during MCP server interactions.

    MCP servers communicate via stdio (stdin/stdout). Any print statements
    or logging to stdout can interfere with this communication. This context
    manager redirects stdout to stderr to prevent such interference.

    Usage:
        with StdioRedirectContext():
            result = await Runner.run(agent, "Query")
            print(result.final_output)  # Goes to stderr, not stdout

    Returns:
        Generator that manages the stdout redirect context
    """
    with redirect_stdout(sys.stderr):
        yield


# =============================================================================
# GitHub MCP Server Factory
# =============================================================================


def _build_github_env() -> dict[str, str]:
    """
    Build environment variables for GitHub MCP server from Django settings.

    Returns:
        Dictionary of environment variables

    Raises:
        ValueError: If GITHUB_TOKEN is not configured
    """
    github_token = getattr(settings, "GITHUB_TOKEN", None)
    if not github_token:
        raise ValueError(
            "GITHUB_TOKEN is not configured in Django settings. "
            "Please set GITHUB_PERSONAL_ACCESS_TOKEN in .env file."
        )

    return {
        "GITHUB_PERSONAL_ACCESS_TOKEN": github_token,
        "GITHUB_TOOLS": _GITHUB_MCP_TOOLS,
    }


def _build_github_params() -> MCPServerParams:
    """
    Build MCPServerParams for GitHub MCP server.

    Returns:
        MCPServerParams configured for GitHub MCP server
    """
    return MCPServerParams(
        command=_GITHUB_MCP_COMMAND,
        args=list(_GITHUB_MCP_ARGS),
        env=_build_github_env(),
    )


def create_github_mcp(
    timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
) -> MCPServerStdio:
    """
    Create a configured GitHub MCP server instance.

    The returned MCPServerStdio instance should be used as an async context manager.
    Credentials are read from Django settings.GITHUB_TOKEN.

    Args:
        timeout_seconds: Client session timeout (default: 60.0)

    Returns:
        MCPServerStdio instance ready for async context manager use

    Raises:
        ValueError: If GITHUB_TOKEN is not configured

    Example:
        github_server = create_github_mcp()
        async with github_server as mcp_github:
            agent = Agent(name="GitHub Bot", mcp_servers=[mcp_github])
            with StdioRedirectContext():
                result = await Runner.run(agent, "List open PRs")
    """
    logger.debug("Creating GitHub MCP server with timeout=%s", timeout_seconds)

    try:
        params = _build_github_params()
        logger.debug("GitHub MCP params built successfully")
    except ValueError as e:
        logger.error("Failed to build GitHub MCP params: %s", e)
        raise

    return MCPServerStdio(
        name=_GITHUB_MCP_NAME,
        params=params.to_mcp_params_dict(),
        client_session_timeout_seconds=timeout_seconds,
    )


# =============================================================================
# Atlassian MCP Server Factory
# =============================================================================


def _build_atlassian_env() -> dict[str, str]:
    """
    Build environment variables for Atlassian MCP server from Django settings.

    Returns:
        Dictionary of environment variables

    Raises:
        ValueError: If required Atlassian credentials are not configured
    """
    # JIRA settings
    jira_server = getattr(settings, "JIRA_SERVER", None)
    jira_email = getattr(settings, "JIRA_EMAIL", None)
    jira_api_token = getattr(settings, "JIRA_API_TOKEN", None)

    # Confluence settings (derived from JIRA in Django settings)
    confluence_server = getattr(settings, "CONFLUENCE_SERVER", None)
    confluence_email = getattr(settings, "CONFLUENCE_EMAIL", jira_email)
    confluence_api_token = getattr(settings, "CONFLUENCE_API_TOKEN", jira_api_token)

    # Validate required credentials
    missing = []
    if not jira_server:
        missing.append("JIRA_SERVER")
    if not jira_email:
        missing.append("JIRA_EMAIL")
    if not jira_api_token:
        missing.append("JIRA_API_TOKEN")
    if not confluence_server:
        missing.append("CONFLUENCE_SERVER")

    if missing:
        raise ValueError(
            f"Missing Atlassian credentials in Django settings: {', '.join(missing)}. "
            "Please configure these in .env file."
        )

    return {
        "JIRA_URL": jira_server,
        "JIRA_USERNAME": jira_email,
        "JIRA_API_TOKEN": jira_api_token,
        "CONFLUENCE_URL": confluence_server,
        "CONFLUENCE_USERNAME": confluence_email,
        "CONFLUENCE_API_TOKEN": confluence_api_token,
    }


def _build_atlassian_params() -> MCPServerParams:
    """
    Build MCPServerParams for Atlassian MCP server.

    Returns:
        MCPServerParams configured for Atlassian MCP server
    """
    return MCPServerParams(
        command=_ATLASSIAN_MCP_COMMAND,
        args=list(_ATLASSIAN_MCP_ARGS),
        env=_build_atlassian_env(),
    )


def create_atlassian_mcp(
    timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
) -> MCPServerStdio:
    """
    Create a configured Atlassian MCP server instance.

    The returned MCPServerStdio instance should be used as an async context manager.
    Credentials are read from Django settings (JIRA_*, CONFLUENCE_*).

    Args:
        timeout_seconds: Client session timeout (default: 60.0)

    Returns:
        MCPServerStdio instance ready for async context manager use

    Raises:
        ValueError: If required Atlassian credentials are not configured

    Example:
        atlassian_server = create_atlassian_mcp()
        async with atlassian_server as mcp_atlassian:
            agent = Agent(name="Atlassian Bot", mcp_servers=[mcp_atlassian])
            with StdioRedirectContext():
                result = await Runner.run(agent, "Search JIRA issues")
    """
    logger.debug("Creating Atlassian MCP server with timeout=%s", timeout_seconds)

    try:
        params = _build_atlassian_params()
        logger.debug("Atlassian MCP params built successfully")
    except ValueError as e:
        logger.error("Failed to build Atlassian MCP params: %s", e)
        raise

    return MCPServerStdio(
        name=_ATLASSIAN_MCP_NAME,
        params=params.to_mcp_params_dict(),
        client_session_timeout_seconds=timeout_seconds,
    )


# =============================================================================
# Generic Factory Function
# =============================================================================


def get_mcp_server(
    server_type: MCPServerType,
    timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
) -> MCPServerStdio:
    """
    Get an MCP server instance by type.

    Generic factory function that routes to specific server factories.

    Args:
        server_type: Type of MCP server to create
        timeout_seconds: Client session timeout (default: 60.0)

    Returns:
        MCPServerStdio instance ready for async context manager use

    Raises:
        ValueError: If server_type is not supported
        ValueError: If required credentials are not configured

    Example:
        server = get_mcp_server(MCPServerType.GITHUB)
        async with server as mcp:
            agent = Agent(name="Bot", mcp_servers=[mcp])
    """
    factories = {
        MCPServerType.GITHUB: create_github_mcp,
        MCPServerType.ATLASSIAN: create_atlassian_mcp,
    }

    factory = factories.get(server_type)
    if factory is None:
        raise ValueError(
            f"Unsupported MCP server type: {server_type}. "
            f"Supported types: {list(factories.keys())}"
        )

    return factory(timeout_seconds=timeout_seconds)
