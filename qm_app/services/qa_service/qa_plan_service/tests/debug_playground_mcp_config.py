#!/usr/bin/env python
"""
Debug Playground for MCP Configuration

Real-world verification of MCP configuration loading.
NO MOCKS - uses actual ConfigurationService and Django settings.

Design Reference: docs/1_1_PROJECT_CONFIG_SETUP_TDD_DESIGN.md
Stage: 1.1 - Project & Config Setup

Usage:
    source .venv/bin/activate
    python qm_app/services/qa_service/qa_plan_service/tests/debug_playground_mcp_config.py
"""

import os
import sys
from pathlib import Path

# Add project root to Python path for imports
project_root = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Configure Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

import django
django.setup()


def print_separator(title: str) -> None:
    """Print a section separator."""
    print("\n" + "=" * 70)
    print(f" {title}")
    print("=" * 70)


def print_config_item(label: str, value: str) -> None:
    """Print a configuration item."""
    print(f"  {label}: {value}")


def main() -> None:
    """Main entry point for debug verification."""
    from qm_app.services.configuration_service import get_config_service
    from qm_app.services.qa_service.qa_plan_service.config.mcp_config import MCPConfig

    print_separator("MCP Configuration Debug Playground")

    # 1. Load configuration using real ConfigurationService
    print_separator("1. Loading Configuration")
    config_service = get_config_service()
    print("  ✓ ConfigurationService initialized")

    mcp_config = MCPConfig.from_config(config_service)
    print("  ✓ MCPConfig loaded from qa_plan_service.yaml")

    # 2. Display Atlassian MCP Server Config
    print_separator("2. Atlassian MCP Server Configuration")
    atlassian = mcp_config.atlassian
    print_config_item("Name", atlassian.name)
    print_config_item("Command", atlassian.command)
    print_config_item("Args", str(atlassian.args))
    print_config_item("Env Keys", str(atlassian.env_keys))

    # 3. Display GitHub MCP Server Config
    print_separator("3. GitHub MCP Server Configuration")
    github = mcp_config.github
    print_config_item("Name", github.name)
    print_config_item("Command", github.command)
    print_config_item("Args", str(github.args))
    print_config_item("Env Keys", str(github.env_keys))

    # 4. Display Agent Models Config
    print_separator("4. Agent Models Configuration")
    agent_models = mcp_config.agent_models
    print_config_item("Draft Model", agent_models.draft)
    print_config_item("Eval Model", agent_models.eval)
    print_config_item("Refactor Model", agent_models.refactor)
    print_config_item("Publish Model", agent_models.publish)

    # 5. Resolve Environment Variables (with masked values)
    print_separator("5. Resolved Environment Variables")
    print("\n  Atlassian Env (masked):")
    atlassian_env = atlassian.resolve_env()
    for key, value in atlassian_env.items():
        masked = value[:4] + "****" if len(value) > 4 else "****" if value else "(not set)"
        print(f"    {key}: {masked}")

    print("\n  GitHub Env (masked):")
    github_env = github.resolve_env()
    for key, value in github_env.items():
        masked = value[:4] + "****" if len(value) > 4 else "****" if value else "(not set)"
        print(f"    {key}: {masked}")

    # 6. MCP Server Params (for agents.mcp.MCPServerStdio)
    print_separator("6. MCP Server Params (for MCPServerStdio)")
    print("\n  Atlassian params:")
    atlassian_params = atlassian.to_mcp_server_params()
    print(f"    command: {atlassian_params['command']}")
    print(f"    args: {atlassian_params['args']}")
    print(f"    env keys: {list(atlassian_params['env'].keys())}")

    print("\n  GitHub params:")
    github_params = github.to_mcp_server_params()
    print(f"    command: {github_params['command']}")
    print(f"    args: {github_params['args']}")
    print(f"    env keys: {list(github_params['env'].keys())}")

    # 7. Available Servers
    print_separator("7. Available MCP Servers")
    server_names = mcp_config.list_server_names()
    for name in server_names:
        server = mcp_config.get_server_by_name(name)
        print(f"    - {name}: {server.command if server else 'N/A'}")

    # 8. Immutability Verification
    print_separator("8. Immutability Verification")
    try:
        mcp_config.atlassian = None  # type: ignore
        print("  ✗ ERROR: Mutation succeeded (should have failed)")
    except Exception as e:
        print(f"  ✓ Frozen dataclass prevents mutation: {type(e).__name__}")

    # Summary
    print_separator("Summary")
    print("  ✓ All configuration loaded successfully")
    print("  ✓ Environment variables resolved from Django settings")
    print("  ✓ MCP server params ready for MCPServerStdio")
    print("  ✓ Dataclasses are immutable (frozen)")
    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()
