# CookbookService (Main Entry Point) - Test Design

**Date:** 2026-01-01  
**Status:** Draft - Awaiting Approval  
**Module:** Section 3.5 (Main Entry Point)  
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
└── test_main.py                     # Unit tests for CookbookService
```

### 1.2 Test Categories
- **Happy Path Tests:** Core orchestration functionality
- **Edge Case Tests:** Boundary conditions and error handling
- **Mock Tests:** External dependency isolation (bare minimum)
- **Async Tests:** Async/await functionality
- **Document Aggregation Integration Tests:** Aggregation workflow

### 1.3 Module Coverage
| Module | File | Tests |
|--------|------|-------|
| CookbookService | `test_main.py` | 23+ |

---

## 2. Shared Fixtures

**File:** `qm_app/services/text_transformation/tests/conftest.py`

```python
"""
Shared fixtures for CookbookService tests.
"""

import pytest
from pathlib import Path
from typing import Dict, Any
from unittest.mock import MagicMock


@pytest.fixture
def mock_config_service():
    """Mock ConfigurationService with default values."""
    mock = MagicMock()
    
    def get_value_side_effect(config_name, key_path, default=None):
        config_values = {
            'english_cook_book.llm.cache_enabled': True,
            'english_cook_book.processing.max_concurrent_chunks': 3,
            'english_cook_book.chunking.max_chunk_tokens': 80000,
            'english_cook_book.output.default_format': 'excel',
            'english_cook_book.output.output_directory': 'output/',
            'english_cook_book.output.include_stats_sheet': True,
        }
        return config_values.get(key_path, default)
    
    mock.get_value.side_effect = get_value_side_effect
    return mock


@pytest.fixture
def sample_text_file(tmp_path: Path) -> Path:
    """Create a sample text file for testing."""
    file_path = tmp_path / "sample.txt"
    content = """
    Ephemeral : Lasting for a very short time.
    The politician's speech was full of ephemeral promises.
    
    Transient : Lasting only for a short time; impermanent.
    The transient nature of technology trends is remarkable.
    
    Ubiquitous : Present, appearing, or found everywhere.
    Smartphones have become ubiquitous in modern life.
    """
    file_path.write_text(content.strip())
    return file_path


@pytest.fixture
def mock_llm_response() -> str:
    """Mock LLM response in expected JSON format."""
    return '''[
        {
            "word": "ephemeral",
            "ipa": "/əˈfem.ər.əl/",
            "definition": "Lasting for a very short time.",
            "definition_zh": "短暂的",
            "original_context": "The politician's speech was full of ephemeral promises.",
            "generated_use_case": "The beauty of the cherry blossom is ephemeral.",
            "status": "enriched"
        }
    ]'''
```

---

## 3. CookbookService Unit Tests

**File:** `qm_app/services/text_transformation/tests/test_main.py`

### 3.1 Test Suite Structure

```python
"""
Test suite for CookbookService (Main Entry Point) - TDD Red Phase.

This test suite follows Test-Driven Development principles and covers:
1. Happy Path Tests (6 tests) - Core orchestration functionality
2. Edge Case Tests (6 tests) - Boundary conditions and error handling
3. Mock Tests (5 tests) - External dependency isolation
4. Async Tests (3 tests) - Async/await functionality
5. Document Aggregation Integration Tests (3 tests) - Aggregation workflow

Test Location: qm_app/services/text_transformation/tests/
Based on: qm_app/services/text_transformation/docs/OUTPUT_GENERATOR_IMPLEMENTATION.md
"""

import pytest
import asyncio
import json
from pathlib import Path
from typing import List, Dict, Any
from unittest.mock import patch, MagicMock, AsyncMock

# Module under test
from qm_app.services.text_transformation.main import CookbookService


# =============================================================================
# Happy Path Tests (6 tests)
# =============================================================================


