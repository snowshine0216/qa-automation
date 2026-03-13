# Chunk Manager Implementation Plan (UPDATED)

**Date:** 2026-01-01  
**Status:** Draft - Awaiting Approval  
**Module:** Section 3.2 (Chunk Manager - LlamaIndex-based)  
**Approach:** Test-Driven Development (TDD)  
**Update:** Using LlamaIndex `SimpleDirectoryReader` and node parsers

---

## 1. Overview

This document outlines the TDD implementation for:

- **3.2 Chunk Manager Module** (`chunk_manager.py`) - **LlamaIndex-based** with parameterized split strategies

**Note:** Input handling is performed directly by LlamaIndex's `SimpleDirectoryReader`, so no separate Input Handler module is needed.

### 1.1 Key Design Principles

- **TDD First:** Write tests before implementation
- **Functional Style:** Chunk splitting strategy is parameterized as functions
- **LlamaIndex Integration:** Use `SimpleDirectoryReader` for loading, node parsers for splitting
- **ConfigurationService Integration:** All settings managed via `text_transformation.yaml`
- **Edge Case Coverage:** Comprehensive test cases for boundary conditions
- **Bare Minimum Mocks:** At least 2 mocks for Chunk Manager module

---

## 1.2 Configuration Management

All service settings are managed through `ConfigurationService` using the configuration file:

**File Location:** `config/text_transformation.yaml`

**Configuration Structure:**

```yaml
english_cook_book:
  # Chunking Strategy Configuration
  chunking:
    max_chunk_tokens: 80000 # Maximum tokens per chunk
    chunk_overlap_tokens: 0 # Overlap tokens between chunks (0 for no overlap)
    min_chunk_tokens: 1000 # Minimum chunk size (merge if smaller)
    default_strategy: "sentence" # Options: "sentence", "token", "markdown"

  # LLM Service Configuration
  llm:
    cache_enabled: true
    cache_ttl_seconds: 86400 # 24 hours
    cache_key_prefix: "cookbook"

  # Processing Configuration
  processing:
    max_concurrent_chunks: 3 # Parallel chunk processing limit

  # Output Configuration
  output:
    default_format: "excel" # Options: "excel", "csv"
    output_directory: "qm_app/services/text_transformation/output/"
    include_stats_sheet: true # Add statistics sheet in Excel output

  # Token Counting
  tokenizer:
    encoding: "cl100k_base" # tiktoken encoding for GPT-4/Claude
    safety_margin: 1.2 # Multiply token count by this for safety
```

---

## 2. Chunk Manager Module - LlamaIndex Integration

**Decision:** Use LlamaIndex's `SimpleDirectoryReader` directly for file loading. The `ChunkManager` focuses solely on chunking logic using parameterized split strategies.

LlamaIndex `SimpleDirectoryReader` handles:

- UTF-8 encoding
- File reading
- Binary file detection
- Special character support

No separate Input Handler module is needed.

### 2.1 Parameterized Split Strategy (Functional Style)

**Core Design:** Split strategy is a **function parameter** that accepts `List[Document]` and returns `List[BaseNode]`.

#### 2.1.1 Split Strategy Function Type

**Design Decision:** Split strategy functions are organized in a dedicated `utils` folder for better modularity and extensibility.

**File Structure:**

```
qm_app/services/text_transformation/
├── utils/
│   ├── __init__.py
│   └── split_strategies.py    # Contains all split strategy implementations
├── chunk_manager.py
└── models/
    └── chunk_stats.py
```

**File Location:** `qm_app/services/text_transformation/utils/split_strategies.py`

