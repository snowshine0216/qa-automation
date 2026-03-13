"""
MCP Server Configuration Models

Frozen dataclasses for MCP server subprocess configuration.
Env values are resolved at runtime from Django settings with safe defaults.

Design Reference: docs/1_1_PROJECT_CONFIG_SETUP_TDD_DESIGN.md
Stage: 1.1 - Project & Config Setup

Usage:
    from qm_app.services.configuration_service import get_config_service
    from qm_app.services.qa_service.qa_plan_service.config.mcp_config import MCPConfig

    config_service = get_config_service()
    mcp_config = MCPConfig.from_config(config_service)
    print(mcp_config.atlassian.command)  # "uvx"
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict

from django.conf import settings

if TYPE_CHECKING:
    from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Helper Functions (Pure, No Side Effects)
# =============================================================================

def _get_qa_plan_section(config_service: "ConfigurationService", section: str) -> dict:
    """
    Safely get a section from qa_plan configuration.

    Args:
        config_service: ConfigurationService instance
        section: Section name under qa_plan (e.g., "mcp_servers", "agent_models")

    Returns:
        Configuration dict for the section, or empty dict if not found
    """
    config = config_service.get_config("qa_plan_service") or {}
    return config.get("qa_plan", {}).get(section, {})


# =============================================================================
# MCPServerConfig
# =============================================================================

@dataclass(frozen=True)
class MCPServerConfig:
    """
    Configuration for a single MCP server subprocess.

    This dataclass holds the configuration needed to spawn and manage
    an MCP server process. Environment variables are resolved at runtime
    from Django settings.

    Attributes:
        name: Server identifier (e.g., "atlassian", "github")
        command: Executable command (e.g., "uvx", "github-mcp-server")
        args: Command-line arguments as immutable tuple
        env_keys: Environment variable keys to resolve from Django settings

    Example:
        config = MCPServerConfig.from_dict("atlassian", {
            "command": "uvx",
            "args": ["mcp-atlassian"],
            "env_keys": ["JIRA_URL", "JIRA_API_TOKEN"]
        })
        env = config.resolve_env()  # {"JIRA_URL": "...", "JIRA_API_TOKEN": "..."}
    """
    name: str
    command: str
    args: tuple[str, ...]
    env_keys: tuple[str, ...]

    @classmethod
    def from_dict(cls, name: str, data: dict) -> "MCPServerConfig":
        """
        Pure factory: dict -> MCPServerConfig.

        Args:
            name: Server name identifier
            data: Configuration dictionary from YAML

        Returns:
            MCPServerConfig instance with parsed values
        """
        return cls(
            name=name,
            command=data.get("command", ""),
            args=tuple(data.get("args", [])),
            env_keys=tuple(data.get("env_keys", [])),
        )

    def resolve_env(self) -> Dict[str, str]:
        """
        Resolves environment variables from Django settings.

        Returns a dictionary of KEY: VALUE pairs. Uses empty string
        as default for missing keys to ensure robustness.

        Returns:
            Dictionary mapping env_key -> resolved value from settings
        """
        resolved: Dict[str, str] = {}
        for key in self.env_keys:
            # Get from Django settings, default to empty string if missing
            # This follows the requirement: "all should have default value"
            val = getattr(settings, key, "")
            resolved[key] = str(val) if val is not None else ""
        return resolved

    def to_mcp_server_params(self) -> dict:
        """
        Convert to parameters suitable for agents.mcp.MCPServerStdio.

        Returns:
            Dictionary with 'command', 'args', and 'env' keys
        """
        return {
            "command": self.command,
            "args": list(self.args),
            "env": self.resolve_env(),
        }


# =============================================================================
# AgentModelsConfig
# =============================================================================

@dataclass(frozen=True)
class AgentModelsConfig:
    """
    LLM model IDs for each agent role.

    Defines which LLM model to use for each stage of the QA plan
    generation pipeline.

    Attributes:
        guardrail: Model for input guardrail checks (e.g., "gpt-4o-mini") - fast, cheap
        draft: Model for initial QA plan draft (e.g., "gpt-4o")
        eval: Model for evaluating draft quality (e.g., "gpt-4o-mini")
        refactor: Model for refactoring based on feedback (e.g., "gpt-4o")
        publish: Model for final publishing prep (e.g., "gpt-4o-mini")

    Example:
        config = AgentModelsConfig.from_dict({
            "guardrail": "gpt-4o-mini",
            "draft": "o1-preview",
            "eval": "gpt-4o"
        })
        print(config.guardrail)  # "gpt-4o-mini"
        print(config.draft)  # "o1-preview"
        print(config.refactor)  # "gpt-4o" (default)
    """
    guardrail: str
    draft: str
    eval: str
    refactor: str
    publish: str

    @classmethod
    def from_dict(cls, data: dict) -> "AgentModelsConfig":
        """
        Pure factory: dict -> AgentModelsConfig.

        Args:
            data: Configuration dictionary from YAML

        Returns:
            AgentModelsConfig instance with parsed values and defaults
        """
        return cls(
            guardrail=data.get("guardrail", "gpt-4o-mini"),
            draft=data.get("draft", "gpt-4o"),
            eval=data.get("eval", "gpt-4o-mini"),
            refactor=data.get("refactor", "gpt-4o"),
            publish=data.get("publish", "gpt-4o-mini"),
        )


# =============================================================================
# MCPConfig (Aggregate)
# =============================================================================

@dataclass(frozen=True)
class MCPConfig:
    """
    Aggregate MCP configuration.

    Root configuration object that aggregates all MCP server configurations
    and agent model settings. Loaded from config/qa_plan_service.yaml.

    Attributes:
        atlassian: Configuration for Atlassian MCP server (Jira, Confluence)
        github: Configuration for GitHub MCP server
        agent_models: LLM model IDs for each agent role

    Example:
        from qm_app.services.configuration_service import get_config_service

        config_service = get_config_service()
        mcp_config = MCPConfig.from_config(config_service)

        # Access server configs
        print(mcp_config.atlassian.command)  # "uvx"
        print(mcp_config.github.args)  # ("stdio",)

        # Access model configs
        print(mcp_config.agent_models.draft)  # "gpt-4o"
    """
    atlassian: MCPServerConfig
    github: MCPServerConfig
    agent_models: AgentModelsConfig

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "MCPConfig":
        """
        Load from config/qa_plan_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            MCPConfig instance with all configurations loaded
        """
        mcp_servers = _get_qa_plan_section(config_service, "mcp_servers")
        agent_models = _get_qa_plan_section(config_service, "agent_models")

        return cls(
            atlassian=MCPServerConfig.from_dict(
                "atlassian",
                mcp_servers.get("atlassian", {})
            ),
            github=MCPServerConfig.from_dict(
                "github",
                mcp_servers.get("github", {})
            ),
            agent_models=AgentModelsConfig.from_dict(agent_models),
        )

    def get_server_by_name(self, name: str) -> MCPServerConfig | None:
        """
        Get MCP server config by name.

        Args:
            name: Server name ("atlassian" or "github")

        Returns:
            MCPServerConfig or None if not found
        """
        servers = {
            "atlassian": self.atlassian,
            "github": self.github,
        }
        return servers.get(name)

    def list_server_names(self) -> tuple[str, ...]:
        """
        List all available MCP server names.

        Returns:
            Tuple of server names
        """
        return ("atlassian", "github")
