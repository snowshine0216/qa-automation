# Weaviate Search & Delete Enhancement - TDD Design Plan

**Created:** 2026-02-04  
**Author:** TDD Architect  
**Status:** Ready for Review  
**Parent Document:** WEAVIATE_SERVICE_TDD_PLAN.md

---

## 1. Overview

### 1.1 Purpose
Enhance `weaviate_service.py` with search and delete capabilities:
- **Fetch Objects**: Paginated object retrieval with filters
- **Delete Operations**: Single and batch delete with dry-run support
- **Similarity Search**: near_text, bm25, hybrid with filters
- **Comprehensive Filtering**: All Weaviate filter operators

### 1.2 Features Summary

| Feature | Description | Key Parameters |
|---------|-------------|----------------|
| `fetch_objects()` | Paginated listing with filters | `limit`, `offset`, `filters`, `cursor` |
| `delete_by_id()` | Delete single object by UUID | `uuid_to_delete` |
| `delete_many()` | Batch delete with filters | `where`, `dry_run` |
| `search_near_text()` | Semantic similarity search | `query`, `limit`, `offset`, `filters`, `distance` |
| `search_bm25()` | Keyword search with BM25F | `query`, `limit`, `offset`, `filters`, `properties` |
| `search_hybrid()` | Combined vector + keyword | `query`, `alpha`, `limit`, `filters`, `fusion_type` |

---

## 2. Data Models

### 2.1 Filter Models (`models/weaviate_filter_models.py`)

```python
"""Weaviate Filter Models - Comprehensive filter support."""

from dataclasses import dataclass, field
from typing import Optional, List, Any, Union
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class FilterOperator(str, Enum):
    """Supported filter operators."""
    EQUAL = "equal"
    NOT_EQUAL = "not_equal"
    GREATER_THAN = "greater_than"
    GREATER_OR_EQUAL = "greater_or_equal"
    LESS_THAN = "less_than"
    LESS_OR_EQUAL = "less_or_equal"
    LIKE = "like"
    CONTAINS_ANY = "contains_any"
    CONTAINS_ALL = "contains_all"
    CONTAINS_NONE = "contains_none"
    IS_NULL = "is_null"


class LogicalOperator(str, Enum):
    """Logical operators for combining filters."""
    AND = "and"
    OR = "or"


@dataclass(frozen=True)
class FilterCondition:
    """
    Single filter condition.
    
    Attributes:
        property_name: Property to filter on
        operator: Filter operator
        value: Value to compare against
    """
    property_name: str
    operator: FilterOperator
    value: Any


@dataclass(frozen=True)
class FilterGroup:
    """
    Group of filter conditions with logical operator.
    
    Attributes:
        conditions: List of filter conditions or nested groups
        logical_operator: AND/OR operator for combining
    """
    conditions: List[Union[FilterCondition, "FilterGroup"]]
    logical_operator: LogicalOperator = LogicalOperator.AND


# Pydantic Input Model for Tools
class FilterConditionInput(BaseModel):
    """Tool input model for filter condition."""
    property_name: str = Field(..., min_length=1, description="Property to filter")
    operator: FilterOperator = Field(..., description="Filter operator")
    value: Any = Field(..., description="Value to compare")
    
    @field_validator("property_name")
    @classmethod
    def validate_property_name(cls, v: str) -> str:
        if not v.replace("_", "").isalnum():
            raise ValueError("Property name must be alphanumeric")
        return v
    
    def to_dataclass(self) -> FilterCondition:
        return FilterCondition(
            property_name=self.property_name,
            operator=self.operator,
            value=self.value,
        )
```

### 2.2 Search Result Models (`models/weaviate_search_models.py`)

```python
"""Weaviate Search Models - Common response structures."""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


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
```

### 2.3 Delete Input Models (`models/weaviate_delete_models.py`)

```python
"""Weaviate Delete Input Models - Delete operation inputs."""

from dataclasses import dataclass
from typing import Optional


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
```

### 2.4 Delete Result Models (`models/weaviate_delete_models.py`)

```python
"""Weaviate Delete Models - Delete operation structures."""

from dataclasses import dataclass
from typing import Optional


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
```

---

## 3. Service Implementation

