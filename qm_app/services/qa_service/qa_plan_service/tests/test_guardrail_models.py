"""
Unit tests for guardrail Pydantic models.

Tests for WorkRelevanceOutput and GuardrailRejection models
defined in models/guardrail.py.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
"""

import pytest
from pydantic import ValidationError

from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    WorkRelevanceOutput,
    GuardrailRejection,
)


# =============================================================================
# TestWorkRelevanceOutput
# =============================================================================


class TestWorkRelevanceOutput:
    """Tests for WorkRelevanceOutput Pydantic model."""

    def test_valid_creation_relevant(self):
        """Happy path: Valid model creation with is_relevant=True."""
        output = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="Contains Jira ticket reference MSTR-12345",
        )
        assert output.is_relevant is True
        assert "MSTR-12345" in output.reasoning
        assert output.confidence == 1.0  # default

    def test_valid_creation_not_relevant(self):
        """Happy path: Valid model creation with is_relevant=False."""
        output = WorkRelevanceOutput(
            is_relevant=False,
            reasoning="Request is about solving math equations",
        )
        assert output.is_relevant is False
        assert "math" in output.reasoning

    def test_custom_confidence(self):
        """Happy path: Model with custom confidence value."""
        output = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="Probably related to QA work",
            confidence=0.8,
        )
        assert output.confidence == 0.8

    def test_confidence_bounds_min(self):
        """Edge: Confidence must be >= 0.0."""
        with pytest.raises(ValidationError) as exc_info:
            WorkRelevanceOutput(
                is_relevant=True,
                reasoning="test",
                confidence=-0.1,  # Invalid: below 0
            )
        assert "confidence" in str(exc_info.value).lower()

    def test_confidence_bounds_max(self):
        """Edge: Confidence must be <= 1.0."""
        with pytest.raises(ValidationError) as exc_info:
            WorkRelevanceOutput(
                is_relevant=True,
                reasoning="test",
                confidence=1.5,  # Invalid: above 1
            )
        assert "confidence" in str(exc_info.value).lower()

    def test_confidence_bounds_edge_valid(self):
        """Edge: Boundary values 0.0 and 1.0 are valid."""
        output_min = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="test",
            confidence=0.0,
        )
        assert output_min.confidence == 0.0

        output_max = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="test",
            confidence=1.0,
        )
        assert output_max.confidence == 1.0

    def test_required_fields_missing_all(self):
        """Negative: Required fields must be provided."""
        with pytest.raises(ValidationError) as exc_info:
            WorkRelevanceOutput()  # Missing required fields
        errors = exc_info.value.errors()
        # Should have errors for is_relevant and reasoning
        error_fields = {e["loc"][0] for e in errors}
        assert "is_relevant" in error_fields
        assert "reasoning" in error_fields

    def test_required_is_relevant(self):
        """Negative: is_relevant is required."""
        with pytest.raises(ValidationError):
            WorkRelevanceOutput(
                reasoning="test",
            )

    def test_required_reasoning(self):
        """Negative: reasoning is required."""
        with pytest.raises(ValidationError):
            WorkRelevanceOutput(
                is_relevant=True,
            )

    def test_model_json_serialization(self):
        """Happy path: Model can be serialized to JSON."""
        output = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="Valid QA request",
            confidence=0.95,
        )
        json_str = output.model_dump_json()
        assert '"is_relevant":true' in json_str.lower()
        assert '"reasoning":"Valid QA request"' in json_str
        assert '"confidence":0.95' in json_str


# =============================================================================
# TestGuardrailRejection
# =============================================================================


class TestGuardrailRejection:
    """Tests for GuardrailRejection Pydantic model."""

    def test_valid_creation(self):
        """Happy path: Valid rejection creation."""
        rejection = GuardrailRejection(
            rejected=True,
            reasoning="Not related to QA work",
            refusal_message="Please provide a valid QA request.",
        )
        assert rejection.rejected is True
        assert rejection.reasoning == "Not related to QA work"
        assert "valid QA request" in rejection.refusal_message

    def test_default_rejected(self):
        """Happy path: rejected defaults to True."""
        rejection = GuardrailRejection(
            reasoning="test",
            refusal_message="test message",
        )
        assert rejection.rejected is True

    def test_from_work_relevance(self):
        """Happy path: Create rejection from WorkRelevanceOutput."""
        output = WorkRelevanceOutput(
            is_relevant=False,
            reasoning="Not related to QA work",
            confidence=0.9,
        )
        rejection = GuardrailRejection.from_work_relevance(output)

        assert rejection.rejected is True
        assert rejection.reasoning == "Not related to QA work"
        assert "MicroStrategy" in rejection.refusal_message
        assert "Jira ticket" in rejection.refusal_message

    def test_from_work_relevance_preserves_reasoning(self):
        """Happy path: Rejection preserves original reasoning from output."""
        output = WorkRelevanceOutput(
            is_relevant=False,
            reasoning="User asked about weather forecasts",
        )
        rejection = GuardrailRejection.from_work_relevance(output)

        assert rejection.reasoning == "User asked about weather forecasts"

    def test_required_reasoning(self):
        """Negative: reasoning is required."""
        with pytest.raises(ValidationError):
            GuardrailRejection(
                refusal_message="test",
            )

    def test_required_refusal_message(self):
        """Negative: refusal_message is required."""
        with pytest.raises(ValidationError):
            GuardrailRejection(
                reasoning="test",
            )

    def test_model_json_serialization(self):
        """Happy path: Model can be serialized to JSON."""
        rejection = GuardrailRejection(
            rejected=True,
            reasoning="Off-topic request",
            refusal_message="Please try again with a QA-related request.",
        )
        json_str = rejection.model_dump_json()
        assert '"rejected":true' in json_str.lower()
        assert "Off-topic request" in json_str
