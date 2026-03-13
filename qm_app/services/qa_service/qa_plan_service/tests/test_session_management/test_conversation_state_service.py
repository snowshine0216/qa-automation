"""
Integration tests for ConversationStateService.

Tests database operations with in-memory SQLite.
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta, timezone

from qm_app.services.qa_service.qa_plan_service.orchestration.conversation_state_service import (
    ConversationStateService,
)


class TestConversationStateService:
    """Integration tests for ConversationStateService."""

    @pytest_asyncio.fixture
    async def service(self):
        """Create ConversationStateService instance."""
        return ConversationStateService()

    @pytest.mark.asyncio
    async def test_create_and_load_state(self, db_session, service):
        """TC-04: Save state, then load - should match."""
        # Create
        created = await service.create_state(
            db=db_session,
            session_id="test-session-001",
            user_id="user-123",
            max_auto_refinements=3,
            max_human_refinements=5,
            timeout_hours=48,
        )
        await db_session.commit()

        # Load
        loaded = await service.load_state(db_session, "test-session-001")

        assert loaded is not None
        assert loaded.session_id == created.session_id
        assert loaded.user_id == created.user_id
        assert loaded.max_auto_refinements == 3
        assert loaded.max_human_refinements == 5
        assert loaded.current_phase == "collecting_materials"

    @pytest.mark.asyncio
    async def test_load_nonexistent_returns_none(self, db_session, service):
        """TC-11: Load nonexistent session returns None."""
        result = await service.load_state(db_session, "nonexistent-session")

        assert result is None

    @pytest.mark.asyncio
    async def test_update_phase_valid(self, db_session, service):
        """TC-05: Valid phase transition succeeds."""
        # Setup
        await service.create_state(
            db=db_session,
            session_id="test-phase",
            user_id="user-123",
        )
        await db_session.commit()

        # Update phase: collecting_materials -> generating
        updated = await service.update_phase(
            db=db_session,
            session_id="test-phase",
            new_phase="generating",
        )
        await db_session.commit()

        assert updated.current_phase == "generating"

        # Update phase: generating -> evaluating
        updated = await service.update_phase(
            db=db_session,
            session_id="test-phase",
            new_phase="evaluating",
        )
        await db_session.commit()

        assert updated.current_phase == "evaluating"

    @pytest.mark.asyncio
    async def test_update_phase_invalid_transition(self, db_session, service):
        """TC-12: Invalid phase transition raises ValueError."""
        # Setup - create state and move to 'done'
        await service.create_state(
            db=db_session,
            session_id="test-invalid",
            user_id="user-123",
        )

        # Move through valid transitions to 'done'
        await service.update_phase(db_session, "test-invalid", "generating")
        await service.update_phase(db_session, "test-invalid", "evaluating")
        await service.update_phase(db_session, "test-invalid", "awaiting_approval")
        await service.update_phase(db_session, "test-invalid", "done")
        await db_session.commit()

        # Try invalid transition
        with pytest.raises(ValueError, match="Invalid phase transition"):
            await service.update_phase(
                db_session,
                "test-invalid",
                "collecting_materials",
            )

    @pytest.mark.asyncio
    async def test_update_phase_session_not_found(self, db_session, service):
        """TC-14: Update phase for missing session raises ValueError."""
        with pytest.raises(ValueError, match="Session not found"):
            await service.update_phase(
                db_session,
                "nonexistent-session",
                "generating",
            )

    @pytest.mark.asyncio
    async def test_add_materials_no_duplicates(self, db_session, service):
        """TC-06: Adding same material twice keeps one copy."""
        await service.create_state(
            db=db_session,
            session_id="test-materials",
            user_id="user-123",
        )
        await db_session.commit()

        # Add materials
        await service.add_materials(
            db_session,
            "test-materials",
            ["https://example.com/doc1"],
        )

        # Add same material again plus a new one
        updated = await service.add_materials(
            db_session,
            "test-materials",
            ["https://example.com/doc1", "https://example.com/doc2"],
        )
        await db_session.commit()

        assert len(updated.materials) == 2
        assert "https://example.com/doc1" in updated.materials
        assert "https://example.com/doc2" in updated.materials

    @pytest.mark.asyncio
    async def test_add_materials_session_not_found(self, db_session, service):
        """TC-15: Add materials to missing session raises ValueError."""
        with pytest.raises(ValueError, match="Session not found"):
            await service.add_materials(
                db_session,
                "nonexistent-session",
                ["https://example.com/doc1"],
            )

    @pytest.mark.asyncio
    async def test_increment_auto_refinement(self, db_session, service):
        """TC-07a: Increment auto-refinement count."""
        await service.create_state(
            db=db_session,
            session_id="test-auto-refine",
            user_id="user-123",
            max_auto_refinements=2,
        )
        await db_session.commit()

        # Increment
        updated = await service.increment_auto_refinement(db_session, "test-auto-refine")
        await db_session.commit()

        assert updated.auto_refinement_count == 1

        # Can increment again
        updated2 = await service.increment_auto_refinement(db_session, "test-auto-refine")
        assert updated2.auto_refinement_count == 2

    @pytest.mark.asyncio
    async def test_increment_human_refinement(self, db_session, service):
        """TC-07b: Increment human-refinement count."""
        await service.create_state(
            db=db_session,
            session_id="test-human-refine",
            user_id="user-123",
            max_human_refinements=3,
        )
        await db_session.commit()

        # Increment
        updated = await service.increment_human_refinement(db_session, "test-human-refine")
        await db_session.commit()

        assert updated.human_refinement_count == 1

        # Can increment again
        updated2 = await service.increment_human_refinement(db_session, "test-human-refine")
        assert updated2.human_refinement_count == 2

    @pytest.mark.asyncio
    async def test_increment_auto_refinement_past_max_raises_error(self, db_session, service):
        """TC-13a: Cannot increment past max auto-refinements."""
        await service.create_state(
            db=db_session,
            session_id="test-max-auto-refine",
            user_id="user-123",
            max_auto_refinements=1,
        )
        await db_session.commit()

        # First increment succeeds
        await service.increment_auto_refinement(db_session, "test-max-auto-refine")

        # Second increment fails
        with pytest.raises(ValueError, match="Max auto-refinements reached"):
            await service.increment_auto_refinement(db_session, "test-max-auto-refine")

    @pytest.mark.asyncio
    async def test_increment_human_refinement_past_max_raises_error(self, db_session, service):
        """TC-13b: Cannot increment past max human-refinements."""
        await service.create_state(
            db=db_session,
            session_id="test-max-human-refine",
            user_id="user-123",
            max_human_refinements=1,
        )
        await db_session.commit()

        # First increment succeeds
        await service.increment_human_refinement(db_session, "test-max-human-refine")

        # Second increment fails
        with pytest.raises(ValueError, match="Max human-refinements reached"):
            await service.increment_human_refinement(db_session, "test-max-human-refine")

    @pytest.mark.asyncio
    async def test_list_user_sessions(self, db_session, service):
        """TC-08: List sessions for user with default pagination."""
        # Create multiple sessions for same user
        await service.create_state(db_session, "session-1", "user-A")
        await service.create_state(db_session, "session-2", "user-A")
        await service.create_state(db_session, "session-3", "user-B")  # Different user
        await db_session.commit()

        # List for user A (default limit=50, offset=0)
        sessions = await service.list_user_sessions(db_session, "user-A")

        assert len(sessions) == 2
        session_ids = {s.session_id for s in sessions}
        assert session_ids == {"session-1", "session-2"}

    @pytest.mark.asyncio
    async def test_list_user_sessions_with_pagination(self, db_session, service):
        """TC-33: Verify pagination limit and offset work correctly."""
        # Create 5 sessions for the user
        for i in range(5):
            await service.create_state(db_session, f"session-{i}", "user-A")
        await db_session.commit()

        # Get first 2
        page1 = await service.list_user_sessions(
            db_session, "user-A", limit=2, offset=0
        )
        assert len(page1) == 2

        # Get next 2
        page2 = await service.list_user_sessions(
            db_session, "user-A", limit=2, offset=2
        )
        assert len(page2) == 2

        # Ensure no overlap between pages
        page1_ids = {s.session_id for s in page1}
        page2_ids = {s.session_id for s in page2}
        assert page1_ids.isdisjoint(page2_ids)

        # Get last page (should have 1 remaining)
        page3 = await service.list_user_sessions(
            db_session, "user-A", limit=2, offset=4
        )
        assert len(page3) == 1

    @pytest.mark.asyncio
    async def test_list_user_sessions_excludes_expired(self, db_session, service):
        """List sessions excludes expired by default."""
        # Create session with expiry in the past
        await service.create_state(
            db_session,
            "expired-session",
            "user-A",
            timeout_hours=0,  # No expiry initially
        )
        await db_session.commit()

        # Manually set to expired
        state = await service.load_state(db_session, "expired-session")
        expired_state = state.model_copy(
            update={"expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        )
        await service.save_state(db_session, expired_state)

        # Create non-expired session
        await service.create_state(db_session, "active-session", "user-A")
        await db_session.commit()

        # List excludes expired by default
        sessions = await service.list_user_sessions(db_session, "user-A")

        assert len(sessions) == 1
        assert sessions[0].session_id == "active-session"

    @pytest.mark.asyncio
    async def test_list_user_sessions_includes_expired_when_requested(self, db_session, service):
        """List sessions includes expired when include_expired=True."""
        # Create session and manually expire it
        await service.create_state(db_session, "expired-session", "user-A")
        await db_session.commit()

        state = await service.load_state(db_session, "expired-session")
        expired_state = state.model_copy(
            update={"expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        )
        await service.save_state(db_session, expired_state)
        await db_session.commit()

        # List with include_expired=True
        sessions = await service.list_user_sessions(
            db_session,
            "user-A",
            include_expired=True,
        )

        assert len(sessions) == 1
        assert sessions[0].session_id == "expired-session"

    @pytest.mark.asyncio
    async def test_delete_expired_sessions(self, db_session, service):
        """TC-27: Delete expired sessions only removes expired."""
        # Create expired session
        await service.create_state(db_session, "expired-session", "user-A")
        state = await service.load_state(db_session, "expired-session")
        expired_state = state.model_copy(
            update={"expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        )
        await service.save_state(db_session, expired_state)

        # Create non-expired session
        await service.create_state(db_session, "active-session", "user-A")
        await db_session.commit()

        # Delete expired
        deleted_count = await service.delete_expired_sessions(db_session)
        await db_session.commit()

        assert deleted_count == 1

        # Verify only active session remains
        active = await service.load_state(db_session, "active-session")
        expired = await service.load_state(db_session, "expired-session")

        assert active is not None
        assert expired is None

    @pytest.mark.asyncio
    async def test_save_state_creates_if_not_exists(self, db_session, service):
        """Save state creates record if it doesn't exist."""
        from qm_app.services.qa_service.qa_plan_service.models.conversation_state import (
            create_initial_state,
        )

        # Create state in memory (not in DB)
        state = create_initial_state(
            session_id="new-session",
            user_id="user-123",
        )

        # Save should create the record
        saved = await service.save_state(db_session, state)
        await db_session.commit()

        # Should be loadable
        loaded = await service.load_state(db_session, "new-session")

        assert loaded is not None
        assert loaded.session_id == "new-session"

    @pytest.mark.asyncio
    async def test_empty_materials_list(self, db_session, service):
        """TC-22: Save state with empty materials."""
        await service.create_state(
            db=db_session,
            session_id="test-empty",
            user_id="user-123",
        )
        await db_session.commit()

        loaded = await service.load_state(db_session, "test-empty")

        assert loaded is not None
        assert loaded.materials == []
        assert loaded.focus_areas == []

    @pytest.mark.asyncio
    async def test_unicode_user_id(self, db_session, service):
        """TC-23: Create session with unicode user ID."""
        await service.create_state(
            db=db_session,
            session_id="unicode-session",
            user_id="用户-123",  # Chinese characters
        )
        await db_session.commit()

        loaded = await service.load_state(db_session, "unicode-session")

        assert loaded is not None
        assert loaded.user_id == "用户-123"

    @pytest.mark.asyncio
    async def test_very_long_material_urls(self, db_session, service):
        """TC-24: Add very long URLs."""
        long_url = "https://example.com/" + "a" * 1000

        await service.create_state(
            db=db_session,
            session_id="long-url-session",
            user_id="user-123",
        )
        await service.add_materials(
            db_session,
            "long-url-session",
            [long_url],
        )
        await db_session.commit()

        loaded = await service.load_state(db_session, "long-url-session")

        assert loaded is not None
        assert len(loaded.materials) == 1
        assert loaded.materials[0] == long_url
