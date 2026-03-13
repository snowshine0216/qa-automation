# Database Service Components

## 1. Query Builder (`db_query.py`)

### Core Function: `get_db_results_by_filters`

The foundation of the query system - accepts filters as either dictionaries or callables.

```python
def get_db_results_by_filters(filters=None, base_query=None, exclude_filters=None):
    queryset = base_query if base_query is not None else ABATestResult.objects
    
    if callable(filters):
        queryset = filters(queryset)
    elif isinstance(filters, dict):
        queryset = queryset.filter(**filters)
    
    return queryset
```

### Filter Functions

All filter functions follow the same pattern - they return a closure that modifies a queryset:

#### Basic Filters
- **`with_build_number(build_number)`**: Exact build match
- **`with_level_id(level_ids=[8, 3, 67, 66])`**: Filter by test levels
- **`with_consolidate_status(consolidate_status)`**: Filter by consolidation status
- **`with_test_id(test_id)`**: Filter by specific test ID

#### Exclusion Filters
- **`exclude_passed()`**: Exclude passed test results
- **`exclude_zero_record_and_passed()`**: Exclude passed and zero-record tests
- **`exclude_not_run()`**: Exclude tests that didn't run

#### Complex Filters
- **`filter_not_run_or_zero()`**: Matches tests with `tot_nbr=0` or `tot_nbr_failed==tot_nbr`
- **`exclude_existing_testanalysis_results(build_number, consolidate_status)`**: Excludes already-analyzed tests
- **`with_distinct_result_links()`**: Returns only unique result links (uses window functions)

### Composed Queries

Pre-built compositions for common use cases:

```python
def get_results_to_analyze(build_number, consolidate_status=None):
    return compose_filters(
        exclude_zero_record_and_passed(),
        with_build_number(build_number),
        with_level_id(),
        exclude_existing_testanalysis_results(build_number, consolidate_status),
        exclude_not_run()
    )
```

## 2. Bulk Operations (`db_operation.py`)

### `bulk_update_or_create`

The workhorse function for efficient database operations.

**Features:**
- Supports composite keys (multiple fields as unique identifier)
- Deduplicates within batch to avoid conflicts
- Single transaction per batch for atomicity
- Configurable batch size (default: 1000)

**Usage:**
```python
objects_data = [
    ({'id': 1}, {'name': 'Test 1', 'value': 100}),
    ({'id': 2}, {'name': 'Test 2', 'value': 200}),
]

created, updated = bulk_update_or_create(
    model=MyModel,
    objects_data=objects_data,
    id_field='id',  # or ['field1', 'field2'] for composite
    batch_size=1000
)
```

### Async Database Operations

All database operations are wrapped with `@sync_to_async` for use in async contexts:

- **`get_test_analysis_results`**: Fetches analysis results with annotations
- **`get_build_summary`**: Retrieves build summary statistics
- **`save_analysis_results`**: Saves analysis data in bulk
- **`save_note_analysis_results`**: Saves LLM categorization results

### Batch Processing

**`get_db_results_batch`** provides cursor-based pagination:

```python
batch_getter = get_db_results_batch(
    filter_func=get_results_to_analyze(build_number),
    base_query=ABATestResult.objects,
    batch_size=100
)

last_id = None
while True:
    batch = await batch_getter(last_id)
    if not batch:
        break
    # Process batch
    last_id = batch[-1].test_result_id
```

## 3. Connection Management (`sqlserver_conn.py`)

Provides connection utilities for SQL Server:

- Connection string building
- Connection pooling
- Error handling and retry logic
- Context managers for safe resource management

## 4. Helper Functions

### `get_latest_value_cnt`

Gets the latest value for a field and total count:

```python
latest_build, count = get_latest_value_cnt(
    model=ABABuildResult,
    field_name='build_number',
    condition={'level_id__in': [8, 3]}
)
```

### `get_distinct_value`

Returns distinct values for a field:

```python
distinct_builds = get_distinct_value(
    model=ABABuildResult,
    field_name='build_number',
    condition={'level_id': 8}
)
```

## Design Principles Applied

### 1. Single Responsibility
Each filter function has one job - apply a specific filter condition.

### 2. Open/Closed Principle
New filters can be added without modifying existing code. Composition allows extending behavior.

### 3. Dependency Inversion
High-level query compositions depend on abstractions (filter functions), not concrete implementations.

### 4. Functional Programming
- **Pure Functions**: Filter functions have no side effects
- **Higher-Order Functions**: Functions that return functions
- **Function Composition**: Building complex behavior from simple parts
