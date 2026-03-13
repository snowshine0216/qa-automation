"""
QA Plan Draft Agent - Core Agent for QA Plan Generation.

Fetches context via MCP servers and generates comprehensive QA plans.
Uses functional factory pattern for testability and immutability.

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
Stage: 3.1 - QAPlanDraftAgent Implementation
"""

from typing import List, Optional

from agents import Agent, InputGuardrail
from agents.mcp import MCPServerStdio

from qm_app.services.qa_service.qa_plan_service.agents.base import create_qa_agent
from qm_app.services.qa_service.qa_plan_service.constants import (
    DRAFT_AGENT_NAME,
    DRAFT_AGENT_PROMPT_FILE,
    DRAFT_AGENT_TEMPLATE_NAME,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Agent Factory (Public API)
# =============================================================================


def create_draft_agent(
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    session_id: str,
    input_guardrails: Optional[List[InputGuardrail]] = None,
) -> Agent:
    """
    Create configured QAPlanDraftAgent.

    Factory function that creates a draft agent with:
    - MCP servers injected for Atlassian/GitHub access
    - load_artifact and save_artifact tools for persisting QA plans
    - LiteLLM model from centralized config

    Args:
        mcp_servers: List of MCPServerStdio instances (github, atlassian)
        storage_service: Storage service for artifact persistence
        session_id: Session identifier for artifact namespacing
        input_guardrails: Optional guardrails to attach

    Returns:
        Configured Agent instance ready for execution

    Usage:
        async with create_github_mcp() as github, create_atlassian_mcp() as atlas:
            agent = create_draft_agent(
                mcp_servers=[github, atlas],
                storage_service=storage,
                session_id="abc123",
            )
            result = await Runner.run(agent, user_input)
    """
    return create_qa_agent(
        session_id=session_id,
        role="draft",
        agent_name=DRAFT_AGENT_NAME,
        prompt_file=DRAFT_AGENT_PROMPT_FILE,
        template_name=DRAFT_AGENT_TEMPLATE_NAME,
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        input_guardrails=input_guardrails,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_draft_agent",
]
