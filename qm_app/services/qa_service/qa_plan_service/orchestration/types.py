"""
Orchestrator Types and State Models.

Dataclasses for internal orchestration state (not LLM-facing).
Following code style: Pydantic for LLM/API, dataclass for internal config.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
               docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
Stage: 2.1 - Input Guardrails & Orchestration Shell
Stage: 4.3 - Full Workflow Integration
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional


# =============================================================================
# OrchestratorPhase (Enum)
# =============================================================================


class OrchestratorPhase(Enum):
    """
    Current phase in the QA Plan orchestration pipeline.

    Represents the state machine for the orchestrator workflow:
    GUARDRAIL -> DRAFT -> EVALUATE -> REFINE -> PUBLISH -> COMPLETED
                      |-> REJECTED (if guardrail fails)
    """

    GUARDRAIL = auto()  # Validating input with guardrails
    DRAFT = auto()  # Generating initial QA plan draft
    EVALUATE = auto()  # Critiquing the plan with eval agent
    REFINE = auto()  # Applying feedback from evaluation
    PUBLISH = auto()  # Publishing to Confluence
    COMPLETED = auto()  # Pipeline finished successfully
    REJECTED = auto()  # Guardrail rejected the request
    HUMAN_REVIEW = auto()  # Ready for human review before publish


# =============================================================================
# AgentType (String Enum for Session Namespacing)
# =============================================================================


class AgentType(str, Enum):
    """
    Agent types in the QA Plan workflow.

    Used for session namespacing to isolate conversation history
    between different agents in the same workflow.

    String enum for easy serialization and session ID construction.
    Session ID pattern: {workflow_session_id}::{agent_type}

    Example:
        >>> AgentType.DRAFT.value
        'draft'
        >>> f"qa-plan-123::{AgentType.DRAFT}"
        'qa-plan-123::draft'
    """

    DRAFT = "draft"
    EVALUATION = "evaluation"
    REFACTOR = "refactor"

    def __str__(self) -> str:
        """Return the string value for session ID construction."""
        return self.value


# =============================================================================
# OrchestratorState (Immutable Dataclass)
# =============================================================================


@dataclass(frozen=True)
class OrchestratorState:
    """
    Immutable state snapshot for the orchestrator.

    Uses dataclass (not Pydantic) because it's internal configuration,
    not exposed to LLM or external APIs. Frozen for immutability -
    state transitions create new instances using functional update methods.

    Attributes:
        session_id: Unique session identifier
        phase: Current phase in the pipeline
        started_at: Timestamp when session started
        draft_artifact_path: Path to draft artifact (if generated)
        eval_artifact_path: Path to evaluation artifact (if generated)
        refine_artifact_path: Path to refined plan artifact (if generated)
        error_message: Error message (if pipeline failed)
    """

    session_id: str
    phase: OrchestratorPhase
    started_at: datetime = field(default_factory=datetime.utcnow)
    draft_artifact_path: Optional[str] = None
    eval_artifact_path: Optional[str] = None
    refine_artifact_path: Optional[str] = None
    error_message: Optional[str] = None

    def with_phase(self, new_phase: OrchestratorPhase) -> "OrchestratorState":
        """
        Create new state with updated phase (functional update).

        Args:
            new_phase: The new phase to transition to

        Returns:
            New OrchestratorState with updated phase, other fields preserved
        """
        return OrchestratorState(
            session_id=self.session_id,
            phase=new_phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=self.refine_artifact_path,
            error_message=self.error_message,
        )

    def with_draft(self, artifact_path: str) -> "OrchestratorState":
        """
        Create new state with draft artifact path set.

        Args:
            artifact_path: Path to the generated draft artifact

        Returns:
            New OrchestratorState with draft path set
        """
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=self.refine_artifact_path,
            error_message=self.error_message,
        )

    def with_eval(self, artifact_path: str) -> "OrchestratorState":
        """
        Create new state with evaluation artifact path set.

        Args:
            artifact_path: Path to the generated evaluation artifact

        Returns:
            New OrchestratorState with eval path set
        """
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=artifact_path,
            refine_artifact_path=self.refine_artifact_path,
            error_message=self.error_message,
        )

    def with_refine(self, artifact_path: str) -> "OrchestratorState":
        """
        Create new state with refined plan artifact path set.

        Args:
            artifact_path: Path to the refined QA plan artifact

        Returns:
            New OrchestratorState with refine path set
        """
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=artifact_path,
            error_message=self.error_message,
        )

    def with_error(self, message: str) -> "OrchestratorState":
        """
        Create new state with error message.

        Automatically sets phase to REJECTED.

        Args:
            message: Error message describing the failure

        Returns:
            New OrchestratorState with error and REJECTED phase
        """
        return OrchestratorState(
            session_id=self.session_id,
            phase=OrchestratorPhase.REJECTED,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=self.refine_artifact_path,
            error_message=message,
        )


# =============================================================================
# PhaseResult (Internal Result Type)
# =============================================================================


@dataclass(frozen=True)
class PhaseResult:
    """
    Result from a single workflow phase.

    Internal type for passing data between phases.
    Not exposed to external API.

    Attributes:
        phase: Which phase produced this result
        content: Text content generated by the phase
        artifact_path: Path where artifact was saved
        success: Whether the phase succeeded
        error_message: Error message if phase failed
    """

    phase: OrchestratorPhase
    content: Optional[str] = None
    artifact_path: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None


# =============================================================================
# WorkflowContext (Shared Context)
# =============================================================================


@dataclass
class WorkflowContext:
    """
    Shared context for workflow execution.

    Encapsulates all resources needed by workflow phases.
    This is a mutable container to allow result accumulation
    as the workflow progresses through phases.

    UPDATED (Stage 8): db_session is now Optional since each agent
    creates its own isolated session via create_agent_scoped_session().

    Attributes:
        session_id: Unique workflow session identifier (used for artifacts)
        mcp_servers: List of MCP servers for external context
        db_session: Optional shared session (deprecated for multi-agent)
        storage_service: Service for artifact persistence
        guardrail: Input guardrail for validation
        draft_content: Accumulated draft content
        evaluation_content: Accumulated evaluation content
        refined_content: Accumulated refined plan content
    """

    session_id: str
    mcp_servers: list  # List[MCPServerStdio] - avoid import cycle
    db_session: Optional[object] = None  # Now optional - agents create their own
    storage_service: object = None  # ArtifactStorageService - avoid import cycle
    guardrail: object = None  # InputGuardrail - avoid import cycle

    # Results accumulator (mutable for phase updates)
    draft_content: Optional[str] = None
    evaluation_content: Optional[str] = None
    refined_content: Optional[str] = None


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "AgentType",
    "OrchestratorPhase",
    "OrchestratorState",
    "PhaseResult",
    "WorkflowContext",
]
