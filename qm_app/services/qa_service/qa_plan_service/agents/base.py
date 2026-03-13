"""
Shared Agent Base Utilities.

Provides common utilities and factory functions for QA Plan agents.
Reduces duplication across evaluation, refactor, and other agents.

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
"""

from typing import Any, List, Optional

from agents import Agent, InputGuardrail, ModelSettings
from agents.mcp import MCPServerStdio

from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
)
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.shared.tools.artifact_tools import (
    create_load_artifact_tool,
    create_save_artifact_tool,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Pure Helper Functions
# =============================================================================


def load_agent_prompt(
    prompt_file: str,
    template_name: str,
    context: Optional[dict] = None,
) -> str:
    """
    Generic prompt loader for agent system prompts.

    Uses Jinja2 template service for template loading and rendering.
    The template is cached for performance.

    Args:
        prompt_file: Path to the YAML prompt file
        template_name: Name of the template within the file
        context: Optional Jinja2 context for template rendering

    Returns:
        Rendered system prompt string
    """
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=prompt_file,
        template_name=template_name,
        context=context or {},
    )


def _get_model_id_for_logging(bundle) -> str:
    """Extract model ID from bundle for logging purposes."""
    if hasattr(bundle.model, "model"):
        return bundle.model.model
    return str(bundle.model)


# =============================================================================
# Agent Factory (Shared)
# =============================================================================


def create_qa_agent(
    session_id: str,
    role: str,
    agent_name: str,
    prompt_file: Optional[str] = None,
    template_name: Optional[str] = None,
    mcp_servers: Optional[List[MCPServerStdio]] = None,
    storage_service: Optional[ArtifactStorageService] = None,
    input_guardrails: Optional[List[InputGuardrail]] = None,
    prompt_context: Optional[dict] = None,
    instructions: Optional[str] = None,
    output_type: Optional[Any] = None,
) -> Agent:
    """
    Shared factory for QA Plan agents.

    Sets up:
    - Model bundle based on role
    - System prompt from template
    - Standard artifact tools (load/save)
    - Agent instance with logger

    Args:
        session_id: Session identifier for artifact namespacing
        role: Agent role for model selection (e.g., 'evaluation', 'refactor')
        agent_name: Name of the agent for logging/identification
        prompt_file: Optional Path to the YAML prompt template file
        template_name: Optional Name of the template within the file
        mcp_servers: Optional List of MCPServerStdio instances
        storage_service: Optional Storage service for artifact persistence
        input_guardrails: Optional guardrails to attach
        prompt_context: Optional context for prompt template rendering
        instructions: Optional direct system instructions (overrides template)
        output_type: Optional structured output type

    Returns:
        Configured Agent instance ready for execution

    Usage:
        agent = create_qa_agent(
            session_id="qa-plan-123",
            role="evaluation",
            agent_name="QAPlanEvaluationAgent",
            prompt_file="qa_plan_prompt/evaluation_agent.yaml",
            template_name="qa-plan-evaluation-system",
            mcp_servers=[github, atlassian],
            storage_service=storage,
        )
    """
    # Validate prompt configuration
    if not instructions and not (prompt_file and template_name):
        raise ValueError(
            "Either 'instructions' OR ('prompt_file' AND 'template_name') must be provided."
        )

    # Load model bundle from centralized config
    bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

    # Load system prompt
    system_prompt = instructions
    if not system_prompt and prompt_file and template_name:
        system_prompt = load_agent_prompt(
            prompt_file=prompt_file,
            template_name=template_name,
            context=prompt_context,
        )

    # Initialize tools list
    tools = []

    # Create artifact tools if storage service is provided
    if storage_service:
        load_artifact = create_load_artifact_tool(storage_service, session_id)
        save_artifact = create_save_artifact_tool(storage_service, session_id)
        tools.extend([load_artifact, save_artifact])

    mcp_servers = mcp_servers or []

    model_id = _get_model_id_for_logging(bundle)

    logger.info(
        f"Creating {agent_name}",
        session_id=session_id,
        role=role,
        model=model_id,
        mcp_server_count=len(mcp_servers),
    )

    return Agent(
        name=agent_name,
        instructions=system_prompt,
        model=bundle.model,
        model_settings=ModelSettings(
            temperature=bundle.temperature,
        ),
        mcp_servers=mcp_servers,
        tools=tools,
        input_guardrails=input_guardrails or [],
        output_type=output_type,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "load_agent_prompt",
    "create_qa_agent",
]