```python
"""
Split strategy functions for chunk management.

This module contains various text splitting strategies that can be used
by the ChunkManager for dividing documents into chunks.
"""

from typing import Callable, List
from llama_index.core import Document
from llama_index.core.schema import BaseNode
from llama_index.core.node_parser import (
    SentenceSplitter,
    TokenTextSplitter,
    MarkdownNodeParser
)

# Type alias for split strategy - accepts Documents, returns Nodes
SplitStrategy = Callable[[List[Document], int, int], List[BaseNode]]


def sentence_split_strategy(documents: List[Document], max_tokens: int, overlap: int) -> List[BaseNode]:
    """
    Split by sentences using LlamaIndex SentenceSplitter.

    This strategy preserves sentence boundaries, making it ideal for
    maintaining semantic coherence in chunks.

    Args:
        documents: List of Document objects from SimpleDirectoryReader
        max_tokens: Maximum tokens per chunk
        overlap: Overlap tokens between chunks

    Returns:
        List of BaseNode objects (TextNode instances)
    """
    splitter = SentenceSplitter(
        chunk_size=max_tokens,
        chunk_overlap=overlap
    )
    nodes = splitter.get_nodes_from_documents(documents)
    return nodes


def token_split_strategy(documents: List[Document], max_tokens: int, overlap: int) -> List[BaseNode]:
    """
    Split by fixed token count using TokenTextSplitter.

    This strategy creates uniformly sized chunks based on token count,
    useful when consistent chunk sizes are more important than semantic boundaries.

    Args:
        documents: List of Document objects
        max_tokens: Maximum tokens per chunk
        overlap: Overlap tokens between chunks

    Returns:
        List of BaseNode objects
    """
    splitter = TokenTextSplitter(
        chunk_size=max_tokens,
        chunk_overlap=overlap
    )
    nodes = splitter.get_nodes_from_documents(documents)
    return nodes


def markdown_split_strategy(documents: List[Document], max_tokens: int, overlap: int) -> List[BaseNode]:
    """
    Split markdown by headers using MarkdownNodeParser.

    This strategy respects markdown structure, splitting on headers to
    maintain document hierarchy and context.

    Args:
        documents: List of Document objects
        max_tokens: Not used (splits by headers)
        overlap: Not used

    Returns:
        List of BaseNode objects

    Note:
        This strategy ignores max_tokens and overlap parameters,
        as it splits based on markdown header structure.
    """
    splitter = MarkdownNodeParser()
    nodes = splitter.get_nodes_from_documents(documents)
    return nodes


# Strategy registry for easy lookup and extension
SPLIT_STRATEGIES = {
    'sentence': sentence_split_strategy,
    'token': token_split_strategy,
    'markdown': markdown_split_strategy,
}


def get_strategy_by_name(name: str) -> SplitStrategy:
    """
    Get a split strategy function by name.

    Args:
        name: Strategy name ('sentence', 'token', or 'markdown')

    Returns:
        Split strategy function

    Raises:
        ValueError: If strategy name is not recognized
    """
    if name not in SPLIT_STRATEGIES:
        available = ', '.join(SPLIT_STRATEGIES.keys())
        raise ValueError(
            f"Unknown strategy '{name}'. Available strategies: {available}"
        )
    return SPLIT_STRATEGIES[name]
```

**Utils Package Init:** `qm_app/services/text_transformation/utils/__init__.py`

```python
"""
Utilities for text transformation service.

This package contains helper functions and utilities for text chunking
and transformation operations.
"""

from qm_app.services.text_transformation.utils.split_strategies import (
    SplitStrategy,
    sentence_split_strategy,
    token_split_strategy,
    markdown_split_strategy,
    SPLIT_STRATEGIES,
    get_strategy_by_name,
)

__all__ = [
    'SplitStrategy',
    'sentence_split_strategy',
    'token_split_strategy',
    'markdown_split_strategy',
    'SPLIT_STRATEGIES',
    'get_strategy_by_name',
]
```

**Benefits of Utils Folder Structure:**

- **Modularity:** Split strategies are separated from the main ChunkManager logic
- **Extensibility:** Easy to add new strategies by adding functions to `split_strategies.py`
- **Discoverability:** Strategy registry (`SPLIT_STRATEGIES`) makes it easy to see all available options
- **Testability:** Strategies can be tested independently from ChunkManager
- **Maintainability:** Clear separation of concerns and single responsibility
- **Reusability:** Strategies can be imported and used by other modules if needed

````

#### 2.1.2 ChunkManager with LlamaIndex Integration

**File Location:** `qm_app/services/text_transformation/chunk_manager.py`

