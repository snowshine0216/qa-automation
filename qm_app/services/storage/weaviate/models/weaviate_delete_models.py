"""Weaviate Delete Models - Delete operation input and result structures."""

from dataclasses import dataclass
from typing import Optional

from qm_app.services.storage.weaviate.models.weaviate_filter_models import FilterGroup


# === Input Models ===

@dataclass(frozen=True)
class DeleteByIdInput:
    """
    Input for delete_by_id operation.

    Attributes:
        collection_name: Target collection
        uuid_to_delete: UUID of the object to delete
    """
    collection_name: str
    uuid_to_delete: str


@dataclass(frozen=True)
class DeleteManyInput:
    """
    Input for delete_many operation.

    Attributes:
        collection_name: Target collection
        filters: Filter conditions for objects to delete
        dry_run: If True, only count matching objects without deletion
    """
    collection_name: str
    filters: FilterGroup
    dry_run: bool = False


# === Result Models ===

@dataclass(frozen=True)
class DeleteByIdResult:
    """
    Result of delete_by_id operation.

    Attributes:
        deleted: Whether object was deleted
        uuid: UUID of the object
        error_message: Error details if failed
        operation_time_ms: Operation duration
    """
    deleted: bool
    uuid: str
    error_message: Optional[str] = None
    operation_time_ms: Optional[float] = None


@dataclass(frozen=True)
class DeleteManyResult:
    """
    Result of delete_many operation.

    Attributes:
        success: Whether operation succeeded
        deleted_count: Number of objects deleted
        failed_count: Number of failed deletions
        dry_run: Whether this was a dry run
        matches: Number of matching objects (dry run)
        error_message: Error details if failed
        operation_time_ms: Operation duration
    """
    success: bool
    deleted_count: int = 0
    failed_count: int = 0
    dry_run: bool = False
    matches: Optional[int] = None  # For dry_run mode
    error_message: Optional[str] = None
    operation_time_ms: Optional[float] = None
