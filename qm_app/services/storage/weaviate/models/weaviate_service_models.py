"""Weaviate Service Internal Models - Typed data structures for service operations."""

from dataclasses import dataclass, field
from typing import Optional, List, Any
from datetime import datetime, timezone
from enum import Enum


class OperationStatus(str, Enum):
    """Status of a Weaviate operation."""

    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"


@dataclass(frozen=True)
class DocumentProperties:
    """
    Structured document properties for Weaviate collections.

    Required Fields:
        title: Document title (vectorized)
        content: Document content (vectorized)
        source_type: Source type identifier
        source_id: Unique source identifier

    Optional Standard Fields:
        created_at: Document creation timestamp

    Dynamic Fields (passed via extra_properties):
        category: List[str] - Hierarchical categories
        severity: str - Severity level (critical|high|medium|low)
        related_issues: List[str] - Related issue keys
        tags: List[str] - Additional tags
        ... any other collection-specific properties

    Attributes:
        title: Document title (vectorized)
        content: Document content (vectorized)
        source_type: Source type identifier
        source_id: Unique source identifier
        created_at: Document creation timestamp
        extra_properties: Additional collection-specific properties
    """

    title: str
    content: str
    source_type: str
    source_id: str
    created_at: Optional[str] = None
    extra_properties: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """
        Convert to dictionary for Weaviate insertion.

        Merges base properties with extra_properties, allowing dynamic
        per-collection fields without schema rigidity.
        """
        base_props = {
            "title": self.title,
            "content": self.content,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "created_at": self.created_at or datetime.now(timezone.utc).isoformat(),
        }
        # Merge extra properties (category, severity, related_issues, etc.)
        return {**base_props, **self.extra_properties}


@dataclass(frozen=True)
class FailedDocument:
    """
    Information about a failed document insertion.

    Attributes:
        index: Document index in batch
        error_message: Error description
        document_id: Optional source document identifier
    """

    index: int
    error_message: str
    document_id: Optional[str] = None


@dataclass(frozen=True)
class InsertResult:
    """
    Result of a single document insert operation.

    Attributes:
        success: Whether insertion succeeded
        collection_name: Target collection name
        uuid: Weaviate UUID of inserted document
        error_message: Error description if failed
        operation_time_ms: Operation duration in milliseconds
    """

    success: bool
    collection_name: str
    uuid: Optional[str] = None
    error_message: Optional[str] = None
    operation_time_ms: Optional[float] = None


@dataclass(frozen=True)
class BatchInsertResult:
    """
    Result of a batch document insert operation.

    Attributes:
        success: Whether all insertions succeeded
        collection_name: Target collection name
        inserted_count: Number of successfully inserted documents
        failed_count: Number of failed insertions
        failed_documents: List of failed document details
        error_message: General error message if batch failed
        operation_time_ms: Total operation duration
    """

    success: bool
    collection_name: str
    inserted_count: int = 0
    failed_count: int = 0
    failed_documents: List[FailedDocument] = field(default_factory=list)
    error_message: Optional[str] = None
    operation_time_ms: Optional[float] = None

    @property
    def status(self) -> OperationStatus:
        """Get operation status based on results."""
        if self.failed_count == 0:
            return OperationStatus.SUCCESS
        elif self.inserted_count == 0:
            return OperationStatus.FAILED
        else:
            return OperationStatus.PARTIAL


@dataclass(frozen=True)
class CollectionInfo:
    """
    Information about a Weaviate collection.

    Attributes:
        name: Collection name
        exists: Whether collection exists
        property_count: Number of properties in schema
        document_count: Number of documents in collection
    """

    name: str
    exists: bool
    property_count: int = 0
    document_count: int = 0


@dataclass(frozen=True)
class VectorConfig:
    """
    Vector configuration for collection creation.

    Attributes:
        name: Vector index name
        source_properties: List of properties to vectorize
        resource_name: Azure resource name
        deployment_id: Model deployment identifier
        base_url: Embedding API base URL
    """

    name: str
    source_properties: List[str]
    resource_name: str
    deployment_id: str
    base_url: str


@dataclass(frozen=True)
class PropertySchema:
    """
    Property schema definition for Weaviate.

    Attributes:
        name: Property name
        data_type: Weaviate data type enum
        vectorize_property_name: Whether to include property name in vectorization
        description: Optional property description
    """

    name: str
    data_type: str  # DataType enum from weaviate.classes.config
    vectorize_property_name: bool = True
    description: Optional[str] = None
