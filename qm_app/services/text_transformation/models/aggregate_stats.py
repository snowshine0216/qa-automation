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
