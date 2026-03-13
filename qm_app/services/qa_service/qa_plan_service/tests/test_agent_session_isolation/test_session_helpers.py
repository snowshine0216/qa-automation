"""
Unit tests for private session helper functions.

These tests verify the _get_session_dependencies and _create_session_from_id
helper functions that eliminate code duplication.
"""

import pytest
from dataclasses import FrozenInstanceError
from unittest.mock import MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    _get_session_dependencies,
    _create_session_from_id,
    SessionDependencies,
)


class TestGetSessionDependencies:
    """Tests for _get_session_dependencies helper function."""

    def test_with_provided_config(self, mock_get_cached_engine, mock_engine):
        """TC-14: Uses provided config, no service call."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.get_config_service"
        ) as mock_get_config:
            deps = _get_session_dependencies(mock_config)

            # Config service should NOT be called when config is provided
            mock_get_config.assert_not_called()

            # Verify dependencies
            assert deps.config is mock_config
            assert deps.engine is mock_engine
            assert deps.database_url == "sqlite+aiosqlite:///:memory:"

    def test_dependencies_are_returned(self, mock_get_cached_engine, mock_engine):
        """Verify dependencies are properly bundled."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = "postgresql+asyncpg://test"

        deps = _get_session_dependencies(mock_config)

        assert isinstance(deps, SessionDependencies)
        assert deps.config is mock_config
        assert deps.engine is mock_engine
        assert deps.database_url == "postgresql+asyncpg://test"


class TestSessionDependencies:
    """Tests for SessionDependencies frozen dataclass."""

    def test_is_immutable(self):
        """TC-16: SessionDependencies cannot be modified after creation."""
        mock_config = MagicMock()
        mock_engine = MagicMock()

        deps = SessionDependencies(
            config=mock_config,
            engine=mock_engine,
            database_url="sqlite:///:memory:",
        )

        # Attempting to modify should raise FrozenInstanceError
        with pytest.raises(FrozenInstanceError):
            deps.config = MagicMock()  # type: ignore

        with pytest.raises(FrozenInstanceError):
            deps.engine = MagicMock()  # type: ignore

        with pytest.raises(FrozenInstanceError):
            deps.database_url = "new_url"  # type: ignore

    def test_equality(self):
        """SessionDependencies with same values are equal."""
        mock_config = MagicMock()
        mock_engine = MagicMock()
        url = "sqlite:///:memory:"

        deps1 = SessionDependencies(config=mock_config, engine=mock_engine, database_url=url)
        deps2 = SessionDependencies(config=mock_config, engine=mock_engine, database_url=url)

        assert deps1 == deps2

    def test_hashable(self):
        """SessionDependencies is hashable (frozen)."""
        mock_config = MagicMock()
        mock_engine = MagicMock()

        deps = SessionDependencies(
            config=mock_config,
            engine=mock_engine,
            database_url="sqlite:///:memory:",
        )

        # Should not raise - frozen dataclass is hashable
        hash(deps)


class TestCreateSessionFromId:
    """Tests for _create_session_from_id factory function."""

    def test_creates_session_with_correct_id(self, mock_engine):
        """TC-17: Creates SQLAlchemySession with correct session ID."""
        mock_config = MagicMock()
        deps = SessionDependencies(
            config=mock_config,
            engine=mock_engine,
            database_url="sqlite:///:memory:",
        )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            MockSession.return_value = mock_session

            result = _create_session_from_id("qa-plan-123::draft", deps)

            # Verify session was created with correct parameters
            MockSession.assert_called_once_with(
                "qa-plan-123::draft",
                engine=mock_engine,
                create_tables=True,
                sessions_table="qm_app_qa_plan_agent_sessions",
                messages_table="qm_app_qa_plan_agent_messages",
            )
            assert result is mock_session

    def test_creates_session_with_workflow_id(self, mock_engine):
        """Creates session with workflow-level (non-namespaced) ID."""
        mock_config = MagicMock()
        deps = SessionDependencies(
            config=mock_config,
            engine=mock_engine,
            database_url="sqlite:///:memory:",
        )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            MockSession.return_value = mock_session

            result = _create_session_from_id("qa-plan-123", deps)

            # Verify session was created with correct ID
            MockSession.assert_called_once()
            call_args = MockSession.call_args
            assert call_args[0][0] == "qa-plan-123"
            assert result is mock_session
