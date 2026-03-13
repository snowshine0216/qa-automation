# Output Generator Module - Code Implementation

**Date:** 2026-01-01  
**Status:** Draft - Awaiting Approval  
**Module:** Section 3.4 (Output Generator)  
**Approach:** Test-Driven Development (TDD)  
**Related:** [Test Plan](./OUTPUT_GENERATOR_TESTS.md) | [Main Entry Point](./MAIN_ENTRY_IMPLEMENTATION.md)

---

## 1. Overview

This document outlines the code implementation for the **Output Generator Module** (`output_generator.py`) - Aggregates, deduplicates, and exports vocabulary entries.

### 1.1 Key Design Principles

- **TDD First:** Write tests before implementation
- **ConfigurationService Integration:** All settings (including `cache_enabled`) managed via `ConfigurationService`
- **Bare Minimum Mocks:** Essential mocks for external dependencies at unit level
- **Real Integration Tests:** Use actual files and minimal mocking for integration tests
- **Edge Case Coverage:** Comprehensive test cases for boundary conditions

### 1.2 LLM Output Format

The LLM returns vocabulary entries as a **JSON array of objects**. Each object represents a single vocabulary entry:

```json
[
  {
    "word": "ephemeral",
    "ipa": "/əˈfem.ər.əl/",
    "definition": "Lasting for a very short time.",
    "definition_zh": "短暂的",
    "original_context": "The politician's speech was ephemeral...",
    "generated_use_case": "The beauty of cherry blossoms is ephemeral...",
    "status": "enriched"
  },
  {
    "word": "transient",
    "ipa": "/ˈtræn.zi.ənt/",
    "definition": "Lasting only for a short time; temporary.",
    "definition_zh": "短暂的；临时的",
    "original_context": "The hotel caters to transient guests...",
    "generated_use_case": "The transient nature of fame...",
    "status": "enriched"
  }
]
```

**Key Points:**

- Response is always a JSON array (even for single entry)
- Each entry is a dictionary with vocabulary columns
- `status` field indicates processing state ("enriched", "partial", "error")

### 1.3 Configuration Management

Output-related settings are managed through `ConfigurationService`:

**File Location:** `config/text_transformation.yaml`

```yaml
english_cook_book:
  llm:
    cache_enabled: true # Read via ConfigurationService
    cache_ttl_seconds: 86400
    cache_key_prefix: "cookbook"

  output:
    default_format: "excel" # Options: "excel", "csv"
    output_directory: "qm_app/services/text_transformation/output/"
    include_stats_sheet: true
```

---

## 2. Output Generator Module

**File Location:** `qm_app/services/text_transformation/output_generator.py`

### 2.1 Class Design

