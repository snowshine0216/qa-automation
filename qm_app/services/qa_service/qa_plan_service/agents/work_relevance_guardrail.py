"""
Work Relevance Guardrail for QA Plan Service.

Implements @input_guardrail pattern from OpenAI Agents SDK to filter
irrelevant requests before expensive processing.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
Spike Reference: docs/spike/input_gardrails.py
Stage: 2.1 - Input Guardrails & Orchestration Shell
Enhancement: Stage 3 - LiteLLM Model Enhancement (SimpleModelFactory)
"""

from typing import List, Union

from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    Runner,
    TResponseInputItem,
    input_guardrail,
)

from qm_app.services.qa_service.qa_plan_service.agents.base import create_qa_agent
from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    WorkRelevanceOutput,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Guardrail Agent Configuration
# =============================================================================

GUARDRAIL_PROMPT = """You are a work relevance filter for a QA Plan generation system.

Your ONLY job is to determine if the user's input is related to:
1. MicroStrategy software development
2. Quality Assurance (QA) tasks
3. Test planning for software features
4. Jira tickets, GitHub PRs, or Confluence pages about software work

Relevant examples:
- "Generate QA plan for ticket MSTR-12345"
- "Help me create test cases for the new dashboard feature"
- "Review the PR at github.com/microstrategy/repo/pull/100"
- "Create a QA plan based on the design doc in Confluence"
- "What test scenarios should I cover for MSTR-67890?"
- "Analyze the Figma design for the new login page and suggest test cases"

NOT relevant examples:
- "Write a poem about clouds"
- "Help me solve this math equation: 2x + 3 = 11"
- "What's the weather today?"
- "Tell me a joke"
- "What's the capital of France?"
- "Help me write an essay about history"

Be STRICT: If the request is not clearly about software QA/Dev, mark is_relevant=False.
When uncertain, err on the side of rejection (is_relevant=False) to protect system resources.
"""


# =============================================================================
# Guardrail Agent Factory
# =============================================================================


def create_guardrail_agent() -> Agent[WorkRelevanceOutput]:
    """
    Create the guardrail check agent using create_qa_agent.

    Uses centralized configuration from config/openai_agent_config.yaml.
    Pure factory function - no side effects except model loading.

    Returns:
        Configured Agent with WorkRelevanceOutput as structured output type
    """
    return create_qa_agent(
        session_id="guardrail-system",
        role="guardrail",
        agent_name="WorkRelevanceGuardrail",
        instructions=GUARDRAIL_PROMPT,
        output_type=WorkRelevanceOutput,
    )


# =============================================================================
# Input Guardrail Decorator Function
# =============================================================================


def create_work_relevance_guardrail():
    """
    Factory that creates an input guardrail function.

    Uses SimpleModelFactory for model configuration from config/openai_agent_config.yaml.
    Returns a decorated guardrail function compatible with OpenAI Agents SDK.

    Returns:
        Decorated guardrail function that can be attached to Agent.input_guardrails

    Usage:
        guardrail = create_work_relevance_guardrail()
        agent = Agent(..., input_guardrails=[guardrail])
    """
    guardrail_agent = create_guardrail_agent()

    @input_guardrail
    async def work_relevance_guardrail(
        ctx: RunContextWrapper[None],
        agent: Agent,
        input: Union[str, List[TResponseInputItem]],
    ) -> GuardrailFunctionOutput:
        """
        Check if user input is relevant to MicroStrategy QA/Dev work.

        This guardrail runs before the main agent processes the input.
        If the input is irrelevant, the tripwire is triggered and the
        main agent will not be executed.

        Args:
            ctx: Runner context wrapper (provides context for nested runs)
            agent: The main agent (not the guardrail agent)
            input: User input (string or message list)

        Returns:
            GuardrailFunctionOutput with tripwire_triggered=True if irrelevant
        """
        logger.debug("Running work relevance guardrail check")

        # Run the guardrail agent to check relevance
        result = await Runner.run(guardrail_agent, input, context=ctx.context)
        output: WorkRelevanceOutput = result.final_output

        logger.info(
            "Work relevance check completed",
            is_relevant=output.is_relevant,
            confidence=output.confidence,
            reasoning=output.reasoning[:100] if output.reasoning else "",
        )

        return GuardrailFunctionOutput(
            output_info=output,
            tripwire_triggered=not output.is_relevant,  # Trip if NOT relevant
        )

    return work_relevance_guardrail


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "WorkRelevanceOutput",
    "create_guardrail_agent",
    "create_work_relevance_guardrail",
    "GUARDRAIL_PROMPT",
]
