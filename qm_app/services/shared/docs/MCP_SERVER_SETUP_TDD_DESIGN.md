# MCP Server Setup - TDD Design Document

## 1. Overview

This document defines the design for a **shared MCP (Model Context Protocol) server setup module** that provides pre-configured MCP server instances for use across different services in the QAnalyst application.

### 1.1 Objectives

1. **Centralize MCP server configuration** under `services/shared` for reuse across multiple services
2. **Deprecate YAML-based MCP configuration** in favor of direct programmatic setup
3. **Read API credentials from Django settings** (loaded from `.env`)
4. **Provide easy-to-import MCP server factories** that users can directly use
5. **Ensure stdout redirection** when interacting with MCP servers to prevent stdio interference

### 1.2 Design Principles

- **Functional Style**: Pure functions, immutable dataclasses, no side effects in factory functions
- **Lazy Initialization**: MCP servers are created on-demand, not at module import time
- **Testability**: All components are easily mockable and testable in isolation
- **Type Safety**: Full type annotations with Pydantic for API-facing models

---

## 2. Architecture Overview

```
┌────────────────────────────────────────────────────────────────────────────┐
│                           services/shared/                                  │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  ┌─────────────────────────┐    ┌─────────────────────────────────────┐   │
│  │   mcp_servers.py        │    │   models/mcp_server_models.py       │   │
│  ├─────────────────────────┤    ├─────────────────────────────────────┤   │
│  │ • create_github_mcp()   │    │ • MCPServerParams (Pydantic)        │   │
│  │ • create_atlassian_mcp()│    │ • MCPServerResult (Pydantic)        │   │
│  │ • get_mcp_server()      │    │ • MCPServerType (Enum)              │   │
│  │ • StdioRedirectContext  │    └─────────────────────────────────────┘   │
│  └─────────────────────────┘                                               │
│                                                                            │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │                      Django Settings                                 │  │
│  ├─────────────────────────────────────────────────────────────────────┤  │
│  │ • GITHUB_TOKEN                                                       │  │
│  │ • JIRA_SERVER, JIRA_EMAIL, JIRA_API_TOKEN                           │  │
│  │ • CONFLUENCE_SERVER, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN         │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                                                                            │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │                      tests/test_mcp_servers.py                       │  │
│  ├─────────────────────────────────────────────────────────────────────┤  │
│  │ • test_create_github_mcp_*                                           │  │
│  │ • test_create_atlassian_mcp_*                                        │  │
│  │ • test_stdio_redirect_context_*                                      │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Deprecation Plan

### 3.1 Components to Deprecate

| Component | Location | Replacement |
|-----------|----------|-------------|
| `MCPServerConfig` dataclass | `qa_plan_service/config/mcp_config.py` | `MCPServerParams` in `shared/models/` |
| `MCPConfig` aggregate | `qa_plan_service/config/mcp_config.py` | Factory functions in `shared/mcp_servers.py` |
| MCP `mcp_servers` YAML section | `config/qa_plan_service.yaml` | Direct Django settings |
| `env_keys` resolution pattern | `MCPServerConfig.resolve_env()` | Direct settings access in factories |

### 3.2 Migration Strategy

1. **Phase 1**: Create new shared MCP server module (this design)
2. **Phase 2**: Update `qa_plan_service` to use new shared module
3. **Phase 3**: Add deprecation warnings to old `MCPServerConfig`
4. **Phase 4**: Remove deprecated code after all consumers migrate

---

## 4. Data Models

### 4.1 MCPServerType (Enum)

```python
# Location: qm_app/services/shared/models/mcp_server_models.py

from enum import Enum

class MCPServerType(str, Enum):
    """Supported MCP server types."""
    GITHUB = "github"
    ATLASSIAN = "atlassian"
```

### 4.2 MCPServerParams (Pydantic Model)

```python
# Location: qm_app/services/shared/models/mcp_server_models.py

from pydantic import BaseModel, Field
from typing import Dict, List, Optional

