"""
Debug Playground for Evaluation Agent.

Manual testing script for the evaluation agent workflow.
Uses real storage and MCP connections for verification.

Usage:
    source .venv/bin/activate
    DJANGO_SETTINGS_MODULE=quality_management.settings \
    python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_evaluation

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
"""

import asyncio
import os
import sys

# Ensure Django settings are loaded
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

import django
django.setup()

from agents import Runner

from qm_app.services.qa_service.qa_plan_service.agents.evaluation_agent import (
    create_evaluation_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.refactor_agent import (
    create_refactor_agent,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_scoped_session,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    LocalFileStorageService,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import AgentType
from qm_app.services.shared.mcp_servers import (
    StdioRedirectContext,
    create_atlassian_mcp,
    create_github_mcp,
)
from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

# user_input = """
#     Generate a QA plan for Create Library Report from Template Enhancement.
#     Materials:
#     - Confluence design: https://microstrategy.atlassian.net/wiki/spaces/TPAC/pages/5757665319/Create+Library+Report+from+Template+Enhancement
#     - PR: https://github.com/mstr-modules/react-report-editor/pull/1488

#     As it's an enhancement, should more focus on regression cases
#     """
session_id = "test-webstation-application"
user_input = """Materials:
    - Confluence page: https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation
    - PR list:
        - https://github.com/mstr-kiai/workstation-content-bundle/pull/320/files
        - https://github.com/mstr-modules/react-object-selector/pull/369
        - https://github.com/mstr-kiai/workstation-homescreen-admin/pull/762/files
    As it's a parity feature with workstation, you need to do search on the existing behaviors in workstation for custom application and content group feature in confluence
"""

# =============================================================================
# Sample QA Plan for Testing
# =============================================================================

SAMPLE_QA_PLAN = """# QA Plan: User Login Feature

## Overview
This QA plan covers the user login feature for the web application.

## Test Scenarios

### Happy Path
1. **Valid Login**: User enters correct email and password
   - Expected: Redirect to dashboard
   - Status: ⬜ Manual Test Required

### Negative Path
1. **Invalid Password**: User enters wrong password
   - Expected: Show error message
   - Status: ⬜ Manual Test Required

## Risks & Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Brute force attacks | Medium | High | Rate limiting |

## Summary
Basic login feature coverage.
"""


# =============================================================================
# Test Functions
# =============================================================================


async def setup_test_artifacts(
    storage_service: LocalFileStorageService,
    session_id: str,
) -> None:
    """Save sample QA plan for testing."""
    await storage_service.save_artifact(
        session_id=session_id,
        stage="draft",
        document_type="qa_plan",
        content=SAMPLE_QA_PLAN,
        metadata={"filename": "qa_plan.md"},
    )
    logger.info("Saved sample QA plan", session_id=session_id)


async def test_evaluation_agent_standalone() -> None:
    """
    Test evaluation agent with mock MCP servers.

    This test verifies the agent can:
    1. Load artifacts using load_artifact tool
    2. Generate evaluation feedback
    3. Save evaluation results
    """
    storage_service = LocalFileStorageService()

    # # Setup test artifacts
    # await setup_test_artifacts(storage_service, session_id)

    logger.info("Creating evaluation agent...", session_id=session_id)

    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()

    try:
        async with github_server as github, atlassian_server as atlassian:
            agent = create_evaluation_agent(
                mcp_servers=[github, atlassian],
                storage_service=storage_service,
                session_id=session_id,
            )

            session = create_agent_scoped_session(session_id, AgentType.EVALUATION)

            logger.info("Running evaluation agent...")
            with StdioRedirectContext():
                result = await Runner.run(
                    agent,
                    user_input,
                    session=session,
                )

                logger.info("Evaluation completed", output_length=len(result.final_output or ""))
                # await storage_service.save_artifact(
                #     session_id=session_id,
                #     stage="evaluation",
                #     document_type="evaluation",
                #     content="# Evaluation for [Feature]...\n\n" + result.final_output,
                #     metadata={"filename": "evaluation.md"},
                # )
                print("\n" + "=" * 60)
                print("EVALUATION RESULT:")
                print("=" * 60)
                print(result.final_output)

    except Exception as e:
        logger.error("Evaluation agent failed", error=str(e))
        raise


async def test_refactor_agent_standalone() -> None:
    """
    Test refactor agent with mock MCP servers.

    This test verifies the agent can:
    1. Load artifacts using load_artifact tool
    2. Save refactor results
    """
    storage_service = LocalFileStorageService()

    # # Setup test artifacts
    # await setup_test_artifacts(storage_service, session_id)

    # Create mock MCP servers (empty list for standalone test)

    logger.info("Creating refactor agent...", session_id=session_id)
    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()

    try:
        async with github_server as github, atlassian_server as atlassian:
            agent = create_refactor_agent(
                mcp_servers=[github, atlassian],
                storage_service=storage_service,
                session_id=session_id,
            )

            session = create_agent_scoped_session(session_id, AgentType.REFACTOR)

            logger.info("Running refactor agent...")

            with StdioRedirectContext():

                result = await Runner.run(
                    agent,
                    user_input,
                    session=session,
                )

                logger.info("Refactor completed", output_length=len(result.final_output or ""))
                print("\n" + "=" * 60)
                print("REFACTOR RESULT:")
                print("=" * 60)
                print(result.final_output)

    except Exception as e:
        logger.error("Evaluation agent failed", error=str(e))
        raise


async def test_full_evaluation_refactor_workflow() -> None:
    """
    Test the complete evaluation → refactor workflow.

    1. Load existing QA plan
    2. Run evaluation agent
    3. Run refactor agent based on evaluation
    4. Verify artifacts saved
    """
    session_id = "test-eval-refactor-workflow-001"
    storage_service = LocalFileStorageService()

    # Setup test artifacts
    await setup_test_artifacts(storage_service, session_id)

    ensure_openai_client_initialized()

    # Use empty MCP servers for standalone test
    mcp_servers = []

    session = create_agent_scoped_session(session_id)

    # Phase 1: Evaluation
    logger.info("Phase 1: Running evaluation agent...")

    eval_agent = create_evaluation_agent(
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        session_id=session_id,
    )

    eval_result = await Runner.run(
        eval_agent,
        "Evaluate the QA plan using load_artifact. Save evaluation using save_artifact with document_type='evaluation'.",
        session=session,
    )

    print("\n" + "=" * 60)
    print("PHASE 1: EVALUATION")
    print("=" * 60)
    print(eval_result.final_output[:1000] if eval_result.final_output else "No output")

    # Phase 2: Refactor
    logger.info("Phase 2: Running refactor agent...")

    refactor_agent = create_refactor_agent(
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        session_id=session_id,
    )

    refactor_result = await Runner.run(
        refactor_agent,
        "Refactor the QA plan based on evaluation. Load both qa_plan and evaluation using load_artifact. "
        "Apply improvements and save refined plan using save_artifact with document_type='refined_plan'.",
        session=session,
    )

    print("\n" + "=" * 60)
    print("PHASE 2: REFACTOR")
    print("=" * 60)
    print(refactor_result.final_output[:1000] if refactor_result.final_output else "No output")

    # Verify artifacts
    logger.info("Verifying artifacts...")

    artifacts = await storage_service.list_session_artifacts(session_id)
    print("\n" + "=" * 60)
    print("SAVED ARTIFACTS:")
    print("=" * 60)
    for artifact_type in artifacts:
        print(f"  - {artifact_type}")

    logger.info("Full workflow completed successfully!")


# =============================================================================
# Main Entry Point
# =============================================================================


def main():
    """Main entry point for debug playground."""
    print("\n" + "=" * 60)
    print("QA Plan Evaluation Agent - Debug Playground")
    print("=" * 60 + "\n")

    test_func = test_evaluation_agent_standalone
    # test_func = test_refactor_agent_standalone
    # test_func = test_full_evaluation_refactor_workflow()

    try:
        asyncio.run(test_func())
        print("\n✅ Test completed successfully!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
