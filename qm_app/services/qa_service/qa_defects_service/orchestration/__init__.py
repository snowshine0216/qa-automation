"""
QA Defects Orchestration Layer

This module implements ORCHESTRATION VIA CODE (not LLM-driven orchestration).
Python controls all flow logic, calling agents wrapped as tools.

Reference: https://openai.github.io/openai-agents-python/multi_agent/
Pattern: "Orchestrating via code"

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md
"""

from qm_app.services.qa_service.qa_defects_service.orchestration.models import (
    OrchestratorResult,
    PhaseContext,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.orchestrator import (
    process_user_request,
)

__all__ = [
    "OrchestratorResult",
    "PhaseContext",
    "process_user_request",
]
