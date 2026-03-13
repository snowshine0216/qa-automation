"""
Chunk Manager Module - LlamaIndex-based text chunking.

This module provides the ChunkManager class for loading and splitting
text files into chunks using various parameterized split strategies.

Uses LlamaIndex's SimpleDirectoryReader for file loading and node parsers
for splitting, integrated with ConfigurationService for configuration
and LLMService for token counting.
"""

from typing import List, Optional
from llama_index.core import SimpleDirectoryReader, Document
from llama_index.core.schema import BaseNode

from qm_app.services.configuration_service.configuration_service import (
    ConfigurationService
)
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.text_transformation.models.chunk_stats import ChunkStats
from qm_app.services.text_transformation.utils.split_strategies import (
    SplitStrategy,
    get_strategy_by_name,
)


class ChunkManager:
    """
    Manages text chunking operations using LlamaIndex.

    This class provides functionality for loading text files and splitting
    them into chunks using configurable strategies. It integrates with
    ConfigurationService for settings and LLMService for token counting.

    Attributes:
        max_chunk_tokens: Maximum tokens allowed per chunk
        chunk_overlap_tokens: Number of overlapping tokens between chunks
        split_strategy: Function used to split documents into nodes
        config_service: ConfigurationService instance for settings
        llm_service: LLMService instance for token counting
    """

    def __init__(
        self,
        max_chunk_tokens: Optional[int] = None,
        chunk_overlap_tokens: Optional[int] = None,
        split_strategy: Optional[SplitStrategy] = None,
        config_service: Optional[ConfigurationService] = None,
        llm_service: Optional[LLMService] = None
    ):
        """
        Initialize ChunkManager with LlamaIndex and ConfigurationService.

        Args:
            max_chunk_tokens: Override config value for max tokens per chunk
            chunk_overlap_tokens: Override config value for overlap tokens
            split_strategy: Custom split strategy function
            config_service: ConfigurationService instance (optional, creates new if None)
            llm_service: LLMService instance (optional, creates new if None)
        """
        # Load configuration
        self.config_service = config_service or ConfigurationService()

        # Load values from config with optional overrides
        self.max_chunk_tokens = max_chunk_tokens if max_chunk_tokens is not None else self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.max_chunk_tokens',
            default=80000
        )

        self.chunk_overlap_tokens = chunk_overlap_tokens if chunk_overlap_tokens is not None else self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.chunk_overlap_tokens',
            default=0
        )

        # Initialize LLMService for token counting
        if llm_service is not None:
            self.llm_service = llm_service
        else:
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

        Uses SimpleDirectoryReader for file loading and the configured
        split strategy for chunking.

        Args:
            file_path: Path to the text file

        Returns:
            List of BaseNode objects (chunks)

        Example:
            >>> manager = ChunkManager(max_chunk_tokens=1000)
            >>> nodes = manager.load_and_split_file("/path/to/document.txt")
            >>> print(f"Created {len(nodes)} chunks")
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

        Loads the file and counts tokens to determine if the content
        exceeds the max_chunk_tokens threshold.

        Args:
            file_path: Path to the text file

        Returns:
            True if file exceeds max_chunk_tokens, False otherwise

        Example:
            >>> manager = ChunkManager(max_chunk_tokens=1000)
            >>> if manager.should_chunk("/path/to/large_doc.txt"):
            ...     print("File needs chunking")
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

        Example:
            >>> manager = ChunkManager(max_chunk_tokens=100)
            >>> count = manager.get_chunk_count("/path/to/document.txt")
            >>> print(f"File will be split into {count} chunks")
        """
        nodes = self.load_and_split_file(file_path)
        return len(nodes)

    def get_chunk_stats(self, file_path: str) -> ChunkStats:
        """
        Get detailed statistics about chunking.

        Loads and splits the file, then calculates comprehensive
        statistics about the resulting chunks.

        Args:
            file_path: Path to the text file

        Returns:
            ChunkStats instance with detailed chunk statistics

        Example:
            >>> manager = ChunkManager(max_chunk_tokens=200)
            >>> stats = manager.get_chunk_stats("/path/to/document.txt")
            >>> print(f"Total tokens: {stats.total_tokens}")
            >>> print(f"Chunks: {stats.chunk_count}")
            >>> print(f"Average tokens per chunk: {stats.avg_tokens_per_chunk}")
        """
        nodes = self.load_and_split_file(file_path)

        # Handle empty file case
        if not nodes:
            return ChunkStats(
                total_tokens=0,
                chunk_count=0,
                avg_tokens_per_chunk=0,
                max_tokens_per_chunk=0,
                min_tokens_per_chunk=0,
                chunks_preview=[]
            )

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
