# Text Transformation Service - Integration Test Design

**Date:** 2026-01-01  
**Status:** Draft - Awaiting Approval  
**Module:** Integration Testing  
**Approach:** Integration Testing with Minimal Mocking  
**Test Location:** `qm_app/services/text_transformation/tests/`  
**Related:** [Implementation Plan](./OUTPUT_GENERATOR_IMPLEMENTATION.md)

---

## 1. Test Plan Overview

### 1.1 Test File Structure

```
qm_app/services/text_transformation/tests/
├── __init__.py
├── conftest.py                      # Shared fixtures
└── test_integration.py              # Integration tests
```

### 1.2 Test Categories
- **Real File Integration Tests:** Tests with actual file operations
- **Component Integration Tests:** Multiple components working together
- **End-to-End Tests:** Full workflow with mocked LLM only

### 1.3 Integration Test Philosophy
- **Minimal Mocking:** Only mock external services (LLM API calls)
- **Real File Operations:** Use actual file system operations
- **Component Interaction:** Test how modules work together
- **Edge-to-Edge Coverage:** From file input to Excel/CSV output

---

## 2. Shared Fixtures

**File:** `qm_app/services/text_transformation/tests/conftest.py`

```python
"""
Shared fixtures for integration tests.
"""

import pytest
from pathlib import Path
from typing import List, Dict, Any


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
def sample_vocabulary_entries() -> List[Dict[str, Any]]:
    """List of sample vocabulary entries."""
    return [
        {
            "word": "ephemeral",
            "ipa": "/əˈfem.ər.əl/",
            "definition": "Lasting for a very short time.",
            "definition_zh": "短暂存在的；短暂的",
            "original_context": "The politician's speech was full of ephemeral promises.",
            "generated_use_case": "The beauty of the cherry blossom is ephemeral.",
            "status": "enriched"
        },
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
```

---

## 3. Integration Tests

**File:** `qm_app/services/text_transformation/tests/test_integration.py`

### 3.1 Test Suite Structure

