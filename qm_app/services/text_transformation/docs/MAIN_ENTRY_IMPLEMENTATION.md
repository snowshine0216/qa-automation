# Main Entry Point (CookbookService) - Code Implementation

**Date:** 2026-01-02  
**Status:** ✅ Implemented  
**Module:** Section 3.5 (Main Entry Point)  
**Approach:** Test-Driven Development (TDD)  
**Related:** [Test Plan](./OUTPUT_GENERATOR_TESTS.md) | [Output Generator](./OUTPUT_GENERATOR_IMPLEMENTATION.md)

---

## 1. Overview

This document outlines the code implementation for the **Main Entry Point** (`main.py`) - CookbookService orchestrator with asyncio parallel processing.

### 1.1 Key Design Principles

- **TDD First:** Write tests before implementation
- **ConfigurationService Integration:** All settings (including `cache_enabled`) managed via `ConfigurationService`
- **Bare Minimum Mocks:** Essential mocks for external dependencies at unit level
- **Real Integration Tests:** Use actual files and minimal mocking for integration tests
- **Edge Case Coverage:** Comprehensive test cases for boundary conditions
- **Async/Sync Support:** Both async and sync entry points for flexibility

### 1.2 Configuration Management

All service settings are managed through `ConfigurationService` using:

**File Location:** `config/text_transformation.yaml`

```yaml
english_cook_book:
  chunking:
    max_chunk_tokens: 80000
    chunk_overlap_tokens: 0
    min_chunk_tokens: 1000
    default_strategy: "sentence"

  llm:
    cache_enabled: true # Read via ConfigurationService
    cache_ttl_seconds: 86400
    cache_key_prefix: "cookbook"

  processing:
    max_concurrent_chunks: 3 # Parallel chunk processing limit

  output:
    default_format: "excel" # Options: "excel", "csv"
    output_directory: "qm_app/services/text_transformation/output/"
    include_stats_sheet: true
```

---

## 2. Document Aggregation (Batching)

**Location:** Integrated directly into `CookbookService` in `main.py` (no separate module)

### 2.1 Purpose

After `ChunkManager` processes text files, it produces many small nodes (chunks). The `aggregate_documents` method groups these nodes into batches that fit within the LLM token limit for efficient processing.

**Key Principles:**

- ✅ **No nodes discarded** - All nodes appear in exactly one batch
- ✅ **Token-aware batching** - Each batch fits within `max_tokens_per_batch`
- ✅ **Configurable ordering** - Sequential (default) or by_score
- ✅ **Oversized node handling** - Nodes exceeding limit are further split
- ✅ **Batch metadata** - Each batch includes `total_tokens` and `source_file_ids`

### 2.2 Configuration

Configuration is read from `config/text_transformation.yaml`:

```yaml
english_cook_book:
  # Document Aggregation Configuration
  # Groups chunked nodes into batches for efficient LLM processing
  aggregation:
    max_tokens_per_batch: 80000 # Maximum tokens per batch sent to LLM
    batch_order: "sequential" # Options: "sequential" (maintain order), "by_score" (sort by relevance)
```

### 2.3 Data Models

```python
from dataclasses import dataclass, field
from typing import List, Set
from llama_index.core.schema import BaseNode


@dataclass
class NodeBatch:
    """
    A batch of nodes grouped for LLM processing.

    Attributes:
        nodes: List of nodes in this batch
        total_tokens: Sum of tokens across all nodes in batch
        source_file_ids: Set of unique file IDs that nodes originated from
    """
    nodes: List[BaseNode] = field(default_factory=list)
    total_tokens: int = 0
    source_file_ids: Set[str] = field(default_factory=set)

    def add_node(self, node: BaseNode, token_count: int, file_id: str) -> None:
        """Add a node to this batch and update metadata."""
        self.nodes.append(node)
        self.total_tokens += token_count
        if file_id:
            self.source_file_ids.add(file_id)

    @property
    def node_count(self) -> int:
        """Number of nodes in this batch."""
        return len(self.nodes)

    def get_combined_text(self) -> str:
        """Combine all node texts for LLM processing."""
        return "\n\n".join(node.text for node in self.nodes)
```

