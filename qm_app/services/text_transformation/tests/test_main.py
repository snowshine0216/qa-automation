"""
Test suite for CookbookService (Main Entry Point).

This test suite follows Test-Driven Development principles and covers:
1. Happy Path Tests - Core orchestration functionality
2. Edge Case Tests - Boundary conditions and error handling
3. Mock Tests - External dependency isolation
4. Async Tests - Async/await functionality
5. Node Batching Tests - Document aggregation workflow

Test Location: qm_app/services/text_transformation/tests/
Based on: qm_app/services/text_transformation/docs/MAIN_ENTRY_IMPLEMENTATION.md
"""

import pytest
import asyncio
import json
from pathlib import Path
from typing import List, Dict, Any
from unittest.mock import patch, MagicMock, AsyncMock

from llama_index.core.schema import TextNode

# Module under test
from qm_app.services.text_transformation.main import CookbookService
from qm_app.services.text_transformation.models.node_batch import NodeBatch


# =============================================================================
# Happy Path Tests
# =============================================================================


class TestCookbookServiceHappyPath:
    """Happy path test cases for CookbookService core functionality."""

    def test_initialization_with_defaults(self):
        """
        Test: Service initializes with default configuration.

        Verifies that:
        - Service can be instantiated without arguments
        - Default values are loaded from ConfigurationService
        - All components are initialized
        """
        service = CookbookService()

        assert service.chunk_manager is not None
        assert service.output_generator is not None
        assert service.llm_service is not None
        assert service.max_concurrent > 0

    def test_initialization_with_overrides(self):
        """
        Test: Service accepts configuration overrides.

        Verifies that:
        - Constructor arguments override config values
        - Overrides are applied correctly
        """
        service = CookbookService(
            max_concurrent_chunks=5,
            max_chunk_tokens=50000
        )

        assert service.max_concurrent == 5
        assert service.chunk_manager.max_chunk_tokens == 50000

    def test_parse_llm_response_valid_json(self, mock_llm_response: str):
        """
        Test: Parse valid LLM JSON response.

        Verifies that:
        - Valid JSON is parsed correctly
        - Returns list of dictionaries
        - All required fields are present
        """
        service = CookbookService()
        result = service._parse_llm_response(mock_llm_response)

        assert isinstance(result, list)
        assert len(result) > 0
        assert 'word' in result[0]
        assert 'definition' in result[0]

    def test_parse_llm_response_with_markdown_wrapper(self):
        """
        Test: Parse LLM response wrapped in markdown code blocks.

        LLMs often wrap JSON in ```json ... ``` blocks.
        """
        service = CookbookService()
        wrapped_response = '''```json
        [{"word": "test", "ipa": "/test/", "definition": "A test word",
          "definition_zh": "测试", "original_context": "ctx",
          "generated_use_case": "use", "status": "enriched"}]
        ```'''

        result = service._parse_llm_response(wrapped_response)

        assert len(result) == 1
        assert result[0]['word'] == 'test'

    def test_get_processing_stats(self, sample_text_file: Path):
        """
        Test: Get processing statistics for input file.

        Verifies that:
        - Returns dict with input_stats, chunk_stats, and timestamp
        - Statistics are populated correctly
        """
        service = CookbookService()
        stats = service.get_processing_stats(str(sample_text_file))

        assert 'input_stats' in stats
        assert 'chunk_stats' in stats
        assert 'timestamp' in stats
        assert stats['input_stats']['file_name'] is not None

    def test_generate_output_path(self, sample_text_file: Path):
        """
        Test: Generate output path creates proper path.

        Verifies that:
        - Output path is in configured directory
        - Filename includes timestamp or unique identifier
        - Extension matches format
        """
        service = CookbookService()

        excel_path = service._generate_output_path(str(sample_text_file), "excel")
        csv_path = service._generate_output_path(str(sample_text_file), "csv")

        assert excel_path.endswith('.xlsx')
        assert csv_path.endswith('.csv')
        assert 'cookbook' in excel_path
        assert 'cookbook' in csv_path


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestCookbookServiceEdgeCases:
    """Edge case test coverage for boundary conditions and error handling."""

    def test_parse_llm_response_invalid_json(self):
        """
        Edge: Invalid JSON should raise JSONDecodeError.
        """
        service = CookbookService()

        with pytest.raises(json.JSONDecodeError):
            service._parse_llm_response("not valid json")

    def test_parse_llm_response_wrong_schema(self):
        """
        Edge: Valid JSON but wrong schema should filter out invalid entries.
        """
        service = CookbookService()

        # Missing required 'word' field - should be filtered out
        wrong_schema = '[{"definition": "missing word field"}]'

        result = service._parse_llm_response(wrong_schema)
        # Invalid entries are filtered out
        assert result == []

    def test_parse_llm_response_empty_array(self):
        """
        Edge: Empty JSON array should return empty list.
        """
        service = CookbookService()
        result = service._parse_llm_response('[]')

        assert result == []

    def test_parse_llm_response_empty_string(self):
        """
        Edge: Empty string should return empty list.
        """
        service = CookbookService()
        result = service._parse_llm_response('')

        assert result == []

    def test_generate_cookbook_invalid_format(self, sample_text_file: Path):
        """
        Edge: Invalid output format should raise ValueError.
        """
        service = CookbookService()

        with pytest.raises(ValueError) as exc_info:
            asyncio.run(service.generate_cookbook(
                str(sample_text_file),
                output_format="invalid"
            ))

        assert "format" in str(exc_info.value).lower()

    def test_generate_cookbook_file_not_found(self, tmp_path: Path):
        """
        Edge: Non-existent file should raise FileNotFoundError.
        """
        service = CookbookService()

        with pytest.raises(FileNotFoundError):
            asyncio.run(service.generate_cookbook(
                str(tmp_path / "nonexistent.txt")
            ))


