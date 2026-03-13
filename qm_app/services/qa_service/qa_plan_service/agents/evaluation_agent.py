"""
QA Plan Evaluation Agent - Quality Critic.

Evaluates QA plans against quality standards and provides
structured feedback for improvement.

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
Stage: 4.1 - Evaluation Agent Implementation
"""

from typing import List, Optional

from agents import Agent, InputGuardrail
from agents.mcp import MCPServerStdio

from qm_app.services.qa_service.qa_plan_service.agents.base import create_qa_agent
from qm_app.services.qa_service.qa_plan_service.constants import (
    EVALUATION_AGENT_NAME,
    EVALUATION_AGENT_PROMPT_FILE,
    EVALUATION_AGENT_TEMPLATE_NAME,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Agent Factory (Public API)
# =============================================================================


def create_evaluation_agent(
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    session_id: str,
    input_guardrails: Optional[List[InputGuardrail]] = None,
) -> Agent:
    """
    Create configured QAPlanEvaluationAgent.

    Factory function that creates an evaluation agent with:
    - MCP servers injected for Atlassian/GitHub access
    - load_artifact tool for reading QA plans
    - save_artifact tool for persisting evaluation results
    - LiteLLM model from centralized config

    The evaluation agent:
    1. Loads the draft QA plan using load_artifact
    2. Retrieves design docs and code context via MCP
    3. Evaluates plan quality across multiple dimensions
    4. Saves structured evaluation feedback

    Args:
        mcp_servers: List of MCPServerStdio instances (github, atlassian)
        storage_service: Storage service for artifact persistence
        session_id: Session identifier for artifact namespacing
        input_guardrails: Optional guardrails to attach

    Returns:
        Configured Agent instance ready for execution

    Usage:
        async with create_github_mcp() as github, create_atlassian_mcp() as atlas:
            agent = create_evaluation_agent(
                mcp_servers=[github, atlas],
                storage_service=storage,
                session_id="abc123",
            )
            result = await Runner.run(
                agent,
                "Evaluate the QA plan. Load it using load_artifact.",
                session=session,
            )
    """
    return create_qa_agent(
        session_id=session_id,
        role="evaluation",
        agent_name=EVALUATION_AGENT_NAME,
        prompt_file=EVALUATION_AGENT_PROMPT_FILE,
        template_name=EVALUATION_AGENT_TEMPLATE_NAME,
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        input_guardrails=input_guardrails,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_evaluation_agent",
]