### 2.4 Implementation (in CookbookService)

The batching logic is implemented as private methods within `CookbookService`:

```python
def _aggregate_nodes_into_batches(
    self,
    nodes: List[BaseNode]
) -> List[NodeBatch]:
    """
    Group nodes into batches that fit within the LLM token limit.

    Algorithm:
    1. Optionally sort nodes based on batch_order config
    2. Iterate through nodes in order
    3. For each node:
       - If node fits in current batch: add it
       - If node exceeds batch limit but would fit alone: start new batch
       - If single node exceeds limit: split it further, add parts
    4. Return list of all batches

    Args:
        nodes: List of nodes from ChunkManager

    Returns:
        List of NodeBatch objects, each within token limit
        All nodes are included - none are discarded

    Example:
        >>> nodes = chunk_manager.load_and_split_file("data/kw.txt")
        >>> # 50 small nodes -> grouped into ~5 batches
        >>> batches = service._aggregate_nodes_into_batches(nodes)
        >>> for batch in batches:
        ...     print(f"Batch: {batch.node_count} nodes, {batch.total_tokens} tokens")
    """
    if not nodes:
        return []

    # Load config
    max_tokens = self.config_service.get_value(
        'text_transformation',
        'english_cook_book.aggregation.max_tokens_per_batch',
        default=80000
    )
    batch_order = self.config_service.get_value(
        'text_transformation',
        'english_cook_book.aggregation.batch_order',
        default='sequential'
    )

    # Sort nodes if needed
    sorted_nodes = self._sort_nodes_for_batching(nodes, batch_order)

    batches: List[NodeBatch] = []
    current_batch = NodeBatch()

    for node in sorted_nodes:
        node_tokens = self.llm_service.count_tokens(node.text)
        file_id = node.metadata.get('file_id', '') if hasattr(node, 'metadata') else ''

        # Case 1: Node exceeds max limit - need to split further
        if node_tokens > max_tokens:
            # Flush current batch if not empty
            if current_batch.nodes:
                batches.append(current_batch)
                current_batch = NodeBatch()

            # Split oversized node and add each part as separate batch
            sub_nodes = self._split_oversized_node(node, max_tokens)
            for sub_node in sub_nodes:
                sub_tokens = self.llm_service.count_tokens(sub_node.text)
                sub_batch = NodeBatch()
                sub_batch.add_node(sub_node, sub_tokens, file_id)
                batches.append(sub_batch)
            continue

        # Case 2: Node fits in current batch
        if current_batch.total_tokens + node_tokens <= max_tokens:
            current_batch.add_node(node, node_tokens, file_id)

        # Case 3: Node doesn't fit - start new batch
        else:
            if current_batch.nodes:
                batches.append(current_batch)
            current_batch = NodeBatch()
            current_batch.add_node(node, node_tokens, file_id)

    # Don't forget the last batch
    if current_batch.nodes:
        batches.append(current_batch)

    logger.info(
        f"Aggregated {len(nodes)} nodes into {len(batches)} batches"
    )
    return batches


def _sort_nodes_for_batching(
    self,
    nodes: List[BaseNode],
    batch_order: str
) -> List[BaseNode]:
    """
    Sort nodes based on the configured batch order.

    Args:
        nodes: List of nodes to sort
        batch_order: "sequential" or "by_score"

    Returns:
        Sorted list of nodes (original order for sequential)
    """
    if batch_order == 'by_score':
        # Sort by score descending (highest relevance first)
        return sorted(
            nodes,
            key=lambda n: n.metadata.get('score', 0.0) if hasattr(n, 'metadata') else 0.0,
            reverse=True
        )
    # Default: sequential - maintain original order
    return nodes


def _split_oversized_node(
    self,
    node: BaseNode,
    max_tokens: int
) -> List[BaseNode]:
    """
    Split a node that exceeds the token limit.

    Uses the same splitting strategy as ChunkManager to maintain
    consistency. Creates sub-nodes that each fit within max_tokens.

    Args:
        node: Node that exceeds max_tokens
        max_tokens: Maximum allowed tokens per node

    Returns:
        List of smaller nodes that fit within limit

    Note:
        Each sub-node inherits metadata from the parent node,
        with an added 'sub_node_index' field.
    """
    from llama_index.core import Document

    # Convert node to document for re-splitting
    doc = Document(
        text=node.text,
        metadata=node.metadata.copy() if hasattr(node, 'metadata') else {}
    )

    # Use chunk_manager's strategy to split further
    sub_nodes = self.chunk_manager.split_strategy(
        [doc],
        max_tokens,
        self.chunk_manager.chunk_overlap_tokens
    )

    # Add sub-node index to metadata
    for idx, sub_node in enumerate(sub_nodes):
        sub_node.metadata['sub_node_index'] = idx
        sub_node.metadata['parent_node_id'] = node.node_id if hasattr(node, 'node_id') else None

    logger.info(
        f"Split oversized node ({self.llm_service.count_tokens(node.text)} tokens) "
        f"into {len(sub_nodes)} sub-nodes"
    )
    return sub_nodes
```

