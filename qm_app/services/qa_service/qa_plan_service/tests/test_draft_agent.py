"""
Unit Tests for QAPlanDraftAgent.

Tests the draft agent factory and integration with standard QA agent base.

Usage:
    source .venv/bin/activate
    pytest qm_app/services/qa_service/qa_plan_service/tests/test_draft_agent.py -v

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
"""

from unittest.mock import MagicMock, patch

import pytest

from qm_app.services.qa_service.qa_plan_service.agents.draft_agent import (
    create_draft_agent,
)
from qm_app.services.qa_service.qa_plan_service.constants import (
    DRAFT_AGENT_NAME,
    DRAFT_AGENT_PROMPT_FILE,
    DRAFT_AGENT_TEMPLATE_NAME,
)
from qm_app.services.qa_service.qa_plan_service.models.draft_agent import (
    DraftAgentContext,
    DraftAgentResult,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_storage_service():
    """Create a mock storage service."""
    service = MagicMock()
    return service


@pytest.fixture
def mock_mcp_server():
    """Create a mock MCP server."""
    server = MagicMock()
    return server


# =============================================================================
# Model Tests
# =============================================================================


class TestDraftAgentContext:
    """Tests for DraftAgentContext Pydantic model."""

    def test_create_with_required_fields(self):
        """Test creating context with required fields only."""
        context = DraftAgentContext(
            session_id="test-123",
            user_input="Generate a QA plan",
        )
        assert context.session_id == "test-123"
        assert context.user_input == "Generate a QA plan"
        assert context.focus_areas == []
        assert context.special_instructions is None

    def test_create_with_all_fields(self):
        """Test creating context with all fields."""
        context = DraftAgentContext(
            session_id="test-456",
            user_input="Generate QA plan for login",
            focus_areas=["security", "performance"],
            special_instructions="Focus on edge cases",
        )
        assert context.session_id == "test-456"
        assert context.focus_areas == ["security", "performance"]
        assert context.special_instructions == "Focus on edge cases"

    def test_serialization(self):
        """Test that context serializes to dict correctly."""
        context = DraftAgentContext(
            session_id="test-789",
            user_input="Test input",
            focus_areas=["api"],
        )
        data = context.model_dump()
        assert data["session_id"] == "test-789"
        assert data["focus_areas"] == ["api"]


class TestDraftAgentResult:
    """Tests for DraftAgentResult dataclass."""

    def test_create_minimal(self):
        """Test creating result with minimal fields."""
        result = DraftAgentResult(qa_plan_content="# QA Plan")
        assert result.qa_plan_content == "# QA Plan"
        assert result.artifact_path is None
        assert result.tokens_used == 0
        assert result.model_id == ""

    def test_create_full(self):
        """Test creating result with all fields."""
        result = DraftAgentResult(
            qa_plan_content="# QA Plan\n## Summary",
            artifact_path="/path/to/plan.md",
            tokens_used=1500,
            model_id="gpt-4o",
        )
        assert result.artifact_path == "/path/to/plan.md"
        assert result.tokens_used == 1500
        assert result.model_id == "gpt-4o"

    def test_has_artifact_true(self):
        """Test has_artifact returns True when path exists."""
        result = DraftAgentResult(
            qa_plan_content="# Plan",
            artifact_path="/path/to/plan.md",
        )
        assert result.has_artifact() is True

    def test_has_artifact_false_none(self):
        """Test has_artifact returns False when path is None."""
        result = DraftAgentResult(qa_plan_content="# Plan")
        assert result.has_artifact() is False

    def test_has_artifact_false_empty(self):
        """Test has_artifact returns False when path is empty."""
        result = DraftAgentResult(
            qa_plan_content="# Plan",
            artifact_path="",
        )
        assert result.has_artifact() is False

    def test_immutability(self):
        """Test that result is frozen (immutable)."""
        result = DraftAgentResult(qa_plan_content="# Plan")
        with pytest.raises(AttributeError):
            result.qa_plan_content = "Modified"


# =============================================================================
# Factory Function Tests
# =============================================================================


class TestCreateDraftAgent:
    """Tests for create_draft_agent factory function."""

    @patch("qm_app.services.qa_service.qa_plan_service.agents.draft_agent.create_qa_agent")
    def test_delegates_to_create_qa_agent(
        self,
        mock_create_qa_agent,
        mock_storage_service,
        mock_mcp_server,
    ):
        """Test that create_draft_agent properly delegates to create_qa_agent."""
        mock_agent = MagicMock()
        mock_create_qa_agent.return_value = mock_agent

        result = create_draft_agent(
            mcp_servers=[mock_mcp_server],
            storage_service=mock_storage_service,
            session_id="test-session",
        )

        assert result == mock_agent
        mock_create_qa_agent.assert_called_once_with(
            session_id="test-session",
            role="draft",
            agent_name=DRAFT_AGENT_NAME,
            prompt_file=DRAFT_AGENT_PROMPT_FILE,
            template_name=DRAFT_AGENT_TEMPLATE_NAME,
            mcp_servers=[mock_mcp_server],
            storage_service=mock_storage_service,
            input_guardrails=None,
        )

    @patch("qm_app.services.qa_service.qa_plan_service.agents.draft_agent.create_qa_agent")
    def test_passes_guardrails(
        self,
        mock_create_qa_agent,
        mock_storage_service,
        mock_mcp_server,
    ):
        """Test that optional guardrails are passed to base factory."""
        mock_guardrail = MagicMock()

        create_draft_agent(
            mcp_servers=[mock_mcp_server],
            storage_service=mock_storage_service,
            session_id="test-session",
            input_guardrails=[mock_guardrail],
        )

        call_kwargs = mock_create_qa_agent.call_args.kwargs
        assert call_kwargs["input_guardrails"] == [mock_guardrail]
