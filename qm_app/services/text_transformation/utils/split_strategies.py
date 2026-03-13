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


def sentence_split_strategy(
    documents: List[Document],
    max_tokens: int,
    overlap: int
) -> List[BaseNode]:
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


def token_split_strategy(
    documents: List[Document],
    max_tokens: int,
    overlap: int
) -> List[BaseNode]:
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


def markdown_split_strategy(
    documents: List[Document],
    max_tokens: int,
    overlap: int
) -> List[BaseNode]:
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