### 3.1 Filter Builder Utility (`utils/filter_builder.py`)

```python
from weaviate.classes.query import Filter as WeaviateFilter
from typing import Optional

class WeaviateFilterBuilder:
    """Utility class to build Weaviate filters from agnostic models."""
    
    @staticmethod
    def build(filter_group: Optional[FilterGroup]) -> Optional[WeaviateFilter]:
        """
        Convert FilterGroup to Weaviate Filter object.
        
        Args:
            filter_group: Agnostic FilterGroup dataclass
            
        Returns:
            Weaviate Filter object or None
        """
        if filter_group is None:
            return None
        
        return WeaviateFilterBuilder._build_group(filter_group)

    @staticmethod
    def _build_condition(condition: FilterCondition) -> WeaviateFilter:
        prop = WeaviateFilter.by_property(condition.property_name)
        operator_map = {
            FilterOperator.EQUAL: prop.equal,
            FilterOperator.NOT_EQUAL: prop.not_equal,
            FilterOperator.GREATER_THAN: prop.greater_than,
            FilterOperator.GREATER_OR_EQUAL: prop.greater_or_equal,
            FilterOperator.LESS_THAN: prop.less_than,
            FilterOperator.LESS_OR_EQUAL: prop.less_or_equal,
            FilterOperator.LIKE: prop.like,
            FilterOperator.CONTAINS_ANY: prop.contains_any,
            FilterOperator.CONTAINS_ALL: prop.contains_all,
            FilterOperator.CONTAINS_NONE: prop.contains_none,
            FilterOperator.IS_NULL: lambda v: prop.is_none(v),
        }
        return operator_map[condition.operator](condition.value)
    
    @staticmethod
    def _build_group(group: FilterGroup) -> WeaviateFilter:
        filters = []
        for item in group.conditions:
            if isinstance(item, FilterCondition):
                filters.append(WeaviateFilterBuilder._build_condition(item))
            else:
                filters.append(WeaviateFilterBuilder._build_group(item))
        
        if not filters:
            return None

        if group.logical_operator == LogicalOperator.AND:
            result = filters[0]
            for f in filters[1:]:
                result = result & f
            return result
        else:  # OR
            result = filters[0]
            for f in filters[1:]:
                result = result | f
            return result
```

### 3.2 Fetch Objects Implementation

```python
from weaviate.exceptions import WeaviateConnectionError, UnexpectedStatusCodeException

def _map_to_search_items(self, objects: List[any]) -> List[SearchResultItem]:
    """Helper to map Weaviate objects to SearchResultItems."""
    return [
        SearchResultItem(
            properties=dict(obj.properties),
            metadata=ObjectMetadata(
                uuid=str(obj.uuid),
                creation_time=obj.metadata.creation_time.isoformat() if obj.metadata.creation_time else None,
                update_time=obj.metadata.update_time.isoformat() if obj.metadata.update_time else None,
                distance=getattr(obj.metadata, 'distance', None),
                score=getattr(obj.metadata, 'score', None),
                explain_score=getattr(obj.metadata, 'explain_score', None),
            ),
        )
        for obj in objects
    ]

async def fetch_objects(
    self,
    input_data: FetchObjectsInput,
) -> SearchResult:
    """
    Fetch objects with pagination and optional filters.
    
    Args:
        input_data: FetchObjectsInput containing all parameters
        
    Returns:
        SearchResult with items and metadata
    """
    start_time = time.time()
    
    try:
        client = await self.connect()
        collection = client.collections.get(input_data.collection_name)
        
        # Build filter using utility class
        weaviate_filter = WeaviateFilterBuilder.build(input_data.filters)
        
        # Execute query
        if input_data.cursor:
            response = await collection.query.fetch_objects(
                limit=input_data.limit,
                after=input_data.cursor,
                filters=weaviate_filter,
                include_vector=input_data.include_vector,
                return_metadata=MetadataQuery(
                    creation_time=True,
                    update_time=True,
                ),
            )
        else:
            response = await collection.query.fetch_objects(
                limit=input_data.limit,
                offset=input_data.offset,
                filters=weaviate_filter,
                include_vector=input_data.include_vector,
                return_metadata=MetadataQuery(
                    creation_time=True,
                    update_time=True,
                ),
            )
        
        # Convert to result items using helper
        items = self._map_to_search_items(response.objects)
        
        # Get cursor for next page
        next_cursor = str(response.objects[-1].uuid) if response.objects else None
        
        return SearchResult(
            success=True,
            search_type=SearchType.FETCH,
            items=items,
            cursor=next_cursor,
            operation_time_ms=(time.time() - start_time) * 1000,
        )
        
    except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
         logger.error(f"Weaviate error in fetch_objects: {e}")
         return SearchResult(
            success=False,
            search_type=SearchType.FETCH,
            error_message=f"Weaviate Error: {str(e)}",
            operation_time_ms=(time.time() - start_time) * 1000,
        )
    except Exception as e:
        logger.error(f"fetch_objects failed: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.FETCH,
            error_message=str(e),
            operation_time_ms=(time.time() - start_time) * 1000,
        )
```

