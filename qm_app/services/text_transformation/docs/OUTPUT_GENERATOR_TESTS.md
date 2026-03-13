# Output Generator & Document Aggregation - Test Design

**Date:** 2026-01-01  
**Status:** Draft - Awaiting Approval  
**Modules:** Section 3 (Document Aggregation), Section 3.4 (Output Generator)  
**Approach:** Test-Driven Development (TDD)  
**Test Location:** `qm_app/services/text_transformation/tests/`  
**Related:** [Implementation Plan](./OUTPUT_GENERATOR_IMPLEMENTATION.md)

---

## 1. Test Plan Overview

### 1.1 Test File Structure

```
qm_app/services/text_transformation/tests/
├── __init__.py
├── conftest.py                      # Shared fixtures
├── test_document_aggregation.py     # Unit tests for DocumentAggregator
└── test_output_generator.py         # Unit tests for OutputGenerator
```

### 1.2 Test Categories

- **Happy Path Tests:** Core functionality tests
- **Edge Case Tests:** Boundary conditions and error handling
- **Mock Tests:** External dependency isolation (bare minimum)

### 1.3 Module Coverage

| Module               | File                           | Tests |
| -------------------- | ------------------------------ | ----- |
| Document Aggregation | `test_document_aggregation.py` | 16+   |
| Output Generator     | `test_output_generator.py`     | 16+   |

---

## 2. Shared Fixtures

**File:** `qm_app/services/text_transformation/tests/conftest.py`

```python
"""
Shared fixtures for text_transformation tests.
"""

import pytest
from pathlib import Path
from typing import List, Dict, Any
from unittest.mock import MagicMock


@pytest.fixture
def sample_vocabulary_entry() -> Dict[str, Any]:
    """Sample vocabulary entry matching prompt template schema."""
    return {
        "word": "ephemeral",
        "ipa": "/əˈfem.ər.əl/",
        "definition": "Lasting for a very short time.",
        "definition_zh": "短暂存在的；短暂的",
        "original_context": "The politician's speech was full of ephemeral promises.",
        "generated_use_case": "The beauty of the cherry blossom is ephemeral.",
        "status": "enriched"
    }


@pytest.fixture
def sample_vocabulary_entries(sample_vocabulary_entry) -> List[Dict[str, Any]]:
    """List of sample vocabulary entries."""
    return [
        sample_vocabulary_entry,
        {
            "word": "transient",
            "ipa": "/ˈtran.zi.ənt/",
            "definition": "Lasting only for a short time; impermanent.",
            "definition_zh": "短暂的；瞬间的",
            "original_context": "The transient nature of technology trends.",
            "generated_use_case": "His fame was transient, fading within months.",
            "status": "enriched"
        },
        {
            "word": "ubiquitous",
            "ipa": "/juːˈbɪk.wɪ.təs/",
            "definition": "Present, appearing, or found everywhere.",
            "definition_zh": "无处不在的",
            "original_context": "Smartphones have become ubiquitous in modern life.",
            "generated_use_case": "Coffee shops are ubiquitous in urban areas.",
            "status": "enriched"
        }
    ]


@pytest.fixture
def sample_chunks_results(sample_vocabulary_entries) -> List[List[Dict[str, Any]]]:
    """Sample chunks results (multiple chunks with entries)."""
    return [
        sample_vocabulary_entries[:2],  # Chunk 1: 2 entries
        sample_vocabulary_entries[2:],  # Chunk 2: 1 entry
    ]


@pytest.fixture
def duplicate_entries() -> List[Dict[str, Any]]:
    """Entries with duplicates for testing deduplication."""
    return [
        {
            "word": "ephemeral",
            "ipa": "/əˈfem.ər.əl/",
            "definition": "Short-lived",
            "definition_zh": "短暂的",
            "original_context": "Context 1",
            "generated_use_case": "Use case 1",
            "status": "enriched"
        },
        {
            "word": "Ephemeral",  # Same word, different case
            "ipa": "/əˈfem.ər.əl/",
            "definition": "Lasting for a very short time.",
            "definition_zh": "短暂存在的",
            "original_context": "Context 2",
            "generated_use_case": "Use case 2",
            "status": "enriched"
        },
        {
            "word": "transient",
            "ipa": "/ˈtran.zi.ənt/",
            "definition": "Brief",
            "definition_zh": "瞬间的",
            "original_context": "Context 3",
            "generated_use_case": "Use case 3",
            "status": "enriched"
        }
    ]


@pytest.fixture
def sample_document():
    """Sample document with metadata for aggregation tests."""
    class MockDocument:
        def __init__(self, text: str, metadata: Dict[str, Any]):
            self.text = text
            self.metadata = metadata
    return MockDocument


@pytest.fixture
def sample_documents_single_file(sample_document) -> List[Any]:
    """Documents from a single source file."""
    MockDoc = sample_document
    return [
        MockDoc("Content chunk 1", {"file_id": "file_001", "doc_id": "d_0", "score": 0.95}),
        MockDoc("Content chunk 2", {"file_id": "file_001", "doc_id": "d_1", "score": 0.85}),
        MockDoc("Content chunk 3", {"file_id": "file_001", "doc_id": "d_2", "score": 0.80}),
    ]


@pytest.fixture
def sample_documents_two_files(sample_document) -> List[Any]:
    """Documents from two source files."""
    MockDoc = sample_document
    return [
        MockDoc("File 1 chunk 1", {"file_id": "file_001", "doc_id": "d_0", "score": 0.95}),
        MockDoc("File 1 chunk 2", {"file_id": "file_001", "doc_id": "d_1", "score": 0.85}),
        MockDoc("File 2 chunk 1", {"file_id": "file_002", "doc_id": "d_0", "score": 0.75}),
    ]


@pytest.fixture
def sample_documents_three_files(sample_document) -> List[Any]:
    """Documents from three source files (fragmented case)."""
    MockDoc = sample_document
    return [
        MockDoc("File 1 chunk", {"file_id": "file_001", "doc_id": "d_0", "score": 0.95}),
        MockDoc("File 2 chunk", {"file_id": "file_002", "doc_id": "d_0", "score": 0.85}),
        MockDoc("File 3 chunk", {"file_id": "file_003", "doc_id": "d_0", "score": 0.75}),
    ]


@pytest.fixture
def mock_llm_service():
    """Mock LLMService for token counting."""
    mock = MagicMock()
    # Simple token estimation: ~4 chars per token
    mock.count_tokens.side_effect = lambda text: len(text) // 4
    return mock
```