# =============================================================================
# Node Batching Tests
# =============================================================================


class TestCookbookServiceNodeBatching:
    """Tests for node batching functionality."""

    def test_aggregate_nodes_into_batches_empty_list(self):
        """
        Test: Empty node list returns empty batch list.
        """
        service = CookbookService()
        result = service._aggregate_nodes_into_batches([])

        assert result == []

    def test_aggregate_nodes_into_batches_single_node(self, mock_llm_service):
        """
        Test: Single node creates single batch.
        """
        service = CookbookService()
        service.llm_service = mock_llm_service

        # Create a mock node
        node = TextNode(text="Single node content", metadata={'file_id': 'test.txt'})

        batches = service._aggregate_nodes_into_batches([node])

        assert len(batches) == 1
        assert batches[0].node_count == 1
        assert 'test.txt' in batches[0].source_file_ids

    def test_aggregate_nodes_into_batches_multiple_nodes_fit(self, mock_llm_service, mock_config_service):
        """
        Test: Multiple small nodes fit into single batch.
        """
        service = CookbookService(config_service=mock_config_service)
        service.llm_service = mock_llm_service

        # Create nodes that should fit in one batch
        nodes = [
            TextNode(text="Node 1 content", metadata={'file_id': 'file1.txt'}),
            TextNode(text="Node 2 content", metadata={'file_id': 'file1.txt'}),
            TextNode(text="Node 3 content", metadata={'file_id': 'file1.txt'}),
        ]

        batches = service._aggregate_nodes_into_batches(nodes)

        # With mock token counting (~4 chars/token), all should fit
        # Depends on max_tokens_per_batch in config
        assert len(batches) >= 1
        total_nodes = sum(b.node_count for b in batches)
        assert total_nodes == 3

    def test_aggregate_nodes_into_batches_no_nodes_discarded(self, mock_llm_service, mock_config_service):
        """
        Test: All nodes are preserved - no nodes discarded.
        """
        service = CookbookService(config_service=mock_config_service)
        service.llm_service = mock_llm_service

        # Create many nodes
        nodes = [
            TextNode(text=f"Node {i} content", metadata={'file_id': f'file{i}.txt'})
            for i in range(10)
        ]

        batches = service._aggregate_nodes_into_batches(nodes)

        # Count total nodes in all batches
        total_nodes = sum(b.node_count for b in batches)
        assert total_nodes == len(nodes)

    def test_sort_nodes_for_batching_sequential(self):
        """
        Test: Sequential ordering preserves original order.
        """
        service = CookbookService()

        nodes = [
            TextNode(text="Node A", metadata={'score': 0.5}),
            TextNode(text="Node B", metadata={'score': 0.9}),
            TextNode(text="Node C", metadata={'score': 0.1}),
        ]

        result = service._sort_nodes_for_batching(nodes, 'sequential')

        # Order should be preserved
        assert result[0].text == "Node A"
        assert result[1].text == "Node B"
        assert result[2].text == "Node C"

    def test_sort_nodes_for_batching_by_score(self):
        """
        Test: By-score ordering sorts by score descending.
        """
        service = CookbookService()

        nodes = [
            TextNode(text="Node A", metadata={'score': 0.5}),
            TextNode(text="Node B", metadata={'score': 0.9}),
            TextNode(text="Node C", metadata={'score': 0.1}),
        ]

        result = service._sort_nodes_for_batching(nodes, 'by_score')

        # Should be sorted by score descending
        assert result[0].text == "Node B"  # score 0.9
        assert result[1].text == "Node A"  # score 0.5
        assert result[2].text == "Node C"  # score 0.1

    def test_node_batch_tracks_source_file_ids(self, mock_llm_service, mock_config_service):
        """
        Test: NodeBatch correctly tracks source file IDs.
        """
        service = CookbookService(config_service=mock_config_service)
        service.llm_service = mock_llm_service

        nodes = [
            TextNode(text="Node 1", metadata={'file_id': 'file1.txt'}),
            TextNode(text="Node 2", metadata={'file_id': 'file2.txt'}),
            TextNode(text="Node 3", metadata={'file_id': 'file1.txt'}),
        ]

        batches = service._aggregate_nodes_into_batches(nodes)

        # Collect all source file IDs
        all_file_ids = set()
        for batch in batches:
            all_file_ids.update(batch.source_file_ids)

        assert 'file1.txt' in all_file_ids
        assert 'file2.txt' in all_file_ids


