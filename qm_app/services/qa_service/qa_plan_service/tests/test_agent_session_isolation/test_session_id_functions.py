"""
Unit tests for session ID pure functions.

Tests for build_agent_session_id and parse_agent_session_id functions
that construct and parse namespaced session IDs.
"""

import pytest

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    build_agent_session_id,
    parse_agent_session_id,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class TestBuildAgentSessionId:
    """Tests for build_agent_session_id pure function."""

    def test_build_draft_session_id(self):
        """TC-01: Build draft session ID."""
        result = build_agent_session_id("qa-plan-abc123", AgentType.DRAFT)
        assert result == "qa-plan-abc123::draft"

    def test_build_evaluation_session_id(self):
        """TC-02: Build evaluation session ID."""
        result = build_agent_session_id("qa-plan-abc123", AgentType.EVALUATION)
        assert result == "qa-plan-abc123::evaluation"

    def test_build_refactor_session_id(self):
        """TC-03: Build refactor session ID."""
        result = build_agent_session_id("qa-plan-abc123", AgentType.REFACTOR)
        assert result == "qa-plan-abc123::refactor"

    def test_preserves_workflow_id_format(self):
        """Workflow ID format is preserved."""
        result = build_agent_session_id("custom-format-123", AgentType.DRAFT)
        assert result.startswith("custom-format-123::")

    def test_session_id_with_special_chars(self):
        """TC-21: Session ID with special characters."""
        result = build_agent_session_id("qa-plan-用户-123", AgentType.DRAFT)
        assert result == "qa-plan-用户-123::draft"

    def test_session_id_with_uuid(self):
        """Session ID with UUID format."""
        uuid_id = "550e8400-e29b-41d4-a716-446655440000"
        result = build_agent_session_id(uuid_id, AgentType.EVALUATION)
        assert result == f"{uuid_id}::evaluation"

    def test_session_id_max_length(self):
        """TC-24: Very long workflow session ID."""
        long_id = "qa-plan-" + "x" * 1000
        result = build_agent_session_id(long_id, AgentType.DRAFT)
        assert result == f"{long_id}::draft"
        assert len(result) > 1000  # No truncation


class TestParseAgentSessionId:
    """Tests for parse_agent_session_id pure function."""

    @pytest.mark.parametrize("agent_type", list(AgentType))
    def test_parse_valid_agent_types(self, agent_type: AgentType):
        """TC-04: Parse all valid agent types."""
        agent_session_id = f"qa-plan-abc123::{agent_type.value}"
        workflow_id, parsed_type = parse_agent_session_id(agent_session_id)

        assert workflow_id == "qa-plan-abc123"
        assert parsed_type == agent_type

    def test_parse_non_namespaced_id(self):
        """TC-05: Non-namespaced ID returns None agent type."""
        workflow_id, agent_type = parse_agent_session_id("qa-plan-abc123")

        assert workflow_id == "qa-plan-abc123"
        assert agent_type is None

    def test_parse_invalid_agent_type(self):
        """TC-11: Unknown agent suffix returns None."""
        workflow_id, agent_type = parse_agent_session_id("qa-plan-abc123::unknown")

        assert workflow_id == "qa-plan-abc123::unknown"
        assert agent_type is None

    def test_parse_id_with_multiple_colons(self):
        """TC-12: ID with extra :: characters."""
        # Uses rsplit to only split on last ::
        workflow_id, agent_type = parse_agent_session_id("qa::plan::abc123::draft")

        assert workflow_id == "qa::plan::abc123"
        assert agent_type == AgentType.DRAFT

    def test_roundtrip_build_parse(self):
        """Build and parse are inverse operations."""
        original_workflow_id = "qa-plan-test-12345"
        original_agent_type = AgentType.EVALUATION

        built = build_agent_session_id(original_workflow_id, original_agent_type)
        parsed_workflow, parsed_agent = parse_agent_session_id(built)

        assert parsed_workflow == original_workflow_id
        assert parsed_agent == original_agent_type

    def test_parse_empty_string(self):
        """Edge case: Empty string."""
        workflow_id, agent_type = parse_agent_session_id("")
        assert workflow_id == ""
        assert agent_type is None

    def test_parse_only_delimiter(self):
        """Edge case: Only delimiter."""
        workflow_id, agent_type = parse_agent_session_id("::")
        assert workflow_id == "::"  # Invalid, returns full string
        assert agent_type is None
