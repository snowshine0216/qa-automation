"""
Category Schema Agent

Generates a CategorySchema from defect titles.
Uses OpenAI Agents SDK with structured output.

This agent:
- Analyzes defect titles to identify thematic categories
- Generates 2-10 categories with clear descriptions and keywords
- Returns a fixed schema to be used for all assignment batches

Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md
"""

from typing import List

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
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategorySchema,
)


PROMPT_FILE = "qa_defects_classify.yaml"
SCHEMA_SYSTEM_TEMPLATE = "category-schema-system"
SCHEMA_USER_TEMPLATE = "category-schema-user"


def create_category_schema_agent() -> Agent:
    """
    Factory function to create a CategorySchemaAgent.

    The agent:
    - Uses QADefectsLLMConfig.categorize_model for LLM
    - Loads system prompt from Jinja2 template
    - Outputs structured CategorySchema
    - Has no tools (pure analysis)

    Returns:
        Agent configured for category schema generation with CategorySchema output type.
    """
    ensure_openai_client_initialized()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=SCHEMA_SYSTEM_TEMPLATE,
        context={},
    )

    return Agent(
        name="CategorySchemaAgent",
        instructions=system_instructions,
        model=llm_config.categorize_model,
        output_type=CategorySchema,
        model_settings=ModelSettings(temperature=0),
    )


def render_schema_user_message(titles: List[str]) -> str:
    """
    Render the user message template with defect titles.

    Args:
        titles: List of defect titles to analyze

    Returns:
        Rendered user message string
    """
    # Format titles as numbered list
    titles_text = "\n".join(f"{i + 1}. {title}" for i, title in enumerate(titles))

    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=SCHEMA_USER_TEMPLATE,
        context={
            "titles": titles_text,
            "title_count": len(titles),
        },
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_category_schema_agent",
    "render_schema_user_message",
    "PROMPT_FILE",
    "SCHEMA_SYSTEM_TEMPLATE",
    "SCHEMA_USER_TEMPLATE",
]
