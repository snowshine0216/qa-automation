"""
Datamodels for chunk statistics and related data.

This module contains dataclasses used by the ChunkManager
to represent chunk statistics and metadata.
"""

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
        """
        Convert ChunkStats to dictionary format.

        Returns:
            Dictionary representation of chunk statistics
        """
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
        """
        Create ChunkStats from a dictionary.

        Args:
            data: Dictionary with chunk statistics

        Returns:
            ChunkStats instance
        """
        return cls(
            total_tokens=data['total_tokens'],
            chunk_count=data['chunk_count'],
            avg_tokens_per_chunk=data['avg_tokens_per_chunk'],
            max_tokens_per_chunk=data['max_tokens_per_chunk'],
            min_tokens_per_chunk=data['min_tokens_per_chunk'],
            chunks_preview=data['chunks_preview']
        )
