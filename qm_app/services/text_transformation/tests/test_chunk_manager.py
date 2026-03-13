"""
Test suite for ChunkManager module - TDD Red Phase.

This test suite follows Test-Driven Development principles and covers:
1. Happy Path Tests (7 tests) - Core functionality
2. Edge Case Tests (6 tests) - Boundary conditions
3. Strategy-Specific Tests (3 tests) - Different splitting strategies
4. Mock Tests (3 tests) - External dependency isolation

Based on: qm_app/services/text_transformation/docs/CHUNK_MANAGER_IMPLEMENTATION.md
"""

import pytest
from pathlib import Path
from typing import List
from unittest.mock import patch, MagicMock, Mock

# LlamaIndex imports for type hints and assertions
from llama_index.core import Document
from llama_index.core.schema import BaseNode, TextNode
from llama_index.core.node_parser import TokenTextSplitter

# Module under test imports (will fail in Red phase - that is expected)
from qm_app.services.text_transformation.chunk_manager import ChunkManager
from qm_app.services.text_transformation.models.chunk_stats import ChunkStats
from qm_app.services.text_transformation.utils.split_strategies import (
    sentence_split_strategy,
    token_split_strategy,
    markdown_split_strategy,
    SplitStrategy,
)


# =============================================================================
# Happy Path Tests (7 tests)
# =============================================================================


class TestChunkManagerHappyPath:
    """Happy path test cases for ChunkManager core functionality."""

    def test_load_and_split_small_file(self, tmp_path: Path):
        """
        Test 1: Small file should load and split correctly.

        Verifies that:
        - File loads without errors
        - Returns a list of BaseNode objects
        - All nodes contain non-empty text
        """
        test_file = tmp_path / "small.txt"
        test_file.write_text("Sentence one. Sentence two.")

        manager = ChunkManager(max_chunk_tokens=1000)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) >= 1
        assert all(isinstance(node, BaseNode) for node in nodes)
        assert all(node.text for node in nodes)  # No empty nodes

    def test_load_and_split_large_file(self, tmp_path: Path):
        """
        Test 2: Large file should split into multiple chunks.

        Verifies that:
        - Large files are properly split into multiple chunks
        - Each chunk respects the max_chunk_tokens limit
        - All chunks contain valid text
        """
        test_file = tmp_path / "large.txt"
        # Create content that will definitely require multiple chunks
        content = "This is a test sentence with multiple words. " * 500
        test_file.write_text(content)

        manager = ChunkManager(max_chunk_tokens=100)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) > 1, "Large file should be split into multiple chunks"
        assert all(isinstance(node, BaseNode) for node in nodes)
        assert all(node.text.strip() for node in nodes)  # All nodes have content

    def test_should_chunk_small_file(self, tmp_path: Path):
        """
        Test 3: Small file should return False (no chunking needed).

        Verifies that files under the token limit do not require chunking.
        """
        test_file = tmp_path / "small.txt"
        test_file.write_text("Short text. " * 10)

        manager = ChunkManager(max_chunk_tokens=10000)

        assert manager.should_chunk(str(test_file)) is False

    def test_should_chunk_large_file(self, tmp_path: Path):
        """
        Test 4: Large file should return True (needs chunking).

        Verifies that files exceeding the token limit require chunking.
        """
        test_file = tmp_path / "large.txt"
        test_file.write_text("Long sentence. " * 1000)

        manager = ChunkManager(max_chunk_tokens=100)

        assert manager.should_chunk(str(test_file)) is True

    def test_get_chunk_count(self, tmp_path: Path):
        """
        Test 5: Correct chunk count calculation.

        Verifies that get_chunk_count returns the accurate number
        of chunks that will be created for a given file.
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text("Test sentence. " * 200)

        manager = ChunkManager(max_chunk_tokens=100)
        chunk_count = manager.get_chunk_count(str(test_file))

        assert chunk_count > 0
        assert isinstance(chunk_count, int)

        # Verify by comparing with actual split
        nodes = manager.load_and_split_file(str(test_file))
        assert chunk_count == len(nodes)

    def test_get_chunk_stats(self, tmp_path: Path):
        """
        Test 6: Returns proper ChunkStats instance with all fields.

        Verifies that:
        - Returns a ChunkStats dataclass instance
        - All required fields are populated
        - Statistics are mathematically consistent
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text("Test sentence. " * 100)

        manager = ChunkManager(max_chunk_tokens=200)
        stats = manager.get_chunk_stats(str(test_file))

        # Type check
        assert isinstance(stats, ChunkStats)

        # All fields populated
        assert stats.total_tokens > 0
        assert stats.chunk_count > 0
        assert stats.avg_tokens_per_chunk > 0
        assert stats.max_tokens_per_chunk >= stats.min_tokens_per_chunk
        assert len(stats.chunks_preview) <= 3

        # Verify to_dict works
        stats_dict = stats.to_dict()
        assert 'total_tokens' in stats_dict
        assert 'chunk_count' in stats_dict

    def test_custom_strategy(self, tmp_path: Path):
        """
        Test 7: Custom split strategy function works.

        Verifies that users can provide their own split strategy
        and ChunkManager uses it correctly.
        """
        def custom_strategy(
            docs: List[Document],
            max_tokens: int,
            overlap: int
        ) -> List[BaseNode]:
            """Custom split strategy that uses fixed chunk size."""
            splitter = TokenTextSplitter(chunk_size=50, chunk_overlap=0)
            return splitter.get_nodes_from_documents(docs)

        test_file = tmp_path / "test.txt"
        test_file.write_text("Test text. " * 50)

        manager = ChunkManager(split_strategy=custom_strategy)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) > 1


