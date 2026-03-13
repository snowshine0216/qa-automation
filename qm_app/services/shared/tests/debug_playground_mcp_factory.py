"""
Debug Playground for MCP Server Factory.

Real-world verification of MCP server factories without mocks.
Connects to actual GitHub and Atlassian MCP servers.

Usage:
    source .venv/bin/activate
    python qm_app/services/shared/tests/debug_playground_mcp_factory.py

Requirements:
    - Valid credentials in .env file
    - github-mcp-server installed (npm install -g @modelcontextprotocol/server-github)
    - uvx available for Atlassian MCP

Design Reference: docs/MCP_SERVER_SETUP_TDD_DESIGN.md
"""

import asyncio
import os
import sys

# add project path to root folder
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Django setup
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
import django
django.setup()

from agents import Agent, Runner, ModelSettings

from qm_app.services.shared import (
    create_github_mcp,
    create_atlassian_mcp,
    get_mcp_server,
    StdioRedirectContext,
    MCPServerType,
)
from qm_app.services.shared.simple_model_factory import SimpleModelFactory


# =============================================================================
# Helper Functions
# =============================================================================


def print_separator(title: str) -> None:
    """Print a visual separator for output."""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}\n")


async def test_github_mcp_factory() -> bool:
    """
    Test GitHub MCP factory with a simple query.

    Returns:
        True if test passed, False otherwise
    """
    print_separator("Testing GitHub MCP Factory")

    try:
        # Create GitHub MCP server
        github_server = create_github_mcp(timeout_seconds=120.0)
        print(f"✓ Created GitHub MCP server: {github_server.name}")
        print(f"  Timeout: {github_server.client_session_timeout_seconds}s")

        # Test async context manager entry
        async with github_server as mcp_github:
            print("✓ GitHub MCP server async context entered")
            print(f"  Available tools: {len(await mcp_github.list_tools())}")

            # Create a simple agent
            bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4.1")
            print(f"  Model ID: {bundle.model.model}")
            print(f"  Temperature: {bundle.temperature}")
            print(f"  Include Usage: {bundle.include_usage}")
            agent = Agent(
                name="GitHub Test Agent",
                instructions="You are a helpful assistant that can access GitHub.",
                mcp_servers=[mcp_github],
                model=bundle.model,
                model_settings=ModelSettings(temperature=bundle.temperature, include_usage=bundle.include_usage),
            )

            # Run a simple query
            with StdioRedirectContext():
                result = await Runner.run(
                    agent,
                    "What tools do you have available for GitHub? Just list the tool names briefly."
                )

            print("✓ Agent query completed")
            print(f"  Response preview: {result.final_output[:200]}...")

        print("✓ GitHub MCP server context exited cleanly")
        return True

    except Exception as e:
        print(f"✗ GitHub MCP test failed: {e}")
        return False


async def test_atlassian_mcp_factory() -> bool:
    """
    Test Atlassian MCP factory with a simple query.

    Returns:
        True if test passed, False otherwise
    """
    print_separator("Testing Atlassian MCP Factory")

    try:
        # Create Atlassian MCP server
        atlassian_server = create_atlassian_mcp(timeout_seconds=120.0)
        print(f"✓ Created Atlassian MCP server: {atlassian_server.name}")
        print(f"  Timeout: {atlassian_server.client_session_timeout_seconds}s")

        # Test async context manager entry
        async with atlassian_server as mcp_atlassian:
            print("✓ Atlassian MCP server async context entered")
            print(f"  Available tools: {len(await mcp_atlassian.list_tools())}")

            # Create a simple agent
            bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4.1")
            print(f"  Model ID: {bundle.model.model}")
            print(f"  Temperature: {bundle.temperature}")
            print(f"  Include Usage: {bundle.include_usage}")
            agent = Agent(
                name="Atlassian Test Agent",
                instructions="You are a helpful assistant that can access Jira and Confluence.",
                mcp_servers=[mcp_atlassian],
                model=bundle.model,
                model_settings=ModelSettings(temperature=bundle.temperature, include_usage=bundle.include_usage),
            )

            # Run a simple query
            with StdioRedirectContext():
                result = await Runner.run(
                    agent,
                    "What Jira and Confluence tools do you have available? Just list the tool names briefly."
                )

            print("✓ Agent query completed")
            print(f"  Response preview: {result.final_output[:200]}...")

        print("✓ Atlassian MCP server context exited cleanly")
        return True

    except Exception as e:
        print(f"✗ Atlassian MCP test failed: {e}")
        return False


