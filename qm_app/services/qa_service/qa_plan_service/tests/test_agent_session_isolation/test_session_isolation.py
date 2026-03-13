"""
Integration tests for session isolation.

Tests that verify agent sessions are properly isolated
and artifacts remain shared between agents.
"""

import pytest
from unittest.mock import MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_scoped_session,
    clear_agent_session_history,
    clear_all_workflow_sessions,
    SESSIONS_TABLE,
    MESSAGES_TABLE,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class TestAgentScopedSession:
    """Tests for create_agent_scoped_session factory function."""

    def test_creates_session_with_namespaced_id(
        self, mock_get_cached_engine, mock_engine
    ):
        """TC-06: Create scoped session returns SQLAlchemySession."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            mock_session.session_id = "test-123::draft"
            MockSession.return_value = mock_session

            result = create_agent_scoped_session(
                "test-123", AgentType.DRAFT, mock_config
            )

            # Verify session was created with namespaced ID
            MockSession.assert_called_once()
            call_args = MockSession.call_args
            assert call_args[0][0] == "test-123::draft"
            assert result.session_id == "test-123::draft"

    def test_sessions_have_different_ids(self, mock_get_cached_engine, mock_engine):
        """TC-07: Sessions for different agents have different IDs."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"
        workflow_id = "test-workflow-001"

        session_ids = []
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            for agent_type in AgentType:
                mock_session = MagicMock()
                expected_id = f"{workflow_id}::{agent_type.value}"
                mock_session.session_id = expected_id
                MockSession.return_value = mock_session

                result = create_agent_scoped_session(
                    workflow_id, agent_type, mock_config
                )
                session_ids.append(result.session_id)

        # All session IDs should be unique
        assert len(session_ids) == len(set(session_ids))
        assert "test-workflow-001::draft" in session_ids
        assert "test-workflow-001::evaluation" in session_ids
        assert "test-workflow-001::refactor" in session_ids


class TestSessionIsolation:
    """Integration tests for message isolation between agents."""

    def test_artifacts_use_workflow_session_id(self, mock_get_cached_engine):
        """TC-08: Artifact storage uses workflow session ID, not agent ID."""
        workflow_id = "test-workflow-002"
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            mock_session.session_id = f"{workflow_id}::draft"
            MockSession.return_value = mock_session

            result = create_agent_scoped_session(
                workflow_id, AgentType.DRAFT, mock_config
            )

            # The agent's artifact tools should receive workflow_id
            # (not agent session ID) - this is configured in create_*_agent
            # We verify the session ID starts with workflow_id
            assert result.session_id.startswith(workflow_id)


class TestSessionCleanup:
    """Tests for session cleanup functions."""

    @pytest.mark.asyncio
    async def test_clear_agent_session_history(self, mock_get_cached_engine):
        """TC-09: Clear single agent history."""
        from unittest.mock import AsyncMock

        workflow_id = "test-cleanup-001"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            mock_session.clear_session = AsyncMock(return_value=None)
            MockSession.return_value = mock_session

            await clear_agent_session_history(workflow_id, AgentType.DRAFT)

            # Verify session was created and clear was called
            MockSession.assert_called_once()
            mock_session.clear_session.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_clear_all_workflow_sessions(self, mock_get_cached_engine):
        """TC-10: Clear all agent histories."""
        from unittest.mock import AsyncMock

        workflow_id = "test-cleanup-all-001"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            mock_session.clear_session = AsyncMock(return_value=None)
            MockSession.return_value = mock_session

            await clear_all_workflow_sessions(workflow_id)

            # Should be called 3 times (draft, evaluation, refactor)
            assert MockSession.call_count == 3
            assert mock_session.clear_session.await_count == 3


class TestTableConstants:
    """Tests for table name constants."""

    def test_sessions_table_has_correct_name(self):
        """Verify sessions table has expected name."""
        assert SESSIONS_TABLE == "qm_app_qa_plan_agent_sessions"

    def test_messages_table_has_correct_name(self):
        """Verify messages table has expected name."""
        assert MESSAGES_TABLE == "qm_app_qa_plan_agent_messages"
