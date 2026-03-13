# Cache Service Documentation

## Overview

The Cache Service provides safe, robust caching utilities for the QAnalyst application. It wraps Django's cache framework with additional error handling, logging, and pattern-based invalidation capabilities.

## Purpose

- **Resilience**: Gracefully handle Redis connection failures without crashing the application
- **Performance**: Reduce database queries through intelligent caching
- **Maintainability**: Provide consistent caching patterns across the codebase
- **Observability**: Log cache operations for debugging and monitoring

## Core Functions

### 1. `safe_cache_get(key, default=None)`

Safely retrieve a value from cache with fallback to default value.

**Parameters:**
- `key` (str): Cache key to retrieve
- `default` (any, optional): Value to return if key not found or error occurs

**Returns:**
- Cached value if found, otherwise `default`

**Example:**
```python
from qm_app.services.cache_service.cache_utils import safe_cache_get

# Get cached value with default fallback
user_data = safe_cache_get('user:123', default={})
```

**Error Handling:**
- Returns `default` on Redis connection errors
- Returns `default` on timeout errors
- Logs warnings for connection issues
- Logs errors for unexpected exceptions

---

### 2. `safe_cache_set(key, value, timeout=604800)`

Safely store a value in cache with size validation.

**Parameters:**
- `key` (str): Cache key to set
- `value` (any): Value to cache (must be serializable)
- `timeout` (int, optional): TTL in seconds (default: 7 days = 604800s)

**Returns:**
- `True` if successful, `False` if error occurred

**Example:**
```python
from qm_app.services.cache_service.cache_utils import safe_cache_set

# Cache data for 1 hour
success = safe_cache_set('user:123', user_data, timeout=3600)
```

**Features:**
- **Size Validation**: Rejects values larger than 512KB to prevent performance issues
- **Error Handling**: Gracefully handles connection failures
- **Logging**: Logs cache operations and size warnings

**Size Limits:**
- Maximum value size: 512KB
- Values exceeding limit are not cached (returns `False`)

---

### 3. `safe_cache_delete(key)`

Safely delete a value from cache.

**Parameters:**
- `key` (str): Cache key to delete

**Returns:**
- `True` if successful, `False` if error occurred

**Example:**
```python
from qm_app.services.cache_service.cache_utils import safe_cache_delete

# Delete cached value
safe_cache_delete('user:123')
```

---

### 4. `safe_cache_clear()`

Safely clear the entire cache.

**Returns:**
- `True` if successful, `False` if error occurred

**Example:**
```python
from qm_app.services.cache_service.cache_utils import safe_cache_clear

# Clear all cache (use with caution!)
safe_cache_clear()
```

**Warning:** This clears ALL cache keys. Use with caution in production.

---

### 5. `invalidate_cache_pattern(pattern)` ⭐ NEW

Invalidate all cache keys matching a given pattern.

**Parameters:**
- `pattern` (str): Redis key pattern with wildcards
  - `*` matches any characters
  - `?` matches single character

**Returns:**
- `int`: Number of keys invalidated

**Example:**
```python
from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern

# Invalidate all ABA consolidation caches
count = invalidate_cache_pattern("aba_tests_pattern:*")
print(f"Invalidated {count} cache keys")

# Invalidate all LLM caches
invalidate_cache_pattern("llm:*")

# Invalidate specific pattern
invalidate_cache_pattern("user:session:*")
```

**Features:**
- **Django Prefix Handling**: Automatically handles Django's cache key prefixing
- **Bulk Deletion**: Efficiently deletes multiple keys in one operation
- **Logging**: Logs the number of keys invalidated
- **Error Resilience**: Returns 0 on errors without crashing

**Use Cases:**
- Clear cache after data source refresh (e.g., ETL table regeneration)
- Invalidate user-specific caches on logout
- Clear stale caches during deployment

---

### 6. `is_redis_available()`

Check if Redis is available and responding.

**Returns:**
- `True` if Redis is available, `False` otherwise

**Example:**
```python
from qm_app.services.cache_service.cache_utils import is_redis_available

if is_redis_available():
    # Use cache
    data = safe_cache_get('key')
else:
    # Fallback to database
    data = fetch_from_database()
```