class MCPServerParams(BaseModel):
    """
    Pydantic model for MCP server subprocess parameters.
    
    This model is used to configure MCPServerStdio instances
    from the OpenAI Agents SDK.
    
    Attributes:
        command: Executable command (e.g., "uvx", "github-mcp-server")
        args: Command-line arguments
        env: Environment variables as key-value pairs
    
    Example:
        params = MCPServerParams(
            command="uvx",
            args=["mcp-atlassian", "--enabled-tools", "jira_search"],
            env={"JIRA_URL": "https://example.atlassian.net"}
        )
    """
    command: str = Field(..., description="Executable command")
    args: List[str] = Field(default_factory=list, description="Command-line arguments")
    env: Dict[str, str] = Field(default_factory=dict, description="Environment variables")
    
    def to_mcp_params_dict(self) -> Dict:
        """Convert to dict format expected by MCPServerStdio."""
        return {
            "command": self.command,
            "args": self.args,
            "env": self.env,
        }
    
    class Config:
        frozen = True
```

### 4.3 MCPServerConfig (Internal Dataclass)

```python
# Location: qm_app/services/shared/models/mcp_server_models.py

from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class MCPServerConfig:
    """
    Internal configuration for MCP server factory.
    
    This is a dataclass (not Pydantic) for internal configuration.
    
    Attributes:
        name: Display name for the server
        timeout_seconds: Client session timeout
        server_type: Type of MCP server
    """
    name: str
    timeout_seconds: float = 60.0
    server_type: MCPServerType = MCPServerType.GITHUB
