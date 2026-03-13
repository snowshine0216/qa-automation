"""
QA Plan Refactor Agent - Plan Editor/Improver.

Refactors QA plans based on evaluation feedback to address
identified issues and improve quality.

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
Stage: 4.2 - Refactor Agent Implementation
"""

from typing import List, Optional

from agents import Agent, InputGuardrail
from agents.mcp import MCPServerStdio

from qm_app.services.qa_service.qa_plan_service.agents.base import create_qa_agent
from qm_app.services.qa_service.qa_plan_service.constants import (
    REFACTOR_AGENT_NAME,
    REFACTOR_AGENT_PROMPT_FILE,
    REFACTOR_AGENT_TEMPLATE_NAME,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Agent Factory (Public API)
# =============================================================================


def create_refactor_agent(
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    session_id: str,
    input_guardrails: Optional[List[InputGuardrail]] = None,
) -> Agent:
    """
    Create configured QAPlanRefactorAgent.

    Factory function that creates a refactor agent with:
    - MCP servers injected for Atlassian/GitHub access
    - load_artifact tool for reading QA plans and evaluations
    - save_artifact tool for persisting refined plans
    - LiteLLM model from centralized config

    The refactor agent:
    1. Loads the draft QA plan and evaluation using load_artifact
    2. Identifies action items from the evaluation
    3. Applies fixes and improvements to the plan
    4. Saves the refined plan using save_artifact

    Args:
        mcp_servers: List of MCPServerStdio instances (github, atlassian)
        storage_service: Storage service for artifact persistence
        session_id: Session identifier for artifact namespacing
        input_guardrails: Optional guardrails to attach

    Returns:
        Configured Agent instance ready for execution

    Usage:
        async with create_github_mcp() as github, create_atlassian_mcp() as atlas:
            agent = create_refactor_agent(
                mcp_servers=[github, atlas],
                storage_service=storage,
                session_id="abc123",
            )
            result = await Runner.run(
                agent,
                "Refactor the QA plan based on evaluation.",
                session=session,
            )
    """
    return create_qa_agent(
        session_id=session_id,
        role="refactor",
        agent_name=REFACTOR_AGENT_NAME,
        prompt_file=REFACTOR_AGENT_PROMPT_FILE,
        template_name=REFACTOR_AGENT_TEMPLATE_NAME,
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        input_guardrails=input_guardrails,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_refactor_agent",
]
