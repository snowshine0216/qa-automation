"""
Shared Progress Tracking Models

Provides common progress tracking models for async task processing across services.
Used by both GitHub Activity Summary and Jira Activity Summary services.

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 4.1
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any


class ProgressStage(str, Enum):
    """
    Base stages for activity summary processing.

    Shared across GitHub and Jira services for consistent progress tracking.
    Inherits from str for JSON serialization compatibility.
    """
    STARTED = "STARTED"           # Task started, parameters resolved
    FETCHING = "FETCHING"         # Fetching activity from external API
    SUMMARIZING = "SUMMARIZING"   # Generating LLM summaries
    AGGREGATING = "AGGREGATING"   # Aggregating results
    COMPLETED = "COMPLETED"       # All processing completed
    FAILED = "FAILED"             # Processing failed with error
    TIMEOUT = "TIMEOUT"           # Task timed out


@dataclass
class ProgressUpdate:
    """
    Shared progress update for callback reporting.

    Designed for Celery task state updates and real-time progress tracking.
    Services can extend this for service-specific fields.

    Attributes:
        stage: Current processing stage (ProgressStage enum)
        progress_percent: Progress percentage (0-100)
        current_item: Index of current item being processed (1-based)
        total_items: Total number of items to process
        current_user: Identifier of user currently being processed
        message: Human-readable status message
        error: Error message if stage is FAILED
        metadata: Additional context data (e.g., partial results)
    """
    stage: ProgressStage
    progress_percent: float = 0.0
    current_item: int = 0
    total_items: int = 0
    current_user: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = field(default=None)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery task state meta."""
        return {
            'stage': self.stage.value,
            'progress_percent': round(self.progress_percent, 1),
            'current_item': self.current_item,
            'total_items': self.total_items,
            'current_user': self.current_user,
            'message': self.message,
            'error': self.error,
            'metadata': self.metadata,
        }

    @classmethod
    def started(cls, total_items: int, message: str = "Starting activity summary") -> 'ProgressUpdate':
        """Factory for STARTED stage."""
        return cls(
            stage=ProgressStage.STARTED,
            progress_percent=0.0,
            total_items=total_items,
            message=message
        )

    @classmethod
    def failed(cls, error: str, current_user: Optional[str] = None) -> 'ProgressUpdate':
        """Factory for FAILED stage."""
        return cls(
            stage=ProgressStage.FAILED,
            error=error,
            current_user=current_user,
            message=f"Failed: {error}"
        )

    @classmethod
    def completed(cls, total_items: int, metadata: Optional[Dict[str, Any]] = None) -> 'ProgressUpdate':
        """Factory for COMPLETED stage."""
        return cls(
            stage=ProgressStage.COMPLETED,
            progress_percent=100.0,
            current_item=total_items,
            total_items=total_items,
            message=f"Completed summary for {total_items} users",
            metadata=metadata
        )
