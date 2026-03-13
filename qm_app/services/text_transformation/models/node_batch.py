"""
NodeBatch data model for document aggregation.

This module provides the NodeBatch dataclass for grouping nodes
into batches that fit within the LLM token limit.
"""

from dataclasses import dataclass, field
from typing import List, Set

from llama_index.core.schema import BaseNode


@dataclass
class NodeBatch:
    """
    A batch of nodes grouped for LLM processing.

    This class represents a collection of nodes that together fit within
    the configured token limit. It tracks metadata about the batch including
    total token count and source file IDs.

    Attributes:
        nodes: List of nodes in this batch
        total_tokens: Sum of tokens across all nodes in batch
        source_file_ids: Set of unique file IDs that nodes originated from

    Example:
        >>> batch = NodeBatch()
        >>> batch.add_node(node, token_count=500, file_id="doc1.txt")
        >>> batch.add_node(another_node, token_count=300, file_id="doc2.txt")
        >>> print(f"Batch has {batch.node_count} nodes, {batch.total_tokens} tokens")
        Batch has 2 nodes, 800 tokens
    """
    nodes: List[BaseNode] = field(default_factory=list)
    total_tokens: int = 0
    source_file_ids: Set[str] = field(default_factory=set)

    def add_node(self, node: BaseNode, token_count: int, file_id: str) -> None:
        """
        Add a node to this batch and update metadata.

        Args:
            node: The node to add to the batch
            token_count: Number of tokens in this node
            file_id: Source file identifier (empty string if unknown)
        """
        self.nodes.append(node)
        self.total_tokens += token_count
        if file_id:
            self.source_file_ids.add(file_id)

    @property
    def node_count(self) -> int:
        """
        Number of nodes in this batch.

        Returns:
            Count of nodes currently in the batch
        """
        return len(self.nodes)

    @property
    def is_empty(self) -> bool:
        """
        Check if the batch is empty.

        Returns:
            True if no nodes have been added, False otherwise
        """
        return len(self.nodes) == 0

    def get_combined_text(self, separator: str = "\n\n") -> str:
        """
        Combine all node texts for LLM processing.

        Args:
            separator: String used to join node texts (default: double newline)

        Returns:
            Combined text from all nodes in the batch
        """
        return separator.join(node.text for node in self.nodes)

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"NodeBatch(nodes={self.node_count}, "
            f"tokens={self.total_tokens}, "
            f"files={len(self.source_file_ids)})"
        )