### 3.3 Delete Operations Implementation

```python
async def delete_by_id(
    self,
    input_data: DeleteByIdInput,
) -> DeleteByIdResult:
    """
    Delete a single object by UUID.
    
    Args:
        input_data: DeleteByIdInput containing collection and UUID
        
    Returns:
        DeleteByIdResult with status
    """
    start_time = time.time()
    
    try:
        client = await self.connect()
        collection = client.collections.get(input_data.collection_name)
        
        # Check if exists first
        exists = await collection.data.exists(input_data.uuid_to_delete)
        if not exists:
            return DeleteByIdResult(
                deleted=False,
                uuid=input_data.uuid_to_delete,
                error_message="Object not found",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        
        await collection.data.delete_by_id(input_data.uuid_to_delete)
        
        logger.info(f"Deleted object {input_data.uuid_to_delete} from {input_data.collection_name}")
        return DeleteByIdResult(
            deleted=True,
            uuid=input_data.uuid_to_delete,
            operation_time_ms=(time.time() - start_time) * 1000,
        )
        
    except Exception as e:
        logger.error(f"delete_by_id failed: {e}")
        return DeleteByIdResult(
            deleted=False,
            uuid=uuid_to_delete,
            error_message=str(e),
            operation_time_ms=(time.time() - start_time) * 1000,
        )


async def delete_many(
    self,
    input_data: DeleteManyInput,
) -> DeleteManyResult:
    """
    Delete multiple objects matching filter.
    
    SAFETY INTERACTION:
    1. Caller should first call with dry_run=True to get match count.
    2. Caller presents matches to user for confirmation.
    3. Only upon implicit/explicit confirmation does caller invoke with dry_run=False.
    
    Args:
        input_data: DeleteManyInput containing collection, filters, and dry_run flag
        
    Returns:
        DeleteManyResult with counts
    """
    start_time = time.time()
    
    try:
        client = await self.connect()
        collection = client.collections.get(input_data.collection_name)
        
        weaviate_filter = WeaviateFilterBuilder.build(input_data.filters)
        if weaviate_filter is None:
            return DeleteManyResult(
                success=False,
                error_message="Refusing to delete all. Filter is required for delete_many.",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        
        # Execute Delete
        result = await collection.data.delete_many(
            where=weaviate_filter,
            dry_run=input_data.dry_run,
        )
        
        if input_data.dry_run:
            logger.info(f"Dry run: {result.matches} objects would be deleted")
            return DeleteManyResult(
                success=True,
                dry_run=True,
                matches=result.matches,
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        
        logger.info(f"Deleted {result.successful} objects from {input_data.collection_name}")
        return DeleteManyResult(
            success=True,
            deleted_count=result.successful,
            failed_count=result.failed,
            dry_run=False,
            operation_time_ms=(time.time() - start_time) * 1000,
        )
        
    except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
        logger.error(f"Weaviate error in delete_many: {e}")
        return DeleteManyResult(
            success=False,
            error_message=f"Weaviate Error: {str(e)}",
            operation_time_ms=(time.time() - start_time) * 1000,
        )
    except Exception as e:
        logger.error(f"delete_many failed: {e}")
        return DeleteManyResult(
            success=False,
            error_message=str(e),
            operation_time_ms=(time.time() - start_time) * 1000,
        )
```