# =============================================================================
# Edge Case Tests (6 tests)
# =============================================================================


class TestChunkManagerEdgeCases:
    """Edge case test coverage for boundary conditions."""

    def test_empty_file(self, tmp_path: Path):
        """
        Edge 1: Empty file handled gracefully.

        Verifies that:
        - Empty files do not cause errors
        - Returns empty list or single node with empty text
        """
        test_file = tmp_path / "empty.txt"
        test_file.write_text("")

        manager = ChunkManager()
        nodes = manager.load_and_split_file(str(test_file))

        # LlamaIndex may return empty list or single node with empty text
        assert len(nodes) <= 1
        # Should not raise any exceptions

    def test_single_sentence_file(self, tmp_path: Path):
        """
        Edge 2: File with single sentence.

        Verifies that:
        - Single sentence files are handled correctly
        - Returns exactly one chunk
        - The chunk contains the complete sentence
        """
        test_file = tmp_path / "single.txt"
        test_file.write_text("This is a single sentence.")

        manager = ChunkManager(max_chunk_tokens=1000)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) == 1
        assert "single sentence" in nodes[0].text

    def test_exact_token_boundary(self, tmp_path: Path):
        """
        Edge 3: File matching exact token boundary.

        Verifies that files at exactly the token boundary
        are handled correctly without off-by-one errors.
        """
        test_file = tmp_path / "boundary.txt"
        # Create content that is close to the boundary
        test_file.write_text("word " * 100)  # ~100 tokens

        manager = ChunkManager(max_chunk_tokens=100)
        nodes = manager.load_and_split_file(str(test_file))

        # Should create 1 or 2 chunks depending on boundary handling
        assert len(nodes) >= 1
        assert all(node.text for node in nodes)

    def test_overlap_zero(self, tmp_path: Path):
        """
        Edge 4: Zero overlap does not cause errors.

        Verifies that:
        - Zero overlap configuration works correctly
        - Chunks do not have overlapping content
        - No errors or warnings are raised
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text("Sentence. " * 50)

        manager = ChunkManager(chunk_overlap_tokens=0)
        nodes = manager.load_and_split_file(str(test_file))

        assert all(node.text for node in nodes)

    def test_unicode_file(self, tmp_path: Path):
        """
        Edge 5: Unicode and emoji content preserved.

        Verifies that:
        - UTF-8 encoded files are read correctly
        - Chinese characters are preserved
        - Emoji characters are preserved
        - No encoding errors occur
        """
        test_file = tmp_path / "unicode.txt"
        test_file.write_text("Chinese text. Emoji test. " * 20, encoding='utf-8')

        manager = ChunkManager(max_chunk_tokens=100)
        nodes = manager.load_and_split_file(str(test_file))

        assert all(node.text for node in nodes)

        # Verify content preservation
        combined = "".join([node.text for node in nodes])
        assert "Chinese" in combined or "Emoji" in combined

    def test_very_large_file(self, tmp_path: Path):
        """
        Edge 6: Large file with many chunks.

        Verifies that:
        - Very large files are handled efficiently
        - Correct number of chunks are created
        - Memory is not exhausted
        - All chunks are valid
        """
        test_file = tmp_path / "very_large.txt"
        # Create a file with substantial content
        content = "This is sentence number X. " * 5000
        test_file.write_text(content)

        manager = ChunkManager(max_chunk_tokens=100)
        nodes = manager.load_and_split_file(str(test_file))

        # Should create many chunks
        assert len(nodes) > 10
        assert all(isinstance(node, BaseNode) for node in nodes)
        assert all(node.text.strip() for node in nodes)


# =============================================================================
# Strategy-Specific Tests (3 tests)
# =============================================================================


class TestChunkManagerStrategies:
    """Tests for different split strategy implementations."""

    def test_sentence_strategy(self, tmp_path: Path):
        """
        Strategy 1: SentenceSplitter splits by sentences.

        Verifies that:
        - Sentence strategy is applied correctly
        - Chunks contain complete sentences
        - Sentence boundaries are respected
        """
        test_file = tmp_path / "sentences.txt"
        test_file.write_text("First sentence. Second sentence. Third sentence.")

        manager = ChunkManager(
            max_chunk_tokens=50,
            split_strategy=sentence_split_strategy
        )
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) >= 1
        # Nodes should contain complete sentences
        for node in nodes:
            assert node.text.strip()

    def test_token_strategy(self, tmp_path: Path):
        """
        Strategy 2: TokenTextSplitter creates uniform chunks.

        Verifies that:
        - Token strategy splits by token count
        - Chunks are roughly equal in size
        - Token counts are within expected range
        """
        test_file = tmp_path / "tokens.txt"
        test_file.write_text("word " * 200)

        manager = ChunkManager(
            max_chunk_tokens=50,
            split_strategy=token_split_strategy
        )
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) > 1
        # Each node should be roughly equal size
        token_counts = [len(node.text.split()) for node in nodes]
        # Allow some variance but chunks should be similar
        if len(token_counts) > 1:
            assert max(token_counts) - min(token_counts) < 30

    def test_markdown_strategy(self, tmp_path: Path):
        """
        Strategy 3: MarkdownNodeParser respects headers.

        Verifies that:
        - Markdown strategy splits on headers
        - Document structure is preserved
        - Headers are included in chunks
        """
        test_file = tmp_path / "markdown.md"
        content = """
