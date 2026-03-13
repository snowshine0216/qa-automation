"""
Conversation State Service.

Manages workflow state persistence for QA Plan conversations.

Design Notes:
- All methods take AsyncSession for transaction control
- Uses pure helper functions for model conversion (functional style)
- State transitions are validated via VALID_PHASE_TRANSITIONS
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update, delete, or_
from sqlalchemy.ext.asyncio import AsyncSession

from qm_app.services.qa_service.qa_plan_service.models.conversation_state import (
    ConversationPhase,
    ConversationState,
    create_initial_state,
    validate_phase_transition,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.db.models import (
    ConversationStateRecord,
)


# --- Pure Helper Functions ---

def _record_to_state(record: ConversationStateRecord) -> ConversationState:
    """Convert ORM record to Pydantic model. Pure function."""
    return ConversationState(
        session_id=record.session_id,
        user_id=record.user_id,
        current_phase=record.current_phase,
        materials=record.materials or [],
        focus_areas=record.focus_areas or [],
        auto_refinement_count=record.auto_refinement_count,
        human_refinement_count=record.human_refinement_count,
        max_auto_refinements=record.max_auto_refinements,
        max_human_refinements=record.max_human_refinements,
        created_at=record.created_at,
        updated_at=record.updated_at,
        expires_at=record.expires_at,
    )


def _state_to_record_dict(state: ConversationState) -> dict:
    """
    Convert Pydantic model to dict for ORM. Pure function.

    Uses Pydantic V2's model_dump() for serialization compatibility.
    """
    return state.model_dump()


def calculate_expiry_time(timeout_hours: int) -> datetime:
    """Calculate session expiry timestamp. Pure function."""
    return datetime.now(timezone.utc) + timedelta(hours=timeout_hours)


class ConversationStateService:
    """
    Manages conversation state persistence.

    Handles CRUD operations for qm_app_qa_plan_conversation_states table.
    Each method takes an AsyncSession for transaction control.

    Usage:
        service = ConversationStateService()

        async with async_session_maker() as db:
            state = await service.create_state(
                db=db,
                session_id="qa-plan-abc123",
                user_id="user-456",
            )
            await db.commit()
    """

    async def create_state(
        self,
        db: AsyncSession,
        session_id: str,
        user_id: str,
        max_auto_refinements: int = 2,
        max_human_refinements: int = 3,
        timeout_hours: int = 24,
    ) -> ConversationState:
        """
        Create a new conversation state.

        Args:
            db: Async database session
            session_id: SDK session identifier
            user_id: User identifier
            max_auto_refinements: Max auto-refinement iterations (internal LLM loop)
            max_human_refinements: Max human-requested refinement iterations
            timeout_hours: Session timeout in hours

        Returns:
            Created ConversationState
        """
        state = create_initial_state(
            session_id=session_id,
            user_id=user_id,
            max_auto_refinements=max_auto_refinements,
            max_human_refinements=max_human_refinements,
            timeout_hours=timeout_hours,
        )

        record = ConversationStateRecord(**_state_to_record_dict(state))
        db.add(record)
        await db.flush()

        return state

    async def load_state(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> ConversationState | None:
        """
        Load conversation state by session ID.

        Args:
            db: Async database session
            session_id: Session to load

        Returns:
            ConversationState if found, None otherwise
        """
        stmt = select(ConversationStateRecord).where(
            ConversationStateRecord.session_id == session_id
        )
        result = await db.execute(stmt)
        record = result.scalar_one_or_none()

        if record is None:
            return None

        return _record_to_state(record)

    async def save_state(
        self,
        db: AsyncSession,
        state: ConversationState,
    ) -> ConversationState:
        """
        Save/update conversation state.

        Args:
            db: Async database session
            state: State to save

        Returns:
            Updated ConversationState with new updated_at
        """
        updated_state = state.model_copy(
            update={"updated_at": datetime.now(timezone.utc)}
        )

        stmt = (
            update(ConversationStateRecord)
            .where(ConversationStateRecord.session_id == state.session_id)
            .values(**_state_to_record_dict(updated_state))
        )

        result = await db.execute(stmt)

        if result.rowcount == 0:
            # Record doesn't exist, create it
            record = ConversationStateRecord(**_state_to_record_dict(updated_state))
            db.add(record)
            await db.flush()

        return updated_state

    async def update_phase(
        self,
        db: AsyncSession,
        session_id: str,
        new_phase: ConversationPhase,
    ) -> ConversationState:
        """
        Update conversation phase with validation.

        Args:
            db: Async database session
            session_id: Session to update
            new_phase: Target phase

        Returns:
            Updated ConversationState

        Raises:
            ValueError: If transition is invalid or session not found
        """
        current_state = await self.load_state(db, session_id)

        if current_state is None:
            raise ValueError(f"Session not found: {session_id}")

        if not validate_phase_transition(current_state.current_phase, new_phase):
            raise ValueError(
                f"Invalid phase transition: {current_state.current_phase} -> {new_phase}"
            )

        updated_state = current_state.model_copy(
            update={
                "current_phase": new_phase,
                "updated_at": datetime.now(timezone.utc),
            }
        )

        return await self.save_state(db, updated_state)

    async def add_materials(
        self,
        db: AsyncSession,
        session_id: str,
        materials: list[str],
    ) -> ConversationState:
        """
        Add materials to session state.

        Args:
            db: Async database session
            session_id: Session to update
            materials: Material URLs to add

        Returns:
            Updated ConversationState

        Raises:
            ValueError: If session not found
        """
        current_state = await self.load_state(db, session_id)

        if current_state is None:
            raise ValueError(f"Session not found: {session_id}")

        # Merge materials (avoid duplicates)
        existing_set = set(current_state.materials)
        new_materials = [m for m in materials if m not in existing_set]
        combined = current_state.materials + new_materials

        updated_state = current_state.model_copy(
            update={
                "materials": combined,
                "updated_at": datetime.now(timezone.utc),
            }
        )

        return await self.save_state(db, updated_state)

    async def increment_auto_refinement(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> ConversationState:
        """
        Increment auto-refinement count for session (internal LLM evaluation loop).

        Args:
            db: Async database session
            session_id: Session to update

        Returns:
            Updated ConversationState

        Raises:
            ValueError: If session not found or max auto-refinements reached
        """
        current_state = await self.load_state(db, session_id)

        if current_state is None:
            raise ValueError(f"Session not found: {session_id}")

        if not current_state.can_auto_refine():
            raise ValueError(
                f"Max auto-refinements reached ({current_state.max_auto_refinements})"
            )

        return await self.save_state(db, current_state.increment_auto_refinement())

    async def increment_human_refinement(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> ConversationState:
        """
        Increment human-refinement count for session (human-requested changes).

        Args:
            db: Async database session
            session_id: Session to update

        Returns:
            Updated ConversationState

        Raises:
            ValueError: If session not found or max human-refinements reached
        """
        current_state = await self.load_state(db, session_id)

        if current_state is None:
            raise ValueError(f"Session not found: {session_id}")

        if not current_state.can_human_refine():
            raise ValueError(
                f"Max human-refinements reached ({current_state.max_human_refinements})"
            )

        return await self.save_state(db, current_state.increment_human_refinement())

    async def list_user_sessions(
        self,
        db: AsyncSession,
        user_id: str,
        include_expired: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ConversationState]:
        """
        List sessions for a user with pagination.

        Args:
            db: Async database session
            user_id: User to list sessions for
            include_expired: Include expired sessions
            limit: Maximum number of sessions to return (default: 50)
            offset: Number of sessions to skip for pagination (default: 0)

        Returns:
            List of ConversationState for user (paginated)
        """
        stmt = select(ConversationStateRecord).where(
            ConversationStateRecord.user_id == user_id
        )

        if not include_expired:
            stmt = stmt.where(or_(
                ConversationStateRecord.expires_at.is_(None),
                ConversationStateRecord.expires_at > datetime.now(timezone.utc),
            ))

        stmt = (
            stmt.order_by(ConversationStateRecord.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await db.execute(stmt)
        records = result.scalars().all()

        return [_record_to_state(r) for r in records]

    async def delete_expired_sessions(
        self,
        db: AsyncSession,
    ) -> int:
        """
        Delete all expired sessions.

        Args:
            db: Async database session

        Returns:
            Number of sessions deleted
        """
        stmt = delete(ConversationStateRecord).where(
            ConversationStateRecord.expires_at < datetime.now(timezone.utc)
        )

        result = await db.execute(stmt)
        return result.rowcount
