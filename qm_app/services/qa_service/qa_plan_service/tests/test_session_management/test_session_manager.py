"""
Unit tests for SessionManager.

Tests session lifecycle management with mock engine.
"""

import pytest
import pytest_asyncio
from unittest.mock import MagicMock, AsyncMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    SessionManager,
    generate_session_id,
    SESSIONS_TABLE,
    MESSAGES_TABLE,
)


class TestGenerateSessionId:
    """Tests for session ID generation."""

    def test_generate_session_id_has_prefix(self):
        """TC-01: Generated session ID has expected prefix."""
        session_id = generate_session_id()

        assert session_id.startswith("qa-plan-")

    def test_generate_session_id_is_unique(self):
        """Generated session IDs are unique."""
        ids = [generate_session_id() for _ in range(100)]

        assert len(set(ids)) == 100

    def test_generate_session_id_length(self):
        """Session ID has expected length."""
        session_id = generate_session_id()

        # qa-plan- (8) + 12 hex chars = 20
        assert len(session_id) == 20


class TestSessionManager:
    """Tests for SessionManager class."""

    @pytest_asyncio.fixture
    async def session_manager(self, mock_session_config, async_engine):
        """Create SessionManager with test engine."""
        return SessionManager(mock_session_config, async_engine)

    @pytest.mark.asyncio
    async def test_create_session_returns_sqlalchemy_session(
        self, session_manager
    ):
        """TC-01: Create session returns SQLAlchemySession."""
        session = await session_manager.create_session("test-user")

        # Should have a session with qa-plan prefix
        assert hasattr(session, "session_id")
        assert session.session_id.startswith("qa-plan-")

    @pytest.mark.asyncio
    async def test_create_session_increments_active_count(
        self, session_manager
    ):
        """Creating sessions increases active count."""
        assert session_manager.get_active_session_count() == 0

        await session_manager.create_session("user-1")
        assert session_manager.get_active_session_count() == 1

        await session_manager.create_session("user-2")
        assert session_manager.get_active_session_count() == 2

    @pytest.mark.asyncio
    async def test_load_session_returns_cached_if_active(
        self, session_manager
    ):
        """TC-02: Load session returns same instance if already active."""
        created = await session_manager.create_session("test-user")
        session_id = created.session_id

        loaded = await session_manager.load_session(session_id, "test-user")

        # Should be the same object (cached)
        assert loaded is created

    @pytest.mark.asyncio
    async def test_load_session_creates_new_if_not_active(
        self, session_manager
    ):
        """Load session creates new instance if not in cache."""
        # Simulate loading a session that's not in active cache
        session = await session_manager.load_session(
            "qa-plan-externalsession",
            "test-user",
        )

        assert session.session_id == "qa-plan-externalsession"
        assert session_manager.get_active_session_count() == 1

    @pytest.mark.asyncio
    async def test_close_session_removes_from_active(
        self, session_manager
    ):
        """Closing session removes it from active tracking."""
        session = await session_manager.create_session("test-user")
        session_id = session.session_id

        assert session_manager.get_active_session_count() == 1

        result = await session_manager.close_session(session_id)

        assert result is True
        assert session_manager.get_active_session_count() == 0

    @pytest.mark.asyncio
    async def test_close_nonexistent_session_returns_false(
        self, session_manager
    ):
        """Closing nonexistent session returns False."""
        result = await session_manager.close_session("nonexistent-session")

        assert result is False

    def test_engine_property_returns_shared_engine(
        self, session_manager, async_engine
    ):
        """Engine property returns the shared engine."""
        assert session_manager.engine is async_engine

    def test_max_history_messages_from_config(self, session_manager):
        """Max history messages comes from config."""
        assert session_manager.max_history_messages == 50

    @pytest.mark.asyncio
    async def test_get_session_id_extracts_id(self, session_manager):
        """Get session ID extracts ID from SQLAlchemySession."""
        session = await session_manager.create_session("test-user")

        extracted_id = session_manager.get_session_id(session)

        assert extracted_id == session.session_id


class TestTableNames:
    """Tests for custom table name constants."""

    def test_sessions_table_has_prefix(self):
        """Sessions table has proper namespace prefix."""
        assert SESSIONS_TABLE == "qm_app_qa_plan_agent_sessions"

    def test_messages_table_has_prefix(self):
        """Messages table has proper namespace prefix."""
        assert MESSAGES_TABLE == "qm_app_qa_plan_agent_messages"
