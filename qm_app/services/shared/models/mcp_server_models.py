"""
MCP Server Models Module

Pydantic and dataclass models for MCP (Model Context Protocol) server configuration.

This module provides:
- MCPServerType: Enum for supported MCP server types
- MCPServerParams: Pydantic model for MCP server subprocess parameters
- MCPServerConfig: Internal dataclass for MCP server factory configuration

Design Reference: docs/MCP_SERVER_SETUP_TDD_DESIGN.md
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List

from pydantic import BaseModel, Field


# =============================================================================
# MCPServerType Enum
# =============================================================================


class MCPServerType(str, Enum):
    """
    Supported MCP server types.

    Attributes:
        GITHUB: GitHub MCP server for repository and PR operations
        ATLASSIAN: Atlassian MCP server for JIRA and Confluence operations
    """

    GITHUB = "github"
    ATLASSIAN = "atlassian"


# =============================================================================
# MCPServerParams Pydantic Model
# =============================================================================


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
    env: Dict[str, str] = Field(
        default_factory=dict, description="Environment variables"
    )

    def to_mcp_params_dict(self) -> Dict:
        """
        Convert to dict format expected by MCPServerStdio.

        Returns:
            Dictionary with command, args, and env keys
        """
        return {
            "command": self.command,
            "args": self.args,
            "env": self.env,
        }

    model_config = {"frozen": True}


# =============================================================================
# MCPServerConfig Internal Dataclass
# =============================================================================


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