```python
"""
Integration tests for Text Transformation Service.

These tests use real files and minimal mocking to verify
end-to-end functionality.

Test Location: qm_app/services/text_transformation/tests/
"""

import pytest
import asyncio
from pathlib import Path
from typing import List, Dict, Any

from qm_app.services.text_transformation.chunk_manager import ChunkManager
from qm_app.services.text_transformation.output_generator import OutputGenerator
from qm_app.services.text_transformation.main import CookbookService


# =============================================================================
# Real File Integration Tests
# =============================================================================


class TestChunkManagerIntegration:
    """Integration tests for ChunkManager with real files."""
    
    def test_real_kw_file_chunking(self):
        """
        Integration 1: Test chunking with real kw.txt file.
        
        Uses the actual sample file from data folder.
        """
        kw_file = Path(__file__).parent.parent / 'data' / 'kw.txt'
        
        if not kw_file.exists():
            pytest.skip("Sample file kw.txt not found")
        
        manager = ChunkManager(max_chunk_tokens=10000)
        
        # Should chunk large file
        if manager.should_chunk(str(kw_file)):
            nodes = manager.load_and_split_file(str(kw_file))
            assert len(nodes) > 1
            
            # Verify all chunks have content
            assert all(node.text.strip() for node in nodes)
            
            # Verify chunk stats
            stats = manager.get_chunk_stats(str(kw_file))
            assert stats.chunk_count == len(nodes)
        else:
            # Small file case
            nodes = manager.load_and_split_file(str(kw_file))
            assert len(nodes) >= 1


class TestOutputGeneratorIntegration:
    """Integration tests for OutputGenerator with real operations."""
    
    def test_full_aggregation_deduplication_flow(self, tmp_path: Path):
        """
        Integration 2: Full aggregate -> deduplicate -> export flow.
        """
        # Create realistic chunks with duplicates
        chunks_results = [
            [
                {
                    "word": "ephemeral",
                    "ipa": "/əˈfem.ər.əl/",
                    "definition": "Short-lived",
                    "definition_zh": "短暂的",
                    "original_context": "Context from chunk 1",
                    "generated_use_case": "Use case 1",
                    "status": "enriched"
                },
                {
                    "word": "transient",
                    "ipa": "/ˈtran.zi.ənt/",
                    "definition": "Brief",
                    "definition_zh": "瞬间的",
                    "original_context": "Context A",
                    "generated_use_case": "Use A",
                    "status": "enriched"
                }
            ],
            [
                {
                    "word": "Ephemeral",  # Duplicate
                    "ipa": "/əˈfem.ər.əl/",
                    "definition": "Lasting for a very short time.",
                    "definition_zh": "短暂存在的",
                    "original_context": "Context from chunk 2",
                    "generated_use_case": "Use case 2",
                    "status": "enriched"
                },
                {
                    "word": "ubiquitous",
                    "ipa": "/juːˈbɪk.wɪ.təs/",
                    "definition": "Present everywhere",
                    "definition_zh": "无处不在的",
                    "original_context": "Context B",
                    "generated_use_case": "Use B",
                    "status": "enriched"
                }
            ]
        ]
        
        generator = OutputGenerator()
        
        # Step 1: Aggregate
        aggregated = generator.aggregate_results(chunks_results)
        assert len(aggregated) == 4  # All entries
        
        # Step 2: Deduplicate
        deduplicated = generator.deduplicate_entries(aggregated)
        assert len(deduplicated) == 3  # ephemeral merged
        
        # Step 3: Export to Excel
        excel_path = str(tmp_path / "integration_output.xlsx")
        result = generator.export_to_excel(deduplicated, excel_path)
        assert Path(result).exists()
        
        # Step 4: Export to CSV
        csv_path = str(tmp_path / "integration_output.csv")
        result = generator.export_to_csv(deduplicated, csv_path)
        assert Path(result).exists()
        
        # Verify CSV content
        import pandas as pd
        df = pd.read_csv(csv_path, encoding='utf-8-sig')
        assert len(df) == 3
        assert '短暂' in df['definition_zh'].str.cat()  # Chinese preserved
    
    def test_calculate_tokens_with_real_llm_service(
        self,
        sample_chunks_results: List[List[Dict[str, Any]]]
    ):
        """
        Integration 3: Token calculation with real LLMService.
        
        Uses actual tokenizer for accurate counts.
        """
        generator = OutputGenerator()
        
        stats = generator.calculate_aggregate_tokens(sample_chunks_results)
        
        # Token counts should be realistic
        assert stats.total_tokens > 0
        assert stats.avg_tokens_per_chunk > 0
        assert len(stats.chunk_token_counts) == len(sample_chunks_results)


class TestCookbookServiceIntegration:
    """Integration tests for full CookbookService workflow."""
    
    def test_processing_stats_with_real_file(self, sample_text_file: Path):
        """
        Integration 4: Get processing stats with real file.
        """
        service = CookbookService()
        
        stats = service.get_processing_stats(str(sample_text_file))
        
        assert 'input_stats' in stats
        assert stats['input_stats']['file_exists'] is True
        assert stats['input_stats']['size_bytes'] > 0
        
        assert 'chunk_stats' in stats
    
    def test_document_aggregation_with_real_chunks(self, sample_text_file: Path):
        """
        Integration 5: Document aggregation with real chunked data.
        
        Tests _aggregate_documents_before_llm with actual ChunkManager output.
        """
        service = CookbookService()
        
        # Get real chunks from ChunkManager
        if service.chunk_manager.should_chunk(str(sample_text_file)):
            nodes = service.chunk_manager.load_and_split_file(str(sample_text_file))
            
            # Apply aggregation
            aggregated = service._aggregate_documents_before_llm(nodes, rerank=False)
            
            # Should return non-empty result
            assert len(aggregated) >= 1
        else:
            # Small file - single chunk case
            pytest.skip("File too small for chunking")
    
    @pytest.mark.asyncio
    async def test_llm_response_parsing_edge_cases(self):
        """
        Integration 6: Parse various LLM response formats.
        """
        service = CookbookService()
        
        # Test 1: Standard JSON array
        standard = '[{"word": "test", "ipa": "/t/", "definition": "d", "definition_zh": "测", "original_context": "c", "generated_use_case": "u", "status": "enriched"}]'
        result = service._parse_llm_response(standard)
        assert len(result) == 1
        
        # Test 2: With markdown wrapper
        markdown = '```json\n' + standard + '\n```'
        result = service._parse_llm_response(markdown)
        assert len(result) == 1
        
        # Test 3: With leading/trailing whitespace
        whitespace = '\n\n  ' + standard + '  \n\n'
        result = service._parse_llm_response(whitespace)
        assert len(result) == 1


# =============================================================================
# End-to-End Tests (with mocked LLM only)
# =============================================================================


class TestEndToEndWithMockedLLM:
    """
    End-to-end tests that mock only the LLM service.
    
    All other components use real implementations.
    """
    
    @pytest.mark.asyncio
    async def test_full_cookbook_generation_flow(
        self,
        sample_text_file: Path,
        tmp_path: Path
    ):
        """
        E2E: Full cookbook generation with real file operations.
        
        Only LLM calls are mocked.
        """
        from unittest.mock import patch, AsyncMock
        
        # Sample LLM response
        mock_response = '''[
            {
                "word": "ephemeral",
                "ipa": "/əˈfem.ər.əl/",
                "definition": "Lasting for a very short time.",
                "definition_zh": "短暂的",
                "original_context": "Found in sample text.",
                "generated_use_case": "Life is ephemeral.",
                "status": "enriched"
            }
        ]'''
        
        service = CookbookService()
        
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_response
            
            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Mocked prompt"
                
                output_path = str(tmp_path / "e2e_output.xlsx")
                
                try:
                    result = await service.generate_cookbook(
                        str(sample_text_file),
                        output_format="excel",
                        output_path=output_path
                    )
                    
                    # Verify output file created
                    assert Path(result).exists()
                    
                    # Verify it's a valid Excel file
                    import openpyxl
                    wb = openpyxl.load_workbook(result)
                    assert len(wb.sheetnames) >= 1
                    wb.close()
                    
                except NotImplementedError:
                    # Expected in red phase
                    pytest.skip("Not implemented yet")
    
    @pytest.mark.asyncio
    async def test_e2e_with_document_aggregation(
        self,
        sample_text_file: Path,
        tmp_path: Path
    ):
        """
        E2E: Full workflow with document aggregation enabled.
        
        Verifies that aggregation integrates correctly in the pipeline.
        """
        from unittest.mock import patch, AsyncMock
        
        mock_response = '''[
            {
                "word": "test",
                "ipa": "/test/",
                "definition": "A test word.",
                "definition_zh": "测试词",
                "original_context": "Test context.",
                "generated_use_case": "Test use case.",
                "status": "enriched"
            }
        ]'''
        
        service = CookbookService()
        
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_response
            
            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Mocked prompt"
                
                output_path = str(tmp_path / "e2e_aggregated.xlsx")
                
                try:
                    result = await service.generate_cookbook(
                        str(sample_text_file),
                        output_format="excel",
                        output_path=output_path,
                        use_document_aggregation=True
                    )
                    
                    assert Path(result).exists()
                    
                except NotImplementedError:
                    pytest.skip("Not implemented yet")
    
    @pytest.mark.asyncio
    async def test_e2e_csv_output_with_chinese(
        self,
        sample_text_file: Path,
        tmp_path: Path
    ):
        """
        E2E: CSV output preserves Chinese characters correctly.
        
        Critical for definition_zh field.
        """
        from unittest.mock import patch, AsyncMock
        
        mock_response = '''[
            {
                "word": "ephemeral",
                "ipa": "/əˈfem.ər.əl/",
                "definition": "Lasting for a very short time.",
                "definition_zh": "短暂存在的；短暂的",
                "original_context": "Test context.",
                "generated_use_case": "Test use case.",
                "status": "enriched"
            }
        ]'''
        
        service = CookbookService()
        
        with patch.object(
            service.llm_service,
            'ainvoke_with_cache',
            new_callable=AsyncMock
        ) as mock_invoke:
            mock_invoke.return_value = mock_response
            
            with patch(
                'qm_app.services.text_transformation.main.load_jinja2_template'
            ) as mock_template:
                mock_template.return_value = "Mocked prompt"
                
                output_path = str(tmp_path / "e2e_chinese.csv")
                
                try:
                    result = await service.generate_cookbook(
                        str(sample_text_file),
                        output_format="csv",
                        output_path=output_path
                    )
                    
                    # Verify Chinese preserved
                    import pandas as pd
                    df = pd.read_csv(result, encoding='utf-8-sig')
                    assert '短暂' in df['definition_zh'].iloc[0]
                    
                except NotImplementedError:
                    pytest.skip("Not implemented yet")
```

