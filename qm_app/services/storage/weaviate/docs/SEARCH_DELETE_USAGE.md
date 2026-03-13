# Weaviate Search & Delete Enhancement - Usage Guide

## 🎯 New Features

This enhancement adds comprehensive search and delete capabilities to the Weaviate service:

- **📋 Object Fetching**: Paginated retrieval with cursor/offset support and filters
- **🔍 Semantic Search**: `near_text` vector similarity search
- **🔎 Keyword Search**: BM25F full-text search
- **⚡ Hybrid Search**: Combined vector + keyword search with configurable fusion
- **🗑️ Delete By ID**: Single object deletion with existence check
- **🗑️ Batch Delete**: Filter-based deletion with dry-run preview
- **🔧 Advanced Filters**: Comprehensive filter operators including array operations

---

## 📦 Filter Models

### Filter Operators

| Operator | Description | Value Type | Example |
|----------|-------------|------------|---------|
| `EQUAL` | Exact match | Any | `FilterCondition("status", EQUAL, "active")` |
| `NOT_EQUAL` | Exclusion | Any | `FilterCondition("team", NOT_EQUAL, "archived")` |
| `GREATER_THAN` | Numeric/date comparison | Number/String | `FilterCondition("score", GREATER_THAN, 90)` |
| `GREATER_OR_EQUAL` | Range (inclusive) | Number/String | `FilterCondition("created_at", GREATER_OR_EQUAL, "2024-01-01")` |
| `LESS_THAN` | Numeric/date comparison | Number/String | `FilterCondition("age_days", LESS_THAN, 30)` |
| `LESS_OR_EQUAL` | Range (inclusive) | Number/String | `FilterCondition("priority", LESS_OR_EQUAL, 5)` |
| `LIKE` | Pattern matching with wildcards | String | `FilterCondition("title", LIKE, "*bug*")` |
| `CONTAINS_ANY` | Array contains ≥1 value | List | `FilterCondition("tags", CONTAINS_ANY, ["urgent", "critical"])` |
| `CONTAINS_ALL` | Array contains all values | List | `FilterCondition("labels", CONTAINS_ALL, ["reviewed", "approved"])` |
| `CONTAINS_NONE` | Array contains none | List | `FilterCondition("tags", CONTAINS_NONE, ["spam", "test"])` |
| `IS_NULL` | Null/existence check | Boolean | `FilterCondition("assignee", IS_NULL, True)` |

### Basic Filter Examples

```python
from qm_app.services.storage.weaviate.models import (
    FilterCondition,
    FilterGroup,
    FilterOperator,
    LogicalOperator,
)

# Example 1: Simple equality filter
filter_active = FilterGroup(
    conditions=[
        FilterCondition("status", FilterOperator.EQUAL, "active"),
    ]
)

# Example 2: Range filter (date)
filter_recent = FilterGroup(
    conditions=[
        FilterCondition("created_at", FilterOperator.GREATER_OR_EQUAL, "2024-01-01"),
        FilterCondition("created_at", FilterOperator.LESS_THAN, "2024-12-31"),
    ],
    logical_operator=LogicalOperator.AND,
)

# Example 3: Text pattern matching
filter_title = FilterGroup(
    conditions=[
        FilterCondition("title", FilterOperator.LIKE, "*Performance*"),
    ]
)

# Example 4: Array operations
filter_tags = FilterGroup(
    conditions=[
        FilterCondition("tags", FilterOperator.CONTAINS_ANY, ["bug", "critical"]),
    ]
)
```

### Complex Nested Filters

```python
# Example: (High severity AND recent) OR (Critical priority)
high_and_recent = FilterGroup(
    conditions=[
        FilterCondition("severity", FilterOperator.EQUAL, "high"),
        FilterCondition("created_at", FilterOperator.GREATER_THAN, "2024-01-01"),
    ],
    logical_operator=LogicalOperator.AND,
)

critical_priority = FilterGroup(
    conditions=[
        FilterCondition("priority", FilterOperator.EQUAL, "critical"),
    ]
)

complex_filter = FilterGroup(
    conditions=[high_and_recent, critical_priority],
    logical_operator=LogicalOperator.OR,
)
```

---

## 🔍 Search Operations

### 1. Fetch Objects (Paginated Retrieval)

