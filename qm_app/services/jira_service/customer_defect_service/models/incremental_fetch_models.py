"""
Data models for incremental fetch functionality.

This module contains data models used by the incremental fetch feature
to track and filter defects that have already been fetched within the current day.
"""

from dataclasses import dataclass, field
from typing import Set, Optional, Dict, Any
from datetime import date


@dataclass
class IncrementalFetchResult:
    """
    Result of incremental fetch filtering.

    This dataclass holds information about the filtering operation,
    including counts and the list of excluded defect keys.

    Attributes:
        original_count: Total number of defects before filtering
        filtered_count: Number of defects remaining after filtering
        excluded_count: Number of defects excluded (already fetched today)
        excluded_keys: Set of defect keys that were excluded
        fetch_date: The date (in configured timezone) used for filtering
    """
    original_count: int
    filtered_count: int
    excluded_count: int
    excluded_keys: Set[str] = field(default_factory=set)
    fetch_date: Optional[date] = None

    @property
    def has_exclusions(self) -> bool:
        """
        Check if any defects were excluded.

        Returns:
            True if at least one defect was excluded, False otherwise
        """
        return self.excluded_count > 0

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for API response.

        Returns:
            Dictionary representation suitable for JSON serialization
        """
        return {
            "original_count": self.original_count,
            "filtered_count": self.filtered_count,
            "excluded_count": self.excluded_count,
            "excluded_keys": list(self.excluded_keys),
            "fetch_date": self.fetch_date.isoformat() if self.fetch_date else None
        }

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"IncrementalFetchResult("
            f"original={self.original_count}, "
            f"filtered={self.filtered_count}, "
            f"excluded={self.excluded_count}, "
            f"date={self.fetch_date})"
        )
