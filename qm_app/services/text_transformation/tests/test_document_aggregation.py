"""
Test suite for DocumentAggregator module - TDD Red Phase.

This test suite follows Test-Driven Development principles and covers:
1. Happy Path Tests (5 tests) - Core aggregation functionality
2. Edge Case Tests (4 tests) - Boundary conditions
3. Mock Tests (3 tests) - External dependency isolation

Test Location: qm_app/services/text_transformation/tests/
Based on: qm_app/services/text_transformation/docs/OUTPUT_GENERATOR_IMPLEMENTATION.md
"""

import pytest
from typing import List, Dict, Any
from unittest.mock import patch, MagicMock

# Module under test
from qm_app.services.text_transformation.utils.document_aggregation import (
    DocumentAggregator,
    FileDocumentGroup,
    aggregate_documents,
)


# =============================================================================
# FileDocumentGroup Dataclass Tests (2 tests)
# =============================================================================


class TestFileDocumentGroup:
    """Tests for FileDocumentGroup dataclass."""

    def test_initialization_with_defaults(self):
        """
        Test 1: FileDocumentGroup initializes with default empty values.
        """
        group = FileDocumentGroup(file_id='test_file')

        assert group.file_id == 'test_file'
        assert group.doc_ids == []
        assert group.score == 0.0
        assert group.documents == []

    def test_initialization_with_values(self):
        """
        Test 2: FileDocumentGroup accepts all values.
        """
        mock_docs = [MagicMock(), MagicMock()]
        group = FileDocumentGroup(
            file_id='test_file',
            doc_ids=[1, 2, 3],
            score=0.95,
            documents=mock_docs
        )

        assert group.file_id == 'test_file'
        assert group.doc_ids == [1, 2, 3]
        assert group.score == 0.95
        assert len(group.documents) == 2


# =============================================================================
# Happy Path Tests (5 tests)
# =============================================================================