### 3.4 Search Operations Implementation

```python
async def search_near_text(
    self,
    input_data: NearTextSearchInput,
) -> SearchResult:
    """
    Semantic similarity search using near_text.
    
    Args:
        input_data: NearTextSearchInput containing all search parameters
        
    Returns:
        SearchResult with items and distances
    """
    start_time = time.time()
    
    try:
        client = await self.connect()
        collection = client.collections.get(input_data.collection_name)
        
        weaviate_filter = WeaviateFilterBuilder.build(input_data.filters)
        
        response = await collection.query.near_text(
            query=input_data.query,
            limit=input_data.limit,
            offset=input_data.offset,
            filters=weaviate_filter,
            distance=input_data.distance,
            return_metadata=MetadataQuery(distance=True),
        )
        
        items = self._map_to_search_items(response.objects)
        
        return SearchResult(
            success=True,
            search_type=SearchType.NEAR_TEXT,
            items=items,
            operation_time_ms=(time.time() - start_time) * 1000,
        )
        
    except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
        logger.error(f"Weaviate error in search_near_text: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.NEAR_TEXT,
            error_message=f"Weaviate Error: {str(e)}",
            operation_time_ms=(time.time() - start_time) * 1000,
        )
    except Exception as e:
        logger.error(f"search_near_text failed: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.NEAR_TEXT,
            error_message=str(e),
            operation_time_ms=(time.time() - start_time) * 1000,
        )


async def search_bm25(
    self,
    input_data: BM25SearchInput,
) -> SearchResult:
    """
    Keyword search using BM25F algorithm.
    
    Args:
        input_data: BM25SearchInput containing all search parameters
        
    Returns:
        SearchResult with items and scores
    """
    start_time = time.time()
    
    try:
        client = await self.connect()
        collection = client.collections.get(input_data.collection_name)
        
        weaviate_filter = WeaviateFilterBuilder.build(input_data.filters)
        
        response = await collection.query.bm25(
            query=input_data.query,
            limit=input_data.limit,
            offset=input_data.offset,
            filters=weaviate_filter,
            query_properties=input_data.properties,
            return_metadata=MetadataQuery(score=True),
        )
        
        items = self._map_to_search_items(response.objects)
        
        return SearchResult(
            success=True,
            search_type=SearchType.BM25,
            items=items,
            operation_time_ms=(time.time() - start_time) * 1000,
        )
        
    except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
        logger.error(f"Weaviate error in search_bm25: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.BM25,
            error_message=f"Weaviate Error: {str(e)}",
            operation_time_ms=(time.time() - start_time) * 1000,
        )
    except Exception as e:
        logger.error(f"search_bm25 failed: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.BM25,
            error_message=str(e),
            operation_time_ms=(time.time() - start_time) * 1000,
        )


async def search_hybrid(
    self,
    input_data: HybridSearchInput,
) -> SearchResult:
    """
    Hybrid search combining vector and keyword search.
    
    Args:
        input_data: HybridSearchInput containing all search parameters
        
    Returns:
        SearchResult with items and scores
    """
    start_time = time.time()
    
    try:
        client = await self.connect()
        collection = client.collections.get(input_data.collection_name)
        
        weaviate_filter = WeaviateFilterBuilder.build(input_data.filters)
        
        # Map fusion type
        from weaviate.classes.query import HybridFusion
        fusion_map = {
            HybridFusionType.RANKED: HybridFusion.RANKED,
            HybridFusionType.RELATIVE_SCORE: HybridFusion.RELATIVE_SCORE,
        }
        
        response = await collection.query.hybrid(
            query=input_data.query,
            alpha=input_data.alpha,
            limit=input_data.limit,
            offset=input_data.offset,
            filters=weaviate_filter,
            query_properties=input_data.properties,
            fusion_type=fusion_map[input_data.fusion_type],
            return_metadata=MetadataQuery(score=True, explain_score=True),
        )
        
        items = self._map_to_search_items(response.objects)
        
        return SearchResult(
            success=True,
            search_type=SearchType.HYBRID,
            items=items,
            operation_time_ms=(time.time() - start_time) * 1000,
        )
        
    except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
        logger.error(f"Weaviate error in search_hybrid: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.HYBRID,
            error_message=f"Weaviate Error: {str(e)}",
            operation_time_ms=(time.time() - start_time) * 1000,
        )
    except Exception as e:
        logger.error(f"search_hybrid failed: {e}")
        return SearchResult(
            success=False,
            search_type=SearchType.HYBRID,
            error_message=str(e),
            operation_time_ms=(time.time() - start_time) * 1000,
        )
```

