"""
Agent Implementations

Contains all specialized agents for the QA Plan Service:
- IntentAgent: Classify user intent (CREATE/EDIT/UPDATE_TO_CONFLUENCE)
- DraftAgent: Generate QA plans with MCP context
- EvaluationAgent: Evaluate QA plans for quality
- RefactorAgent: Refactor QA plans based on evaluation feedback
- WebResearchAgent: Tavily-based web research
- DesignDocContextAgent: Figma/Confluence context extraction
- DevContextAgent: GitHub PR context extraction
- QAContextAgent: Jira QA context extraction
- SynthesisAgent: QA Plan synthesis and generation
- WriteToConfluenceAgent: Confluence publishing
"""

from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
    # Tools
    extract_urls_tool,
    validate_url_tool,
    # Factory
    create_intent_agent,
    # API Functions
    classify_intent,
    classify_intent_streamed,
    StreamedIntentResult,
    # Constants
    INTENT_PROMPT_FILE,
    INTENT_PROMPT_TEMPLATE_NAME,
    # Internal (for testing)
    _load_intent_prompt,
    _create_stream_with_resilience,
)
from qm_app.services.qa_service.qa_plan_service.agents.draft_agent import (
    create_draft_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.base import (
    load_agent_prompt,
    create_qa_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.evaluation_agent import (
    create_evaluation_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.refactor_agent import (
    create_refactor_agent,
)

__all__ = [
    # Intent Agent
    "extract_urls_tool",
    "validate_url_tool",
    "create_intent_agent",
    "classify_intent",
    "classify_intent_streamed",
    "StreamedIntentResult",
    "INTENT_PROMPT_FILE",
    "INTENT_PROMPT_TEMPLATE_NAME",
    "_load_intent_prompt",
    "_create_stream_with_resilience",
    # Draft Agent
    "create_draft_agent",
    # Base Utilities
    "load_agent_prompt",
    "create_qa_agent",
    # Evaluation Agent
    "create_evaluation_agent",
    # Refactor Agent
    "create_refactor_agent",
]

# Additional agent implementations will be added in later stages