```python
from typing import List, Optional
from llama_index.core import SimpleDirectoryReader, Document
from llama_index.core.schema import BaseNode
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.text_transformation.models.chunk_stats import ChunkStats
from qm_app.services.text_transformation.utils.split_strategies import (
    SplitStrategy,
    get_strategy_by_name,
)

class ChunkManager:
    def __init__(
        self,
        max_chunk_tokens: Optional[int] = None,
        chunk_overlap_tokens: Optional[int] = None,
        split_strategy: Optional[SplitStrategy] = None,
        config_service: Optional[ConfigurationService] = None
    ):
        """
        Initialize ChunkManager with LlamaIndex and ConfigurationService.

        Args:
            max_chunk_tokens: Override config value
            chunk_overlap_tokens: Override config value
            split_strategy: Custom split strategy function
            config_service: ConfigurationService instance
        """
        # Load configuration
        self.config_service = config_service or ConfigurationService()

        # Load values from config with optional overrides
        self.max_chunk_tokens = max_chunk_tokens or self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.max_chunk_tokens',
            default=80000
        )

        self.chunk_overlap_tokens = chunk_overlap_tokens or self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.chunk_overlap_tokens',
            default=0
        )

        # Initialize LLMService for token counting
        cache_enabled = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.llm.cache_enabled',
            default=True
        )
        self.llm_service = LLMService(cache_enabled=cache_enabled)

        # Determine split strategy
        if split_strategy:
            self.split_strategy = split_strategy
        else:
            strategy_name = self.config_service.get_value(
                'text_transformation',
                'english_cook_book.chunking.default_strategy',
                default='sentence'
            )
            # Use the utility function from split_strategies module
            self.split_strategy = get_strategy_by_name(strategy_name)

    def load_and_split_file(self, file_path: str) -> List[BaseNode]:
        """
        Load a text file using LlamaIndex and split into nodes.

        Args:
            file_path: Path to the text file

        Returns:
            List of BaseNode objects (chunks)
        """
        # Load file using LlamaIndex SimpleDirectoryReader
        reader = SimpleDirectoryReader(input_files=[file_path])
        documents = reader.load_data()

        # Split documents into nodes using strategy
        nodes = self.split_strategy(
            documents,
            self.max_chunk_tokens,
            self.chunk_overlap_tokens
        )

        return nodes

    def should_chunk(self, file_path: str) -> bool:
        """
        Determine if file needs chunking based on token count.

        Args:
            file_path: Path to the text file

        Returns:
            True if file exceeds max_chunk_tokens
        """
        # Load file
        reader = SimpleDirectoryReader(input_files=[file_path])
        documents = reader.load_data()

        # Count tokens in all documents
        total_text = " ".join([doc.text for doc in documents])
        token_count = self.llm_service.count_tokens(total_text)

        return token_count > self.max_chunk_tokens

    def get_chunk_count(self, file_path: str) -> int:
        """
        Calculate how many chunks the file will be split into.

        Args:
            file_path: Path to the text file

        Returns:
            Number of chunks
        """
        nodes = self.load_and_split_file(file_path)
        return len(nodes)

    def get_chunk_stats(self, file_path: str) -> ChunkStats:
        """
        Get detailed statistics about chunking.

        Args:
            file_path: Path to the text file

        Returns:
            ChunkStats instance with detailed chunk statistics
        """
        nodes = self.load_and_split_file(file_path)

        # Calculate token counts for each chunk
        chunk_tokens = [self.llm_service.count_tokens(node.text) for node in nodes]
        total_tokens = sum(chunk_tokens)

        return ChunkStats(
            total_tokens=total_tokens,
            chunk_count=len(nodes),
            avg_tokens_per_chunk=total_tokens // len(nodes) if nodes else 0,
            max_tokens_per_chunk=max(chunk_tokens) if chunk_tokens else 0,
            min_tokens_per_chunk=min(chunk_tokens) if chunk_tokens else 0,
            chunks_preview=[node.text[:100] + "..." for node in nodes[:3]]
        )
````

### 2.2 ChunkStats Datamodel

**File Location:** `qm_app/services/text_transformation/models/chunk_stats.py`

The `ChunkStats` dataclass provides a type-safe, structured representation of chunk statistics:

```python
from dataclasses import dataclass
from typing import List

