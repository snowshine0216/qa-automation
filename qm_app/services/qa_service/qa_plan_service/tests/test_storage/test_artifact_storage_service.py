"""
Tests for Artifact Storage Service Interface

Tests the abstract interface components:
- DocumentType validation
- ArtifactSearchResult dataclass
- VALID_DOCUMENT_TYPES constant
"""

import pytest
from typing import get_args

from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactSearchResult,
    DocumentType,
    VALID_DOCUMENT_TYPES,
    validate_document_type,
)


# =============================================================================
# DocumentType Tests
# =============================================================================

class TestDocumentType:
    """Tests for DocumentType literal and validation."""

    def test_valid_document_types_contains_all_types(self) -> None:
        """TC: VALID_DOCUMENT_TYPES contains all expected document types."""
        expected = {"background", "design", "qa_plan", "review", "qa_context", "dev_context", "data"}
        assert VALID_DOCUMENT_TYPES == expected

    def test_valid_document_types_is_frozenset(self) -> None:
        """TC: VALID_DOCUMENT_TYPES is immutable."""
        assert isinstance(VALID_DOCUMENT_TYPES, frozenset)

    def test_valid_document_types_matches_literal(self) -> None:
        """TC: VALID_DOCUMENT_TYPES matches get_args of DocumentType literal."""
        literal_args = frozenset(get_args(DocumentType))
        assert VALID_DOCUMENT_TYPES == literal_args


class TestValidateDocumentType:
    """Tests for validate_document_type function."""

    @pytest.mark.parametrize("doc_type", [
        "background",
        "design",
        "qa_plan",
        "review",
        "qa_context",
        "dev_context",
    ])
    def test_validate_valid_document_type(self, doc_type: str) -> None:
        """TC: validate_document_type returns input for valid types."""
        result = validate_document_type(doc_type)
        assert result == doc_type

    def test_validate_invalid_document_type_raises(self) -> None:
        """TC-16: Invalid document type raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            validate_document_type("invalid_type")

        assert "Invalid document_type: 'invalid_type'" in str(exc_info.value)
        assert "Must be one of:" in str(exc_info.value)

    def test_validate_empty_string_raises(self) -> None:
        """TC: Empty string raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            validate_document_type("")

        assert "Invalid document_type: ''" in str(exc_info.value)

    def test_validate_none_like_string_raises(self) -> None:
        """TC: String 'None' raises ValueError."""
        with pytest.raises(ValueError):
            validate_document_type("None")

    def test_validate_case_sensitive(self) -> None:
        """TC: Validation is case-sensitive."""
        with pytest.raises(ValueError):
            validate_document_type("Background")  # Wrong case


# =============================================================================
# ArtifactSearchResult Tests
# =============================================================================

class TestArtifactSearchResult:
    """Tests for ArtifactSearchResult dataclass."""

    def test_create_search_result(self) -> None:
        """TC: Can create ArtifactSearchResult with all fields."""
        result = ArtifactSearchResult(
            session_id="session-123",
            document_type="qa_plan",
            chunk_content="Test content chunk",
            score=0.95,
            metadata={"key": "value"},
        )

        assert result.session_id == "session-123"
        assert result.document_type == "qa_plan"
        assert result.chunk_content == "Test content chunk"
        assert result.score == 0.95
        assert result.metadata == {"key": "value"}

    def test_search_result_is_frozen(self) -> None:
        """TC: ArtifactSearchResult is immutable."""
        result = ArtifactSearchResult(
            session_id="session-123",
            document_type="qa_plan",
            chunk_content="Test content",
            score=0.9,
            metadata={},
        )

        with pytest.raises(AttributeError):
            result.session_id = "new-id"  # type: ignore

    def test_search_result_equality(self) -> None:
        """TC: Two search results with same values are equal."""
        result1 = ArtifactSearchResult(
            session_id="session-123",
            document_type="qa_plan",
            chunk_content="Test",
            score=0.9,
            metadata={},
        )
        result2 = ArtifactSearchResult(
            session_id="session-123",
            document_type="qa_plan",
            chunk_content="Test",
            score=0.9,
            metadata={},
        )

        assert result1 == result2
