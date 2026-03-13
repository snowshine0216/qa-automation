"""
QA Plan Service Constants.

Centralized constants for the QA Plan Service to avoid magic strings
and provide single source of truth for configuration values.

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
               docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
"""

# =============================================================================
# Prompt Template Constants
# =============================================================================

# Draft Agent prompt configuration
DRAFT_AGENT_PROMPT_FILE = "qa_plan_prompt/draft_agent.yaml"
DRAFT_AGENT_TEMPLATE_NAME = "qa-plan-draft-system"

# Intent Agent prompt configuration (reference from existing)
INTENT_AGENT_PROMPT_FILE = "qa_plan_prompt/intent_classification.yaml"
INTENT_AGENT_TEMPLATE_NAME = "qa-plan-intent-classification"

# Evaluation Agent prompt configuration
EVALUATION_AGENT_PROMPT_FILE = "qa_plan_prompt/evaluation_agent.yaml"
EVALUATION_AGENT_TEMPLATE_NAME = "qa-plan-evaluation-system"

# Refactor Agent prompt configuration
REFACTOR_AGENT_PROMPT_FILE = "qa_plan_prompt/refactor_agent.yaml"
REFACTOR_AGENT_TEMPLATE_NAME = "qa-plan-refactor-system"


# =============================================================================
# Agent Names
# =============================================================================

DRAFT_AGENT_NAME = "QAPlanDraftAgent"
INTENT_AGENT_NAME = "QAPlanIntentAgent"
EVALUATION_AGENT_NAME = "QAPlanEvaluationAgent"
REFACTOR_AGENT_NAME = "QAPlanRefactorAgent"


# =============================================================================
# Document Types for Artifacts
# =============================================================================

# Document type for draft QA plans (used with save_artifact tool)
DRAFT_DOCUMENT_TYPE = "qa_plan"
DRAFT_DEFAULT_FILENAME = "qa_plan.md"
DRAFT_STAGE = "draft"

# Document type for evaluation results
DOCUMENT_TYPE_EVALUATION = "evaluation"
EVALUATION_DEFAULT_FILENAME = "evaluation.md"
EVALUATION_STAGE = "evaluation"

# Document type for refined plans
DOCUMENT_TYPE_REFINED_PLAN = "refined_plan"
REFINED_PLAN_DEFAULT_FILENAME = "refined_plan.md"
REFACTOR_STAGE = "refactor"


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Prompt Template Constants
    "DRAFT_AGENT_PROMPT_FILE",
    "DRAFT_AGENT_TEMPLATE_NAME",
    "INTENT_AGENT_PROMPT_FILE",
    "INTENT_AGENT_TEMPLATE_NAME",
    "EVALUATION_AGENT_PROMPT_FILE",
    "EVALUATION_AGENT_TEMPLATE_NAME",
    "REFACTOR_AGENT_PROMPT_FILE",
    "REFACTOR_AGENT_TEMPLATE_NAME",
    # Agent Names
    "DRAFT_AGENT_NAME",
    "INTENT_AGENT_NAME",
    "EVALUATION_AGENT_NAME",
    "REFACTOR_AGENT_NAME",
    # Document Types
    "DRAFT_DOCUMENT_TYPE",
    "DRAFT_DEFAULT_FILENAME",
    "DRAFT_STAGE",
    "DOCUMENT_TYPE_EVALUATION",
    "EVALUATION_DEFAULT_FILENAME",
    "EVALUATION_STAGE",
    "DOCUMENT_TYPE_REFINED_PLAN",
    "REFINED_PLAN_DEFAULT_FILENAME",
    "REFACTOR_STAGE",
]
