"""
RCA Categorize Agent - Dedicated agent for Root Cause Analysis categorization.

Uses OpenAI Agent SDK pattern for categorizing RCA defects by functionality/feature area.
Integrates with Weaviate for storing categorized results.

Design Reference: docs/4_RCA_CATEGORIZATION_TDD_PLAN.md
"""

from typing import List, Optional

from agents import Agent
from agents.mcp import MCPServerStdio

from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_assistant_agent.models.rca_models import (
    EvaluationResult,
)
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.storage.weaviate.tools import (
    batch_insert_documents_tool,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Constants
# =============================================================================

AGENT_NAME = "RCACategorizeAgent"
PROMPT_FILE = "qa_assistant_prompt/rca_categorization.yaml"
TEMPLATE_NAME = "rca-categorization-system"

EVAL_AGENT_NAME = "RCAEvaluationAgent"
EVAL_PROMPT_FILE = "qa_assistant_prompt/rca_evaluation.yaml"
EVAL_TEMPLATE_NAME = "rca-evaluation-system"


# =============================================================================
# Pure Helper Functions
# =============================================================================


def load_agent_prompt(
    weaviate_collection_name: str,
    focus_context: Optional[str] = None,
) -> str:
    """
    Load and render system prompt for RCA categorization agent.

    Args:
        weaviate_collection_name: Name of Weaviate collection for storage
        focus_context: Optional focus areas for categorization

    Returns:
        Rendered system prompt string
    """
    context = {
        "weaviate_collection_name": weaviate_collection_name,
    }
    if focus_context:
        context["focus_context"] = focus_context

    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=TEMPLATE_NAME,
        context=context
    )


def _get_model_id_for_logging(bundle) -> str:
    """Extract model ID from bundle for logging purposes."""
    if hasattr(bundle.model, "model"):
        return bundle.model.model
    return str(bundle.model)


# =============================================================================
# Agent Factory (Public API)
# =============================================================================


def create_rca_categorize_agent(
    weaviate_collection_name: str,
    model_name: str = "azure/5.1",
    focus_context: Optional[str] = None,
    mcp_servers: Optional[List[MCPServerStdio]] = None,
) -> Agent:
    """
    Create configured RCACategorizeAgent using OpenAI Agent SDK pattern.

    Factory function that creates an agent with:
    - Weaviate tools for saving categorized results
    - Jinja2-rendered system prompt
    - LiteLLM model from centralized config
    - OpenAI client initialization

    Args:
        weaviate_collection_name: Name of Weaviate collection for storage
        model_name: LLM model identifier (default: "azure/5.1")
        focus_context: Optional focus areas for categorization
        mcp_servers: Optional MCP servers for additional capabilities

    Returns:
        Configured Agent instance ready for execution

    Usage:
        agent = create_rca_categorize_agent(
            weaviate_collection_name="RCAReports",
            model_name="azure/5.1",
        )
        result = await Runner.run(agent, user_input)
    """

    # Load model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)

    # Load system prompt
    system_prompt = load_agent_prompt(
        weaviate_collection_name=weaviate_collection_name,
        focus_context=focus_context,
    )

    # Create Weaviate tools

    model_id = _get_model_id_for_logging(bundle)

    logger.info(
        f"Creating {AGENT_NAME}",
        extra={
            "model": model_id,
            "weaviate_collection": weaviate_collection_name
        }
    )

    return Agent(
        name=AGENT_NAME,
        instructions=system_prompt,
        model=bundle.model,
        tools=[batch_insert_documents_tool],
    )


def create_rca_evaluation_agent(
    model_name: str = "azure/5.1",
) -> Agent:
    """
    Create configured RCAEvaluationAgent using OpenAI Agent SDK pattern.

    Args:
        model_name: LLM model identifier (default: "azure/5.1")

    Returns:
        Configured Agent instance with structured output
    """
    # Load model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)

    # Load system prompt
    system_prompt = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=EVAL_PROMPT_FILE,
        template_name=EVAL_TEMPLATE_NAME,
        context={},
    )

    model_id = _get_model_id_for_logging(bundle)

    logger.info(
        f"Creating {EVAL_AGENT_NAME}",
        extra={
            "model": model_id,
        }
    )

    return Agent(
        name=EVAL_AGENT_NAME,
        instructions=system_prompt,
        model=bundle.model,
        output_type=EvaluationResult,  # Structured output
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_rca_categorize_agent",
    "create_rca_evaluation_agent",
    "AGENT_NAME",
]
