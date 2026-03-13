"""
Intent Classifier Agent

Classifies user intent and extracts parameters for QA Defects analysis.
Uses OpenAI Agents SDK with structured output.

DESIGN DECISIONS (v3):
- LLM only outputs defect_scope, not JQL
- Static system prompt (no dynamic context injection)
- JQL generation is handled by UserIntent.generate_jql() in Python

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md
"""

# CRITICAL: Initialize OpenAI client BEFORE importing Agent
# This ensures the agents SDK uses our custom client with OpenRouter base_url
from qm_app.services.shared.openai_client_setup import (
    ensure_openai_client_initialized,
)

# Initialize client at module level
ensure_openai_client_initialized()

# Now safe to import Agent - it will use the default client we just set
from agents import Agent, Runner, ModelSettings

from qm_app.services.configuration_service import get_config_service
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
)
from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
    extract_issue_key_from_jira_url_tool,
)


PROMPT_FILE = "qa_defects_intent.yaml"
TEMPLATE_NAME = "intent-classifier-system"


def create_intent_classifier_agent() -> Agent:
    """
    Factory function to create an IntentClassifierAgent.

    The agent:
    - Uses QADefectsLLMConfig.intent_model for LLM
    - Loads system prompt from Jinja2 template (static, no dynamic context)
    - Has access to extract_issue_key_from_jira_url_tool
    - Outputs structured UserIntent (LLM outputs scope, Python generates JQL)

    Returns:
        Agent configured for intent classification with UserIntent output type.

    Note:
        OpenAI client is initialized at module level (before Agent import).
        Each call creates a new Agent instance using the shared client.
    """
    # Load configuration
    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    # Render system instructions from Jinja2 template
    # NOTE: No dynamic context needed - get_dynamic_instructions was removed (unused)
    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=TEMPLATE_NAME,
        context={},
    )

    # Create and return the agent
    return Agent(
        name="IntentClassifierAgent",
        instructions=system_instructions,
        model=llm_config.intent_model,
        tools=[extract_issue_key_from_jira_url_tool],
        output_type=UserIntent,
        model_settings=ModelSettings(
            temperature=0,
        ),
    )


async def classify_user_intent(user_input: str) -> UserIntent:
    """
    Classify user intent from free-text input.

    This is the primary entry point for intent classification.

    Args:
        user_input: Free-text user request

    Returns:
        UserIntent with classified intent and extracted parameters

    Example:
        >>> intent = await classify_user_intent("Analyze feature https://jira.com/browse/ABC-123")
        >>> print(intent.intent_type)
        'FEATURE_ANALYSIS'
        >>> print(intent.issue_keys)
        ['ABC-123']
    """
    agent = create_intent_classifier_agent()
    result = await Runner.run(agent, user_input)
    return result.final_output


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_intent_classifier_agent",
    "classify_user_intent",
    "PROMPT_FILE",
    "TEMPLATE_NAME",
]