---

### 7. `generate_cache_key(prefix, *args, **kwargs)`

Generate a consistent cache key using SHA256 hashing.

**Parameters:**
- `prefix` (str): Cache key prefix (e.g., 'llm', 'embedding')
- `*args`: Variable positional arguments
- `**kwargs`: Variable keyword arguments (sorted for consistency)

**Returns:**
- `str`: Cache key in format `prefix:sha256_hash`

**Example:**
```python
from qm_app.services.cache_service.cache_utils import generate_cache_key

# Generate cache key from complex data
key = generate_cache_key('user', user_id, role='admin', tenant='acme')
# Returns: 'user:a1b2c3d4e5f6...'
```

**Features:**
- **Deterministic**: Same inputs always produce same key
- **Collision-resistant**: Uses SHA256 hashing
- **Kwargs Sorting**: Ensures consistent keys regardless of argument order

---

### 8. `generate_llm_cache_key(operation, content, **params)`

Generate a cache key specifically for LLM operations.

**Parameters:**
- `operation` (str): LLM operation type (e.g., 'embedding', 'completion')
- `content` (str): Main content to process
- `**params`: Additional parameters (model, temperature, etc.)

**Returns:**
- `str`: Cache key in format `llm:operation:sha256_hash`

**Example:**
```python
from qm_app.services.cache_service.cache_utils import generate_llm_cache_key

# Generate LLM cache key
key = generate_llm_cache_key(
    'embedding',
    'test text',
    model='text-embedding-ada-002'
)
# Returns: 'llm:embedding:a1b2c3d4...'
```

---

## Common Patterns

### Pattern 1: Cache-Aside (Lazy Loading)

```python
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

def get_user_data(user_id):
    # Try cache first
    cache_key = f'user:{user_id}'
    cached_data = safe_cache_get(cache_key)
    
    if cached_data is not None:
        return cached_data
    
    # Cache miss - fetch from database
    data = fetch_user_from_database(user_id)
    
    # Store in cache for 1 hour
    safe_cache_set(cache_key, data, timeout=3600)
    
    return data
```

### Pattern 2: Cache Invalidation on Update

```python
from qm_app.services.cache_service.cache_utils import safe_cache_delete, safe_cache_set

def update_user_data(user_id, new_data):
    # Update database
    update_database(user_id, new_data)
    
    # Invalidate cache
    cache_key = f'user:{user_id}'
    safe_cache_delete(cache_key)
    
    # Optional: Warm cache with new data
    safe_cache_set(cache_key, new_data, timeout=3600)
```

### Pattern 3: Bulk Cache Invalidation

```python
from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern

def refresh_etl_table():
    # Regenerate ETL table
    generate_etl_table()
    
    # Invalidate all related caches
    invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
    logger.info(f"Invalidated {invalidated_count} cache keys after ETL refresh")
```

### Pattern 4: Conditional Caching

```python
from qm_app.services.cache_service.cache_utils import is_redis_available, safe_cache_get, safe_cache_set

def get_expensive_data():
    if is_redis_available():
        # Try cache if Redis is available
        cached = safe_cache_get('expensive_data')
        if cached:
            return cached
    
    # Compute expensive data
    data = compute_expensive_data()
    
    # Cache if Redis is available
    if is_redis_available():
        safe_cache_set('expensive_data', data, timeout=3600)
    
    return data
```

---

## Cache Key Naming Conventions

Follow these conventions for consistent cache key naming:

### Format
```
<namespace>:<entity>:<identifier>[:<attribute>]
```

### Examples
- `user:profile:123` - User profile for ID 123
- `aba_tests_pattern:fetch_unconsolidated_by_qe:hash123` - ABA test pattern query
- `llm:embedding:hash456` - LLM embedding result
- `session:data:abc123` - Session data

### Best Practices
1. **Use colons** (`:`) as separators
2. **Start with namespace** to group related keys
3. **Include entity type** for clarity
4. **Use identifiers** for specific instances
5. **Keep keys short** but descriptive

---

## Cache TTL Guidelines

Choose appropriate TTL based on data characteristics:

