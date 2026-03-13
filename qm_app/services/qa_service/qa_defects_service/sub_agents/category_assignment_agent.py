"""
Category Assignment Agent

Assigns defects to categories using a fixed CategorySchema.
Uses OpenAI Agents SDK with structured output.

This agent:
- Receives a fixed CategorySchema that MUST be used consistently
- Assigns each defect to exactly one category
- Returns IssueCategoryPlan with categorized issue keys

Design Reference: docs/8_TDD_PHASE_4_CLASSIFY.md
"""

import json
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
    IssueCategoryPlan,
)


PROMPT_FILE = "qa_defects_classify.yaml"
ASSIGN_SYSTEM_TEMPLATE = "category-assignment-system"
ASSIGN_USER_TEMPLATE = "category-assignment-user"


def create_category_assignment_agent(schema: CategorySchema) -> Agent:
    """
    Factory function to create a CategoryAssignmentAgent.

    The agent:
    - Uses QADefectsLLMConfig.categorize_model for LLM
    - Loads system prompt with embedded CategorySchema (fixed categories)
    - Outputs structured IssueCategoryPlan
    - Has no tools (pure assignment)

    Args:
        schema: CategorySchema that MUST be used for all assignments

    Returns:
        Agent configured for category assignment with IssueCategoryPlan output type.
    """
    ensure_openai_client_initialized()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    # Embed schema in system instructions
    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=ASSIGN_SYSTEM_TEMPLATE,
        context={
            "schema_context": schema.to_assignment_context(),
            "category_names": schema.category_names,
        },
    )

    return Agent(
        name="CategoryAssignmentAgent",
        instructions=system_instructions,
        model=llm_config.categorize_model,
        output_type=IssueCategoryPlan,
        model_settings=ModelSettings(temperature=0),
    )


def render_assignment_user_message(
    defects: List[dict],  # List of {"issue_key": str, "title": str}
) -> str:
    """
    Render the user message template with defects to assign.

    Args:
        defects: List of dicts with issue_key and title

    Returns:
        Rendered user message string
    """
    defects_json = json.dumps(defects, indent=2)

    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=ASSIGN_USER_TEMPLATE,
        context={
            "defects_json": defects_json,
            "defect_count": len(defects),
        },
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_category_assignment_agent",
    "render_assignment_user_message",
    "PROMPT_FILE",
    "ASSIGN_SYSTEM_TEMPLATE",
    "ASSIGN_USER_TEMPLATE",
]