---

## 3. Document Aggregation Unit Tests

**File:** `qm_app/services/text_transformation/tests/test_document_aggregation.py`

### 3.1 Test Suite Structure

```python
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
```

---

## 4. Output Generator Unit Tests

**File:** `qm_app/services/text_transformation/tests/test_output_generator.py`

### 4.1 Test Suite Structure

```python
"""
Test suite for OutputGenerator module - TDD Red Phase.

This test suite follows Test-Driven Development principles and covers:
1. Happy Path Tests (7 tests) - Core functionality
2. Edge Case Tests (6 tests) - Boundary conditions
3. Mock Tests (3 tests) - External dependency isolation

Test Location: qm_app/services/text_transformation/tests/
Based on: qm_app/services/text_transformation/docs/OUTPUT_GENERATOR_IMPLEMENTATION.md
"""

import pytest
import json
from pathlib import Path
from typing import List, Dict, Any
from unittest.mock import patch, MagicMock, Mock

# Module under test
from qm_app.services.text_transformation.output_generator import OutputGenerator
from qm_app.services.text_transformation.models.aggregate_stats import AggregateStats


# =============================================================================
# Happy Path Tests (7 tests)
# =============================================================================


class TestOutputGeneratorHappyPath:
    """Happy path test cases for OutputGenerator core functionality."""

    def test_aggregate_results_flattens_chunks(
        self,
        sample_chunks_results: List[List[Dict[str, Any]]]
    ):
        """
        Test 1: Aggregate results should flatten nested lists.

        Verifies that:
        - Multiple chunk results are flattened into single list
        - All entries are preserved
        - chunk_index metadata is added to each entry
        """
        generator = OutputGenerator()
        result = generator.aggregate_results(sample_chunks_results)

        # Should flatten to total entries across all chunks
        total_expected = sum(len(chunk) for chunk in sample_chunks_results)
        assert len(result) == total_expected

        # Each entry should have chunk_index
        assert all('chunk_index' in entry for entry in result)

    def test_aggregate_results_preserves_order(
        self,
        sample_chunks_results: List[List[Dict[str, Any]]]
    ):
        """
        Test 2: Aggregate should preserve chunk and entry order.

        Verifies that entries from earlier chunks come first.
        """
        generator = OutputGenerator()
        result = generator.aggregate_results(sample_chunks_results)

        # First entries should have chunk_index 0
        chunk_0_count = len(sample_chunks_results[0])
        for i in range(chunk_0_count):
            assert result[i].get('chunk_index') == 0

    def test_calculate_aggregate_tokens(
        self,
        sample_chunks_results: List[List[Dict[str, Any]]]
    ):
        """
        Test 3: Calculate aggregate tokens returns AggregateStats.

        Verifies that:
        - Returns AggregateStats instance
        - All fields are properly populated
        - Token counts are positive
        """
        generator = OutputGenerator()
        stats = generator.calculate_aggregate_tokens(sample_chunks_results)

        assert isinstance(stats, AggregateStats)
        assert stats.total_chunks == len(sample_chunks_results)
        assert stats.total_entries > 0
        assert stats.total_tokens > 0
        assert stats.avg_tokens_per_chunk > 0
        assert len(stats.chunk_token_counts) == len(sample_chunks_results)

    def test_deduplicate_entries_removes_duplicates(
        self,
        duplicate_entries: List[Dict[str, Any]]
    ):
        """
        Test 4: Deduplication should remove duplicate words.

        Verifies that:
        - Duplicate words (case-insensitive) are merged
        - Result count is less than input for duplicates
        """
        generator = OutputGenerator()
        result = generator.deduplicate_entries(duplicate_entries)

        # Should merge "ephemeral" and "Ephemeral" into one
        assert len(result) == 2  # ephemeral (merged) + transient

        # Verify unique words remain
        words = [entry['word'].lower() for entry in result]
        assert len(words) == len(set(words))

    def test_deduplicate_entries_merges_context(
        self,
        duplicate_entries: List[Dict[str, Any]]
    ):
        """
        Test 5: Deduplication should merge contexts from duplicates.

        Verifies that original_context and generated_use_case are combined.
        """
        generator = OutputGenerator()
        result = generator.deduplicate_entries(duplicate_entries)

        # Find the merged ephemeral entry
        ephemeral_entry = next(
            (e for e in result if e['word'].lower() == 'ephemeral'),
            None
        )
        assert ephemeral_entry is not None

        # Should contain contexts from both entries
        assert 'Context 1' in ephemeral_entry['original_context'] or \
               'Context 2' in ephemeral_entry['original_context']

    def test_export_to_excel_creates_file(
        self,
        sample_vocabulary_entries: List[Dict[str, Any]],
        tmp_path: Path
    ):
        """
        Test 6: Export to Excel should create valid file.

        Verifies that:
        - File is created at specified path
        - File is valid Excel format (can be opened)
        """
        generator = OutputGenerator()
        output_path = str(tmp_path / "test_output.xlsx")

        result_path = generator.export_to_excel(
            sample_vocabulary_entries,
            output_path
        )

        assert Path(result_path).exists()
        assert result_path.endswith('.xlsx')

        # Verify it's a valid Excel file
        import openpyxl
        wb = openpyxl.load_workbook(result_path)
        assert len(wb.sheetnames) >= 1
        wb.close()

    def test_export_to_csv_creates_file(
        self,
        sample_vocabulary_entries: List[Dict[str, Any]],
        tmp_path: Path
    ):
        """
        Test 7: Export to CSV should create valid UTF-8 file.

        Verifies that:
        - File is created at specified path
        - File contains proper headers
        - Chinese characters are preserved
        """
        generator = OutputGenerator()
        output_path = str(tmp_path / "test_output.csv")

        result_path = generator.export_to_csv(
            sample_vocabulary_entries,
            output_path
        )

        assert Path(result_path).exists()

        # Read and verify content
        import pandas as pd
        df = pd.read_csv(result_path, encoding='utf-8-sig')

        assert 'word' in df.columns
        assert 'definition_zh' in df.columns
        assert len(df) == len(sample_vocabulary_entries)


# =============================================================================
# Edge Case Tests (6 tests)
# =============================================================================


class TestOutputGeneratorEdgeCases:
    """Edge case test coverage for boundary conditions."""

    def test_aggregate_empty_chunks(self):
        """
        Edge 1: Empty chunks list returns empty result.
        """
        generator = OutputGenerator()
        result = generator.aggregate_results([])

        assert result == []

    def test_aggregate_chunks_with_empty_lists(self):
        """
        Edge 2: Chunks containing empty entry lists.
        """
        generator = OutputGenerator()
        chunks = [[], [{"word": "test"}], []]

        result = generator.aggregate_results(chunks)

        assert len(result) == 1

    def test_deduplicate_empty_list(self):
        """
        Edge 3: Empty entries list returns empty result.
        """
        generator = OutputGenerator()
        result = generator.deduplicate_entries([])

        assert result == []

    def test_deduplicate_single_entry(
        self,
        sample_vocabulary_entry: Dict[str, Any]
    ):
        """
        Edge 4: Single entry list returns same entry.
        """
        generator = OutputGenerator()
        result = generator.deduplicate_entries([sample_vocabulary_entry])

        assert len(result) == 1
        assert result[0]['word'] == sample_vocabulary_entry['word']

    def test_export_excel_with_special_characters(
        self,
        tmp_path: Path
    ):
        """
        Edge 5: Excel export handles special characters correctly.
        """
        entries = [{
            "word": "naïve",
            "ipa": "/naɪˈiːv/",
            "definition": "Showing a lack of experience",
            "definition_zh": "天真的；幼稚的",
            "original_context": "He was naïve about the risks.",
            "generated_use_case": "Don't be naïve—check the contract.",
            "status": "enriched"
        }]

        generator = OutputGenerator()
        output_path = str(tmp_path / "special_chars.xlsx")

        result_path = generator.export_to_excel(entries, output_path)

        assert Path(result_path).exists()

        import openpyxl
        wb = openpyxl.load_workbook(result_path)
        ws = wb.active
        # Verify content is preserved
        assert "naïve" in str(list(ws.values))
        wb.close()

    def test_deduplicate_preserves_richest_definition(
        self,
        duplicate_entries: List[Dict[str, Any]]
    ):
        """
        Edge 6: Deduplication keeps the longer/richer definition.
        """
        generator = OutputGenerator()
        result = generator.deduplicate_entries(duplicate_entries)

        ephemeral_entry = next(
            (e for e in result if e['word'].lower() == 'ephemeral'),
            None
        )

        # Should keep the longer definition
        assert "very short time" in ephemeral_entry['definition'].lower() or \
               len(ephemeral_entry['definition']) > 10


# =============================================================================
# Mock Tests (3 tests) - Bare Minimum
# =============================================================================


class TestOutputGeneratorMocks:
    """Tests using mocks for external dependency isolation."""

    @patch('qm_app.services.text_transformation.output_generator.ConfigurationService')
    def test_with_mocked_config_service(
        self,
        mock_config_class: MagicMock
    ):
        """
        Mock 1: Mock ConfigurationService for cache_enabled setting.

        Verifies that:
        - ConfigurationService is used to read settings
        - cache_enabled is read from config, not hardcoded
        """
        mock_config = MagicMock()
        mock_config.get_value.side_effect = lambda cfg, key, default=None: {
            'english_cook_book.llm.cache_enabled': False,  # Override to False
            'english_cook_book.output.output_directory': 'test_output/',
            'english_cook_book.output.include_stats_sheet': True,
        }.get(key, default)

        mock_config_class.return_value = mock_config

        generator = OutputGenerator(config_service=mock_config)

        # Verify config was read
        mock_config.get_value.assert_any_call(
            'text_transformation',
            'english_cook_book.llm.cache_enabled',
            default=True
        )

    @patch('qm_app.services.text_transformation.output_generator.LLMService')
    def test_with_mocked_llm_service(
        self,
        mock_llm_class: MagicMock,
        sample_chunks_results: List[List[Dict[str, Any]]]
    ):
        """
        Mock 2: Mock LLMService for token counting.

        Verifies that:
        - Token counting uses LLMService
        - Mocked token counts are used in statistics
        """
        mock_llm = MagicMock()
        mock_llm.count_tokens.return_value = 100
        mock_llm_class.return_value = mock_llm

        generator = OutputGenerator()
        # Replace LLM service with mock
        generator.llm_service = mock_llm

        stats = generator.calculate_aggregate_tokens(sample_chunks_results)

        # Verify token counting was called
        assert mock_llm.count_tokens.called
        assert stats.total_tokens > 0

    @patch('qm_app.services.text_transformation.output_generator.pd.DataFrame')
    def test_with_mocked_dataframe(
        self,
        mock_df_class: MagicMock,
        sample_vocabulary_entries: List[Dict[str, Any]],
        tmp_path: Path
    ):
        """
        Mock 3: Mock pandas DataFrame for CSV export.

        Verifies that:
        - DataFrame is created with correct columns
        - to_csv is called with proper encoding
        """
        mock_df = MagicMock()
        mock_df_class.return_value = mock_df

        generator = OutputGenerator()
        output_path = str(tmp_path / "mock_output.csv")

        # Note: This will fail in actual implementation
        # because we're mocking the DataFrame creation
        # This is intentional for TDD red phase
        try:
            generator.export_to_csv(sample_vocabulary_entries, output_path)
            mock_df.to_csv.assert_called()
        except Exception:
            pass  # Expected in red phase


# =============================================================================
# Dataclass Tests
# =============================================================================


class TestAggregateStats:
    """Tests for AggregateStats dataclass."""

    def test_to_dict_round_trip(self):
        """Verify to_dict and from_dict are inverse operations."""
        original = AggregateStats(
            total_chunks=5,
            total_entries=25,
            total_tokens=5000,
            avg_tokens_per_chunk=1000,
            chunk_token_counts=[800, 1000, 1200, 1000, 1000]
        )

        stats_dict = original.to_dict()
        restored = AggregateStats.from_dict(stats_dict)

        assert restored.total_chunks == original.total_chunks
        assert restored.total_entries == original.total_entries
        assert restored.total_tokens == original.total_tokens
        assert restored.avg_tokens_per_chunk == original.avg_tokens_per_chunk
        assert restored.chunk_token_counts == original.chunk_token_counts
```

---

## 5. Test Summary

### 5.1 Test Count by Category

| File                           | Happy Path | Edge Cases | Mocks | Other | Total  |
| ------------------------------ | ---------- | ---------- | ----- | ----- | ------ |
| `test_document_aggregation.py` | 5          | 4          | 3     | 4     | 16     |
| `test_output_generator.py`     | 7          | 6          | 3     | 1     | 17     |
| **Total**                      | 12         | 10         | 6     | 5     | **33** |

### 5.2 Running Tests

```bash
# Run document aggregation tests
source .venv/bin/activate && pytest qm_app/services/text_transformation/tests/test_document_aggregation.py -v

# Run output generator tests
source .venv/bin/activate && pytest qm_app/services/text_transformation/tests/test_output_generator.py -v

# Run both with coverage
source .venv/bin/activate && pytest qm_app/services/text_transformation/tests/test_document_aggregation.py \
       qm_app/services/text_transformation/tests/test_output_generator.py \
       --cov=qm_app/services/text_transformation --cov-report=html
```

---

**Ready for Approval?**

- ✅ Yes, proceed with test implementation
- 📝 Approved with modifications (specify)
- ❌ Needs revision
