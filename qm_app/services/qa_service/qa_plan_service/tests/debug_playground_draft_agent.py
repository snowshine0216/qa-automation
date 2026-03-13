"""
Debug Playground for QAPlanDraftAgent.

Tests the Draft Agent with real MCP servers (GitHub, Atlassian).
This is a manual verification script for real-world testing.

Usage:
    source .venv/bin/activate
    DJANGO_SETTINGS_MODULE=quality_management.settings \
    python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_draft_agent

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
"""

import asyncio
import os


# Django setup - must be done before importing Django-dependent modules
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

import django

django.setup()

from agents import Runner

from qm_app.services.qa_service.qa_plan_service.agents.draft_agent import (
    create_draft_agent,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    LocalFileStorageService,
)
from qm_app.services.shared.mcp_servers import (
    StdioRedirectContext,
    create_atlassian_mcp,
    create_github_mcp,
)


# =============================================================================
# Test Functions
# =============================================================================


async def test_draft_agent_basic():
    """Test draft agent with basic prompt (no MCP calls)."""
    print("\n" + "=" * 60)
    print("TEST: Draft Agent Basic (No MCP)")
    print("=" * 60)

    session_id = "test-draft-basic-002"
    storage = LocalFileStorageService()

    user_input = """
    Generate a simple QA plan for a login feature.
    Focus on security and error handling.

    Note: This is a basic test without real URLs, so just generate a template.
    """

    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()

    try:
        async with github_server as github, atlassian_server as atlassian:
            agent = create_draft_agent(
                mcp_servers=[github, atlassian],
                storage_service=storage,
                session_id=session_id,
            )

            print(f"Session: {session_id}")
            print(f"Input: {user_input[:100]}...")
            print("-" * 60)

            with StdioRedirectContext():
                result = await Runner.run(agent, user_input)

            print(f"Output preview: {result.final_output[:500]}...")
            print("✅ Draft Agent basic test completed")
            return True

    except Exception as e:
        print(f"❌ EXCEPTION: {e}")
        import traceback

        traceback.print_exc()
        return False


async def test_draft_agent_with_mcp():
    """Test draft agent with real MCP server calls."""
    print("\n" + "=" * 60)
    print("TEST: Draft Agent with MCP Servers")
    print("=" * 60)

    session_id = "test-webstation-application-azure"
    storage = LocalFileStorageService()

    # Replace with your actual test URLs
    # user_input = """
    # Generate a QA plan for the new webstation feature.

    # Materials:
    # - Confluence design: https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation
    # - Jira ticket: https://strategyagile.atlassian.net/browse/BCIN-6518 and https://strategyagile.atlassian.net/browse/BCIN-6526
    # - PR: https://github.com/mstr-kiai/productstrings/pull/14452 and https://github.com/mstr-modules/react-object-selector/pull/369
    # """
    # Materials:
    # - Confluence design: https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation
    # - PR: https://github.com/mstr-modules/react-report-editor/pull/1488
    user_input = """
    Generate a QA plan for Integrate the Application & Content Group into WebStation
    Materials:
    - Confluence page: https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation
    - PR list:
        - https://github.com/mstr-kiai/workstation-content-bundle/pull/320/files
        - https://github.com/mstr-modules/react-object-selector/pull/369
        - https://github.com/mstr-kiai/workstation-homescreen-admin/pull/762/files
    As it's a parity feature with workstation, you need to do search on the existing behaviors in workstation for custom application and content group feature in confluence
    """

    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()

    try:
        async with github_server as github, atlassian_server as atlassian:
            agent = create_draft_agent(
                mcp_servers=[github, atlassian],
                storage_service=storage,
                session_id=session_id,
            )

            print(f"Session: {session_id}")
            print(f"Input: {user_input[:100]}...")
            print("-" * 60)

            with StdioRedirectContext():
                result = await Runner.run(agent, user_input)

            output = result.final_output
            print(f"Output length: {len(output)} chars")
            print(f"Output preview:\n{output[:1000]}...")
            print("✅ Draft Agent with MCP test completed")
            return True

    except Exception as e:
        print(f"❌ EXCEPTION: {e}")
        import traceback

        traceback.print_exc()
        return False


async def test_save_artifact():
    """Test that save_artifact tool works correctly."""
    print("\n" + "=" * 60)
    print("TEST: Save Artifact Tool")
    print("=" * 60)

    session_id = "test-artifact-001"
    storage = LocalFileStorageService()

    # Force agent to call save_artifact
    user_input = """
    Create a minimal QA plan with just a title and call save_artifact.

    The plan should be:
    # QA Plan for Test Feature
    This is a test plan.

    After generating this content, call save_artifact with:
    - filename: "test_qa_plan.md"
    - content: the plan above
    - document_type: "qa_plan"
    """

    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()

    try:
        async with github_server as github, atlassian_server as atlassian:
            agent = create_draft_agent(
                mcp_servers=[github, atlassian],
                storage_service=storage,
                session_id=session_id,
            )

            print(f"Session: {session_id}")
            print("-" * 60)

            with StdioRedirectContext():
                result = await Runner.run(agent, user_input)

                print(f"Output: {result.final_output[:500]}...")

            # Check if artifact was saved
            exists = await storage.artifact_exists(session_id, "qa_plan")
            if exists:
                print("✅ Artifact was saved successfully!")
                content = await storage.load_artifact(session_id, "qa_plan")
                print(f"Saved content preview: {content[:200]}...")
            else:
                print("⚠️ Artifact was not saved (agent may not have called tool)")

            return True

    except Exception as e:
        print(f"❌ EXCEPTION: {e}")
        import traceback

        traceback.print_exc()
        return False


# =============================================================================
# Main Entry Point
# =============================================================================


async def main():
    """Run all draft agent tests."""
    print("=" * 60)
    print("DEBUG PLAYGROUND: QAPlanDraftAgent")
    print("=" * 60)

    results = []

    # Test 1: Basic draft agent
    # results.append(("Basic", await test_draft_agent_basic()))

    # Test 2: Draft agent with MCP
    # Uncomment to test with real MCP servers
    # results.append(("MCP", await test_draft_agent_with_mcp()))
    await test_draft_agent_with_mcp()

    # # Test 3: Save artifact
    # results.append(("SaveArtifact", await test_save_artifact()))

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {name}: {status}")


if __name__ == "__main__":
    asyncio.run(main())
