"""
Conversation State Models for QA Plan Service.

Uses Pydantic for:
- Serialization to/from database JSONB
- Validation when state transitions occur
- Integration with OpenAI Agents SDK context

Design Notes:
- Pydantic models are used because they touch the OpenAI Agents SDK (per user rule)
- All state methods return new instances (functional style, no mutation)
- Phase transitions are validated via a state machine
"""

from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field


# Type alias for conversation phases
ConversationPhase = Literal[
    "collecting_materials",
    "collecting_focus",
    "generating",
    "evaluating",        # Internal LLM quality evaluation
    "awaiting_approval",
    "refining",
    "publishing",
    "done",
]


class ConversationState(BaseModel):
    """
    QA Plan conversation state.

    Tracks the current workflow phase and accumulated context.
    Stored in qm_app_qa_plan_conversation_states table.

    Attributes:
        session_id: Unique session identifier
        user_id: User who owns this conversation
        current_phase: Current workflow phase
        materials: URLs of materials collected from user
        focus_areas: User-specified focus areas (optional)
        auto_refinement_count: Number of internal auto-refinement iterations (from evaluating phase)
        human_refinement_count: Number of human-requested refinement iterations
        max_auto_refinements: Maximum allowed auto-refinement iterations before presenting to human
        max_human_refinements: Maximum allowed human-requested refinement iterations
        created_at: Session creation timestamp
        updated_at: Last update timestamp
        expires_at: Session expiration timestamp
    """
    session_id: str
    user_id: str
    current_phase: ConversationPhase = "collecting_materials"
    materials: list[str] = Field(default_factory=list)
    focus_areas: list[str] = Field(default_factory=list)
    auto_refinement_count: int = 0  # Internal LLM evaluation loop
    human_refinement_count: int = 0  # Human-requested changes
    max_auto_refinements: int = 2  # Max internal refinements before presenting to human
    max_human_refinements: int = 3  # Max human-requested refinements
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime | None = None

    model_config = {"frozen": False}  # Allow updates during workflow

    def is_expired(self) -> bool:
        """Check if session has expired."""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def can_auto_refine(self) -> bool:
        """Check if more auto-refinement iterations are allowed."""
        return self.auto_refinement_count < self.max_auto_refinements

    def can_human_refine(self) -> bool:
        """Check if more human-requested refinement iterations are allowed."""
        return self.human_refinement_count < self.max_human_refinements

    def increment_auto_refinement(self) -> "ConversationState":
        """Return new state with incremented auto-refinement count."""
        return self.model_copy(
            update={
                "auto_refinement_count": self.auto_refinement_count + 1,
                "updated_at": datetime.now(timezone.utc),
            }
        )

    def increment_human_refinement(self) -> "ConversationState":
        """Return new state with incremented human-refinement count."""
        return self.model_copy(
            update={
                "human_refinement_count": self.human_refinement_count + 1,
                "updated_at": datetime.now(timezone.utc),
            }
        )

    @property
    def total_refinement_count(self) -> int:
        """Total refinements (auto + human)."""
        return self.auto_refinement_count + self.human_refinement_count


# Valid phase transitions for state machine validation
# Flow: generating → evaluating → (auto-refine loop OR present to human)
#       awaiting_approval → refining → (re-evaluate OR present to human)
VALID_PHASE_TRANSITIONS: dict[ConversationPhase, frozenset[ConversationPhase]] = {
    "collecting_materials": frozenset({"collecting_focus", "generating"}),
    "collecting_focus": frozenset({"generating"}),
    "generating": frozenset({"evaluating"}),  # Always evaluate after generation
    "evaluating": frozenset({"refining", "awaiting_approval"}),  # Auto-refine if below threshold, else present to human
    "awaiting_approval": frozenset({"refining", "publishing", "done"}),
    "refining": frozenset({"evaluating", "awaiting_approval"}),  # Re-evaluate after refine, or skip to human if human-requested
    "publishing": frozenset({"done"}),
    "done": frozenset(),  # Terminal state
}


def validate_phase_transition(
    current: ConversationPhase,
    target: ConversationPhase,
) -> bool:
    """
    Validate if a phase transition is allowed.

    Args:
        current: Current conversation phase
        target: Target phase to transition to

    Returns:
        True if transition is valid, False otherwise
    """
    return target in VALID_PHASE_TRANSITIONS.get(current, frozenset())


def create_initial_state(
    session_id: str,
    user_id: str,
    max_auto_refinements: int = 2,
    max_human_refinements: int = 3,
    timeout_hours: int = 24,
) -> ConversationState:
    """
    Create a new conversation state with initial values.

    Args:
        session_id: Unique session identifier
        user_id: User who owns this conversation
        max_auto_refinements: Maximum auto-refinement iterations (internal LLM loop)
        max_human_refinements: Maximum human-requested refinement iterations
        timeout_hours: Hours until session expires

    Returns:
        New ConversationState with defaults
    """
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=timeout_hours) if timeout_hours > 0 else None

    return ConversationState(
        session_id=session_id,
        user_id=user_id,
        current_phase="collecting_materials",
        materials=[],
        focus_areas=[],
        auto_refinement_count=0,
        human_refinement_count=0,
        max_auto_refinements=max_auto_refinements,
        max_human_refinements=max_human_refinements,
        created_at=now,
        updated_at=now,
        expires_at=expires_at,
    )
