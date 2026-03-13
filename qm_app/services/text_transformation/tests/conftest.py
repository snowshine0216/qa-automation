"""
Shared fixtures for text transformation service tests.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock


# =============================================================================
# Mock Fixtures
# =============================================================================


@pytest.fixture
def mock_config_service():
    """Mock ConfigurationService with default values."""
    mock = MagicMock()

    def get_value_side_effect(config_name, key_path, default=None):
        config_values = {
            'english_cook_book.llm.cache_enabled': True,
            'english_cook_book.processing.max_concurrent_chunks': 3,
            'english_cook_book.chunking.max_chunk_tokens': 80000,
            'english_cook_book.chunking.chunk_overlap_tokens': 0,
            'english_cook_book.chunking.default_strategy': 'sentence',
            'english_cook_book.output.default_format': 'excel',
            'english_cook_book.output.output_directory': 'output/',
            'english_cook_book.output.include_stats_sheet': True,
            # Aggregation config for CookbookService
            'english_cook_book.aggregation.max_tokens_per_batch': 80000,
            'english_cook_book.aggregation.batch_order': 'sequential',
        }
        return config_values.get(key_path, default)

    mock.get_value.side_effect = get_value_side_effect
    return mock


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


# =============================================================================
# File Fixtures
# =============================================================================


@pytest.fixture
def sample_text_file(tmp_path: Path) -> Path:
    """Create a sample text file for testing (from MAIN_TESTS.md)."""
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
def small_text_file(tmp_path: Path) -> Path:
    """Create a small text file for testing."""
    file_path = tmp_path / "small.txt"
    file_path.write_text("Sentence one. Sentence two. Sentence three.")
    return file_path


@pytest.fixture
def large_text_file(tmp_path: Path) -> Path:
    """Create a large text file that requires chunking."""
    file_path = tmp_path / "large.txt"
    # Generate enough content to exceed typical token limits
    content = "This is a longer sentence with more words. " * 1000
    file_path.write_text(content)
    return file_path


@pytest.fixture
def empty_file(tmp_path: Path) -> Path:
    """Create an empty text file."""
    file_path = tmp_path / "empty.txt"
    file_path.write_text("")
    return file_path


@pytest.fixture
def unicode_file(tmp_path: Path) -> Path:
    """Create a file with unicode and emoji content."""
    file_path = tmp_path / "unicode.txt"
    content = "Chinese text. 中文测试. Emoji test 🚀. Japanese text. " * 20
    file_path.write_text(content, encoding='utf-8')
    return file_path


@pytest.fixture
def markdown_file(tmp_path: Path) -> Path:
    """Create a markdown file with headers."""
    file_path = tmp_path / "markdown.md"
    content = """# Header 1
Content for section 1.

## Header 2
Content for section 2.

### Header 3
Content for section 3.

## Another Section
More content here.
"""
    file_path.write_text(content)
    return file_path


@pytest.fixture
def single_sentence_file(tmp_path: Path) -> Path:
    """Create a file with a single sentence."""
    file_path = tmp_path / "single.txt"
    file_path.write_text("This is a single sentence.")
    return file_path


# =============================================================================
# Output Generator & Document Aggregation Fixtures
# =============================================================================


from typing import List, Dict, Any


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
