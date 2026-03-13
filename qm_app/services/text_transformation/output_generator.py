"""
Output Generator Module for Fancy English Cookbook Service.

Handles aggregation, deduplication, and export of vocabulary entries
to Excel/CSV format.
"""

from typing import List, Dict, Optional
from pathlib import Path
from collections import defaultdict
import json

import pandas as pd
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill

from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.llm.llm_service import LLMService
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