async def test_generic_factory() -> bool:
    """
    Test generic get_mcp_server factory.

    Returns:
        True if test passed, False otherwise
    """
    print_separator("Testing Generic MCP Factory")

    try:
        # Test GitHub via generic factory
        github_server = get_mcp_server(MCPServerType.GITHUB, timeout_seconds=60.0)
        print(f"✓ Created server via get_mcp_server(GITHUB): {github_server.name}")

        # Test Atlassian via generic factory
        atlassian_server = get_mcp_server(MCPServerType.ATLASSIAN, timeout_seconds=60.0)
        print(f"✓ Created server via get_mcp_server(ATLASSIAN): {atlassian_server.name}")

        return True

    except Exception as e:
        print(f"✗ Generic factory test failed: {e}")
        return False


async def test_multi_server_agent() -> bool:
    """
    Test agent with multiple MCP servers.

    Returns:
        True if test passed, False otherwise
    """
    print_separator("Testing Multi-Server Agent")

    try:
        # Create both MCP servers
        github_server = create_github_mcp()
        atlassian_server = create_atlassian_mcp()

        print("✓ Created both MCP servers")

        async with github_server as mcp_github, atlassian_server as mcp_atlassian:
            print("✓ Both MCP server contexts entered")

            github_tools = await mcp_github.list_tools()
            atlassian_tools = await mcp_atlassian.list_tools()

            print(f"  GitHub tools: {len(github_tools)}")
            print(f"  Atlassian tools: {len(atlassian_tools)}")

            # Create agent with both servers
            bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4.1")
            agent = Agent(
                name="DevOps Assistant",
                instructions="You help with GitHub PRs and JIRA tickets.",
                mcp_servers=[mcp_github, mcp_atlassian],
                model=bundle.model,
                model_settings=ModelSettings(temperature=bundle.temperature, include_usage=bundle.include_usage),
            )

            # Run a simple query
            with StdioRedirectContext():
                result = await Runner.run(
                    agent,
                    "How many tools do you have total? Just give me the count."
                )

            print("✓ Multi-server agent query completed")
            print(f"  Response: {result.final_output[:100]}...")

        print("✓ Both MCP server contexts exited cleanly")
        return True

    except Exception as e:
        print(f"✗ Multi-server test failed: {e}")
        return False


def test_stdio_redirect() -> bool:
    """
    Test StdioRedirectContext behavior.

    Returns:
        True if test passed, False otherwise
    """
    print_separator("Testing StdioRedirectContext")

    try:
        original_stdout = sys.stdout

        # Test redirect
        with StdioRedirectContext():
            # This should go to stderr
            print("This message should appear on stderr")

        # Verify stdout is restored
        if sys.stdout is original_stdout:
            print("✓ Stdout restored after context exit")
        else:
            print("✗ Stdout not properly restored")
            return False

        return True

    except Exception as e:
        print(f"✗ StdioRedirectContext test failed: {e}")
        return False


async def main() -> None:
    """Run all debug tests."""
    print_separator("MCP Server Factory Debug Playground")
    print("Running real-world verification tests (NO MOCKS)")

    results = []

    # # Test StdioRedirectContext (sync)
    # results.append(("StdioRedirectContext", test_stdio_redirect()))

    # # Test generic factory
    # results.append(("Generic Factory", await test_generic_factory()))

    # # Test GitHub MCP
    # results.append(("GitHub MCP Factory", await test_github_mcp_factory()))

    # Test Atlassian MCP
    # results.append(("Atlassian MCP Factory", await test_atlassian_mcp_factory()))

    # Test multi-server agent
    results.append(("Multi-Server Agent", await test_multi_server_agent()))

    # Summary
    print_separator("Test Summary")
    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {status}: {name}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All tests passed!")
    else:
        print("\n⚠️ Some tests failed. Check the output above for details.")


if __name__ == "__main__":
    asyncio.run(main())