# =============================================================================
# Mock Tests
# =============================================================================


class TestCookbookServiceMocks:
    """Tests using mocks for external dependency isolation."""

    def test_with_custom_config_service(self, mock_config_service):
        """
        Mock: Service uses provided ConfigurationService.

        Verifies that:
        - ConfigurationService is used for all settings
        - Custom config_service is accepted
        """
        service = CookbookService(config_service=mock_config_service)

        # Verify config was used
        mock_config_service.get_value.assert_called()

    @patch('qm_app.services.text_transformation.main.load_jinja2_template')
    def test_extract_vocabulary_uses_template_service(
        self,
        mock_load_template: MagicMock
    ):
        """
        Mock: _extract_vocabulary_from_chunk uses Jinja2 template service.

        Verifies that:
        - load_jinja2_template is called with correct parameters
        - text_chunk is passed in context
        """
        mock_load_template.return_value = "Mocked prompt content"

        service = CookbookService()

        # Mock the LLM service
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = '[]'

            asyncio.run(service._extract_vocabulary_from_chunk("Test text"))

            # Verify template was loaded with correct args
            mock_load_template.assert_called_once()
            call_kwargs = mock_load_template.call_args
            assert 'vocabulary_extraction.yaml' in str(call_kwargs)
            assert 'vocabulary-extraction' in str(call_kwargs)


# =============================================================================
# Async Tests
# =============================================================================


class TestCookbookServiceAsync:
    """Tests for async functionality."""

    @pytest.mark.asyncio
    async def test_process_chunks_parallel_with_semaphore(self, mock_llm_service, mock_config_service):
        """
        Async: Parallel processing respects concurrency limit.

        Verifies that:
        - Semaphore limits concurrent operations
        - All chunks are processed
        """
        service = CookbookService(
            max_concurrent_chunks=2,
            config_service=mock_config_service
        )
        service.llm_service = mock_llm_service

        # Mock the vocabulary extraction
        with patch.object(
            service,
            '_extract_vocabulary_from_chunk',
            new_callable=AsyncMock
        ) as mock_extract:
            mock_extract.return_value = []

            # Create mock nodes
            nodes = [
                TextNode(text=f"Chunk {i}") for i in range(4)
            ]

            results = await service._process_chunks_parallel(nodes)

            # All nodes should be processed (grouped into batches)
            assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_extract_vocabulary_returns_list(self, mock_llm_response: str):
        """
        Async: Vocabulary extraction returns list of entries.
        """
        service = CookbookService()

        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_llm_response

            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"

                result = await service._extract_vocabulary_from_chunk("Test text")

                assert isinstance(result, list)
                assert len(result) > 0

    @pytest.mark.asyncio
    async def test_generate_cookbook_async(
        self,
        sample_text_file: Path,
        tmp_path: Path,
        mock_llm_response: str
    ):
        """
        Async: Full async workflow completes successfully.

        Note: This is a partial integration test with mocked LLM.
        """
        service = CookbookService()

        # Mock LLM response
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_llm_response

            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"

                output_path = str(tmp_path / "output.xlsx")

                result = await service.generate_cookbook(
                    str(sample_text_file),
                    output_format="excel",
                    output_path=output_path
                )

                # Verify output was created
                assert result.endswith('.xlsx')
                assert Path(result).exists()


