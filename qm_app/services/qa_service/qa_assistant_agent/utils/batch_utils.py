"""Batch processing utilities."""

from typing import List, TypeVar

T = TypeVar('T')


def chunk_issues(
    issues: List[T],
    batch_size: int
) -> List[List[T]]:
    """
    Split issues into batches of specified size.

    Args:
        issues: List of items to chunk
        batch_size: Maximum items per batch

    Returns:
        List of batches

    Example:
        >>> chunk_issues([1, 2, 3, 4, 5], 2)
        [[1, 2], [3, 4], [5]]
    """
    return [issues[i:i + batch_size] for i in range(0, len(issues), batch_size)]