---

## 4. Test Strategy

### 4.1 Test Cases Summary

| Method | Happy Path | Negative Path | Edge Cases |
|--------|------------|---------------|------------|
| `fetch_objects` | Basic fetch, with filters, pagination | Empty collection, invalid collection | Large offset (Slow), cursor pagination (preferred), deleted cursor |
| `delete_by_id` | Successful delete | Non-existent UUID, invalid UUID format | Already deleted object |
| `delete_many` | Delete with filters, dry_run | Missing filter, no matches | Max batch limit, partial failures |
| `search_near_text` | Basic search, with filters | Empty query, invalid collection | Distance threshold |
| `search_bm25` | Basic search, specific properties | No matches, invalid property | Special characters in query |
| `search_hybrid` | Basic search, custom alpha | Alpha out of range | All fusion types, Score explanation |
| `filter_complexity` | Nested groups (AND/OR trees) | Invalid operator for type | Deep nesting (recursion check), ContainsAny |

### 4.2 Sample Test Implementation

```python
import pytest
from unittest.mock import AsyncMock, MagicMock

@pytest.mark.asyncio
async def test_fetch_objects_with_pagination():
    """Test fetch_objects with limit and offset."""
    service = WeaviateService()
    service._client = AsyncMock()
    
    mock_collection = MagicMock()
    mock_response = MagicMock()
    mock_response.objects = [
        MagicMock(
            uuid="uuid-1",
            properties={"title": "Test"},
            metadata=MagicMock(creation_time=None, update_time=None),
        )
    ]
    mock_collection.query.fetch_objects = AsyncMock(return_value=mock_response)
    service._client.collections.get.return_value = mock_collection
    
    result = await service.fetch_objects("TestCollection", limit=10, offset=0)
    
    assert result.success is True
    assert result.count == 1
    assert result.items[0].properties["title"] == "Test"


@pytest.mark.asyncio
async def test_complex_filter_logic():
    """Test (A=1 OR B=2) AND (C=3) nested filter logic."""
    service = WeaviateService()
    service._client = AsyncMock()
    mock_collection = MagicMock()
    service._client.collections.get.return_value = mock_collection
    
    # (A=1 OR B=2)
    group_or = FilterGroup(
        conditions=[
            FilterCondition("A", FilterOperator.EQUAL, 1),
            FilterCondition("B", FilterOperator.EQUAL, 2)
        ],
        logical_operator=LogicalOperator.OR
    )
    # AND (C=3)
    complex_filter = FilterGroup(
        conditions=[
            group_or,
            FilterCondition("C", FilterOperator.EQUAL, 3)
        ],
        logical_operator=LogicalOperator.AND
    )
    
    await service.fetch_objects("TestCollection", filters=complex_filter)
    
    # Verification (implementation dependent, checking if builder was called correctly)
    # This assumes we mock the builder or check the args passed to fetch_objects
    assert mock_collection.query.fetch_objects.called


@pytest.mark.asyncio
async def test_delete_by_id_success():
    """Test successful delete_by_id."""
    service = WeaviateService()
    service._client = AsyncMock()
    
    mock_collection = MagicMock()
    mock_collection.data.exists = AsyncMock(return_value=True)
    mock_collection.data.delete_by_id = AsyncMock()
    service._client.collections.get.return_value = mock_collection
    
    result = await service.delete_by_id("TestCollection", "test-uuid")
    
    assert result.deleted is True
    assert result.uuid == "test-uuid"
    assert result.error_message is None


@pytest.mark.asyncio
async def test_delete_many_dry_run():
    """Test delete_many with dry_run mode."""
    service = WeaviateService()
    service._client = AsyncMock()
    
    mock_collection = MagicMock()
    mock_result = MagicMock(matches=5)
    mock_collection.data.delete_many = AsyncMock(return_value=mock_result)
    service._client.collections.get.return_value = mock_collection
    
    filters = FilterGroup(
        conditions=[FilterCondition("name", FilterOperator.LIKE, "Test*")]
    )
    result = await service.delete_many("TestCollection", filters, dry_run=True)
    
    assert result.success is True
    assert result.dry_run is True
    assert result.matches == 5
```