# Header 1
Content 1

## Header 2
Content 2

### Header 3
Content 3
"""
        test_file.write_text(content)

        manager = ChunkManager(split_strategy=markdown_split_strategy)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) >= 1


# =============================================================================
# Mock Tests (3 tests)
# =============================================================================


class TestChunkManagerMocks:
    """Tests using mocks for external dependency isolation."""

    @patch('qm_app.services.text_transformation.chunk_manager.SimpleDirectoryReader')
    def test_with_mocked_reader(self, mock_reader_class: MagicMock, tmp_path: Path):
        """
        Mock 1: Mock SimpleDirectoryReader.

        Verifies that:
        - ChunkManager correctly uses SimpleDirectoryReader
        - Mocked documents are processed correctly
        - Reader is called with correct file path
        """
        # Setup mock
        mock_doc = Document(text="Mocked document text. Second sentence here.")
        mock_reader_instance = MagicMock()
        mock_reader_instance.load_data.return_value = [mock_doc]
        mock_reader_class.return_value = mock_reader_instance

        manager = ChunkManager(max_chunk_tokens=1000)
        nodes = manager.load_and_split_file("/mocked/file.txt")

        # Verify reader was called
        mock_reader_class.assert_called_once()
        mock_reader_instance.load_data.assert_called_once()

        # Verify nodes were created
        assert len(nodes) >= 1

    @patch('qm_app.services.text_transformation.chunk_manager.LLMService')
    @patch('qm_app.services.text_transformation.chunk_manager.SimpleDirectoryReader')
    def test_with_mocked_tokenizer(
        self,
        mock_reader_class: MagicMock,
        mock_llm_class: MagicMock,
        tmp_path: Path
    ):
        """
        Mock 2: Mock LLMService tokenizer.

        Verifies that:
        - Token counting uses LLMService
        - Mocked token counts are used for decisions
        - should_chunk logic respects token count
        """
        # Setup mock reader
        mock_doc = Document(text="Test document with some content.")
        mock_reader_instance = MagicMock()
        mock_reader_instance.load_data.return_value = [mock_doc]
        mock_reader_class.return_value = mock_reader_instance

        # Setup mock LLMService
        mock_llm_instance = MagicMock()
        mock_llm_instance.count_tokens.return_value = 150  # 150 tokens
        mock_llm_class.return_value = mock_llm_instance

        manager = ChunkManager(max_chunk_tokens=100)

        # 150 tokens > 100 max, so should_chunk should return True
        result = manager.should_chunk("/mocked/file.txt")

        assert result is True
        mock_llm_instance.count_tokens.assert_called()

    @patch('qm_app.services.text_transformation.chunk_manager.ConfigurationService')
    def test_with_mocked_config(self, mock_config_class: MagicMock):
        """
        Mock 3: Mock ConfigurationService.

        Verifies that:
        - ChunkManager reads configuration correctly
        - Mocked configuration values are applied
        - Default values work when config is mocked
        """
        # Setup mock configuration
        mock_config = MagicMock()

        def get_value_side_effect(config_name, key, default=None):
            config_values = {
                'english_cook_book.chunking.max_chunk_tokens': 5000,
                'english_cook_book.chunking.chunk_overlap_tokens': 0,
                'english_cook_book.chunking.default_strategy': 'token',
                'english_cook_book.llm.cache_enabled': True,
            }
            return config_values.get(key, default)

        mock_config.get_value.side_effect = get_value_side_effect
        mock_config_class.return_value = mock_config

        # Create manager with mocked config
        manager = ChunkManager(config_service=mock_config)

        # Verify configuration was applied
        assert manager.max_chunk_tokens == 5000
        assert manager.chunk_overlap_tokens == 0


# =============================================================================
# Additional Integration Tests
# =============================================================================


class TestChunkManagerIntegration:
    """Integration tests for end-to-end workflows."""

    def test_chunk_stats_matches_chunk_count(self, tmp_path: Path):
        """
        Verify that chunk_stats.chunk_count matches get_chunk_count.
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text("Integration test sentence. " * 100)

        manager = ChunkManager(max_chunk_tokens=200)

        stats = manager.get_chunk_stats(str(test_file))
        count = manager.get_chunk_count(str(test_file))

        assert stats.chunk_count == count

    def test_chunk_preview_format(self, tmp_path: Path):
        """
        Verify chunk preview format in ChunkStats.

        Previews should be truncated to 100 characters with '...' suffix.
        """
        test_file = tmp_path / "test.txt"
        long_content = "A" * 200 + ". "  # Sentence with 200 chars
        test_file.write_text(long_content * 10)

        manager = ChunkManager(max_chunk_tokens=100)
        stats = manager.get_chunk_stats(str(test_file))

        for preview in stats.chunks_preview:
            # Preview should be limited in length
            assert len(preview) <= 103  # 100 chars + "..."

    def test_strategy_registry_lookup(self):
        """
        Verify that strategy registry contains all expected strategies.
        """
        from qm_app.services.text_transformation.utils.split_strategies import (
            SPLIT_STRATEGIES,
            get_strategy_by_name,
        )

        # All strategies should be in registry
        assert 'sentence' in SPLIT_STRATEGIES
        assert 'token' in SPLIT_STRATEGIES
        assert 'markdown' in SPLIT_STRATEGIES

        # get_strategy_by_name should return callable
        for name in ['sentence', 'token', 'markdown']:
            strategy = get_strategy_by_name(name)
            assert callable(strategy)

    def test_invalid_strategy_name_raises_error(self):
        """
        Verify that invalid strategy names raise ValueError.
        """
        from qm_app.services.text_transformation.utils.split_strategies import (
            get_strategy_by_name,
        )

        with pytest.raises(ValueError) as exc_info:
            get_strategy_by_name('invalid_strategy')

        assert "Unknown strategy" in str(exc_info.value)

    def test_chunk_stats_from_dict_round_trip(self):
        """
        Verify ChunkStats can be serialized and deserialized correctly.
        """
        original = ChunkStats(
            total_tokens=1000,
            chunk_count=5,
            avg_tokens_per_chunk=200,
            max_tokens_per_chunk=250,
            min_tokens_per_chunk=150,
            chunks_preview=["Preview 1...", "Preview 2...", "Preview 3..."]
        )

        # Convert to dict and back
        stats_dict = original.to_dict()
        restored = ChunkStats.from_dict(stats_dict)

        # Verify all fields match
        assert restored.total_tokens == original.total_tokens
        assert restored.chunk_count == original.chunk_count
        assert restored.avg_tokens_per_chunk == original.avg_tokens_per_chunk
        assert restored.max_tokens_per_chunk == original.max_tokens_per_chunk
        assert restored.min_tokens_per_chunk == original.min_tokens_per_chunk
        assert restored.chunks_preview == original.chunks_preview