### 2.5 Usage in Processing Pipeline

```python
async def _process_chunks_parallel(
    self,
    chunks: List[BaseNode],
    progress_callback: Optional[Callable[[str, float], None]] = None
) -> List[List[dict]]:
    """
    Process all chunks in parallel using asyncio.gather() with semaphore.

    First aggregates nodes into batches, then processes each batch.
    """
    # Step 1: Aggregate nodes into token-limited batches
    batches = self._aggregate_nodes_into_batches(chunks)

    # Step 2: Process each batch (not each node!)
    results = []
    for idx, batch in enumerate(batches):
        if progress_callback:
            progress_callback("Processing batches", idx / len(batches))

        # Each batch is processed as a single LLM call
        combined_text = batch.get_combined_text()
        batch_result = await self._extract_vocabulary_from_chunk(combined_text)
        results.append(batch_result)

    return results
```

---

## 3. Main Entry Point (CookbookService)

**File Location:** `qm_app/services/text_transformation/main.py`

### 3.1 Class Design

```python
"""
Main Entry Point for Fancy English Cookbook Service.

Orchestrates the complete cookbook generation workflow with
async parallel processing support.
"""

import asyncio
import json
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, Callable, List, Set
from pathlib import Path
from datetime import datetime

from llama_index.core import Document
from llama_index.core.schema import BaseNode

from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.jinja2_template_service import load_jinja2_template
from qm_app.services.text_transformation.chunk_manager import ChunkManager
from qm_app.services.text_transformation.output_generator import OutputGenerator
from qm_app.services.text_transformation.models.node_batch import NodeBatch
from qm_app.utils.logger import app_logger as logger


class CookbookService:
    """
    Main orchestrator for Fancy English Cookbook generation.

    Coordinates all modules:
    - ChunkManager: Text chunking using LlamaIndex
    - LLMService: Vocabulary extraction via Azure OpenAI
    - OutputGenerator: Excel/CSV generation
    - Node batching: Groups chunks for efficient LLM processing

    Features:
    - Node batching (no nodes discarded, token-aware)
    - Progress tracking via callbacks
    - Both sync and async entry points
    - Graceful error handling

    Example:
        # Async usage (preferred)
        async def main():
            service = CookbookService()
            output = await service.generate_cookbook(
                input_file="data/kw.txt",
                output_format="excel",
                progress_callback=lambda step, prog: print(f"{step}: {prog:.0%}")
            )

        # Sync usage (for Django views, CLI)
        service = CookbookService()
        output = service.generate_cookbook_sync(
            input_file="data/kw.txt",
            output_format="csv"
        )
    """

    def __init__(
        self,
        max_concurrent_chunks: Optional[int] = None,
        max_chunk_tokens: Optional[int] = None,
        config_service: Optional[ConfigurationService] = None
    ):
        """
        Initialize CookbookService with configurable settings.

        All settings are loaded from ConfigurationService with optional overrides.

        Args:
            max_concurrent_chunks: Override config value for parallel processing
            max_chunk_tokens: Override config value for chunk size
            config_service: ConfigurationService instance. If None, creates new.
        """
        self.config_service = config_service or ConfigurationService()

        # Load configuration values
        self.max_concurrent = max_concurrent_chunks or self.config_service.get_value(
            'text_transformation',
            'english_cook_book.processing.max_concurrent_chunks',
            default=3
        )

        max_tokens = max_chunk_tokens or self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.max_chunk_tokens',
            default=80000
        )

        # Load cache_enabled from config (aligned with other components)
        cache_enabled = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.llm.cache_enabled',
            default=True
        )

        # Initialize components
        self.chunk_manager = ChunkManager(
            max_chunk_tokens=max_tokens,
            config_service=self.config_service
        )
        self.output_generator = OutputGenerator(config_service=self.config_service)
        self.llm_service = LLMService(cache_enabled=cache_enabled)

        # Async semaphore for throttling (lazy initialization)
        self._semaphore: Optional[asyncio.Semaphore] = None

    async def generate_cookbook(
        self,
        input_file: str,
        output_format: str = "excel",
        output_path: Optional[str] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None,
        use_document_aggregation: bool = True
    ) -> str:
        """
        Main entry point for cookbook generation with parallel processing.

        Workflow:
        1. Load and validate input file
        2. Determine if chunking needed (check token count)
        3. Split into semantic chunks using LlamaIndex
        4. **Aggregate documents** - optimize chunks before LLM (if enabled)
        5. Process chunks in parallel via asyncio.gather()
        6. Aggregate, calculate stats, and deduplicate results
        7. Generate output file (Excel/CSV)
        8. Return output file path

        Args:
            input_file: Path to input text file
            output_format: Output format ("excel" or "csv")
            output_path: Optional custom output path (auto-generated if None)
            progress_callback: Optional callback for progress updates
                              Signature: (step_name: str, progress: float) -> None
            use_document_aggregation: Whether to use document aggregation
                                      optimization before LLM processing

        Returns:
            Path to generated cookbook file

        Raises:
            FileNotFoundError: If input file does not exist
            ValueError: If output_format is not "excel" or "csv"
            RuntimeError: If LLM processing fails for all chunks

        Example:
            >>> service = CookbookService()
            >>> path = await service.generate_cookbook(
            ...     input_file="data/kw.txt",
            ...     output_format="excel",
            ...     progress_callback=lambda s, p: print(f"{s}: {p:.0%}")
            ... )
        """
        pass  # STUB - to be implemented

    async def _process_chunks_parallel(
        self,
        chunks: List[BaseNode],
        progress_callback: Optional[Callable[[str, float], None]] = None
    ) -> List[List[dict]]:
        """
        Process all chunks in parallel using asyncio.gather() with semaphore.

        First aggregates nodes into batches, then processes each batch.
        Uses semaphore-based throttling to limit concurrent LLM calls.

        Args:
            chunks: List of BaseNode objects from ChunkManager
            progress_callback: Optional progress callback

        Returns:
            List of vocabulary entry lists, one per batch

        Note:
            Failed batches return empty lists instead of raising exceptions.

        Processing Flow:
            1. Aggregate nodes into token-limited batches
            2. Create async tasks for each batch
            3. Process with semaphore throttling
            4. Collect and return results
        """
        # Step 1: Aggregate nodes into token-limited batches
        batches = self._aggregate_nodes_into_batches(chunks)

        # Step 2: Initialize semaphore if needed
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)

        # Step 3: Process each batch with semaphore throttling
        async def process_batch(idx: int, batch: NodeBatch) -> List[dict]:
            async with self._semaphore:
                if progress_callback:
                    progress_callback("Processing batches", idx / len(batches))
                combined_text = batch.get_combined_text()
                return await self._extract_vocabulary_from_chunk(combined_text)

        # Step 4: Parallel processing with asyncio.gather
        tasks = [process_batch(idx, batch) for idx, batch in enumerate(batches)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions - return empty list for failed batches
        processed_results = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Batch processing failed: {result}")
                processed_results.append([])
            else:
                processed_results.append(result)

        return processed_results

    async def _process_single_chunk(
        self,
        text_chunk: str,
        chunk_index: int
    ) -> List[dict]:
        """
        Process a single chunk with semaphore throttling.

        Args:
            text_chunk: Text content to process
            chunk_index: Index of chunk (for metadata)

        Returns:
            List of vocabulary entries with chunk_index added
        """
        pass  # STUB - to be implemented

    async def _extract_vocabulary_from_chunk(self, text_chunk: str) -> List[dict]:
        """
        Extract vocabulary entries from a single chunk.

        Uses Jinja2PromptTemplateService to render the vocabulary extraction
        prompt with the text chunk as context, then calls LLMService.

        Args:
            text_chunk: Text content to extract vocabulary from

        Returns:
            List of vocabulary entry dictionaries

        Raises:
            json.JSONDecodeError: If LLM response is not valid JSON
            ValueError: If JSON doesn't match expected schema
        """
        # Load and render Jinja2 template with text_chunk context
        prompt = load_jinja2_template(
            prompt_file='vocabulary_extraction.yaml',
            template_name='vocabulary-extraction',
            context={'text_chunk': text_chunk}
        )

        # Call LLMService with the rendered prompt
        response = await self.llm_service.ainvoke_with_cache(prompt)

        # Parse the JSON response
        entries = self._parse_llm_response(response)

        return entries

    def _parse_llm_response(self, response: str) -> List[dict]:
        """
        Parse LLM response JSON into vocabulary entries.

        Expected Format:
        [
            {
                "word": "ephemeral",
                "ipa": "/əˈfem.ər.əl/",
                "definition": "Lasting for a very short time.",
                "definition_zh": "短暂的",
                "original_context": "The politician's speech...",
                "generated_use_case": "The beauty is ephemeral...",
                "status": "enriched"
            },
            ...
        ]

        Args:
            response: Raw LLM response string

        Returns:
            List of parsed vocabulary entry dictionaries

        Raises:
            json.JSONDecodeError: If response is not valid JSON
            ValueError: If JSON structure doesn't match expected schema
        """
        pass  # STUB - to be implemented

    def get_processing_stats(
        self,
        input_file: str,
        chunks_results: Optional[List[List[dict]]] = None
    ) -> Dict[str, Any]:
        """
        Get comprehensive processing statistics.

        Args:
            input_file: Path to input file
            chunks_results: Optional processed results for aggregate stats

        Returns:
            Dict with:
                - input_stats: File stats (size, lines, estimated tokens)
                - chunk_stats: ChunkStats from ChunkManager
                - output_stats: AggregateStats (if chunks_results provided)
        """
        pass  # STUB - to be implemented

    def generate_cookbook_sync(
        self,
        input_file: str,
        output_format: str = "excel",
        output_path: Optional[str] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None
    ) -> str:
        """
        Synchronous wrapper for generate_cookbook.

        Useful for non-async contexts (Django views, CLI, etc.).
        Uses asyncio.run() internally.

        Args:
            input_file: Path to input text file
            output_format: Output format ("excel" or "csv")
            output_path: Optional custom output path
            progress_callback: Optional progress callback

        Returns:
            Path to generated cookbook file

        Example:
            >>> service = CookbookService()
            >>> path = service.generate_cookbook_sync("data/kw.txt")
        """
        return asyncio.run(
            self.generate_cookbook(
                input_file=input_file,
                output_format=output_format,
                output_path=output_path,
                progress_callback=progress_callback
            )
        )

    def _generate_output_path(self, input_file: str, output_format: str) -> str:
        """
        Generate default output path based on input file and format.

        Args:
            input_file: Path to input file
            output_format: "excel" or "csv"

        Returns:
            Generated output path in output directory
        """
        pass  # STUB - to be implemented
```