---

## 5. File Structure Update

```
qm_app/services/storage/weaviate/
├── models/
│   ├── __init__.py
│   ├── weaviate_config.py           # Existing
│   ├── weaviate_service_models.py   # Existing
│   ├── weaviate_filter_models.py    # NEW: Filter models
│   ├── weaviate_search_models.py    # NEW: Search result models
│   └── weaviate_delete_models.py    # NEW: Delete result models
├── utils/
│   ├── __init__.py
│   └── filter_builder.py            # NEW: Filter conversion utility
├── weaviate_service.py              # ENHANCED: Add new methods
└── tests/
    ├── test_weaviate_search.py      # NEW: Search tests
    └── test_weaviate_delete.py      # NEW: Delete tests
```

---

## 6. README Enhancement Section

### 6.1 Filter Construction Examples

Add a comprehensive section to `README.md` with practical filter examples:

#### Basic Filter Operations

```python
from qm_app.services.storage.weaviate.models.weaviate_filter_models import (
    FilterCondition,
    FilterGroup,
    FilterOperator,
    LogicalOperator,
)

# Example 1: Simple equality filter
filter_severity = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="severity",
            operator=FilterOperator.EQUAL,
            value="high",
        )
    ]
)

# Example 2: Range filter (numeric comparison)
filter_date_range = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="created_timestamp",
            operator=FilterOperator.GREATER_OR_EQUAL,
            value="2024-01-01T00:00:00Z",
        ),
        FilterCondition(
            property_name="created_timestamp",
            operator=FilterOperator.LESS_THAN,
            value="2024-12-31T23:59:59Z",
        ),
    ],
    logical_operator=LogicalOperator.AND,
)

# Example 3: Text pattern matching
filter_title_like = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="title",
            operator=FilterOperator.LIKE,
            value="*Performance*",  # Wildcards supported
        )
    ]
)

# Example 4: Array operations - ContainsAny
filter_tags_any = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="tags",
            operator=FilterOperator.CONTAINS_ANY,
            value=["bug", "regression", "critical"],
        )
    ]
)

# Example 5: Array operations - ContainsAll
filter_tags_all = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="labels",
            operator=FilterOperator.CONTAINS_ALL,
            value=["approved", "verified"],
        )
    ]
)

# Example 6: Array operations - ContainsNone
filter_exclude_tags = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="tags",
            operator=FilterOperator.CONTAINS_NONE,
            value=["deprecated", "archived"],
        )
    ]
)

# Example 7: Null check
filter_has_assignee = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="assignee",
            operator=FilterOperator.IS_NULL,
            value=False,  # False = not null, True = is null
        )
    ]
)
```

#### Complex Filter Groups (Nested Logic)

```python
# Example 8: OR logic - High severity OR critical priority
filter_critical_items = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="severity",
            operator=FilterOperator.EQUAL,
            value="high",
        ),
        FilterCondition(
            property_name="priority",
            operator=FilterOperator.EQUAL,
            value="critical",
        ),
    ],
    logical_operator=LogicalOperator.OR,
)

# Example 9: Nested groups - (High severity AND recent) OR (Critical priority)
recent_high_filter = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="severity",
            operator=FilterOperator.EQUAL,
            value="high",
        ),
        FilterCondition(
            property_name="created_at",
            operator=FilterOperator.GREATER_THAN,
            value="2024-01-01",
        ),
    ],
    logical_operator=LogicalOperator.AND,
)

critical_priority_filter = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="priority",
            operator=FilterOperator.EQUAL,
            value="critical",
        )
    ]
)

# Combine nested groups
complex_filter = FilterGroup(
    conditions=[recent_high_filter, critical_priority_filter],
    logical_operator=LogicalOperator.OR,
)

# Example 10: Multi-level nesting - Team X bugs OR (Team Y + High severity + Recent)
team_x_bugs = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="team",
            operator=FilterOperator.EQUAL,
            value="TeamX",
        ),
        FilterCondition(
            property_name="type",
            operator=FilterOperator.EQUAL,
            value="bug",
        ),
    ],
    logical_operator=LogicalOperator.AND,
)

team_y_high_recent = FilterGroup(
    conditions=[
        FilterCondition(
            property_name="team",
            operator=FilterOperator.EQUAL,
            value="TeamY",
        ),
        FilterCondition(
            property_name="severity",
            operator=FilterOperator.EQUAL,
            value="high",
        ),
        FilterCondition(
            property_name="days_old",
            operator=FilterOperator.LESS_OR_EQUAL,
            value=7,
        ),
    ],
    logical_operator=LogicalOperator.AND,
)

multi_team_filter = FilterGroup(
    conditions=[team_x_bugs, team_y_high_recent],
    logical_operator=LogicalOperator.OR,
)
```

