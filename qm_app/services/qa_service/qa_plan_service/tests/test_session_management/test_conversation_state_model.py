"""
Unit tests for ConversationState model.

Tests Pydantic model validation and helper functions.
"""

import pytest
from datetime import datetime, timedelta, timezone

from qm_app.services.qa_service.qa_plan_service.models.conversation_state import (
    ConversationPhase,
    ConversationState,
    create_initial_state,
    validate_phase_transition,
    VALID_PHASE_TRANSITIONS,
)


class TestConversationStateModel:
    """Tests for ConversationState Pydantic model."""

    def test_create_initial_state_defaults(self):
        """TC-03: Create initial state with default values."""
        state = create_initial_state(
            session_id="test-session-123",
            user_id="user-456",
        )

        assert state.session_id == "test-session-123"
        assert state.user_id == "user-456"
        assert state.current_phase == "collecting_materials"
        assert state.materials == []
        assert state.focus_areas == []
        assert state.auto_refinement_count == 0
        assert state.human_refinement_count == 0
        assert state.max_auto_refinements == 2
        assert state.max_human_refinements == 3

    def test_create_initial_state_with_custom_values(self):
        """Create state with custom refinement limits and timeout."""
        state = create_initial_state(
            session_id="test-session",
            user_id="user-123",
            max_auto_refinements=3,
            max_human_refinements=5,
            timeout_hours=48,
        )

        assert state.max_auto_refinements == 3
        assert state.max_human_refinements == 5
        assert state.expires_at is not None

    def test_create_initial_state_with_zero_timeout(self):
        """Create state with no expiry (timeout_hours=0)."""
        state = create_initial_state(
            session_id="test-session",
            user_id="user-123",
            timeout_hours=0,
        )

        assert state.expires_at is None

    def test_is_expired_returns_false_for_valid_session(self):
        """Check non-expired session."""
        state = create_initial_state(
            session_id="test",
            user_id="user",
            timeout_hours=24,
        )

        assert state.is_expired() is False

    def test_is_expired_returns_true_for_expired_session(self):
        """TC-10: Check expired session."""
        now = datetime.now(timezone.utc)
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="collecting_materials",
            expires_at=now - timedelta(hours=1),  # Expired 1 hour ago
        )

        assert state.is_expired() is True

    def test_is_expired_returns_false_for_no_expiry(self):
        """Check session with no expiration."""
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="collecting_materials",
            expires_at=None,  # No expiration
        )

        assert state.is_expired() is False

    def test_can_auto_refine_returns_true_under_limit(self):
        """Check auto-refinement allowed when under limit."""
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="evaluating",
            auto_refinement_count=1,
            max_auto_refinements=2,
        )

        assert state.can_auto_refine() is True

    def test_can_auto_refine_returns_false_at_limit(self):
        """Check auto-refinement blocked at limit."""
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="evaluating",
            auto_refinement_count=2,
            max_auto_refinements=2,
        )

        assert state.can_auto_refine() is False

    def test_can_human_refine_returns_true_under_limit(self):
        """Check human-refinement allowed when under limit."""
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="awaiting_approval",
            human_refinement_count=2,
            max_human_refinements=3,
        )

        assert state.can_human_refine() is True

    def test_can_human_refine_returns_false_at_limit(self):
        """Check human-refinement blocked at limit."""
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="awaiting_approval",
            human_refinement_count=3,
            max_human_refinements=3,
        )

        assert state.can_human_refine() is False

    def test_increment_auto_refinement_creates_new_state(self):
        """TC-07a: Increment auto-refinement returns new state."""
        original = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="evaluating",
            auto_refinement_count=1,
        )

        updated = original.increment_auto_refinement()

        assert updated.auto_refinement_count == 2
        assert original.auto_refinement_count == 1  # Original unchanged
        assert updated.updated_at > original.updated_at

    def test_increment_human_refinement_creates_new_state(self):
        """TC-07b: Increment human-refinement returns new state."""
        original = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="refining",
            human_refinement_count=1,
        )

        updated = original.increment_human_refinement()

        assert updated.human_refinement_count == 2
        assert original.human_refinement_count == 1  # Original unchanged
        assert updated.updated_at > original.updated_at

    def test_total_refinement_count(self):
        """TC-32: Check total refinement count property."""
        state = ConversationState(
            session_id="test",
            user_id="user",
            current_phase="refining",
            auto_refinement_count=2,
            human_refinement_count=1,
        )

        assert state.total_refinement_count == 3