```

---

## 5. Factory Functions

### 5.1 Core Factory Functions

```python
# Location: qm_app/services/shared/mcp_servers.py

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
"""

import sys
from contextlib import contextmanager, redirect_stdout
from typing import Generator, Optional

from django.conf import settings
from agents.mcp import MCPServerStdio

from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerConfig,
    MCPServerType,
)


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
    params = _build_github_params()
    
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
    params = _build_atlassian_params()
    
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
```

---

## 6. Module Exports

### 6.1 Models __init__.py Update

```python
# Location: qm_app/services/shared/models/__init__.py

from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerConfig,
    MCPServerType,
)

__all__ = [
    # ... existing exports ...
    "MCPServerParams",
    "MCPServerConfig",
    "MCPServerType",
]
```

### 6.2 Shared __init__.py Update

```python
# Location: qm_app/services/shared/__init__.py

# Add these imports
from qm_app.services.shared.mcp_servers import (
    create_github_mcp,
    create_atlassian_mcp,
    get_mcp_server,
    StdioRedirectContext,
)
from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerConfig,
    MCPServerType,
)

__all__ = [
    # ... existing exports ...
    # MCP Server exports
    "create_github_mcp",
    "create_atlassian_mcp",
    "get_mcp_server",
    "StdioRedirectContext",
    "MCPServerParams",
    "MCPServerConfig",
    "MCPServerType",
]
```

---

## 7. Usage Examples

### 7.1 Basic GitHub MCP Usage

```python
import asyncio
from qm_app.services.shared import (
    create_github_mcp,
    StdioRedirectContext,
    ensure_openai_client_initialized,
)
from agents import Agent, Runner

async def main():
    # Ensure OpenAI client is initialized
    ensure_openai_client_initialized()
    
    # Create GitHub MCP server
    github_server = create_github_mcp()
    
    async with github_server as mcp_github:
        agent = Agent(
            name="GitHub Assistant",
            instructions="Help with GitHub PR analysis.",
            mcp_servers=[mcp_github],
            model="gpt-4o"
        )
        
        # Use StdioRedirectContext to prevent stdio interference
        with StdioRedirectContext():
            result = await Runner.run(
                agent,
                "List the changes in PR https://github.com/org/repo/pull/123"
            )
            print(result.final_output)

if __name__ == "__main__":
    asyncio.run(main())
```

### 7.2 Multi-Server Usage (GitHub + Atlassian)

```python
import asyncio
from qm_app.services.shared import (
    create_github_mcp,
    create_atlassian_mcp,
    StdioRedirectContext,
    ensure_openai_client_initialized,
)
from agents import Agent, Runner

async def main():
    ensure_openai_client_initialized()
    
    # Create both MCP servers
    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()
    
    async with github_server as mcp_github, atlassian_server as mcp_atlassian:
        agent = Agent(
            name="DevOps Assistant",
            instructions="Help with GitHub PRs and JIRA tickets.",
            mcp_servers=[mcp_github, mcp_atlassian],
            model="gpt-4o"
        )
        
        with StdioRedirectContext():
            result = await Runner.run(
                agent,
                "Find JIRA tickets linked to PR #123 in org/repo"
            )
            print(result.final_output)

if __name__ == "__main__":
    asyncio.run(main())
```

### 7.3 Using Generic Factory

```python
from qm_app.services.shared import get_mcp_server, MCPServerType

# Create server by type
github_server = get_mcp_server(MCPServerType.GITHUB)
atlassian_server = get_mcp_server(MCPServerType.ATLASSIAN, timeout_seconds=120.0)
```

---

## 8. Configuration Requirements

### 8.1 Django Settings (Already Exists)

The following settings are already configured in `quality_management/settings.py`:

```python
# GitHub
GITHUB_TOKEN = config.external_services.GITHUB_PERSONAL_ACCESS_TOKEN.get_secret_value()

# JIRA
JIRA_SERVER = config.external_services.JIRA_SERVER
JIRA_EMAIL = config.external_services.JIRA_EMAIL
JIRA_API_TOKEN = config.external_services.JIRA_API_TOKEN.get_secret_value()

# Confluence (derived from JIRA in settings.py)
CONFLUENCE_SERVER = config.external_services.CONFLUENCE_SERVER
CONFLUENCE_API_TOKEN = JIRA_API_TOKEN
CONFLUENCE_EMAIL = JIRA_EMAIL
```

### 8.2 Required .env Variables

```bash
# GitHub
GITHUB_PERSONAL_ACCESS_TOKEN=ghp_your_token_here

# Atlassian (JIRA + Confluence)
JIRA_SERVER=https://your-company.atlassian.net
JIRA_EMAIL=user@your-company.com
JIRA_API_TOKEN=your_atlassian_api_token

# Confluence (optional, defaults to JIRA values if not set)
CONFLUENCE_SERVER=https://your-company.atlassian.net/wiki
```

---

## 9. Test Strategy

### 9.1 Test Cases Overview

| Test Case | Type | Description |
|-----------|------|-------------|
| `test_build_github_env_happy_path` | Happy | Valid GitHub settings → env dict |
| `test_build_github_env_missing_token` | Negative | Missing token → ValueError |
| `test_build_atlassian_env_happy_path` | Happy | Valid Atlassian settings → env dict |
| `test_build_atlassian_env_missing_credentials` | Negative | Missing credentials → ValueError |
| `test_create_github_mcp_returns_mcp_server` | Happy | Factory returns MCPServerStdio |
| `test_create_atlassian_mcp_returns_mcp_server` | Happy | Factory returns MCPServerStdio |
| `test_get_mcp_server_github` | Happy | Generic factory routes correctly |
| `test_get_mcp_server_atlassian` | Happy | Generic factory routes correctly |
| `test_get_mcp_server_invalid_type` | Negative | Invalid type → ValueError |
| `test_stdio_redirect_context` | Happy | Stdout redirected to stderr |
| `test_mcp_server_params_to_dict` | Happy | Pydantic model → dict conversion |
| `test_mcp_server_params_immutable` | Edge | Frozen model rejects mutation |

### 9.2 Test Implementation

```python
# Location: qm_app/services/shared/tests/test_mcp_servers.py

"""
Tests for MCP Server Factory Module.

