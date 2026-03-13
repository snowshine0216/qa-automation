"""Weaviate Search Models - Common response structures."""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum

from qm_app.services.storage.weaviate.models.weaviate_filter_models import FilterGroup


class SearchType(str, Enum):
    """Type of search performed."""
    FETCH = "fetch"
    NEAR_TEXT = "near_text"
    BM25 = "bm25"
    HYBRID = "hybrid"


class HybridFusionType(str, Enum):
    """Fusion algorithm for hybrid search."""
    RANKED = "ranked"
    RELATIVE_SCORE = "relative_score"


@dataclass(frozen=True)
class ObjectMetadata:
    """
    Metadata for a Weaviate object.

    Attributes:
        uuid: Object UUID
        creation_time: Creation timestamp (ISO format)
        update_time: Last update timestamp
        distance: Vector distance (for similarity search)
        score: BM25/hybrid score
        explain_score: Score explanation (hybrid only)
    """
    uuid: str
    creation_time: Optional[str] = None
    update_time: Optional[str] = None
    distance: Optional[float] = None
    score: Optional[float] = None
    explain_score: Optional[str] = None


@dataclass(frozen=True)
class SearchResultItem:
    """
    Single search result item.

    Attributes:
        properties: Object properties
        metadata: Object metadata including scores
    """
    properties: Dict[str, Any]
    metadata: ObjectMetadata


@dataclass(frozen=True)
class SearchResult:
    """
    Common search result structure.

    Attributes:
        success: Whether search succeeded
        search_type: Type of search performed
        items: List of result items
        total_count: Total matching objects (if available)
        cursor: Cursor for next page (if using cursor pagination)
        operation_time_ms: Search duration
        error_message: Error details if failed
    """
    success: bool
    search_type: SearchType
    items: List[SearchResultItem] = field(default_factory=list)
    total_count: Optional[int] = None
    cursor: Optional[str] = None
    operation_time_ms: Optional[float] = None
    error_message: Optional[str] = None

    @property
    def count(self) -> int:
        """Number of items in current result."""
        return len(self.items)


@dataclass(frozen=True)
class FetchObjectsInput:
    """
    Input for fetch_objects operation.

    Attributes:
        collection_name: Target collection
        limit: Maximum results (default 10, max 100)
        offset: Skip first N results (simple pagination). NOTE: Prefer cursor for deep pagination.
        cursor: Cursor for efficient deep pagination (UUID-based, preferred)
        filters: Optional filter conditions
        include_vector: Whether to include vector in response
    """
    collection_name: str
    limit: int = 10
    offset: Optional[int] = None
    cursor: Optional[str] = None
    filters: Optional[FilterGroup] = None
    include_vector: bool = False


@dataclass(frozen=True)
class NearTextSearchInput:
    """
    Input for near_text semantic search operation.

    Attributes:
        collection_name: Target collection
        query: Text query for semantic search
        limit: Maximum results (default 10, max 100)
        offset: Skip first N results
        filters: Optional filter conditions
        distance: Maximum distance threshold for results
    """
    collection_name: str
    query: str
    limit: int = 10
    offset: Optional[int] = None
    filters: Optional[FilterGroup] = None
    distance: Optional[float] = None


@dataclass(frozen=True)
class BM25SearchInput:
    """
    Input for BM25 keyword search operation.

    Attributes:
        collection_name: Target collection
        query: Keyword query
        limit: Maximum results (default 10, max 100)
        offset: Skip first N results
        filters: Optional filter conditions
        properties: Properties to search in (None = all text properties)
    """
    collection_name: str
    query: str
    limit: int = 10
    offset: Optional[int] = None
    filters: Optional[FilterGroup] = None
    properties: Optional[List[str]] = None


@dataclass(frozen=True)
class HybridSearchInput:
    """
    Input for hybrid search operation (vector + keyword).

    Attributes:
        collection_name: Target collection
        query: Search query
        alpha: Balance between keyword (0) and vector (1). Default 0.5
        limit: Maximum results (default 10, max 100)
        offset: Skip first N results
        filters: Optional filter conditions
        properties: Properties for BM25 component (None = all)
        fusion_type: Fusion algorithm (RANKED or RELATIVE_SCORE)
    """
    collection_name: str
    query: str
    alpha: float = 0.5
    limit: int = 10
    offset: Optional[int] = None
    filters: Optional[FilterGroup] = None
    properties: Optional[List[str]] = None
    fusion_type: HybridFusionType = HybridFusionType.RELATIVE_SCORE