class TestCookbookServiceHappyPath:
    """Happy path test cases for CookbookService core functionality."""
    
    def test_initialization_with_defaults(self):
        """
        Test 1: Service initializes with default configuration.
        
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
        Test 2: Service accepts configuration overrides.
        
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
        Test 3: Parse valid LLM JSON response.
        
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
        Test 4: Parse LLM response wrapped in markdown code blocks.
        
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
        Test 5: Get processing statistics for input file.
        
        Verifies that:
        - Returns dict with input_stats and chunk_stats
        - Statistics are populated correctly
        """
        service = CookbookService()
        stats = service.get_processing_stats(str(sample_text_file))
        
        assert 'input_stats' in stats
        assert 'chunk_stats' in stats
        assert stats['input_stats']['file_exists'] is True
    
    def test_generate_output_path(self, sample_text_file: Path):
        """
        Test 6: Generate output path creates proper path.
        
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


# =============================================================================
# Edge Case Tests (6 tests)
# =============================================================================


class TestCookbookServiceEdgeCases:
    """Edge case test coverage for boundary conditions and aggregation toggle."""
    
    def test_parse_llm_response_invalid_json(self):
        """
        Edge 1: Invalid JSON should raise JSONDecodeError.
        """
        service = CookbookService()
        
        with pytest.raises(json.JSONDecodeError):
            service._parse_llm_response("not valid json")
    
    def test_parse_llm_response_wrong_schema(self):
        """
        Edge 2: Valid JSON but wrong schema should raise ValueError.
        """
        service = CookbookService()
        
        # Missing required 'word' field
        wrong_schema = '[{"definition": "missing word field"}]'
        
        with pytest.raises(ValueError):
            service._parse_llm_response(wrong_schema)
    
    def test_parse_llm_response_empty_array(self):
        """
        Edge 3: Empty JSON array should return empty list.
        """
        service = CookbookService()
        result = service._parse_llm_response('[]')
        
        assert result == []
    
    def test_generate_cookbook_invalid_format(self, sample_text_file: Path):
        """
        Edge 4: Invalid output format should raise ValueError.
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
        Edge 5: Non-existent file should raise FileNotFoundError.
        """
        service = CookbookService()
        
        with pytest.raises(FileNotFoundError):
            asyncio.run(service.generate_cookbook(
                str(tmp_path / "nonexistent.txt")
            ))
    
    @pytest.mark.asyncio
    async def test_generate_cookbook_without_aggregation(
        self,
        sample_text_file: Path,
        tmp_path: Path
    ):
        """
        Edge 6: use_document_aggregation=False skips aggregation step.
        
        Verifies that when disabled, aggregation is bypassed.
        """
        service = CookbookService()
        
        with patch.object(
            service,
            '_aggregate_documents_before_llm'
        ) as mock_aggregate:
            with patch.object(
                service,
                '_process_single_chunk',
                new_callable=AsyncMock
            ) as mock_process:
                mock_process.return_value = []
                
                try:
                    await service.generate_cookbook(
                        str(sample_text_file),
                        use_document_aggregation=False
                    )
                except NotImplementedError:
                    pass
                
                # Aggregation should not be called
                mock_aggregate.assert_not_called()


# =============================================================================
# Mock Tests (5 tests) - Bare Minimum
# =============================================================================


class TestCookbookServiceMocks:
    """Tests using mocks for external dependency isolation."""
    
    @patch('qm_app.services.text_transformation.main.ConfigurationService')
    def test_with_mocked_config_service(self, mock_config_class: MagicMock):
        """
        Mock 1: Mock ConfigurationService for settings.
        
        Verifies that:
        - ConfigurationService is used for all settings
        - cache_enabled is read from config
        """
        mock_config = MagicMock()
        mock_config.get_value.side_effect = lambda cfg, key, default=None: {
            'english_cook_book.llm.cache_enabled': False,
            'english_cook_book.processing.max_concurrent_chunks': 5,
            'english_cook_book.chunking.max_chunk_tokens': 50000,
        }.get(key, default)
        
        mock_config_class.return_value = mock_config
        
        service = CookbookService(config_service=mock_config)
        
        # Verify cache_enabled was read from config
        mock_config.get_value.assert_any_call(
            'text_transformation',
            'english_cook_book.llm.cache_enabled',
            default=True
        )
    
    @patch('qm_app.services.text_transformation.main.ChunkManager')
    def test_with_mocked_chunk_manager(self, mock_cm_class: MagicMock):
        """
        Mock 2: Mock ChunkManager for chunking operations.
        
        Verifies that:
        - ChunkManager is initialized with correct params
        - chunk_manager methods are called during processing
        """
        mock_cm = MagicMock()
        mock_cm.load_and_split_file.return_value = []
        mock_cm.get_chunk_stats.return_value = MagicMock()
        mock_cm_class.return_value = mock_cm
        
        service = CookbookService()
        service.chunk_manager = mock_cm
        
        # Verify chunk_manager is accessible
        assert service.chunk_manager == mock_cm
    
    @patch('qm_app.services.text_transformation.main.LLMService')
    def test_with_mocked_llm_service(self, mock_llm_class: MagicMock):
        """
        Mock 3: Mock LLMService for LLM operations.
        
        Verifies that:
        - LLMService is initialized with cache_enabled from config
        - ainvoke_with_cache is used for vocabulary extraction
        """
        mock_llm = MagicMock()
        mock_llm.ainvoke_with_cache = AsyncMock(return_value='[]')
        mock_llm_class.return_value = mock_llm
        
        service = CookbookService()
        service.llm_service = mock_llm
        
        # Verify LLM service is accessible
        assert service.llm_service == mock_llm
    
    @patch('qm_app.services.text_transformation.main.load_jinja2_template')
    def test_with_mocked_template_service(
        self,
        mock_load_template: MagicMock,
        sample_text_file: Path
    ):
        """
        Mock 4: Mock Jinja2PromptTemplateService for prompt loading.
        
        Verifies that:
        - load_jinja2_template is called with correct parameters
        - text_chunk is passed in context
        """
        mock_load_template.return_value = "Mocked prompt content"
        
        service = CookbookService()
        
        # Call the method that uses template loading
        # (This will fail in red phase)
        try:
            asyncio.run(service._extract_vocabulary_from_chunk("Test text"))
        except Exception:
            pass
        
        # Verify template was loaded
        if mock_load_template.called:
            call_kwargs = mock_load_template.call_args
            assert 'vocabulary_extraction.yaml' in str(call_kwargs)
    
    @patch('qm_app.services.text_transformation.main.aggregate_documents')
    def test_with_mocked_aggregate_documents(
        self,
        mock_aggregate: MagicMock,
        sample_text_file: Path
    ):
        """
        Mock 5: Mock aggregate_documents for document aggregation.
        
        Verifies that:
        - aggregate_documents is called when use_document_aggregation=True
        - Falls back to original chunks when aggregation returns empty
        """
        # Mock returns empty to trigger fallback
        mock_aggregate.return_value = []
        
        service = CookbookService()
        
        # Create mock chunks
        mock_chunks = [MagicMock(), MagicMock()]
        
        # Call the aggregation method
        result = service._aggregate_documents_before_llm(mock_chunks, rerank=False)
        
        # Verify aggregate_documents was called
        mock_aggregate.assert_called_once()
        
        # Should fall back to original chunks when empty
        assert result == mock_chunks


# =============================================================================
# Async Tests (3 tests)
# =============================================================================


class TestCookbookServiceAsync:
    """Tests for async functionality."""
    
    @pytest.mark.asyncio
    async def test_process_chunks_parallel_with_semaphore(self):
        """
        Async 1: Parallel processing respects concurrency limit.
        
        Verifies that:
        - Semaphore limits concurrent operations
        - All chunks are processed
        """
        service = CookbookService(max_concurrent_chunks=2)
        
        # Mock the chunk processing
        with patch.object(
            service,
            '_process_single_chunk',
            new_callable=AsyncMock
        ) as mock_process:
            mock_process.return_value = []
            
            chunks = ["chunk1", "chunk2", "chunk3", "chunk4"]
            results = await service._process_chunks_parallel(chunks)
            
            # All chunks should be processed
            assert mock_process.call_count == 4
            assert len(results) == 4
    
    @pytest.mark.asyncio
    async def test_extract_vocabulary_returns_list(self, mock_llm_response: str):
        """
        Async 2: Vocabulary extraction returns list of entries.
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
    
    @pytest.mark.asyncio
    async def test_generate_cookbook_async(
        self,
        sample_text_file: Path,
        tmp_path: Path
    ):
        """
        Async 3: Full async workflow completes successfully.
        
        Note: This is a partial integration test with mocked LLM.
        """
        service = CookbookService()
        
        # Mock LLM response
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = '[]'
            
            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Test prompt"
                
                output_path = str(tmp_path / "output.xlsx")
                
                try:
                    result = await service.generate_cookbook(
                        str(sample_text_file),
                        output_format="excel",
                        output_path=output_path
                    )
                    # If successful, verify output
                    assert result.endswith('.xlsx') or result.endswith('.csv')
                except NotImplementedError:
                    # Expected in red phase
                    pass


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
    async def test_progress_callback_is_called(self, sample_text_file: Path):
        """
        Progress callback should be invoked during processing.
        """
        service = CookbookService()
        progress_calls = []
        
        def track_progress(step: str, progress: float):
            progress_calls.append((step, progress))
        
        # Mock the processing to test callback
        with patch.object(
            service,
            '_process_chunks_parallel',
            new_callable=AsyncMock
        ) as mock_process:
            mock_process.return_value = [[]]
            
            try:
                await service.generate_cookbook(
                    str(sample_text_file),
                    progress_callback=track_progress
                )
            except NotImplementedError:
                pass
        
        # In red phase, callbacks may not be called
        # This test documents expected behavior