Tests cover:
- Environment variable building from Django settings
- Factory function behavior
- Generic factory routing
- Stdio redirect context manager
"""

import sys
from io import StringIO
from unittest.mock import patch, MagicMock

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
def mock_all_settings(mock_github_settings, mock_atlassian_settings):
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

    def test_missing_jira_server(self):
        """Missing JIRA_SERVER → ValueError."""
        with patch("qm_app.services.shared.mcp_servers.settings") as mock_settings:
            mock_settings.JIRA_SERVER = None
            mock_settings.JIRA_EMAIL = "test@example.com"
            mock_settings.JIRA_API_TOKEN = "token"
            mock_settings.CONFLUENCE_SERVER = "https://test.atlassian.net/wiki"
            
            with pytest.raises(ValueError, match="JIRA_SERVER"):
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


class TestCreateAtlassianMcp:
    """Tests for create_atlassian_mcp factory."""

    def test_returns_mcp_server_stdio(self, mock_atlassian_settings):
        """Factory returns MCPServerStdio instance."""
        from agents.mcp import MCPServerStdio
        
        server = create_atlassian_mcp()
        
        assert isinstance(server, MCPServerStdio)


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
```

---

## 10. Logging Strategy

```python
# In mcp_servers.py

from qm_app.utils.logger import get_logger

logger = get_logger(__name__)

def create_github_mcp(timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS) -> MCPServerStdio:
    """..."""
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
```

---

## 11. File Structure Summary

```
qm_app/services/shared/
├── __init__.py                    # Update to export MCP components
├── mcp_servers.py                 # NEW: Factory functions
├── models/
│   ├── __init__.py               # Update to export MCP models
│   └── mcp_server_models.py      # NEW: Pydantic/dataclass models
├── tests/
│   └── test_mcp_servers.py       # NEW: Test suite
└── docs/
    └── MCP_SERVER_SETUP_TDD_DESIGN.md  # This document
```

---

## 12. Implementation Checklist

### Phase 1: Core Implementation ✅ COMPLETED

- [x] Create `models/mcp_server_models.py` with:
  - [x] `MCPServerType` enum
  - [x] `MCPServerParams` Pydantic model
  - [x] `MCPServerConfig` dataclass

- [x] Create `mcp_servers.py` with:
  - [x] `StdioRedirectContext` context manager
  - [x] `_build_github_env()` helper
  - [x] `_build_atlassian_env()` helper
  - [x] `_build_github_params()` helper
  - [x] `_build_atlassian_params()` helper
  - [x] `create_github_mcp()` factory
  - [x] `create_atlassian_mcp()` factory
  - [x] `get_mcp_server()` generic factory

- [x] Update `models/__init__.py` to export MCP models
- [x] Update `__init__.py` to export MCP factories

### Phase 2: Testing ✅ COMPLETED

- [x] Create `tests/test_mcp_servers.py` with:
  - [x] MCPServerParams tests
  - [x] GitHub environment builder tests
  - [x] Atlassian environment builder tests
  - [x] Factory function tests
  - [x] Generic factory tests
  - [x] Stdio redirect context tests

### Phase 3: Debug Playground ✅ COMPLETED

- [x] Create `tests/debug_playground_mcp_factory.py` with REAL CASE NO MOCK:
  - [x] GitHub MCP factory tests
  - [x] Atlassian MCP factory tests
  - [x] Generic factory tests
  - [x] Multi-server agent tests
  - [x] Stdio redirect context tests

### Phase 4: Migration

- [ ] Update `qa_plan_service` to use new shared MCP module
- [ ] Add deprecation warnings to old `MCPServerConfig` in `qa_plan_service/config/mcp_config.py`
- [ ] Update `config/qa_plan_service.yaml` to remove `mcp_servers` section (or keep for backwards compatibility)

### Phase 5: Documentation ✅ COMPLETED

- [x] Create `README_MCP_SERVERS.md` user documentation
- [x] Update `services/shared/__init__.py` docstring



---

## 13. Verification Commands

```bash
# Run tests
cd /path/to/qanalyst
source .venv/bin/activate
pytest qm_app/services/shared/tests/test_mcp_servers.py -v

# Run with coverage
pytest qm_app/services/shared/tests/test_mcp_servers.py --cov=qm_app.services.shared.mcp_servers --cov-report=term-missing

# Type checking
mypy qm_app/services/shared/mcp_servers.py qm_app/services/shared/models/mcp_server_models.py

# Integration test (manual)
python -c "
from qm_app.services.shared import create_github_mcp, MCPServerType
print('GitHub MCP:', create_github_mcp())
"
```

---

## 14. References

- [OpenAI Agents SDK - MCP Documentation](https://github.com/openai/openai-agents-python/blob/main/docs/mcp.md)
- [GitHub MCP Server](https://github.com/github/github-mcp-server)
- [Atlassian MCP Server](https://github.com/sooperset/mcp-atlassian)
- Existing spike implementations:
  - `qa_plan_service/docs/spike/github_mcp.py`
  - `qa_plan_service/docs/spike/atlassian_mcp.py`