| Data Type | Recommended TTL | Rationale |
|-----------|----------------|-----------|
| User sessions | 30 minutes - 2 hours | Balance security and UX |
| Query results | 5 minutes - 1 hour | Reduce database load |
| Computed statistics | 1 hour - 6 hours | Expensive to compute |
| Static content | 24 hours - 7 days | Rarely changes |
| Real-time data | 30 seconds - 5 minutes | Needs freshness |

**Default TTL**: 7 days (604800 seconds)

---

## Error Handling

All cache functions handle errors gracefully:

### Connection Errors
- **Caught**: `redis.exceptions.ConnectionError`, `redis.exceptions.TimeoutError`
- **Action**: Log warning, return default/False
- **Impact**: Application continues without cache

### Unexpected Errors
- **Caught**: All other exceptions
- **Action**: Log error, return default/False
- **Impact**: Application continues without cache

### Example Error Logs
```
WARNING - Redis connection error when getting key 'user:123': Connection refused
ERROR - Unexpected error when setting cache key 'data:456': Serialization failed
INFO - Invalidated 15 cache keys matching pattern: 'aba_tests_pattern:*'
```

---

## Integration with ABA Consolidation

The cache service is integrated with ABA consolidation to ensure fresh data:

### Auto-Invalidation on ETL Refresh

When the `qm_app_aba_etl_table` is refreshed, all ABA consolidation caches are automatically invalidated:

```python
# In analysis_etl_generator.py
def generate_analysis_table(self) -> Dict:
    # Generate ETL table
    analysis_table_result = self.generate_table(self.create_sql, self.index_sqls)
    
    # Auto-invalidate ABA consolidation cache
    from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern
    invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
    logger.info(f"Auto-invalidated {invalidated_count} cache keys after ETL refresh")
```

### Cache Layers

1. **DAO Layer**: Query results cached for 6 hours
   - `aba_tests_pattern:fetch_unconsolidated_by_qe:*`
   - `aba_tests_pattern:fetch_product_defect_tests:*`
   - `aba_tests_pattern:fetch_unstable_tests_by_qe:*`

2. **Metrics Layer**: Computed statistics cached for 6 hours
   - `aba_tests_pattern:compute_qe_unconsolidated_stats:*`
   - `aba_tests_pattern:compute_defective_test_stats:*`
   - `aba_tests_pattern:compute_unstable_test_stats_by_qe:*`

### Benefits
- **Fresh Data**: Users see updated data immediately after ETL refresh
- **Performance**: Reduced database queries through caching
- **Automatic**: No manual cache clearing required

---

## Testing

### Unit Tests

```python
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    invalidate_cache_pattern
)

def test_cache_operations():
    # Test set and get
    safe_cache_set('test:key', 'test_value', timeout=60)
    assert safe_cache_get('test:key') == 'test_value'
    
    # Test pattern invalidation
    safe_cache_set('test:key1', 'value1', timeout=60)
    safe_cache_set('test:key2', 'value2', timeout=60)
    count = invalidate_cache_pattern('test:*')
    assert count == 2
    assert safe_cache_get('test:key1') is None
```

### Integration Tests

Run the provided test script:
```bash
python test_aba_cache_invalidation.py
```

---

## Monitoring

### Cache Hit Rate

Monitor cache effectiveness:
```python
hits = 0
misses = 0

def get_data(key):
    global hits, misses
    data = safe_cache_get(key)
    if data:
        hits += 1
    else:
        misses += 1
    return data

# Calculate hit rate
hit_rate = hits / (hits + misses) * 100
```

### Cache Size

Monitor cache memory usage:
```bash
# Redis CLI
redis-cli INFO memory
redis-cli DBSIZE
```

---

## Related Documentation

- [ABA Consolidation Data Flow](../../../docs/features/ABA_CONSOLIDATION_DATA_FLOW.md)
- [ABA ETL README](../aba_v2/aba_etl/README.md)
- [ABA Tests Pattern README](../aba_v2/aba_tests_pattern/README.md)

---

## Changelog

### 2025-11-27
- Added `invalidate_cache_pattern()` function for bulk cache invalidation
- Integrated auto-invalidation with ABA ETL table generation
- Added Django cache key prefix handling
- Updated documentation with new patterns and examples