class TestPhaseTransitionValidation:
    """Tests for phase transition validation."""

    @pytest.mark.parametrize("current,target,expected", [
        ("collecting_materials", "collecting_focus", True),
        ("collecting_materials", "generating", True),
        ("collecting_focus", "generating", True),
        ("generating", "evaluating", True),  # Always evaluate after generation
        ("evaluating", "refining", True),  # Auto-refine if below threshold
        ("evaluating", "awaiting_approval", True),  # Pass threshold, present to human
        ("awaiting_approval", "refining", True),
        ("awaiting_approval", "publishing", True),
        ("awaiting_approval", "done", True),
        ("refining", "evaluating", True),  # Re-evaluate after auto-refine
        ("refining", "awaiting_approval", True),  # Skip to human if human-requested refine
        ("publishing", "done", True),
    ])
    def test_valid_phase_transitions(
        self,
        current: ConversationPhase,
        target: ConversationPhase,
        expected: bool,
    ):
        """TC-26: Validate all valid phase transitions."""
        assert validate_phase_transition(current, target) == expected

    @pytest.mark.parametrize("current,target", [
        ("done", "collecting_materials"),  # No escape from done
        ("generating", "collecting_materials"),  # No going backwards
        ("generating", "awaiting_approval"),  # TC-12a: Must go through evaluating first
        ("evaluating", "generating"),  # No going backwards
        ("awaiting_approval", "generating"),  # No re-generating
        ("awaiting_approval", "evaluating"),  # Human feedback goes to refining, not evaluating
        ("collecting_focus", "collecting_materials"),  # No going backwards
    ])
    def test_invalid_phase_transitions(
        self,
        current: ConversationPhase,
        target: ConversationPhase,
    ):
        """TC-12: Invalid transitions should return False."""
        assert validate_phase_transition(current, target) is False

    def test_done_is_terminal_state(self):
        """Done state has no valid transitions."""
        assert VALID_PHASE_TRANSITIONS["done"] == frozenset()

    def test_all_phases_have_transitions_defined(self):
        """All phases should have transition rules defined."""
        expected_phases = {
            "collecting_materials",
            "collecting_focus",
            "generating",
            "evaluating",
            "awaiting_approval",
            "refining",
            "publishing",
            "done",
        }

        assert set(VALID_PHASE_TRANSITIONS.keys()) == expected_phases

    def test_generating_to_awaiting_approval_is_invalid(self):
        """TC-12a: generating -> awaiting_approval skips evaluating phase."""
        assert validate_phase_transition("generating", "awaiting_approval") is False

    def test_evaluating_to_refining_valid_for_auto_loop(self):
        """TC-28: evaluating -> refining is valid for auto-refine loop."""
        assert validate_phase_transition("evaluating", "refining") is True

    def test_evaluating_to_awaiting_approval_valid(self):
        """TC-29: evaluating -> awaiting_approval is valid after passing threshold."""
        assert validate_phase_transition("evaluating", "awaiting_approval") is True

    def test_refining_to_evaluating_valid_for_reeval(self):
        """TC-30: refining -> evaluating is valid for re-evaluation."""
        assert validate_phase_transition("refining", "evaluating") is True

    def test_refining_to_awaiting_approval_valid_for_human(self):
        """TC-31: refining -> awaiting_approval is valid after human-requested refine."""
        assert validate_phase_transition("refining", "awaiting_approval") is True