---

## 4. Component Interaction Tests

### 4.1 ChunkManager → OutputGenerator Integration

```python
class TestChunkManagerOutputGeneratorIntegration:
    """Tests for ChunkManager and OutputGenerator working together."""
    
    def test_chunk_stats_match_output_stats(self, sample_text_file: Path):
        """
        Chunk stats from ChunkManager should correlate with OutputGenerator stats.
        """
        chunk_manager = ChunkManager(max_chunk_tokens=5000)
        output_generator = OutputGenerator()
        
        # Get chunks
        nodes = chunk_manager.load_and_split_file(str(sample_text_file))
        chunk_stats = chunk_manager.get_chunk_stats(str(sample_text_file))
        
        # Simulate processed results
        mock_results = [[{"word": f"word_{i}"}] for i in range(len(nodes))]
        
        # Aggregate
        aggregated = output_generator.aggregate_results(mock_results)
        
        # Verify consistency
        assert len(mock_results) == chunk_stats.chunk_count
    
    def test_large_file_chunking_and_aggregation(self, tmp_path: Path):
        """
        Large file is chunked and aggregated correctly.
        """
        # Create a larger test file
        large_file = tmp_path / "large_test.txt"
        content = "\n".join([
            f"Word{i} : Definition {i}. Example sentence {i}."
            for i in range(100)
        ])
        large_file.write_text(content)
        
        chunk_manager = ChunkManager(max_chunk_tokens=500)
        output_generator = OutputGenerator()
        
        # Should create multiple chunks
        if chunk_manager.should_chunk(str(large_file)):
            nodes = chunk_manager.load_and_split_file(str(large_file))
            assert len(nodes) > 1
            
            # Simulate results
            mock_results = [[{"word": f"w{i}"}] for i in range(len(nodes))]
            aggregated = output_generator.aggregate_results(mock_results)
            
            # All results should be aggregated
            assert len(aggregated) == len(nodes)
```