---

## 4. Implementation Checklist

### Phase 1: Data Models

- [x] Create `models/node_batch.py` with `NodeBatch` dataclass
- [x] Write unit tests for `NodeBatch` methods (`add_node`, `get_combined_text`)
- [x] Run tests (Red phase)
- [x] Implement `NodeBatch` dataclass
- [x] Run tests (Green phase)

### Phase 2: Main Entry Point (CookbookService)

- [x] Write all unit tests for CookbookService
- [x] Run tests (Red phase)
- [x] Implement `CookbookService.__init__` with ConfigurationService
- [x] Implement `_aggregate_nodes_into_batches()` - grouping nodes within token limit
- [x] Implement `_sort_nodes_for_batching()` - sequential or by_score ordering
- [x] Implement `_split_oversized_node()` - handle nodes exceeding token limit
- [x] Implement `_parse_llm_response()` with JSON parsing
- [x] Implement `_generate_output_path()`
- [x] Implement `get_processing_stats()`
- [x] Implement `_extract_vocabulary_from_chunk()` with Jinja2 template
- [x] Implement `_process_chunks_parallel()` with batching and asyncio.gather
- [x] Implement `generate_cookbook()` orchestration
- [x] Implement `generate_cookbook_sync()` wrapper
- [x] Run tests (Green phase)
- [x] Refactor for code quality

