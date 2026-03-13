"""
Defect Analyzer Agent

Analyzes a single DefectContextItem and produces a DefectSummary.
Uses OpenAI Agents SDK with structured output.

This agent:
- Uses QADefectsLLMConfig.summarize_model_default for LLM
- Loads system prompt from Jinja2 template (with optional focus_context)
- Outputs structured DefectSummary (LLM-generated fields only)
- Has no tools (pure analysis, no tool calls)

Design Reference: docs/7_TDD_PHASE_35_ANALYZE.md
"""

# CRITICAL: Initialize OpenAI client BEFORE importing Agent
# This ensures the agents SDK uses our custom client with OpenRouter base_url
from qm_app.services.shared.openai_client_setup import (
    ensure_openai_client_initialized,
)

from agents import Agent, ModelSettings

from qm_app.services.configuration_service import get_config_service
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
)


# Prompt file is in centralized prompt_template_files directory
PROMPT_FILE = "qa_defects_analyze.yaml"
SYSTEM_TEMPLATE = "defect-analyzer-system"
USER_TEMPLATE = "defect-analyzer-user"


def create_defect_analyzer_agent(focus_context: str | None = None) -> Agent:
    """
    Factory function to create a DefectAnalyzerAgent.

    The agent:
    - Uses QADefectsLLMConfig.summarize_model_default for LLM
    - Loads system prompt from Jinja2 template (with optional focus_context)
    - Outputs structured DefectSummary
    - Has no tools (pure analysis)

    Args:
        focus_context: Optional user focus areas (e.g., "performance", "mobile")

    Returns:
        Agent configured for defect analysis with DefectSummary output type.
    """
    # Ensure OpenAI client is initialized
    ensure_openai_client_initialized()

    # Load configuration
    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    # Render system instructions with focus_context
    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=SYSTEM_TEMPLATE,
        context={"focus_context": focus_context},
    )

    return Agent(
        name="DefectAnalyzerAgent",
        instructions=system_instructions,
        model=llm_config.summarize_model_default,
        output_type=DefectSummary,
        model_settings=ModelSettings(temperature=0),
    )


def render_user_message(context_json: str) -> str:
    """
    Render the user message template with the context JSON.

    Pure function that renders the user prompt template.

    Args:
        context_json: JSON string containing the minimal defect context for LLM

    Returns:
        Rendered user message string
    """
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=USER_TEMPLATE,
        context={"context_json": context_json},
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_defect_analyzer_agent",
    "render_user_message",
    "PROMPT_FILE",
    "SYSTEM_TEMPLATE",
    "USER_TEMPLATE",
]