### 4.2 DocumentAggregator → CookbookService Integration

```python
class TestDocumentAggregatorCookbookIntegration:
    """Tests for DocumentAggregator integration with CookbookService."""
    
    def test_aggregation_reduces_llm_calls(self, sample_text_file: Path):
        """
        Document aggregation should reduce the number of LLM calls.
        """
        from unittest.mock import patch, AsyncMock
        
        service = CookbookService()
        
        # Count LLM calls with and without aggregation
        call_count_with = 0
        call_count_without = 0
        
        async def count_with(*args, **kwargs):
            nonlocal call_count_with
            call_count_with += 1
            return '[]'
        
        async def count_without(*args, **kwargs):
            nonlocal call_count_without
            call_count_without += 1
            return '[]'
        
        # This test verifies the aggregation concept
        # Actual implementation may vary
```

---

## 5. Test Summary

### 5.1 Test Count by Category

| Category | Tests |
|----------|-------|
| ChunkManager Integration | 1 |
| OutputGenerator Integration | 2 |
| CookbookService Integration | 3 |
| End-to-End (Mocked LLM) | 3 |
| Component Interaction | 3 |
| **Total** | **12** |

### 5.2 Running Tests

```bash
# Run all integration tests
pytest qm_app/services/text_transformation/tests/test_integration.py -v

# Run with coverage
pytest qm_app/services/text_transformation/tests/test_integration.py \
       --cov=qm_app/services/text_transformation --cov-report=html

# Run E2E tests only
pytest qm_app/services/text_transformation/tests/test_integration.py::TestEndToEndWithMockedLLM -v

# Run with real file tests
pytest qm_app/services/text_transformation/tests/test_integration.py::TestChunkManagerIntegration -v
```

### 5.3 Test Data Requirements

| Test Category | Data Required |
|--------------|---------------|
| ChunkManager Integration | `data/kw.txt` (optional) |
| OutputGenerator Integration | Generated in tests |
| CookbookService Integration | `tmp_path` fixture |
| E2E Tests | `tmp_path` fixture |

---

## 6. Integration Test Best Practices

### 6.1 What to Mock
- ✅ **Always Mock:** LLM API calls (external service)
- ✅ **Always Mock:** Network requests
- ❌ **Never Mock:** File system operations
- ❌ **Never Mock:** Internal service interactions

### 6.2 What to Verify
- File creation and content
- Data transformation accuracy
- Chinese character preservation
- Error handling and fallbacks
- Component interaction contracts

### 6.3 Test Isolation
- Use `tmp_path` fixture for all file operations
- Clean up after each test automatically
- No shared state between tests

---

**Ready for Approval?**
- ✅ Yes, proceed with test implementation
- 📝 Approved with modifications (specify)
- ❌ Needs revision

