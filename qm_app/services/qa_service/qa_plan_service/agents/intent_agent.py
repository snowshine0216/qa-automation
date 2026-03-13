"""
Intent Classification Agent for QA Plan Service.

Uses OpenAI Agents SDK to classify user intent and extract material URLs.
Outputs structured QAPlanIntent via Pydantic output_type.

Design Reference: 1_3_INTENT_CLASSIFICATION_AGENT_TDD_DESIGN.md
"""

from typing import Any

from agents import Agent, AgentOutputSchema, Runner, function_tool

from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    IntentConfig,
    URLValidationConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.intent import (
    QAPlanIntent,
)
from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    extract_urls_from_text_safe,
    validate_url,
)
from qm_app.utils.retry import api_retry
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker
from qm_app.services.shared.openai_client_setup import (
    ensure_openai_client_initialized,
)

# Type alias for session (avoiding direct import until needed)
SQLAlchemySession = Any


# =============================================================================
# Function Tools for Agent
# =============================================================================


@function_tool
def extract_urls_tool(text: str) -> list[str]:
    """
    Extract all URLs from user input text.

    Use this tool to find URLs in natural language text.
    Returns list of extracted URL strings.

    Args:
        text: User input text that may contain URLs

    Returns:
        List of extracted URL strings (deduplicated)

    Raises:
        InputTooLargeError: If input size exceeds 100KB (default)
    """
    return extract_urls_from_text_safe(text)


@function_tool
def validate_url_tool(url: str, whitelist: list[str]) -> dict[str, Any]:
    """
    Validate a URL against security whitelist and categorize it.

    Use this tool to check if a URL is allowed and determine its type.

    Args:
        url: URL to validate
        whitelist: List of allowed domain patterns (e.g., ["*.atlassian.net", "github.com"])

    Returns:
        Dictionary with validation result:
        - is_valid: bool
        - domain: str or None
        - material_type: str or None (confluence_url, jira_url, github_pr, figma_url, external_url)
        - rejection_reason: str or None
        - metadata: dict (extracted identifiers like page_id, issue_key, etc.)
    """
    result = validate_url(url, tuple(whitelist))
    return result.model_dump()


# =============================================================================
# Agent Factory
# =============================================================================

# Prompt template constants
INTENT_PROMPT_FILE = "qa_plan_prompt/intent_classification.yaml"
INTENT_PROMPT_TEMPLATE_NAME = "qa-plan-intent-classification"


def create_intent_agent(
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
) -> Agent[QAPlanIntent]:
    """
    Create Intent Classification Agent.

    Args:
        intent_config: Agent model configuration
        url_validation_config: URL whitelist configuration

    Returns:
        Configured Agent with QAPlanIntent output type
    """
    # Ensure OpenAI client is initialized (lazy singleton pattern)
    ensure_openai_client_initialized()

    # Build prompt context with whitelist
    whitelist_str = ", ".join(url_validation_config.whitelist)

    # Load system prompt from Jinja2 template
    system_prompt = _load_intent_prompt(whitelist_str)

    return Agent(
        name="QAPlanIntentAgent",
        instructions=system_prompt,
        model=intent_config.model,
        # Use AgentOutputSchema with strict_json_schema=False because
        # MaterialReference.metadata uses dict[str, Any], which is not
        # compatible with strict JSON schema mode
        output_type=AgentOutputSchema(QAPlanIntent, strict_json_schema=False),
        tools=[
            extract_urls_tool,
            validate_url_tool,
        ],
    )


def _load_intent_prompt(whitelist_str: str) -> str:
    """
    Load and render intent classification prompt from Jinja2 template.

    Uses Jinja2PromptTemplateService for centralized prompt management.

    Args:
        whitelist_str: Comma-separated list of allowed domain patterns

    Returns:
        Rendered system prompt string
    """
    from qm_app.services.prompt_templates.jinja2_template_service import (
        Jinja2PromptTemplateService,
    )

    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=INTENT_PROMPT_FILE,
        template_name=INTENT_PROMPT_TEMPLATE_NAME,
        context={"whitelist_str": whitelist_str},
    )