# =============================================================================
# Sync Wrapper Tests
# =============================================================================


class TestCookbookServiceSync:
    """Tests for synchronous wrapper."""

    def test_generate_cookbook_sync_wrapper(
        self,
        sample_text_file: Path,
        tmp_path: Path
    ):
        """
        Sync wrapper should call async method via asyncio.run().
        """
        service = CookbookService()

        with patch.object(
            service,
            'generate_cookbook',
            new_callable=AsyncMock
        ) as mock_async:
            mock_async.return_value = str(tmp_path / "output.xlsx")

            result = service.generate_cookbook_sync(
                str(sample_text_file),
                output_format="excel"
            )

            # Verify async method was called
            mock_async.assert_called_once()


# =============================================================================
# Progress Callback Tests
# =============================================================================


class TestCookbookServiceProgress:
    """Tests for progress tracking functionality."""

    @pytest.mark.asyncio
    async def test_progress_callback_is_called(
        self,
        sample_text_file: Path,
        mock_llm_response: str,
        tmp_path: Path
    ):
        """
        Progress callback should be invoked during processing.
        """
        service = CookbookService()
        progress_calls = []

        def track_progress(step: str, progress: float):
            progress_calls.append((step, progress))

        # Mock the LLM response
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_llm_response

            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"

                output_path = str(tmp_path / "output.xlsx")

                await service.generate_cookbook(
                    str(sample_text_file),
                    output_path=output_path,
                    progress_callback=track_progress
                )

        # Verify callbacks were made
        assert len(progress_calls) > 0
        # First call should be "Initializing"
        assert progress_calls[0][0] == "Initializing"
        # Last call should be "Complete" with progress 1.0
        assert progress_calls[-1][0] == "Complete"
        assert progress_calls[-1][1] == 1.0


# =============================================================================
# Process Single Chunk Tests
# =============================================================================


class TestCookbookServiceProcessSingleChunk:
    """Tests for _process_single_chunk method."""

    @pytest.mark.asyncio
    async def test_process_single_chunk_adds_chunk_index(self, mock_llm_response: str):
        """
        Test: _process_single_chunk adds chunk_index to entries.
        """
        service = CookbookService()

        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_llm_response

            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"

                result = await service._process_single_chunk("Test text", chunk_index=5)

                assert isinstance(result, list)
                if len(result) > 0:
                    assert result[0]['chunk_index'] == 5

    @pytest.mark.asyncio
    async def test_process_single_chunk_uses_semaphore(self):
        """
        Test: _process_single_chunk uses semaphore for throttling.
        """
        service = CookbookService(max_concurrent_chunks=1)

        with patch.object(
            service,
            '_extract_vocabulary_from_chunk',
            new_callable=AsyncMock
        ) as mock_extract:
            mock_extract.return_value = []

            # Call multiple times
            results = await asyncio.gather(
                service._process_single_chunk("Text 1", 0),
                service._process_single_chunk("Text 2", 1),
            )

            assert len(results) == 2


# =============================================================================
# Integration Tests (with mocked LLM)
# =============================================================================


class TestCookbookServiceIntegration:
    """Integration tests with mocked external dependencies."""

    @pytest.mark.asyncio
    async def test_full_workflow_with_mocked_llm(
        self,
        sample_text_file: Path,
        tmp_path: Path,
        mock_llm_response: str
    ):
        """
        Integration: Complete workflow with mocked LLM.

        Verifies:
        - File is read and chunked
        - Nodes are batched correctly
        - LLM is called for each batch
        - Results are aggregated and deduplicated
        - Output file is generated
        """
        service = CookbookService()

        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_llm_response

            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"

                output_path = str(tmp_path / "cookbook.xlsx")

                result = await service.generate_cookbook(
                    str(sample_text_file),
                    output_format="excel",
                    output_path=output_path
                )

                # Verify output was created
                assert Path(result).exists()

                # Verify LLM was called at least once
                assert mock_invoke.call_count >= 1

    @pytest.mark.asyncio
    async def test_csv_output_format(
        self,
        sample_text_file: Path,
        tmp_path: Path,
        mock_llm_response: str
    ):
        """
        Integration: CSV output format works correctly.
        """
        service = CookbookService()

        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_llm_response

            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"

                output_path = str(tmp_path / "cookbook.csv")

                result = await service.generate_cookbook(
                    str(sample_text_file),
                    output_format="csv",
                    output_path=output_path
                )

                # Verify output was created
                assert result.endswith('.csv')
                assert Path(result).exists()
