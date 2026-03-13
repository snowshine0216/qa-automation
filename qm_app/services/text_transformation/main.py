"""
Main Entry Point for Fancy English Cookbook Service.

Orchestrates the complete cookbook generation workflow with
async parallel processing support.

Features:
- Node batching (no nodes discarded, token-aware)
- Progress tracking via callbacks
- Both sync and async entry points
- Graceful error handling
"""

import asyncio
import json
import sys
from typing import Optional, Dict, Any, Callable, List
from pathlib import Path
from datetime import datetime

from llama_index.core import Document
from llama_index.core.schema import BaseNode


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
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
        # Step 1: Validate input file
        input_path = Path(input_file)
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_file}")

        # Validate output format
        if output_format not in ("excel", "csv"):
            raise ValueError(f"Invalid output_format: {output_format}. Must be 'excel' or 'csv'")

        if progress_callback:
            progress_callback("Initializing", 0.0)

        logger.info(f"Starting cookbook generation for: {input_file}")

        # Step 2 & 3: Load and split file into chunks
        if progress_callback:
            progress_callback("Loading and chunking", 0.1)

        chunks = self.chunk_manager.load_and_split_file(input_file)
        logger.info(f"Created {len(chunks)} chunks from input file")

        # Step 4 & 5: Process chunks (with optional aggregation)
        if progress_callback:
            progress_callback("Processing chunks", 0.2)

        if use_document_aggregation:
            chunks_results = await self._process_chunks_parallel(chunks, progress_callback)
        else:
            # Process each chunk individually without batching
            chunks_results = []
            for idx, chunk in enumerate(chunks):
                if progress_callback:
                    progress_callback("Processing chunks", 0.2 + (0.6 * idx / len(chunks)))
                result = await self._extract_vocabulary_from_chunk(chunk.text)
                chunks_results.append(result)

        # Step 6: Aggregate and deduplicate results
        if progress_callback:
            progress_callback("Aggregating results", 0.8)

        all_entries = self.output_generator.aggregate_results(chunks_results)
        deduplicated_entries = self.output_generator.deduplicate_entries(all_entries)

        logger.info(
            f"Aggregated {len(all_entries)} entries, "
            f"{len(deduplicated_entries)} after deduplication"
        )

        # Check if we have any results
        if not deduplicated_entries:
            raise RuntimeError("No vocabulary entries extracted from input")

        # Step 7: Generate output file
        if progress_callback:
            progress_callback("Generating output", 0.9)

        final_output_path = output_path or self._generate_output_path(input_file, output_format)

        # Ensure output directory exists
        Path(final_output_path).parent.mkdir(parents=True, exist_ok=True)

        if output_format == "excel":
            self.output_generator.export_to_excel(deduplicated_entries, final_output_path)
        else:
            self.output_generator.export_to_csv(deduplicated_entries, final_output_path)

        if progress_callback:
            progress_callback("Complete", 1.0)

        logger.info(f"Cookbook generated successfully: {final_output_path}")
        return final_output_path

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

        if not batches:
            return []

        # Step 2: Initialize semaphore if needed
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)

        # Step 3: Process each batch with semaphore throttling
        async def process_batch(idx: int, batch: NodeBatch) -> List[dict]:
            async with self._semaphore:
                if progress_callback:
                    # Progress from 0.2 to 0.8 during chunk processing
                    progress = 0.2 + (0.6 * idx / len(batches))
                    progress_callback("Processing batches", progress)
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
        # Initialize semaphore if needed
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)

        async with self._semaphore:
            entries = await self._extract_vocabulary_from_chunk(text_chunk)
            # Add chunk index to each entry
            for entry in entries:
                entry['chunk_index'] = chunk_index
            return entries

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
        if not response or not response.strip():
            logger.warning("Empty LLM response received")
            return []

        # Try to extract JSON from the response
        # Sometimes LLM wraps JSON in markdown code blocks
        cleaned_response = response.strip()

        # Remove markdown code block if present
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:]
        elif cleaned_response.startswith("```"):
            cleaned_response = cleaned_response[3:]
        if cleaned_response.endswith("```"):
            cleaned_response = cleaned_response[:-3]

        cleaned_response = cleaned_response.strip()

        try:
            entries = json.loads(cleaned_response)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.debug(f"Response was: {response[:500]}...")
            raise

        # Validate structure
        if not isinstance(entries, list):
            raise ValueError(f"Expected JSON array from LLM, got {type(entries).__name__}")

        # Validate each entry has at least 'word' field
        valid_entries = []
        for entry in entries:
            if isinstance(entry, dict) and 'word' in entry:
                valid_entries.append(entry)
            else:
                logger.warning(f"Skipping invalid entry: {entry}")

        return valid_entries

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
        input_path = Path(input_file)

        # Calculate input file stats
        input_stats = {}
        if input_path.exists():
            content = input_path.read_text()
            input_stats = {
                'file_size_bytes': input_path.stat().st_size,
                'line_count': len(content.splitlines()),
                'estimated_tokens': self.llm_service.count_tokens(content),
                'file_name': input_path.name
            }

        # Get chunk stats from ChunkManager
        chunk_stats = None
        if input_path.exists():
            try:
                chunk_stats_obj = self.chunk_manager.get_chunk_stats(input_file)
                chunk_stats = {
                    'total_tokens': chunk_stats_obj.total_tokens,
                    'chunk_count': chunk_stats_obj.chunk_count,
                    'avg_tokens_per_chunk': chunk_stats_obj.avg_tokens_per_chunk,
                    'max_tokens_per_chunk': chunk_stats_obj.max_tokens_per_chunk,
                    'min_tokens_per_chunk': chunk_stats_obj.min_tokens_per_chunk
                }
            except Exception as e:
                logger.warning(f"Failed to get chunk stats: {e}")

        # Calculate output stats if results provided
        output_stats = None
        if chunks_results:
            try:
                aggregate_stats = self.output_generator.calculate_aggregate_tokens(chunks_results)
                output_stats = {
                    'total_entries': aggregate_stats.total_entries,
                    'unique_entries': aggregate_stats.unique_entries,
                    'total_tokens': aggregate_stats.total_tokens,
                    'chunks_processed': aggregate_stats.chunks_processed
                }
            except Exception as e:
                logger.warning(f"Failed to get output stats: {e}")

        return {
            'input_stats': input_stats,
            'chunk_stats': chunk_stats,
            'output_stats': output_stats,
            'timestamp': datetime.now().isoformat()
        }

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
        # Get output directory from config
        output_dir = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.output.output_directory',
            default='qm_app/services/text_transformation/output/'
        )

        # Create filename based on input file
        input_path = Path(input_file)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        extension = ".xlsx" if output_format == "excel" else ".csv"
        filename = f"{input_path.stem}_cookbook_{timestamp}{extension}"

        return str(Path(output_dir) / filename)


