"""
GitHub Service - Utility Modules

This package contains utility functions for GitHub service operations.

Modules:
- pr_data_chunker: Chunks GitHub PR data for LLM consumption
- pr_content_adapter: Adapter for making GitHub PR data chunkable

These utilities were migrated from qa_defects_service/utils to improve
service cohesion and reusability.
"""

from .pr_data_chunker import (
    PRDataChunker,
    ChunkingConfig,
    OversizedLineStrategy,
    get_pr_data_chunker,
)

from .pr_content_adapter import (
    ChunkableGitHubPR,
)

__all__ = [
    "PRDataChunker",
    "ChunkingConfig",
    "OversizedLineStrategy",
    "get_pr_data_chunker",
    "ChunkableGitHubPR",
]
