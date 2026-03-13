"""
Orchestration Layer

Manages workflow orchestration, state management, and session handling:
- QAPlanOrchestrator: Main orchestrator for intent routing
- ContentGatheringOrchestrator: Parallel context gathering
- Session Manager: SQLAlchemy session management (functional API)
- ConversationStateService: Workflow state persistence
- Factory functions: Dependency injection utilities
"""

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_session,
    managed_agent_session,
    clear_session_history,
    SESSIONS_TABLE,
    MESSAGES_TABLE,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.conversation_state_service import (
    ConversationStateService,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.factory import (
    create_session_manager,
    get_shared_engine,
    dispose_shared_engine,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
    OrchestratorState,
    PhaseResult,
    WorkflowContext,
)


__all__ = [
    # Session Manager (functional API)
    "create_agent_session",
    "managed_agent_session",
    "clear_session_history",
    "SESSIONS_TABLE",
    "MESSAGES_TABLE",
    # Conversation State Service
    "ConversationStateService",
    # Factory Functions
    "create_session_manager",
    "get_shared_engine",
    "dispose_shared_engine",
    # Types
    "OrchestratorPhase",
    "OrchestratorState",
    "PhaseResult",
    "WorkflowContext",
]