# =============================================================================
# Public API Functions
# =============================================================================


@async_circuit_breaker(openai_breaker)
@api_retry
async def classify_intent(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
) -> QAPlanIntent:
    """
    Classify user intent and extract materials.

    Primary entry point for intent classification with built-in resilience.
    Supports both stateless and session-enabled modes.

    Resilience Features:
    - Circuit breaker (openai_breaker): Prevents cascade failures
    - Retry with exponential backoff: 5 attempts, 0.5-60s delay

    Args:
        user_message: User input text
        intent_config: Agent model configuration
        url_validation_config: URL whitelist configuration
        session: Optional SQLAlchemySession for conversation persistence.
                 When provided, conversation history is maintained.

    Returns:
        QAPlanIntent with classified intent and extracted materials

    Raises:
        CircuitBreakerOpenError: When circuit breaker is open (service degraded)
        httpx.HTTPStatusError: After all retry attempts exhausted
    """
    agent = create_intent_agent(intent_config, url_validation_config)

    result = await Runner.run(
        agent,
        user_message,
        session=session,
    )

    return result.final_output


async def classify_intent_streamed(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
) -> "StreamedIntentResult":
    """
    Classify user intent with streaming events for real-time UI updates.

    Uses same resilience patterns as classify_intent but yields events
    during processing for progress indication.

    Resilience Features:
    - Circuit breaker protection on stream initialization
    - Retry with exponential backoff on transient failures

    Args:
        user_message: User input text
        intent_config: Agent model configuration
        url_validation_config: URL whitelist configuration
        session: Optional SQLAlchemySession for conversation persistence

    Returns:
        StreamedIntentResult that provides:
        - async iteration over streaming events
        - final_output property for the QAPlanIntent result

    Raises:
        CircuitBreakerOpenError: When circuit breaker is open

    Example:
        streamed = await classify_intent_streamed(msg, config, url_config)
        async for event in streamed.stream_events():
            print(event)
        result = streamed.final_output
    """
    agent = create_intent_agent(intent_config, url_validation_config)

    # Initialize stream with resilience - retry/circuit breaker apply here
    result = await _create_stream_with_resilience(agent, user_message, session)

    return StreamedIntentResult(result)


class StreamedIntentResult:
    """
    Wrapper for streamed intent classification result.

    Provides async iteration over events and access to final output.
    Since Python async generators cannot return values, this wrapper
    provides a clean API for both streaming and result access.
    """

    def __init__(self, runner_result):
        """Initialize with Runner.run_streamed result."""
        self._result = runner_result
        self._consumed = False

    async def stream_events(self):
        """
        Async generator yielding streaming events.

        Yields:
            Streaming events from Runner.run_streamed() including:
            - Tool call events
            - Partial response events
            - Completion events
        """
        if self._consumed:
            raise RuntimeError("Stream events have already been consumed")
        self._consumed = True

        async for event in self._result.stream_events():
            yield event

    @property
    def final_output(self) -> QAPlanIntent:
        """
        Get the final QAPlanIntent result.

        Returns:
            QAPlanIntent with classified intent and extracted materials

        Note:
            This should be accessed after consuming stream_events().
        """
        return self._result.final_output


@async_circuit_breaker(openai_breaker)
@api_retry
async def _create_stream_with_resilience(
    agent: Agent,
    user_message: str,
    session: SQLAlchemySession | None,
):
    """
    Create stream runner with resilience decorators.

    This internal helper applies circuit breaker and retry patterns
    to the stream initialization phase.
    """
    return Runner.run_streamed(agent, user_message, session=session)


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Tools
    "extract_urls_tool",
    "validate_url_tool",
    # Factory
    "create_intent_agent",
    # API Functions
    "classify_intent",
    "classify_intent_streamed",
    "StreamedIntentResult",
    # Constants
    "INTENT_PROMPT_FILE",
    "INTENT_PROMPT_TEMPLATE_NAME",
    # Internal (for testing)
    "_load_intent_prompt",
    "_create_stream_with_resilience",
]