```python
"""
Output Generator Module for Fancy English Cookbook Service.

Handles aggregation, deduplication, and export of vocabulary entries
to Excel/CSV format.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
from collections import defaultdict
import json

import pandas as pd
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows

from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.llm_service.llm_service import LLMService
from qm_app.services.text_transformation.models.aggregate_stats import AggregateStats
from qm_app.utils.logger import app_logger as logger


class OutputGenerator:
    """
    Generates structured output (Excel/CSV) from vocabulary entries.

    Responsibilities:
    - Aggregate results from multiple chunks
    - Deduplicate entries (same word appearing in multiple chunks)
    - Calculate token statistics for aggregated results
    - Generate Excel/CSV output with proper formatting

    Example:
        >>> generator = OutputGenerator()
        >>> entries = generator.aggregate_results(chunks_results)
        >>> deduplicated = generator.deduplicate_entries(entries)
        >>> path = generator.export_to_excel(deduplicated, "output.xlsx")
    """

    # Expected columns in vocabulary entries (from prompt template)
    VOCABULARY_COLUMNS = [
        'word',
        'ipa',
        'definition',
        'definition_zh',
        'original_context',
        'generated_use_case',
        'status'
    ]

    def __init__(self, config_service: Optional[ConfigurationService] = None):
        """
        Initialize OutputGenerator with ConfigurationService.

        Args:
            config_service: ConfigurationService instance. If None, creates new instance.
        """
        self.config_service = config_service or ConfigurationService()

        # Load cache_enabled from config (aligned with other components)
        cache_enabled = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.llm.cache_enabled',
            default=True
        )
        self.llm_service = LLMService(cache_enabled=cache_enabled)

        # Load output settings
        self.output_directory = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.output.output_directory',
            default='qm_app/services/text_transformation/output/'
        )
        self.include_stats_sheet = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.output.include_stats_sheet',
            default=True
        )

    def aggregate_results(self, chunks_results: List[List[dict]]) -> List[dict]:
        """
        Aggregate vocabulary entries from multiple chunks into a single list.

        Args:
            chunks_results: List of vocabulary entry lists, one per chunk

        Returns:
            Flattened list of all vocabulary entries with chunk_index metadata

        Example:
            >>> chunks = [
            ...     [{"word": "ephemeral", ...}],
            ...     [{"word": "transient", ...}]
            ... ]
            >>> entries = generator.aggregate_results(chunks)
            >>> len(entries)  # 2 entries
            2
        """
        if not chunks_results:
            return []

        aggregated_entries = []

        for chunk_index, chunk_entries in enumerate(chunks_results):
            for entry in chunk_entries:
                # Validate entry before adding
                if self._validate_entry(entry):
                    # Add chunk_index metadata to each entry
                    entry_with_metadata = entry.copy()
                    entry_with_metadata['chunk_index'] = chunk_index
                    aggregated_entries.append(entry_with_metadata)
                else:
                    logger.warning(
                        f"Skipping invalid entry in chunk {chunk_index}: "
                        f"missing 'word' field"
                    )

        logger.info(
            f"Aggregated {len(aggregated_entries)} entries "
            f"from {len(chunks_results)} chunks"
        )

        return aggregated_entries

    def calculate_aggregate_tokens(
        self,
        chunks_results: List[List[dict]]
    ) -> AggregateStats:
        """
        Calculate token statistics for aggregated documents/chunks.

        Args:
            chunks_results: List of vocabulary entry lists from chunks

        Returns:
            AggregateStats with detailed token counts

        Example:
            >>> stats = generator.calculate_aggregate_tokens(chunks_results)
            >>> print(f"Total tokens: {stats.total_tokens}")
        """
        if not chunks_results:
            return AggregateStats(
                total_chunks=0,
                total_entries=0,
                total_tokens=0,
                avg_tokens_per_chunk=0,
                chunk_token_counts=[]
            )

        chunk_token_counts = []
        total_entries = 0

        for chunk_entries in chunks_results:
            # Serialize all entries in the chunk for token counting
            chunk_text = ' '.join(
                self._serialize_entry(entry)
                for entry in chunk_entries
            )
            chunk_tokens = self.llm_service.count_tokens(chunk_text)
            chunk_token_counts.append(chunk_tokens)
            total_entries += len(chunk_entries)

        total_tokens = sum(chunk_token_counts)
        total_chunks = len(chunks_results)
        avg_tokens_per_chunk = total_tokens // total_chunks if total_chunks > 0 else 0

        stats = AggregateStats(
            total_chunks=total_chunks,
            total_entries=total_entries,
            total_tokens=total_tokens,
            avg_tokens_per_chunk=avg_tokens_per_chunk,
            chunk_token_counts=chunk_token_counts
        )

        logger.info(
            f"Calculated aggregate stats: {total_chunks} chunks, "
            f"{total_entries} entries, {total_tokens} tokens"
        )

        return stats

    def deduplicate_entries(self, entries: List[dict]) -> List[dict]:
        """
        Remove duplicate vocabulary entries based on word field.

        Deduplication Strategy:
        - Group by 'word' field (case-insensitive)
        - Keep the entry with the longest/richest definition
        - Merge original_context and generated_use_case from all occurrences
        - Preserve IPA from first occurrence if available
        - Combine definition_zh if different translations exist

        Args:
            entries: List of vocabulary entry dictionaries

        Returns:
            Deduplicated list with merged information

        Example:
            >>> entries = [
            ...     {"word": "ephemeral", "definition": "Short-lived"},
            ...     {"word": "Ephemeral", "definition": "Lasting for a very short time"}
            ... ]
            >>> result = generator.deduplicate_entries(entries)
            >>> len(result)  # 1 (merged)
            1
        """
        if not entries:
            return []

        # Group entries by word (case-insensitive)
        grouped: Dict[str, List[dict]] = defaultdict(list)
        for entry in entries:
            word = entry.get('word', '').strip().lower()
            if word:
                grouped[word].append(entry)

        deduplicated = []

        for word_key, word_entries in grouped.items():
            if len(word_entries) == 1:
                # No duplicates, use as-is
                deduplicated.append(word_entries[0])
            else:
                # Merge duplicates
                merged = self._merge_entries(word_entries)
                deduplicated.append(merged)

        logger.info(
            f"Deduplicated {len(entries)} entries to {len(deduplicated)} unique words"
        )

        return deduplicated

    def _merge_entries(self, entries: List[dict]) -> dict:
        """
        Merge multiple entries for the same word.

        Args:
            entries: List of entries with the same word

        Returns:
            Merged entry with combined information
        """
        # Sort by definition length (longest first) to keep richest definition
        sorted_entries = sorted(
            entries,
            key=lambda e: len(e.get('definition', '')),
            reverse=True
        )

        # Start with the entry that has the longest definition
        merged = sorted_entries[0].copy()

        # Collect all contexts and use cases
        all_contexts = set()
        all_use_cases = set()
        all_definitions_zh = set()

        for entry in entries:
            if entry.get('original_context'):
                all_contexts.add(entry['original_context'].strip())
            if entry.get('generated_use_case'):
                all_use_cases.add(entry['generated_use_case'].strip())
            if entry.get('definition_zh'):
                all_definitions_zh.add(entry['definition_zh'].strip())

        # Merge contexts (join with separator)
        if all_contexts:
            merged['original_context'] = ' | '.join(sorted(all_contexts))

        # Merge use cases
        if all_use_cases:
            merged['generated_use_case'] = ' | '.join(sorted(all_use_cases))

        # Merge Chinese definitions (if different)
        if len(all_definitions_zh) > 1:
            merged['definition_zh'] = '；'.join(sorted(all_definitions_zh))
        elif all_definitions_zh:
            merged['definition_zh'] = list(all_definitions_zh)[0]

        # Use IPA from first entry if not in merged
        for entry in entries:
            if entry.get('ipa') and not merged.get('ipa'):
                merged['ipa'] = entry['ipa']
                break

        return merged

    def export_to_excel(
        self,
        entries: List[dict],
        output_path: str,
        include_stats: Optional[bool] = None
    ) -> str:
        """
        Export vocabulary entries to Excel file with formatting.

        Creates an Excel workbook with:
        - Main sheet: Vocabulary entries with all columns
        - Stats sheet (optional): Processing statistics

        Args:
            entries: List of vocabulary entry dictionaries
            output_path: Path for the output Excel file
            include_stats: Override config value for including stats sheet

        Returns:
            Path to the generated Excel file

        Raises:
            ValueError: If entries list is empty
            IOError: If file cannot be written
        """
        if not entries:
            raise ValueError("Cannot export empty entries list to Excel")

        # Ensure output directory exists
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Create DataFrame from entries
        df = pd.DataFrame(entries)

        # Reorder columns to match expected order
        ordered_columns = [
            col for col in self.VOCABULARY_COLUMNS
            if col in df.columns
        ]
        # Add any extra columns (like chunk_index)
        extra_columns = [col for col in df.columns if col not in ordered_columns]
        df = df[ordered_columns + extra_columns]

        # Create workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Vocabulary"

        # Write header
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        for col_idx, col_name in enumerate(df.columns, 1):
            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_alignment

        # Write data rows
        for row_idx, row in enumerate(df.itertuples(index=False), 2):
            for col_idx, value in enumerate(row, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = Alignment(wrap_text=True, vertical="top")

        # Adjust column widths
        for col_idx, col_name in enumerate(df.columns, 1):
            if col_name in ['definition', 'original_context', 'generated_use_case']:
                ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 50
            elif col_name in ['definition_zh']:
                ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 20
            else:
                ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 15

        # Add stats sheet if configured
        should_include_stats = include_stats if include_stats is not None else self.include_stats_sheet
        if should_include_stats:
            stats_ws = wb.create_sheet(title="Statistics")
            stats_data = [
                ("Metric", "Value"),
                ("Total Entries", len(entries)),
                ("Unique Words", len(set(e.get('word', '').lower() for e in entries))),
                ("Enriched Entries", sum(1 for e in entries if e.get('status') == 'enriched')),
                ("Partial Entries", sum(1 for e in entries if e.get('status') == 'partial')),
                ("Error Entries", sum(1 for e in entries if e.get('status') == 'error')),
            ]
            for row_idx, (metric, value) in enumerate(stats_data, 1):
                stats_ws.cell(row=row_idx, column=1, value=metric)
                stats_ws.cell(row=row_idx, column=2, value=value)

            # Format stats header
            stats_ws.cell(row=1, column=1).fill = header_fill
            stats_ws.cell(row=1, column=1).font = header_font
            stats_ws.cell(row=1, column=2).fill = header_fill
            stats_ws.cell(row=1, column=2).font = header_font

        # Save workbook
        wb.save(output_path)
        wb.close()

        logger.info(f"Exported {len(entries)} entries to Excel: {output_path}")

        return str(output_path)

    def export_to_csv(
        self,
        entries: List[dict],
        output_path: str
    ) -> str:
        """
        Export vocabulary entries to CSV file.

        Uses UTF-8 encoding with BOM for proper Chinese character support.

        Args:
            entries: List of vocabulary entry dictionaries
            output_path: Path for the output CSV file

        Returns:
            Path to the generated CSV file

        Raises:
            ValueError: If entries list is empty
            IOError: If file cannot be written
        """
        if not entries:
            raise ValueError("Cannot export empty entries list to CSV")

        # Ensure output directory exists
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Create DataFrame from entries
        df = pd.DataFrame(entries)

        # Reorder columns to match expected order
        ordered_columns = [
            col for col in self.VOCABULARY_COLUMNS
            if col in df.columns
        ]
        # Add any extra columns (like chunk_index)
        extra_columns = [col for col in df.columns if col not in ordered_columns]
        df = df[ordered_columns + extra_columns]

        # Export to CSV with UTF-8 BOM encoding for Chinese character support
        df.to_csv(output_path, index=False, encoding='utf-8-sig')

        logger.info(f"Exported {len(entries)} entries to CSV: {output_path}")

        return str(output_path)

    def _validate_entry(self, entry: dict) -> bool:
        """
        Validate that an entry has required fields.

        Args:
            entry: Vocabulary entry dictionary

        Returns:
            True if entry has required 'word' field
        """
        if not isinstance(entry, dict):
            return False

        word = entry.get('word')
        if not word or not isinstance(word, str) or not word.strip():
            return False

        return True

    def _serialize_entry(self, entry: dict) -> str:
        """
        Serialize entry to string for token counting.

        Args:
            entry: Vocabulary entry dictionary

        Returns:
            JSON string representation
        """
        return json.dumps(entry, ensure_ascii=False)
```

