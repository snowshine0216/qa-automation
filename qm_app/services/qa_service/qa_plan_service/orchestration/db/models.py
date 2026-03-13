"""
SQLAlchemy ORM Models for Session Management.

Defines the custom conversation_states table schema.

Design Notes:
- Uses SQLAlchemy 2.0 declarative style
- JSONB for PostgreSQL native JSON storage (with fallback to JSON for SQLite in tests)
- Table name prefixed with 'qm_app_qa_plan_' for namespace isolation
"""

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    String,
    JSON,
)
from sqlalchemy.orm import DeclarativeBase

# Try to use PostgreSQL JSONB, fall back to JSON for SQLite testing
try:
    from sqlalchemy.dialects.postgresql import JSONB
    JsonColumn = JSONB
except ImportError:
    JsonColumn = JSON  # type: ignore


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


class ConversationStateRecord(Base):
    """
    SQLAlchemy model for qm_app_qa_plan_conversation_states table.

    Stores workflow state for each QA Plan conversation session.

    Attributes:
        id: Primary key
        session_id: Unique session identifier (matches SDK session)
        user_id: User who owns this conversation
        current_phase: Current workflow phase (validated by constraint)
        materials: JSONB list of material URLs
        focus_areas: JSONB list of focus areas
        auto_refinement_count: Internal LLM evaluation loop count
        human_refinement_count: Human-requested refinement count
        max_auto_refinements: Max allowed auto-refinements
        max_human_refinements: Max allowed human-refinements
        created_at: Session creation timestamp
        updated_at: Last update timestamp (auto-updated)
        expires_at: Session expiration timestamp (nullable)
    """
    __tablename__ = "qm_app_qa_plan_conversation_states"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(255), unique=True, nullable=False, index=True)
    user_id = Column(String(255), nullable=False, index=True)

    # Workflow phase
    current_phase = Column(
        String(50),
        nullable=False,
        default="collecting_materials",
    )

    # Materials and context (stored as JSONB in PostgreSQL, JSON in SQLite)
    materials = Column(JSON, default=list)
    focus_areas = Column(JSON, default=list)

    # Refinement tracking (separate auto vs human)
    auto_refinement_count = Column(Integer, default=0)  # Internal LLM evaluation loop
    human_refinement_count = Column(Integer, default=0)  # Human-requested refinements
    max_auto_refinements = Column(Integer, default=2)  # Max auto-refinements
    max_human_refinements = Column(Integer, default=3)  # Max human-requested refinements

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Constraints and indexes
    __table_args__ = (
        CheckConstraint(
            current_phase.in_([
                "collecting_materials",
                "collecting_focus",
                "generating",
                "evaluating",
                "awaiting_approval",
                "refining",
                "publishing",
                "done",
            ]),
            name="valid_phase_check",
        ),
        Index("idx_conversation_states_expires_at", "expires_at"),
    )

    def __repr__(self) -> str:
        return (
            f"<ConversationStateRecord("
            f"session_id={self.session_id!r}, "
            f"phase={self.current_phase!r}, "
            f"user_id={self.user_id!r})>"
        )