```python
from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import (
    FetchObjectsInput,
    FilterGroup,
    FilterCondition,
    FilterOperator,
)

service = await get_weaviate_service()

# Basic fetch
input_data = FetchObjectsInput(
    collection_name="QADocuments",
    limit=20,
)
result = await service.fetch_objects(input_data)

# With filters
filter_group = FilterGroup(
    conditions=[
        FilterCondition("source_type", FilterOperator.EQUAL, "RCA"),
        FilterCondition("severity", FilterOperator.EQUAL, "high"),
    ],
    logical_operator=LogicalOperator.AND,
)

input_data = FetchObjectsInput(
    collection_name="QADocuments",
    limit=20,
    filters=filter_group,
)
result = await service.fetch_objects(input_data)

# Cursor pagination (recommended for deep pagination)
input_data = FetchObjectsInput(
    collection_name="QADocuments",
    limit=20,
    cursor=result.cursor,  # From previous page
)
result_page2 = await service.fetch_objects(input_data)
```

### 2. Semantic Search (near_text)

```python
from qm_app.services.storage.weaviate.models import NearTextSearchInput

input_data = NearTextSearchInput(
    collection_name="QADocuments",
    query="database performance degradation",
    limit=10,
    distance=0.7,  # Max distance threshold
    filters=FilterGroup(
        conditions=[
            FilterCondition("status", FilterOperator.NOT_EQUAL, "resolved"),
        ],
    ),
)

result = await service.search_near_text(input_data)

# Access results
for item in result.items:
    print(f"Title: {item.properties['title']}")
    print(f"Distance: {item.metadata.distance}")
```

### 3. Keyword Search (BM25)

```python
from qm_app.services.storage.weaviate.models import BM25SearchInput

input_data = BM25SearchInput(
    collection_name="QADocuments",
    query="authentication failure",
    limit=15,
    properties=["title", "content"],  # Search only these fields
    filters=FilterGroup(
        conditions=[
            FilterCondition("source_type", FilterOperator.EQUAL, "TEST_CASE"),
        ],
    ),
)

result = await service.search_bm25(input_data)

# Access scores
for item in result.items:
    print(f"Title: {item.properties['title']}")
    print(f"BM25 Score: {item.metadata.score}")
```

### 4. Hybrid Search (Vector + Keyword)

```python
from qm_app.services.storage.weaviate.models import (
    HybridSearchInput,
    HybridFusionType,
)

input_data = HybridSearchInput(
    collection_name="QADocuments",
    query="login security vulnerability",
    alpha=0.7,  # 0=pure keyword, 1=pure vector, 0.5=balanced
    limit=10,
    fusion_type=HybridFusionType.RELATIVE_SCORE,  # or RANKED
    filters=FilterGroup(
        conditions=[
            FilterCondition("severity", FilterOperator.EQUAL, "high"),
        ],
    ),
)

result = await service.search_hybrid(input_data)

# Access hybrid scores
for item in result.items:
    print(f"Title: {item.properties['title']}")
    print(f"Score: {item.metadata.score}")
    print(f"Explanation: {item.metadata.explain_score}")
```

---

## 🗑️ Delete Operations

### 1. Delete by ID

```python
from qm_app.services.storage.weaviate.models import DeleteByIdInput

input_data = DeleteByIdInput(
    collection_name="QADocuments",
    uuid_to_delete="123e4567-e89b-12d3-a456-426614174000",
)

result = await service.delete_by_id(input_data)

if result.deleted:
    print(f"✓ Deleted in {result.operation_time_ms:.2f}ms")
else:
    print(f"✗ Error: {result.error_message}")
```

### 2. Batch Delete with Dry Run

```python
from qm_app.services.storage.weaviate.models import DeleteManyInput

# Step 1: DRY RUN - Preview what will be deleted
filter_group = FilterGroup(
    conditions=[
        FilterCondition("status", FilterOperator.EQUAL, "archived"),
        FilterCondition("created_at", FilterOperator.LESS_THAN, "2023-01-01"),
    ],
    logical_operator=LogicalOperator.AND,
)

input_data = DeleteManyInput(
    collection_name="QADocuments",
    filters=filter_group,
    dry_run=True,  # SAFE: Only count, don't delete
)

dry_result = await service.delete_many(input_data)
print(f"Would delete {dry_result.matches} objects")

# Step 2: Get user confirmation
if dry_result.matches > 0:
    user_confirmed = input(f"Delete {dry_result.matches} objects? (yes/no): ")
    
    if user_confirmed.lower() == "yes":
        # Step 3: Execute actual deletion
        input_data = DeleteManyInput(
            collection_name="QADocuments",
            filters=filter_group,
            dry_run=False,  # EXECUTE deletion
        )
        
        result = await service.delete_many(input_data)
        print(f"✓ Deleted {result.deleted_count} objects")
        if result.failed_count > 0:
            print(f"⚠ Failed: {result.failed_count} objects")
```

