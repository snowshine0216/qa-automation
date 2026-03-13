# Database Service Architecture

## Design Philosophy

The Database Service follows **functional programming** principles combined with Django's ORM, emphasizing:

1. **Composability**: Small, reusable filter functions that can be composed
2. **Immutability**: Query filters don't mutate state
3. **Declarative**: Describe what you want, not how to get it
4. **Type Safety**: Leverage Python type hints for better IDE support

## Architecture Layers

```mermaid
graph TD
    A[Application Layer] --> B[Query Composition Layer]
    B --> C[Filter Functions]
    C --> D[Django ORM]
    D --> E[(Database)]
    
    F[Bulk Operations] --> D
    G[Async Wrappers] --> D
```

## Core Patterns

### 1. Filter Function Pattern

Each filter is a **higher-order function** that returns a function accepting a queryset:

```python
def with_build_number(build_number):
    def filter_func(queryset):
        return queryset.filter(build_number=build_number)
    return filter_func
```

This enables **partial application** and **function composition**.

### 2. Composition Pattern

Multiple filters are composed using `compose_filters`:

```python
def compose_filters(*filter_funcs):
    def composed(queryset):
        for filter_func in filter_funcs:
            queryset = filter_func(queryset)
        return queryset
    return composed
```

This is a **reduce** operation over filter functions.

### 3. Bulk Operations Pattern

The `bulk_update_or_create` function provides efficient batch operations:

- **Single Transaction**: All operations wrapped in `transaction.atomic()`
- **Composite Keys**: Supports both single and multi-field unique identifiers
- **Deduplication**: Automatically handles duplicate keys within a batch
- **Batch Processing**: Processes data in configurable batch sizes

### 4. Async Wrapper Pattern

Synchronous Django ORM operations are wrapped with `sync_to_async`:

```python
@sync_to_async
def get_test_analysis_results(build_number, consolidate_status):
    queryset = ABATestAnalysis.objects.filter(...)
    return list(queryset)
```

## Data Flow

1. **Query Definition**: Application defines filters using composition
2. **Query Execution**: Composed filter applied to base queryset
3. **Result Processing**: Results converted to appropriate format
4. **Caching** (optional): Results cached for future requests

## Performance Optimizations

- **Lazy Evaluation**: Django querysets are lazy; filters don't execute until needed
- **Batch Processing**: Large datasets processed in chunks to avoid memory issues
- **Connection Pooling**: Reuses database connections
- **Retry Logic**: Automatic retry on transient connection errors