@dataclass
class ChunkStats:
    """
    Statistics for text chunking operations.

    Attributes:
        total_tokens: Total number of tokens across all chunks
        chunk_count: Number of chunks created
        avg_tokens_per_chunk: Average tokens per chunk
        max_tokens_per_chunk: Maximum tokens in any chunk
        min_tokens_per_chunk: Minimum tokens in any chunk
        chunks_preview: Preview of the first few chunks (first 100 chars each)
    """
    total_tokens: int
    chunk_count: int
    avg_tokens_per_chunk: int
    max_tokens_per_chunk: int
    min_tokens_per_chunk: int
    chunks_preview: List[str]

    def to_dict(self) -> dict:
        """Convert to dictionary format for backwards compatibility."""
        return {
            'total_tokens': self.total_tokens,
            'chunk_count': self.chunk_count,
            'avg_tokens_per_chunk': self.avg_tokens_per_chunk,
            'max_tokens_per_chunk': self.max_tokens_per_chunk,
            'min_tokens_per_chunk': self.min_tokens_per_chunk,
            'chunks_preview': self.chunks_preview
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'ChunkStats':
        """Create from dictionary format."""
        return cls(
            total_tokens=data['total_tokens'],
            chunk_count=data['chunk_count'],
            avg_tokens_per_chunk=data['avg_tokens_per_chunk'],
            max_tokens_per_chunk=data['max_tokens_per_chunk'],
            min_tokens_per_chunk=data['min_tokens_per_chunk'],
            chunks_preview=data['chunks_preview']
        )
```

**Benefits:**

- **Type Safety:** IDE autocomplete and type checking
- **Immutability Option:** Using frozen=True for thread safety
- **Serialization:** Easy conversion to/from dictionaries
- **Documentation:** Clear field descriptions via docstrings
- **Testability:** Easier to assert on specific attributes

### 2.3 TDD Test Plan

**File:** `qm_app/services/text_transformation/tests/test_chunk_manager.py`

#### Test Suite Structure

```
qm_app/services/text_transformation/tests/
├── __init__.py
├── conftest.py              # Shared fixtures (mock_config, file fixtures)
└── test_chunk_manager.py    # Unit tests for ChunkManager
```

class TestChunkManager: # Happy Path Tests
test_load_and_split_small_file()
test_load_and_split_large_file()
test_should_chunk_small_file()
test_should_chunk_large_file()
test_get_chunk_count()
test_get_chunk_stats()
test_custom_strategy()

    # Edge Case Tests
    test_empty_file()
    test_single_sentence_file()
    test_exact_token_boundary()
    test_overlap_zero()
    test_unicode_file()
    test_very_large_file()

    # Strategy Tests
    test_sentence_strategy()
    test_token_strategy()
    test_markdown_strategy()

````

#### 2.2.1 Happy Path Test Cases

**Test 1: Load and Split Small File**
```python
def test_load_and_split_small_file(tmp_path):
    """Small file should load and split correctly."""
    test_file = tmp_path / "small.txt"
    test_file.write_text("Sentence one. Sentence two.")

    manager = ChunkManager(max_chunk_tokens=1000)
    nodes = manager.load_and_split_file(str(test_file))

    assert len(nodes) >= 1
    assert all(isinstance(node, BaseNode) for node in nodes)
    assert all(node.text for node in nodes)  # No empty nodes
````

**Test 2: Should Chunk - Small File**

```python
def test_should_chunk_small_file(tmp_path):
    """Small file should not need chunking."""
    test_file = tmp_path / "small.txt"
    test_file.write_text("Short text. " * 10)

    manager = ChunkManager(max_chunk_tokens=10000)

    assert manager.should_chunk(str(test_file)) is False
```

**Test 3: Should Chunk - Large File**

```python
def test_should_chunk_large_file(tmp_path):
    """Large file should need chunking."""
    test_file = tmp_path / "large.txt"
    test_file.write_text("Long sentence. " * 1000)

    manager = ChunkManager(max_chunk_tokens=100)

    assert manager.should_chunk(str(test_file)) is True
```

**Test 4: Get Chunk Stats**

```python
def test_get_chunk_stats(tmp_path):
    """Test detailed chunk statistics."""
    test_file = tmp_path / "test.txt"
    test_file.write_text("Test sentence. " * 100)

    manager = ChunkManager(max_chunk_tokens=200)
    stats = manager.get_chunk_stats(str(test_file))

    assert isinstance(stats, ChunkStats)
    assert stats.total_tokens > 0
    assert stats.chunk_count > 0
    assert stats.avg_tokens_per_chunk > 0
    assert stats.max_tokens_per_chunk >= stats.min_tokens_per_chunk
    assert len(stats.chunks_preview) <= 3
```

**Test 5: Custom Strategy**

```python
def test_custom_strategy(tmp_path):
    """Test using a custom split strategy."""
    def custom_strategy(docs, max_tokens, overlap):
        # Simple custom strategy
        splitter = TokenTextSplitter(chunk_size=50, chunk_overlap=0)
        return splitter.get_nodes_from_documents(docs)

    test_file = tmp_path / "test.txt"
    test_file.write_text("Test text. " * 50)

    manager = ChunkManager(split_strategy=custom_strategy)
    nodes = manager.load_and_split_file(str(test_file))

    assert len(nodes) > 1
```

#### 2.2.2 Edge Case Test Cases

**Edge 1: Empty File**

```python
def test_empty_file(tmp_path):
    """Empty file should return empty or single empty node."""
    test_file = tmp_path / "empty.txt"
    test_file.write_text("")

    manager = ChunkManager()
    nodes = manager.load_and_split_file(str(test_file))

    # LlamaIndex may return empty list or single node with empty text
    assert len(nodes) <= 1
```

**Edge 2: Overlap Zero**

```python
def test_overlap_zero(tmp_path):
    """Zero overlap should not cause errors."""
    test_file = tmp_path / "test.txt"
    test_file.write_text("Sentence. " * 50)

    manager = ChunkManager(chunk_overlap_tokens=0)
    nodes = manager.load_and_split_file(str(test_file))

    assert all(node.text for node in nodes)
```

**Edge 3: Unicode File**

```python
def test_unicode_file(tmp_path):
    """Unicode content should be handled correctly."""
    test_file = tmp_path / "unicode.txt"
    test_file.write_text("中文测试。Emoji 🚀 test. " * 20, encoding='utf-8')

    manager = ChunkManager(max_chunk_tokens=100)
    nodes = manager.load_and_split_file(str(test_file))

    assert all(node.text for node in nodes)
    # Verify content preservation
    combined = "".join([node.text for node in nodes])
    assert "中文" in combined
    assert "🚀" in combined
```

#### 2.2.3 Strategy-Specific Tests

**Test 1: Sentence Strategy**

```python
from qm_app.services.text_transformation.utils.split_strategies import sentence_split_strategy

def test_sentence_strategy(tmp_path):
    """Sentence strategy should split by sentences."""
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
```

**Test 2: Token Strategy**

```python
from qm_app.services.text_transformation.utils.split_strategies import token_split_strategy

def test_token_strategy(tmp_path):
    """Token strategy should split by token count."""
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
    assert max(token_counts) - min(token_counts) < 30
```

**Test 3: Markdown Strategy**

```python
from qm_app.services.text_transformation.utils.split_strategies import markdown_split_strategy

def test_markdown_strategy(tmp_path):
    """Markdown strategy should split by headers."""
    test_file = tmp_path / "markdown.md"
    test_file.write_text("""
# Header 1
Content 1

## Header 2
Content 2

### Header 3
Content 3
""")

    manager = ChunkManager(split_strategy=markdown_split_strategy)
    nodes = manager.load_and_split_file(str(test_file))

    assert len(nodes) >= 1
```

#### 2.2.4 Bare Minimum Mocks

**Mock 1: SimpleDirectoryReader**

```python
@patch('llama_index.core.SimpleDirectoryReader')
def test_with_mocked_reader(mock_reader):
    """Mock SimpleDirectoryReader to test document loading."""
    mock_doc = Document(text="Mocked document text")
    mock_reader.return_value.load_data.return_value = [mock_doc]

    manager = ChunkManager()
    nodes = manager.load_and_split_file("/mocked/file.txt")

    assert len(nodes) >= 1
```

**Mock 2: LLMService Tokenizer**

```python
@patch('qm_app.services.llm.llm_service.LLMService')
def test_with_mocked_tokenizer(mock_llm):
    """Mock tokenizer to control token counting."""
    mock_tokenizer = MagicMock()
    mock_tokenizer.encode.return_value = [1] * 150  # 150 tokens
    mock_llm.return_value.tokenizer = mock_tokenizer
    mock_llm.return_value.count_tokens.return_value = 150

    # Test should_chunk logic with mocked tokens
    # (Need to mock SimpleDirectoryReader too for complete test)
```

**Mock 3: ConfigurationService**

```python
@patch('qm_app.services.configuration_service.configuration_service.ConfigurationService')
def test_with_mocked_config(mock_config_service):
    """Mock ConfigurationService to test config loading."""
    mock_config = MagicMock()
    mock_config.get_value.side_effect = lambda cfg, key, default: {
        'english_cook_book.chunking.max_chunk_tokens': 5000,
        'english_cook_book.chunking.chunk_overlap_tokens': 0,
        'english_cook_book.chunking.default_strategy': 'token',
    }.get('.'.join(key.split('.')[-3:]), default)

    mock_config_service.return_value = mock_config

    manager = ChunkManager(config_service=mock_config)

    assert manager.max_chunk_tokens == 5000
    assert manager.chunk_overlap_tokens == 0
```

---

## 3. Implementation Checklist

### Phase 1: Chunk Manager (LlamaIndex-based)

- [ ] Create `utils` folder structure
- [ ] Create `utils/__init__.py`
- [ ] Create `utils/split_strategies.py` with `SplitStrategy` type
- [ ] Implement 3 split strategy functions in utils
- [ ] Implement `get_strategy_by_name()` helper function
- [ ] Create `ChunkStats` datamodel
- [ ] Write all 18+ test cases
- [ ] Run tests (Red phase)
- [ ] Implement `ChunkManager` with LlamaIndex
- [ ] Implement `load_and_split_file()`
- [ ] Implement `should_chunk()`
- [ ] Implement `get_chunk_count()`
- [ ] Implement `get_chunk_stats()` returning `ChunkStats`
- [ ] Run tests (Green phase)
- [ ] Refactor for code quality

### Phase 2: Configuration

- [ ] Create `text_transformation.yaml` (DONE)
- [ ] Test ConfigurationService integration

---

## 4. Success Criteria

**Chunk Manager:**

- ✅ All 18+ tests pass
- ✅ Code coverage > 95%
- ✅ Split strategy is parameterized
- ✅ LlamaIndex properly integrated
- ✅ Returns BaseNode objects from splits
- ✅ ConfigurationService integrated
- ✅ 3+ mocks implemented
- ✅ 3+ split strategies available

---

## 5. Key Changes from Original Plan

1. **Removed Input Handler Module:** LlamaIndex `SimpleDirectoryReader` handles all file loading directly
2. **Node-based Returns:** Strategies return `List[BaseNode]` not `List[str]`
3. **Document Input:** Strategies accept `List[Document]` from SimpleDirectoryReader
4. **Updated Strategy Names:** `sentence`, `token`, `markdown` (removed `paragraph`, `fixed_size`)
5. **Zero Overlap Default:** Changed from 100 to 0 in config
6. **Utils Folder Structure:** Split strategies organized in `utils/split_strategies.py` for better modularity and extensibility
7. **ChunkStats Dataclass:** Using type-safe dataclass instead of dictionary for chunk statistics
8. **Strategy Registry:** Added `SPLIT_STRATEGIES` dictionary and `get_strategy_by_name()` helper for easy strategy lookup

---

**Ready for Approval?**

- ✅ Yes, proceed with implementation
- 📝 Approved with modifications (specify)
- ❌ Needs revision