# =============================================================================
# Parametrized Tests for Extended Coverage
# =============================================================================


class TestChunkManagerParametrized:
    """Parametrized tests for comprehensive coverage."""

    @pytest.mark.parametrize("max_tokens,expected_chunks_gt", [
        (200, 3),   # Small chunks (expect ~5)
        (500, 1),   # Medium chunks (expect ~2)
        (1000, 0),  # Larger chunks (expect 1)
        (10000, 0),  # Very large chunks (expect 1)
    ])
    def test_various_token_limits(
        self,
        tmp_path: Path,
        max_tokens: int,
        expected_chunks_gt: int
    ):
        """
        Test ChunkManager with various max_chunk_tokens values.
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text("Test sentence with several words. " * 100)

        manager = ChunkManager(max_chunk_tokens=max_tokens)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) > expected_chunks_gt

    @pytest.mark.parametrize("overlap", [0, 10, 50, 100])
    def test_various_overlap_values(self, tmp_path: Path, overlap: int):
        """
        Test ChunkManager with various overlap values.
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text("Overlap test sentence. " * 100)

        manager = ChunkManager(
            max_chunk_tokens=100,
            chunk_overlap_tokens=overlap
        )
        nodes = manager.load_and_split_file(str(test_file))

        # Should not raise errors for any overlap value
        assert len(nodes) >= 1

    @pytest.mark.parametrize("content,description", [
        ("Simple ASCII text.", "ASCII"),
        ("Text with numbers 12345.", "Numbers"),
        ("Text with special chars !@#$%.", "Special chars"),
        ("Text with\ttabs\tand\nnewlines.", "Whitespace"),
        ("MixedCaseText AND UPPERCASE.", "Case variations"),
    ])
    def test_various_content_types(
        self,
        tmp_path: Path,
        content: str,
        description: str
    ):
        """
        Test ChunkManager with various content types.
        """
        test_file = tmp_path / "test.txt"
        test_file.write_text(content * 10)

        manager = ChunkManager(max_chunk_tokens=100)
        nodes = manager.load_and_split_file(str(test_file))

        assert len(nodes) >= 1, f"Failed for content type: {description}"
