"""
QA Defects Service - Sub-Agents

This package contains specialized agents for the QA Defects Service.
Each agent is a subagent that handles a specific task in the analysis pipeline.

Agents:
- IntentClassifierAgent: Classifies user intent and extracts parameters
- DefectAnalyzerAgent: Analyzes single defects and produces DefectSummary

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md, docs/7_TDD_PHASE_35_ANALYZE.md
"""

from .intent_classifier_agent import (
    create_intent_classifier_agent,
    classify_user_intent,
    PROMPT_FILE as INTENT_PROMPT_FILE,
    TEMPLATE_NAME as INTENT_TEMPLATE_NAME,
)
from .defect_analyzer_agent import (
    create_defect_analyzer_agent,
    render_user_message,
    PROMPT_FILE as ANALYZE_PROMPT_FILE,
    SYSTEM_TEMPLATE as ANALYZE_SYSTEM_TEMPLATE,
    USER_TEMPLATE as ANALYZE_USER_TEMPLATE,
)

__all__ = [
    # Intent Classifier Agent
    "create_intent_classifier_agent",
    "classify_user_intent",
    "INTENT_PROMPT_FILE",
    "INTENT_TEMPLATE_NAME",
    # Defect Analyzer Agent
    "create_defect_analyzer_agent",
    "render_user_message",
    "ANALYZE_PROMPT_FILE",
    "ANALYZE_SYSTEM_TEMPLATE",
    "ANALYZE_USER_TEMPLATE",
]