---

## 🎨 Complete Usage Example

```python
import asyncio
from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import *

async def find_and_cleanup_old_rcas():
    """Find high-severity RCAs and clean up old archived ones."""
    service = await get_weaviate_service()
    
    # 1. Find high-severity RCAs from last quarter
    high_severity_filter = FilterGroup(
        conditions=[
            FilterCondition("source_type", FilterOperator.EQUAL, "RCA"),
            FilterCondition("severity", FilterOperator.EQUAL, "high"),
            FilterCondition("created_at", FilterOperator.GREATER_THAN, "2024-10-01"),
        ],
        logical_operator=LogicalOperator.AND,
    )
    
    fetch_input = FetchObjectsInput(
        collection_name="QADocuments",
        limit=50,
        filters=high_severity_filter,
    )
    
    result = await service.fetch_objects(fetch_input)
    print(f"Found {result.count} high-severity RCAs")
    
    # 2. Semantic search for similar issues
    if result.count > 0:
        first_rca = result.items[0]
        search_input = NearTextSearchInput(
            collection_name="QADocuments",
            query=first_rca.properties["content"],
            limit=10,
            distance=0.5,
        )
        
        similar = await service.search_near_text(search_input)
        print(f"Found {similar.count} similar RCAs")
    
    # 3. Clean up old archived data (with safety check)
    old_filter = FilterGroup(
        conditions=[
            FilterCondition("status", FilterOperator.EQUAL, "archived"),
            FilterCondition("created_at", FilterOperator.LESS_THAN, "2023-01-01"),
        ],
        logical_operator=LogicalOperator.AND,
    )
    
    delete_input = DeleteManyInput(
        collection_name="QADocuments",
        filters=old_filter,
        dry_run=True,
    )
    
    dry_result = await service.delete_many(delete_input)
    print(f"Would clean up {dry_result.matches} old archived documents")

# Run
asyncio.run(find_and_cleanup_old_rcas())
```

---

## 🧪 Testing

Run the debug playground to test all features:

```bash
python -m qm_app.services.storage.weaviate.debug_playground_search_delete
```

Run unit tests:

```bash
pytest qm_app/services/storage/weaviate/tests/test_weaviate_search.py -v
pytest qm_app/services/storage/weaviate/tests/test_weaviate_delete.py -v
```

---

## ⚠️ Best Practices

1. **Pagination**: Use `cursor` for deep pagination (>1000 results), as `offset` gets slower
2. **Filters**: Always add filters to `delete_many` to prevent accidental full collection deletion
3. **Dry Run**: Always run `delete_many` with `dry_run=True` first to verify
4. **Alpha Tuning**: For hybrid search, start with `alpha=0.5` and adjust based on results
5. **Distance Threshold**: For `near_text`, use `distance=0.7` as a starting point
6. **Immutability**: Remember all input models are frozen dataclasses - create new instances instead of modifying

---

## 📚 API Reference

### SearchResult Properties

```python
result.success          # bool: Operation success
result.search_type      # SearchType: Type of search performed
result.items           # List[SearchResul tItem]: Result items
result.count           # int: Number of items (property)
result.cursor          # Optional[str]: Next page cursor
result.operation_time_ms # float: Duration in milliseconds
result.error_message    # Optional[str]: Error details
```

### DeleteManyResult Properties

```python
result.success         # bool: Operation success
result.deleted_count   # int: Successfully deleted
result.failed_count    # int: Failed deletions
result.dry_run         # bool: Was this a dry run?
result.matches         # Optional[int]: Objects matched (dry run)
result.error_message   # Optional[str]: Error details
result.operation_time_ms # float: Duration in milliseconds
```
