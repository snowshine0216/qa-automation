# Cache Service Quick Reference

## Invalidate Cache Pattern

### Function Signature
```python
def invalidate_cache_pattern(pattern: str) -> int
```

### Usage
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

### Common Patterns

| Pattern | Description | Use Case |
|---------|-------------|----------|
| `aba_tests_pattern:*` | All ABA consolidation caches | After ETL table refresh |
| `llm:*` | All LLM caches | After model update |
| `user:*` | All user caches | User logout/data change |
| `session:*` | All session caches | Session cleanup |
| `*:fetch_*` | All fetch query caches | Database schema change |
| `*:compute_*` | All computed caches | Algorithm update |

### Features
- ✅ Handles Django cache key prefixing automatically
- ✅ Returns count of invalidated keys
- ✅ Graceful error handling
- ✅ Comprehensive logging
- ✅ No application crash on Redis errors

### Return Values
- `int > 0`: Number of keys successfully invalidated
- `0`: No keys found or error occurred

### Error Handling
- Catches `redis.exceptions.ConnectionError`
- Catches `redis.exceptions.TimeoutError`
- Logs warnings for connection errors
- Logs errors for unexpected exceptions
- Returns `0` on any error (safe fallback)

---

## Other Cache Functions

### Get from Cache
```python
from qm_app.services.cache_service.cache_utils import safe_cache_get

value = safe_cache_get('key', default=None)
```

### Set to Cache
```python
from qm_app.services.cache_service.cache_utils import safe_cache_set

success = safe_cache_set('key', value, timeout=3600)  # 1 hour
```

### Delete from Cache
```python
from qm_app.services.cache_service.cache_utils import safe_cache_delete

success = safe_cache_delete('key')
```

### Clear All Cache
```python
from qm_app.services.cache_service.cache_utils import safe_cache_clear

success = safe_cache_clear()  # ⚠️ Use with caution!
```

### Check Redis Availability
```python
from qm_app.services.cache_service.cache_utils import is_redis_available

if is_redis_available():
    # Use cache
    pass
else:
    # Fallback
    pass
```

### Generate Cache Key
```python
from qm_app.services.cache_service.cache_utils import generate_cache_key

key = generate_cache_key('prefix', arg1, arg2, param='value')
# Returns: 'prefix:sha256_hash'
```

---

## ABA Consolidation Integration

### Auto-Invalidation
Cache is automatically invalidated when ETL table is refreshed:

```python
# In analysis_etl_generator.py
def generate_analysis_table(self) -> Dict:
    # ... generate ETL table ...
    
    # Auto-invalidate cache
    invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
    logger.info(f"Auto-invalidated {invalidated_count} cache keys")
```

### Cache Layers
1. **DAO Layer** (6-hour TTL)
   - `aba_tests_pattern:fetch_*`
   
2. **Metrics Layer** (6-hour TTL)
   - `aba_tests_pattern:compute_*`

### Refresh Flow
```
ETL Refresh → Auto-invalidate → User Refresh → Fresh Data ✅
```

---

## Monitoring

### Check Cache Keys
```bash
# Redis CLI
redis-cli KEYS "*aba_tests_pattern:*"
redis-cli KEYS "*llm:*"
```

### Monitor Logs
```bash
# Success
grep "Auto-invalidated" logs/db_service.log

# Errors
grep "Failed to invalidate" logs/db_service.log
```

### Cache Statistics
```bash
# Redis CLI
redis-cli INFO memory
redis-cli DBSIZE
```

---

## Best Practices

### ✅ DO
- Use specific patterns (e.g., `aba_tests_pattern:*`)
- Invalidate after data source changes
- Log invalidation operations
- Handle errors gracefully
- Use appropriate TTLs

### ❌ DON'T
- Use overly broad patterns (e.g., `*`)
- Invalidate unnecessarily
- Ignore error handling
- Cache sensitive data without encryption
- Use very long TTLs for dynamic data

---

## Troubleshooting

### Issue: Cache not invalidating
**Solution**: Check Django cache key prefix
```python
from django.core.cache import cache
print(cache.key_prefix)  # Check prefix
```

### Issue: Redis connection errors
**Solution**: Check Redis availability
```python
from qm_app.services.cache_service.cache_utils import is_redis_available
print(is_redis_available())  # Should return True
```

### Issue: Too many keys to invalidate
**Solution**: Use more specific pattern or batch delete
```python
# Instead of "*"
invalidate_cache_pattern("specific_namespace:*")
```

---

## Documentation Links

- [Full Cache Service Documentation](./CACHE_SERVICE.md)
- [ABA Consolidation Data Flow](../../../docs/features/ABA_CONSOLIDATION_DATA_FLOW.md)
- [Implementation Summary](../../../docs/features/ABA_CONSOLIDATION_CACHE_AUTO_INVALIDATION.md)