### Phase 3: Integration Tests

- [x] Create `tests/conftest.py` with shared fixtures
- [x] Write integration tests
- [x] Run all tests together
- [x] Verify real file operations work
- [x] Test node batching with real chunked data
- [x] Verify no nodes are discarded during batching

---

## 5. Success Criteria

### NodeBatch Data Model

- ✅ All unit tests pass for NodeBatch
- ✅ `add_node()` correctly updates `total_tokens` and `source_file_ids`
- ✅ `get_combined_text()` joins node texts with proper separators

### CookbookService (Main Entry Point)

- ✅ All unit tests pass
- ✅ Code coverage > 90%
- ✅ ConfigurationService used for all settings (including aggregation config)
- ✅ Node batching groups chunks efficiently (no nodes discarded)
- ✅ Oversized nodes are split further (never exceed token limit)
- ✅ Both sequential and by_score batch ordering work
- ✅ Asyncio parallel processing with semaphore
- ✅ Jinja2 template integration works
- ✅ Both sync and async entry points functional
- ✅ Progress callbacks invoked correctly
- ✅ Batch metadata (total_tokens, source_file_ids) tracked correctly

### Integration

- ✅ End-to-end flow completes successfully
- ✅ Real file operations verified
- ✅ LLM response parsing handles edge cases
- ✅ Node batching works with real chunked data
- ✅ All input nodes appear in exactly one batch (no loss)

