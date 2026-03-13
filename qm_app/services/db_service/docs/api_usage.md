# Database Service API Usage

## Query Building

### Basic Usage

```python
from qm_app.services.db_service.db_query import (
    get_db_results_by_filters,
    with_build_number,
    with_level_id,
    exclude_passed
)

# Simple filter
results = get_db_results_by_filters(
    filters=with_build_number("11.5.0600.0100"),
    base_query=ABATestResult.objects
)

# Composed filters
from qm_app.services.db_service.db_query import compose_filters

complex_filter = compose_filters(
    with_build_number("11.5.0600.0100"),
    with_level_id([8, 3]),
    exclude_passed()
)

results = get_db_results_by_filters(
    filters=complex_filter,
    base_query=ABATestResult.objects
)
```

### Pre-built Query Functions

```python
from qm_app.services.db_service.db_query import get_results_to_analyze

# Get all test results ready for analysis
filter_func = get_results_to_analyze(
    build_number="11.5.0600.0100",
    consolidate_status=0
)

results = get_db_results_by_filters(
    filters=filter_func,
    base_query=ABATestResult.objects
)
```

## Bulk Operations

### Simple Bulk Create/Update

```python
from qm_app.services.db_service.db_operation import bulk_update_or_create
from qm_app.models.aba_models import ABATestAnalysis

# Prepare data
objects_data = [
    (
        {'test_result_id': 123, 'build_number': '11.5.0600.0100'},  # Key
        {'test_name': 'Test1', 'failure_type': 1}  # Data
    ),
    (
        {'test_result_id': 124, 'build_number': '11.5.0600.0100'},
        {'test_name': 'Test2', 'failure_type': 2}
    ),
]

# Execute bulk operation
created, updated = bulk_update_or_create(
    model=ABATestAnalysis,
    objects_data=objects_data,
    id_field=['test_result_id', 'build_number'],  # Composite key
    batch_size=1000
)

print(f"Created: {created}, Updated: {updated}")
```

### Async Bulk Operations

```python
from qm_app.services.db_service.db_operation import save_analysis_results

# Async context
async def process_analysis():
    results = [
        {
            'test_id': 1,
            'test_result_id': 123,
            'build_number': '11.5.0600.0100',
            'analysis': [
                {'note_id': 'N1', 'note_title': 'Error 1'},
                {'note_id': 'N2', 'note_title': 'Error 2'}
            ]
        }
    ]
    
    saved_count = await save_analysis_results(results)
    print(f"Saved {saved_count} records")
```

## Batch Processing

### Processing Large Datasets

```python
from qm_app.services.db_service.db_operation import get_db_results_batch
from qm_app.services.db_service.db_query import get_results_to_analyze

async def process_all_results(build_number):
    # Create batch getter
    batch_getter = await get_db_results_batch(
        filter_func=get_results_to_analyze(build_number),
        base_query=ABATestResult.objects,
        batch_size=100
    )
    
    last_id = None
    total_processed = 0
    
    while True:
        batch = await batch_getter(last_id)
        if not batch:
            break
        
        # Process batch
        for result in batch:
            # Your processing logic here
            pass
        
        total_processed += len(batch)
        last_id = batch[-1].test_result_id
        print(f"Processed {total_processed} results")
```

## Async Database Queries

### Fetching Data

```python
from qm_app.services.db_service.db_operation import (
    get_test_analysis_results,
    get_build_summary
)

async def fetch_analysis_data(build_number):
    # Get test analysis results with annotations
    results = await get_test_analysis_results(
        build_number=build_number,
        consolidate_status=0
    )
    
    # Get build summary
    summary = await get_build_summary(
        build_number=build_number,
        consolidate_status=0
    )
    
    return results, summary
```

## Error Handling

### Connection Retry

```python
from qm_app.services.db_service.db_operation import handle_db_timeout_error

async def safe_db_operation():
    max_retries = 3
    for attempt in range(max_retries):
        try:
            result = await some_db_operation()
            return result
        except Exception as e:
            should_retry = await handle_db_timeout_error(e, "operation_name")
            if not should_retry or attempt == max_retries - 1:
                raise
```

## Best Practices

### 1. Use Composition for Complex Queries

```python
# Good: Composable and reusable
def get_failed_tests_for_analysis(build_number):
    return compose_filters(
        with_build_number(build_number),
        exclude_passed(),
        exclude_not_run(),
        with_level_id([8, 3])
    )

# Avoid: Hardcoded and not reusable
def get_failed_tests(build_number):
    return ABATestResult.objects.filter(
        build_number=build_number,
        result_type_id__ne=10,
        tot_nbr__gt=0,
        level_id__in=[8, 3]
    )
```

### 2. Use Batch Processing for Large Datasets

```python
# Good: Memory efficient
async def process_large_dataset():
    batch_getter = await get_db_results_batch(...)
    # Process in chunks

# Avoid: Loads everything into memory
def process_all():
    all_results = list(ABATestResult.objects.all())  # BAD!
```

### 3. Use Bulk Operations

```python
# Good: Single transaction, efficient
bulk_update_or_create(model, objects_data, id_field)

# Avoid: Multiple transactions, slow
for obj_data in objects_data:
    Model.objects.update_or_create(...)  # BAD!
```