### 2.2 AggregateStats Datamodel

**File Location:** `qm_app/services/text_transformation/models/aggregate_stats.py`

```python
"""
Aggregate statistics dataclass for output generation.
"""

from dataclasses import dataclass
from typing import List, Dict, Any


@dataclass
class AggregateStats:
    """
    Statistics for aggregated vocabulary entries.

    Attributes:
        total_chunks: Number of chunks processed
        total_entries: Total vocabulary entries across all chunks
        total_tokens: Total tokens across all entries (serialized)
        avg_tokens_per_chunk: Average tokens per chunk
        chunk_token_counts: List of token counts per chunk
    """
    total_chunks: int
    total_entries: int
    total_tokens: int
    avg_tokens_per_chunk: int
    chunk_token_counts: List[int]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format for serialization."""
        return {
            'total_chunks': self.total_chunks,
            'total_entries': self.total_entries,
            'total_tokens': self.total_tokens,
            'avg_tokens_per_chunk': self.avg_tokens_per_chunk,
            'chunk_token_counts': self.chunk_token_counts
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AggregateStats':
        """Create from dictionary format."""
        return cls(
            total_chunks=data['total_chunks'],
            total_entries=data['total_entries'],
            total_tokens=data['total_tokens'],
            avg_tokens_per_chunk=data['avg_tokens_per_chunk'],
            chunk_token_counts=data['chunk_token_counts']
        )
```