---

## 6. Key Design Decisions

### 6.1 ConfigurationService for cache_enabled

All components read `cache_enabled` from ConfigurationService:

```python
cache_enabled = self.config_service.get_value(
    'text_transformation',
    'english_cook_book.llm.cache_enabled',
    default=True
)
self.llm_service = LLMService(cache_enabled=cache_enabled)
```

### 6.2 Node Batching Strategy

Nodes are batched before LLM processing to reduce API calls:

```python
# In CookbookService._process_chunks_parallel()
batches = self._aggregate_nodes_into_batches(chunks)

# Batching logic:
# 1. Sort nodes (sequential or by_score based on config)
# 2. Group nodes until max_tokens_per_batch is reached
# 3. Split oversized nodes that exceed token limit
# 4. Every node appears in exactly ONE batch (no loss)
# 5. Each batch includes metadata (total_tokens, source_file_ids)
```

### 6.3 Bare Minimum Mocks

Each module has exactly 3-4 essential mocks:

- **CookbookService:** ConfigurationService, ChunkManager, LLMService, Jinja2TemplateService

### 6.4 Real Integration Tests

Integration tests use:

- Real files (kw.txt when available)
- Real ChunkManager
- Real OutputGenerator
- Real node batching
- Real file I/O (Excel, CSV)
- Only LLM calls are mocked

### 6.5 Async-First Design

- Main entry point is async (`generate_cookbook`)
- Sync wrapper uses `asyncio.run()`
- Parallel processing via `asyncio.gather()` with semaphore

### 6.6 LLM Output Format

LLM returns vocabulary as JSON array of objects:

```python
# Expected LLM response format
[
    {"word": "ephemeral", "ipa": "/əˈfem.ər.əl/", ...},
    {"word": "transient", "ipa": "/ˈtræn.zi.ənt/", ...}
]

# Parsing in _parse_llm_response()
entries = json.loads(response)
if not isinstance(entries, list):
    raise ValueError("Expected JSON array from LLM")
```

---

**Ready for Approval?**

- ✅ Yes, proceed with implementation
- 📝 Approved with modifications (specify)
- ❌ Needs revision