#### Practical Use Cases with Search Operations

```python
from qm_app.services.storage.weaviate.models.weaviate_search_models import (
    FetchObjectsInput,
    NearTextSearchInput,
    BM25SearchInput,
    HybridSearchInput,
)
from qm_app.services.storage.weaviate import get_weaviate_service

# Use Case 1: Fetch high-severity RCAs from last quarter
service = get_weaviate_service()

fetch_input = FetchObjectsInput(
    collection_name="QADocuments",
    limit=20,
    filters=FilterGroup(
        conditions=[
            FilterCondition(
                property_name="source_type",
                operator=FilterOperator.EQUAL,
                value="RCA",
            ),
            FilterCondition(
                property_name="severity",
                operator=FilterOperator.EQUAL,
                value="high",
            ),
            FilterCondition(
                property_name="created_at",
                operator=FilterOperator.GREATER_THAN,
                value="2024-10-01",
            ),
        ],
        logical_operator=LogicalOperator.AND,
    ),
)

result = await service.fetch_objects(fetch_input)

# Use Case 2: Semantic search for performance issues, excluding resolved
search_input = NearTextSearchInput(
    collection_name="QADocuments",
    query="database performance degradation",
    limit=10,
    filters=FilterGroup(
        conditions=[
            FilterCondition(
                property_name="status",
                operator=FilterOperator.NOT_EQUAL,
                value="resolved",
            ),
            FilterCondition(
                property_name="tags",
                operator=FilterOperator.CONTAINS_ANY,
                value=["performance", "latency", "timeout"],
            ),
        ],
        logical_operator=LogicalOperator.AND,
    ),
    distance=0.7,  # Max distance threshold
)

search_result = await service.search_near_text(search_input)

# Use Case 3: BM25 keyword search on specific properties
bm25_input = BM25SearchInput(
    collection_name="QADocuments",
    query="authentication failure",
    limit=15,
    properties=["title", "content"],  # Only search these fields
    filters=FilterGroup(
        conditions=[
            FilterCondition(
                property_name="source_type",
                operator=FilterOperator.EQUAL,
                value="TEST_CASE",
            )
        ]
    ),
)

bm25_result = await service.search_bm25(bm25_input)

# Use Case 4: Hybrid search with custom alpha balance
hybrid_input = HybridSearchInput(
    collection_name="QADocuments",
    query="login security vulnerability",
    alpha=0.7,  # Favor vector search (semantic)
    limit=10,
    filters=FilterGroup(
        conditions=[
            FilterCondition(
                property_name="severity",
                operator=FilterOperator.EQUAL,
                value="high",
            ),
            FilterCondition(
                property_name="team",
                operator=FilterOperator.CONTAINS_ANY,
                value=["Security", "Authentication"],
            ),
        ],
        logical_operator=LogicalOperator.AND,
    ),
)

hybrid_result = await service.search_hybrid(hybrid_input)
```

#### Delete Operations with Filters