---

## 3. Implementation Checklist

### Phase 1: Output Generator

- [ ] Create `models/aggregate_stats.py` dataclass
- [ ] Write all 16 unit tests for OutputGenerator
- [ ] Run tests (Red phase)
- [ ] Implement `OutputGenerator.__init__` with ConfigurationService
- [ ] Implement `aggregate_results()`
- [ ] Implement `calculate_aggregate_tokens()` with LLMService
- [ ] Implement `deduplicate_entries()` with smart merging
- [ ] Implement `export_to_excel()` with openpyxl
- [ ] Implement `export_to_csv()` with pandas UTF-8 support
- [ ] Run tests (Green phase)
- [ ] Refactor for code quality

---

## 4. Success Criteria

### Output Generator

- ✅ All 16+ unit tests pass
- ✅ Code coverage > 90%
- ✅ ConfigurationService used for cache_enabled setting
- ✅ LLMService used for token counting
- ✅ Excel/CSV exports work with Chinese characters
- ✅ Deduplication merges context correctly

---

## 5. Key Design Decisions

### 5.1 ConfigurationService for cache_enabled

All components read `cache_enabled` from ConfigurationService:

```python
cache_enabled = self.config_service.get_value(
    'text_transformation',
    'english_cook_book.llm.cache_enabled',
    default=True
)
self.llm_service = LLMService(cache_enabled=cache_enabled)
```

### 5.2 Bare Minimum Mocks

OutputGenerator has exactly 3 essential mocks:

- **ConfigurationService:** Mock for configuration values
- **LLMService:** Mock for token counting
- **DataFrame:** Mock for pandas operations (export tests)

### 5.3 LLM Output Format

LLM returns vocabulary as JSON array of objects:

```python
# Expected LLM response format
[
    {"word": "ephemeral", "ipa": "/əˈfem.ər.əl/", ...},
    {"word": "transient", "ipa": "/ˈtræn.zi.ənt/", ...}
]
```

---

**Ready for Approval?**

- ✅ Yes, proceed with implementation
- 📝 Approved with modifications (specify)
- ❌ Needs revision