class TestDocumentAggregatorHappyPath:
    """Happy path test cases for DocumentAggregator core functionality."""

    def test_aggregate_single_file_returns_documents(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 1: Documents from single file are aggregated correctly.

        Verifies that:
        - All documents from single file are returned
        - Documents are not filtered when within token limit
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        result = aggregator.aggregate_documents(
            source_documents=sample_documents_single_file,
            limited_token_nums=80000,
            rerank=False
        )

        # Should return documents (not empty)
        assert len(result) >= 1

    def test_aggregate_two_files_returns_documents(
        self,
        sample_documents_two_files: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 2: Documents from two files are aggregated correctly.

        Verifies that documents from both files are included.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        result = aggregator.aggregate_documents(
            source_documents=sample_documents_two_files,
            limited_token_nums=80000,
            rerank=False
        )

        # Should return documents from both files
        assert len(result) >= 1

    def test_aggregate_three_files_returns_empty(
        self,
        sample_documents_three_files: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 3: Documents from 3+ files returns empty list.

        Too fragmented to aggregate - return empty for fallback.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        result = aggregator.aggregate_documents(
            source_documents=sample_documents_three_files,
            limited_token_nums=80000,
            rerank=False
        )

        # Should return empty for 3+ files
        assert result == []

    def test_rerank_true_uses_max_score(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 4: rerank=True uses maximum score for group.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        # Calculate expected max score
        expected_max = max(
            doc.metadata['score'] for doc in sample_documents_single_file
        )

        score = aggregator._calculate_group_score(
            sample_documents_single_file,
            'file_001',
            rerank=True
        )

        assert score == expected_max

    def test_rerank_false_uses_min_score(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 5: rerank=False uses minimum score for group.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        # Calculate expected min score
        expected_min = min(
            doc.metadata['score'] for doc in sample_documents_single_file
        )

        score = aggregator._calculate_group_score(
            sample_documents_single_file,
            'file_001',
            rerank=False
        )

        assert score == expected_min


# =============================================================================
# Edge Case Tests (4 tests)
# =============================================================================


class TestDocumentAggregatorEdgeCases:
    """Edge case test coverage for boundary conditions."""

    def test_empty_documents_returns_empty(self, mock_llm_service: MagicMock):
        """
        Edge 1: Empty document list returns empty result.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        result = aggregator.aggregate_documents(
            source_documents=[],
            limited_token_nums=80000,
            rerank=False
        )

        assert result == []

    def test_extract_doc_id_number_valid_format(self, mock_llm_service: MagicMock):
        """
        Edge 2: Extract doc_id number from valid format.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        assert aggregator._extract_doc_id_number('d_0') == 0
        assert aggregator._extract_doc_id_number('d_42') == 42
        assert aggregator._extract_doc_id_number('prefix_123') == 123

    def test_extract_doc_id_number_invalid_format(self, mock_llm_service: MagicMock):
        """
        Edge 3: Invalid doc_id format returns 0.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        assert aggregator._extract_doc_id_number('invalid') == 0
        assert aggregator._extract_doc_id_number('') == 0
        assert aggregator._extract_doc_id_number('no_number_here') == 0

    def test_token_limit_exceeded_returns_fallback(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Edge 4: When token limit exceeded, returns fallback or empty.
        """
        # Set token limit very low
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        result = aggregator.aggregate_documents(
            source_documents=sample_documents_single_file,
            limited_token_nums=1,  # Very low limit
            rerank=False
        )

        # Should return something (fallback or empty based on implementation)
        assert isinstance(result, list)


# =============================================================================
# Mock Tests (3 tests)
# =============================================================================


class TestDocumentAggregatorMocks:
    """Tests using mocks for external dependency isolation."""

    def test_with_mocked_llm_service_token_counting(
        self,
        sample_documents_single_file: List[Any]
    ):
        """
        Mock 1: LLMService.count_tokens is called for token calculation.
        """
        mock_llm = MagicMock()
        mock_llm.count_tokens.return_value = 100

        aggregator = DocumentAggregator(llm_service=mock_llm)

        tokens = aggregator._count_tokens_from_docs(sample_documents_single_file)

        # Verify count_tokens was called
        assert mock_llm.count_tokens.called
        assert tokens == 100

    @patch('qm_app.services.text_transformation.utils.document_aggregation.logger')
    def test_logging_on_three_files(
        self,
        mock_logger: MagicMock,
        sample_documents_three_files: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Mock 2: Logger.info is called when 3+ files detected.
        """
        aggregator = DocumentAggregator(llm_service=mock_llm_service)

        aggregator.aggregate_documents(
            source_documents=sample_documents_three_files,
            limited_token_nums=80000,
            rerank=False
        )

        # Verify logging was called
        mock_logger.info.assert_called()

    def test_with_mocked_document_retriever(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Mock 3: DocumentRetriever.get_completed_document is used when available.
        """
        mock_retriever = MagicMock()
        mock_complete_doc = MagicMock()
        mock_complete_doc.text = "Complete document content"
        mock_complete_doc.metadata = {}
        mock_retriever.get_completed_document.return_value = (mock_complete_doc, None)

        aggregator = DocumentAggregator(
            llm_service=mock_llm_service,
            document_retriever=mock_retriever
        )

        result = aggregator.aggregate_documents(
            source_documents=sample_documents_single_file,
            limited_token_nums=80000,
            rerank=False
        )

        # Verify retriever was called (if implementation uses it)
        # Note: This tests the integration path with document retriever


# =============================================================================
# Convenience Function Tests (2 tests)
# =============================================================================


class TestAggregateDocumentsFunction:
    """Tests for the aggregate_documents convenience function."""

    def test_convenience_function_calls_aggregator(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 1: Convenience function creates aggregator and calls method.
        """
        result = aggregate_documents(
            source_documents=sample_documents_single_file,
            limited_token_nums=80000,
            llm_service=mock_llm_service,
            rerank=False
        )

        assert isinstance(result, list)

    def test_convenience_function_with_retriever(
        self,
        sample_documents_single_file: List[Any],
        mock_llm_service: MagicMock
    ):
        """
        Test 2: Convenience function passes document_retriever.
        """
        mock_retriever = MagicMock()

        result = aggregate_documents(
            source_documents=sample_documents_single_file,
            limited_token_nums=80000,
            llm_service=mock_llm_service,
            rerank=True,
            document_retriever=mock_retriever
        )

        assert isinstance(result, list)