# =============================================================================
# CLI Entry Point
# =============================================================================


def main():

    # Progress callback for CLI
    def progress_callback(step: str, progress: float):
        bar_length = 30
        filled = int(bar_length * progress)
        bar = "█" * filled + "░" * (bar_length - filled)
        print(f"\r{step}: [{bar}] {progress:.0%}", end="", flush=True)
        if progress >= 1.0:
            print()  # New line when complete

    print("=" * 60)
    print("🍳 Fancy English Cookbook Generator")
    print("=" * 60)
    print("-" * 60)

    try:
        service = CookbookService()

        output_path = service.generate_cookbook_sync(
            input_file='qm_app/services/text_transformation/data/kw3.txt',
            output_format='excel',
            output_path=None,
            progress_callback=progress_callback
        )

        print("-" * 60)
        print("✅ Cookbook generated successfully!")
        print(f"📁 Output: {output_path}")
        print("=" * 60)

    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}")
        exit(1)
    except ValueError as e:
        print(f"\n❌ Validation Error: {e}")
        exit(1)
    except RuntimeError as e:
        print(f"\n❌ Processing Error: {e}")
        exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected Error: {e}")
        logger.exception("Unexpected error during cookbook generation")
        exit(1)


if __name__ == "__main__":
    main()
