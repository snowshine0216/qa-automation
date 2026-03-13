"""
Tests for session context managers.

Tests managed_agent_session and managed_agent_scoped_session
async context managers for proper lifecycle management.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    managed_agent_session,
    managed_agent_scoped_session,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class TestManagedAgentSession:
    """Tests for managed_agent_session context manager."""

    @pytest.mark.asyncio
    async def test_yields_session(self):
        """TC-18: Context manager yields session within context."""
        mock_session = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_session"
        ) as mock_create:
            mock_create.return_value = mock_session

            async with managed_agent_session("qa-plan-123") as session:
                assert session is mock_session
                mock_create.assert_called_once_with("qa-plan-123", None)

    @pytest.mark.asyncio
    async def test_logs_on_context_exit(self):
        """Context manager logs debug message on exit."""
        mock_session = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_session"
        ) as mock_create:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.logger"
            ) as mock_logger:
                mock_create.return_value = mock_session

                async with managed_agent_session("qa-plan-123"):
                    pass

                mock_logger.debug.assert_called_once()

    @pytest.mark.asyncio
    async def test_with_custom_config(self):
        """Context manager passes config to create_agent_session."""
        mock_session = MagicMock()
        mock_config = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_session"
        ) as mock_create:
            mock_create.return_value = mock_session

            async with managed_agent_session("qa-plan-123", config=mock_config) as session:
                assert session is mock_session
                mock_create.assert_called_once_with("qa-plan-123", mock_config)


class TestManagedAgentScopedSession:
    """Tests for managed_agent_scoped_session context manager."""

    @pytest.mark.asyncio
    async def test_yields_scoped_session(self):
        """TC-19: Agent-scoped context manager yields scoped session."""
        mock_session = MagicMock()
        mock_session.session_id = "qa-plan-123::draft"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            mock_create.return_value = mock_session

            async with managed_agent_scoped_session(
                "qa-plan-123", AgentType.DRAFT
            ) as session:
                assert session is mock_session
                mock_create.assert_called_once_with(
                    "qa-plan-123", AgentType.DRAFT, None
                )

    @pytest.mark.asyncio
    async def test_logs_cleanup_on_exit(self):
        """TC-20: Context manager logs debug on context exit."""
        mock_session = MagicMock()
        mock_session.session_id = "qa-plan-123::evaluation"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.logger"
            ) as mock_logger:
                mock_create.return_value = mock_session

                async with managed_agent_scoped_session(
                    "qa-plan-123", AgentType.EVALUATION
                ):
                    pass

                mock_logger.debug.assert_called_once()
                # Verify log message includes relevant context
                call_args = mock_logger.debug.call_args
                assert "Agent-scoped session context completed" in str(call_args)

    @pytest.mark.asyncio
    async def test_handles_exception_in_context(self):
        """Context manager cleans up even on exception."""
        mock_session = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.logger"
            ) as mock_logger:
                mock_create.return_value = mock_session

                with pytest.raises(ValueError):
                    async with managed_agent_scoped_session(
                        "qa-plan-123", AgentType.REFACTOR
                    ):
                        raise ValueError("Simulated error")

                # Logger should still be called on cleanup
                mock_logger.debug.assert_called_once()

    @pytest.mark.asyncio
    async def test_with_custom_config(self):
        """Context manager passes config to create_agent_scoped_session."""
        mock_session = MagicMock()
        mock_config = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            mock_create.return_value = mock_session

            async with managed_agent_scoped_session(
                "qa-plan-123", AgentType.DRAFT, config=mock_config
            ) as session:
                assert session is mock_session
                mock_create.assert_called_once_with(
                    "qa-plan-123", AgentType.DRAFT, mock_config
                )