```python
from qm_app.services.storage.weaviate.models.weaviate_delete_models import (
    DeleteByIdInput,
    DeleteManyInput,
)

# Use Case 5: Delete by ID
delete_input = DeleteByIdInput(
    collection_name="QADocuments",
    uuid_to_delete="123e4567-e89b-12d3-a456-426614174000",
)

delete_result = await service.delete_by_id(delete_input)

# Use Case 6: Bulk delete with dry run (preview)
delete_many_input = DeleteManyInput(
    collection_name="QADocuments",
    filters=FilterGroup(
        conditions=[
            FilterCondition(
                property_name="status",
                operator=FilterOperator.EQUAL,
                value="archived",
            ),
            FilterCondition(
                property_name="created_at",
                operator=FilterOperator.LESS_THAN,
                value="2023-01-01",
            ),
        ],
        logical_operator=LogicalOperator.AND,
    ),
    dry_run=True,  # Preview mode - no actual deletion
)

dry_run_result = await service.delete_many(delete_many_input)
print(f"Would delete {dry_run_result.matches} documents")

# Use Case 7: Actual bulk delete after confirmation
if dry_run_result.matches > 0 and user_confirmed:
    delete_many_input.dry_run = False  # ERROR: Can't modify frozen dataclass!
    # Correct approach: Create new instance
    actual_delete_input = DeleteManyInput(
        collection_name=delete_many_input.collection_name,
        filters=delete_many_input.filters,
        dry_run=False,  # Execute deletion
    )
    actual_result = await service.delete_many(actual_delete_input)
    print(f"Deleted {actual_result.deleted_count} documents")
```

### 6.2 Filter Operator Reference

| Operator | Use Case | Value Type | Example |
|----------|----------|------------|---------|
| `EQUAL` | Exact match | Any | `property_name="status", operator=EQUAL, value="open"` |
| `NOT_EQUAL` | Exclusion | Any | `property_name="team", operator=NOT_EQUAL, value="archived"` |
| `GREATER_THAN` | Range (numeric/date) | Number/String | `property_name="score", operator=GREATER_THAN, value=90` |
| `GREATER_OR_EQUAL` | Range (inclusive) | Number/String | `property_name="created_at", operator=GREATER_OR_EQUAL, value="2024-01-01"` |
| `LESS_THAN` | Range (numeric/date) | Number/String | `property_name="age_days", operator=LESS_THAN, value=30` |
| `LESS_OR_EQUAL` | Range (inclusive) | Number/String | `property_name="priority", operator=LESS_OR_EQUAL, value=5` |
| `LIKE` | Pattern matching | String | `property_name="title", operator=LIKE, value="*bug*"` (wildcards: `*`, `?`) |
| `CONTAINS_ANY` | Array contains at least one | List | `property_name="tags", operator=CONTAINS_ANY, value=["urgent", "critical"]` |
| `CONTAINS_ALL` | Array contains all values | List | `property_name="labels", operator=CONTAINS_ALL, value=["reviewed", "approved"]` |
| `CONTAINS_NONE` | Array contains none | List | `property_name="tags", operator=CONTAINS_NONE, value=["spam", "test"]` |
| `IS_NULL` | Null/existence check | Boolean | `property_name="assignee", operator=IS_NULL, value=True` (True=is null, False=not null) |

---

## 7. Implementation Checklist

- [ ] Create `weaviate_filter_models.py` with filter dataclasses
- [ ] Create `weaviate_search_models.py` with search result and input models
- [ ] Create `weaviate_delete_models.py` with delete input and result models
- [ ] Create `filter_builder.py` utility for Weaviate filter conversion
- [ ] Implement `fetch_objects()` in WeaviateService (using `FetchObjectsInput`)
- [ ] Implement `delete_by_id()` in WeaviateService (using `DeleteByIdInput`)
- [ ] Implement `delete_many()` in WeaviateService (using `DeleteManyInput`)
- [ ] Implement `search_near_text()` in WeaviateService (using `NearTextSearchInput`)
- [ ] Implement `search_bm25()` in WeaviateService (using `BM25SearchInput`)
- [ ] Implement `search_hybrid()` in WeaviateService (using `HybridSearchInput`)
- [ ] Write unit tests for all new methods
- [ ] Update debug_playground_weaviate.py with new features
- [ ] Update __init__.py exports
- [ ] **Enhance README.md with Section 6 filter examples and delete/search example**
