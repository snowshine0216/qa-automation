# Cache Service

Redis-based caching infrastructure with fallback support and TTL management.

## Overview

Provides caching layer for:
- Application data caching
- API response caching
- Session storage
- Cache invalidation strategies

## Quick Start

```python
from qm_app.services.cache_service import CacheService

cache = CacheService()

# Set cache
await cache.set('my_key', 'value', ttl=3600)

# Get cache
value = await cache.get('my_key')

# Delete cache
await cache.delete('my_key')
```

## Configuration

```python
REDIS_CONFIG = {
    'host': 'localhost',
    'port': 6379,
    'db': 0,
    'ttl': 86400,  # Default TTL in seconds
}
```

## Running Tests

```bash
pytest qm_app/services/cache_service/tests/ -v
```

## Common Operations

```python
cache = CacheService()

# Atomic operations
await cache.increment('counter')
await cache.decrement('counter')

# Pattern operations
await cache.delete_pattern('user:*')

# Cache with fallback
value = await cache.get_or_fetch(
    key='expensive_data',
    fetch_fn=lambda: fetch_data_from_db(),
    ttl=3600
)
```

## Support

For issues, check test files or open an issue.
