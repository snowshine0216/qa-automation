# Database Service Future Enhancements

## Code Quality & Standards (Linus-Level Scrutiny)

### Critical Issues

1. **Type Hints Incomplete**
   - Many functions lack return type annotations
   - Parameter types not consistently specified
   - Use `typing.Protocol` for filter function signatures

```python
# Current
def with_build_number(build_number):
    def filter_func(queryset):
        return queryset.filter(build_number=build_number)
    return filter_func

# Should be
from typing import Callable
from django.db.models import QuerySet

FilterFunc = Callable[[QuerySet], QuerySet]

def with_build_number(build_number: str) -> FilterFunc:
    def filter_func(queryset: QuerySet) -> QuerySet:
        return queryset.filter(build_number=build_number)
    return filter_func
```

2. **Error Handling Inconsistent**
   - Some functions silently return empty lists on error
   - Others raise exceptions
   - No standardized error types

**Recommendation**: Define custom exception hierarchy:
```python
class DatabaseServiceError(Exception):
    pass

class QueryBuildError(DatabaseServiceError):
    pass

class BulkOperationError(DatabaseServiceError):
    pass
```

3. **Logging Levels Misused**
   - `logger.info()` used for debug-level details
   - Missing context in error logs
   - No structured logging

### Functional Programming Violations

1. **Impure Functions**
   - `bulk_update_or_create` modifies database state (acceptable for this use case)
   - But should be clearly documented as having side effects

2. **Missing Monadic Patterns**
   - No `Result` or `Option` types for error handling
   - Consider using `returns` library for Railway-Oriented Programming

```python
from returns.result import Result, Success, Failure

def safe_bulk_update(model, data) -> Result[tuple[int, int], str]:
    try:
        created, updated = bulk_update_or_create(model, data)
        return Success((created, updated))
    except Exception as e:
        return Failure(str(e))
```

## Architecture Improvements

### 1. Repository Pattern

Abstract database access behind repositories:

```python
class TestResultRepository:
    def __init__(self, model=ABATestResult):
        self.model = model
    
    async def find_by_build(self, build_number: str) -> List[ABATestResult]:
        filter_func = with_build_number(build_number)
        return await self._execute_query(filter_func)
    
    async def _execute_query(self, filter_func):
        queryset = get_db_results_by_filters(
            filters=filter_func,
            base_query=self.model.objects
        )
        return await sync_to_async(list)(queryset)
```

### 2. Query Object Pattern

Encapsulate complex queries:

```python
@dataclass
class TestResultQuery:
    build_number: str
    level_ids: List[int] = field(default_factory=lambda: [8, 3])
    exclude_passed: bool = True
    consolidate_status: Optional[int] = None
    
    def to_filter(self) -> FilterFunc:
        filters = [
            with_build_number(self.build_number),
            with_level_id(self.level_ids)
        ]
        if self.exclude_passed:
            filters.append(exclude_passed())
        if self.consolidate_status is not None:
            filters.append(with_consolidate_status(self.consolidate_status))
        return compose_filters(*filters)
```

### 3. Unit of Work Pattern

Manage transactions across multiple operations:

```python
class UnitOfWork:
    def __init__(self):
        self._operations = []
    
    def register(self, operation):
        self._operations.append(operation)
    
    async def commit(self):
        async with transaction.atomic():
            for op in self._operations:
                await op()
```

## Performance Enhancements

### 1. Query Optimization

- **Add Query Profiling**: Log slow queries automatically
- **Implement Query Caching**: Cache frequently-used query results
- **Use `select_related` and `prefetch_related`**: Reduce N+1 queries

```python
def with_related_data():
    def filter_func(queryset):
        return queryset.select_related('level', 'build').prefetch_related('notes')
    return filter_func
```

### 2. Connection Pooling

- Use `django-db-connection-pool` for better connection management
- Configure pool size based on load testing

### 3. Async Database Driver

- Consider `asyncpg` for PostgreSQL or async MySQL drivers
- Would eliminate need for `sync_to_async` wrappers

## Testing Improvements

### 1. Property-Based Testing

Use `hypothesis` for testing filter composition:

```python
from hypothesis import given, strategies as st

@given(st.text(), st.lists(st.integers()))
def test_filter_composition_is_associative(build, levels):
    f1 = compose_filters(with_build_number(build), with_level_id(levels))
    f2 = compose_filters(with_level_id(levels), with_build_number(build))
    # Assert both produce same results
```

### 2. Integration Tests

- Test actual database operations with test fixtures
- Use `pytest-django` for better test isolation

### 3. Performance Tests

- Benchmark bulk operations with different batch sizes
- Profile query execution time

## Documentation

### 1. API Documentation

Generate API docs from docstrings using Sphinx:

```python
def bulk_update_or_create(
    model: Type[Model],
    objects_data: List[Tuple[Dict, Dict]],
    id_field: Union[str, List[str]],
    batch_size: int = 1000
) -> Tuple[int, int]:
    """
    Efficiently bulk update or create records.
    
    Args:
        model: Django model class
        objects_data: List of (key_dict, data_dict) tuples
        id_field: Field name(s) for unique identification
        batch_size: Records per batch (default: 1000)
    
    Returns:
        Tuple of (created_count, updated_count)
    
    Raises:
        ValueError: If id_field doesn't exist in model
        DatabaseServiceError: On database operation failure
    
    Example:
        >>> objects_data = [({'id': 1}, {'name': 'Test'})]
        >>> created, updated = bulk_update_or_create(
        ...     MyModel, objects_data, 'id'
        ... )
    """
```

### 2. Architecture Decision Records (ADRs)

Document why certain patterns were chosen:

- Why functional composition over inheritance?
- Why cursor-based pagination over offset-based?
- Why composite keys over surrogate keys?

## Django Conventions

### Violations to Fix

1. **Model Imports**: Should use `apps.get_model()` for lazy loading
2. **Settings Access**: Use `django.conf.settings` consistently
3. **Query Optimization**: Missing `only()` and `defer()` for large models

### Best Practices to Adopt

1. **Custom Managers**: Move complex queries to model managers
2. **Custom QuerySets**: Encapsulate common query patterns
3. **Signals**: Use for cross-cutting concerns (audit logging)

```python
class TestResultQuerySet(models.QuerySet):
    def for_build(self, build_number):
        return self.filter(build_number=build_number)
    
    def failed_only(self):
        return self.exclude(result_type_id=10)

class TestResultManager(models.Manager):
    def get_queryset(self):
        return TestResultQuerySet(self.model, using=self._db)
    
    def for_build(self, build_number):
        return self.get_queryset().for_build(build_number)
```

## Security

### 1. SQL Injection Prevention

- Always use parameterized queries
- Validate input before building dynamic queries
- Use Django's ORM instead of raw SQL where possible

### 2. Access Control

- Implement row-level security for multi-tenant scenarios
- Add permission checks before bulk operations

## Monitoring & Observability

### 1. Metrics

Track:
- Query execution time
- Bulk operation throughput
- Connection pool utilization
- Error rates

### 2. Distributed Tracing

Integrate with OpenTelemetry for end-to-end request tracing.

### 3. Alerting

Alert on:
- Slow queries (>1s)
- High error rates
- Connection pool exhaustion