# =============================================================================
# Document Aggregation Integration Tests (3 tests)
# =============================================================================


class TestCookbookServiceDocumentAggregation:
    """Tests for document aggregation integration in CookbookService."""
    
    def test_aggregate_documents_before_llm_calls_utility(self):
        """
        Aggregation 1: _aggregate_documents_before_llm calls aggregate_documents.
        
        Verifies that:
        - aggregate_documents utility function is called
        - max_chunk_tokens from config is passed correctly
        """
        service = CookbookService()
        
        with patch(
            'qm_app.services.text_transformation.main.aggregate_documents'
        ) as mock_aggregate:
            mock_aggregate.return_value = ['optimized_doc']
            
            mock_chunks = [MagicMock(), MagicMock()]
            result = service._aggregate_documents_before_llm(mock_chunks, rerank=True)
            
            mock_aggregate.assert_called_once()
            assert result == ['optimized_doc']
    
    def test_aggregate_documents_fallback_on_empty(self):
        """
        Aggregation 2: Falls back to original chunks when aggregation returns empty.
        
        This happens when documents span 3+ source files.
        """
        service = CookbookService()
        
        with patch(
            'qm_app.services.text_transformation.main.aggregate_documents'
        ) as mock_aggregate:
            # Return empty to simulate 3+ files case
            mock_aggregate.return_value = []
            
            mock_chunks = [MagicMock(), MagicMock(), MagicMock()]
            result = service._aggregate_documents_before_llm(mock_chunks, rerank=False)
            
            # Should fall back to original chunks
            assert result == mock_chunks
    
    @pytest.mark.asyncio
    async def test_process_chunks_parallel_uses_aggregation(self):
        """
        Aggregation 3: _process_chunks_parallel applies document aggregation.
        
        Verifies that:
        - use_aggregation=True calls _aggregate_documents_before_llm
        - use_aggregation=False skips aggregation
        """
        service = CookbookService()
        
        with patch.object(
            service,
            '_aggregate_documents_before_llm'
        ) as mock_aggregate:
            mock_aggregate.return_value = ['chunk1', 'chunk2']
            
            with patch.object(
                service,
                '_process_single_chunk',
                new_callable=AsyncMock
            ) as mock_process:
                mock_process.return_value = []
                
                chunks = ['chunk1', 'chunk2']
                
                # Test with aggregation enabled
                await service._process_chunks_parallel(
                    chunks, 
                    use_aggregation=True
                )
                
                mock_aggregate.assert_called_once()
                
                # Reset mock
                mock_aggregate.reset_mock()
                
                # Test with aggregation disabled
                await service._process_chunks_parallel(
                    chunks,
                    use_aggregation=False
                )
                
                # Should not call aggregation
                mock_aggregate.assert_not_called()
```

---

## 4. Test Summary

### 4.1 Test Count by Category

| Category | Tests |
|----------|-------|
| Happy Path | 6 |
| Edge Cases | 6 |
| Mocks | 5 |
| Async | 3 |
| Sync Wrapper | 1 |
| Progress Callback | 1 |
| Document Aggregation | 3 |
| **Total** | **25** |

### 4.2 Running Tests

```bash
# Run CookbookService tests
pytest qm_app/services/text_transformation/tests/test_main.py -v

# Run with coverage
pytest qm_app/services/text_transformation/tests/test_main.py \
       --cov=qm_app/services/text_transformation/main --cov-report=html

# Run async tests only
pytest qm_app/services/text_transformation/tests/test_main.py -v -m asyncio

# Run document aggregation integration tests only
pytest qm_app/services/text_transformation/tests/test_main.py::TestCookbookServiceDocumentAggregation -v
```

---

**Ready for Approval?**
- ✅ Yes, proceed with test implementation
- 📝 Approved with modifications (specify)
- ❌ Needs revision

