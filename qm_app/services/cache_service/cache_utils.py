"""
Cache utility functions to safely interact with Redis cache.
These functions handle exceptions gracefully to prevent application crashes
if Redis is temporarily unavailable.
"""

from django.core.cache import cache
import logging
import redis
import hashlib

logger = logging.getLogger(__name__)


def safe_cache_get(key, default=None):
    """
    Safely get a value from cache, returning a default if not found or if Redis is down.
    """
    try:
        value = cache.get(key, default)
        return value
    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        logger.warning(
            f"Redis connection error when getting key '{key}': {str(e)}")
        return default
    except Exception as e:
        logger.error(
            f"Unexpected error when getting cache key '{key}': {str(e)}")
        return default


def safe_cache_set(key, value, timeout=3600 * 24 * 7):
    """
    Safely set a value in cache, ignoring any Redis connection errors.

    Args:
        key: The cache key
        value: The value to store
        timeout: Optional timeout in seconds. Uses default TTL if not specified.

    Returns:
        bool: True if successful, False if an error occurred
    """
    try:
        # Limit the size of the value to prevent hanging on large data
        try:
            import json
            # Use JSON serialization for more accurate size measurement
            try:
                value_str = json.dumps(value)
            except (TypeError, ValueError):
                # Fallback to str() if JSON serialization fails
                value_str = str(value)

            value_size = len(value_str)
            if value_size > 512 * 1024:  # Reduced to 512KB limit
                logger.warning(
                    f"Cache value too large for key '{key}': {value_size} bytes "
                    f"(limit: 512KB), skipping cache"
                )
                return False
            logger.debug(f"Caching value of size {value_size} bytes for key '{key}'")
        except Exception as e:
            logger.warning(f"Could not check cache value size for key '{key}': {str(e)}, skipping cache")
            return False

        cache.set(key, value, timeout=timeout)

        return True
    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        logger.warning(
            f"Redis connection error when setting key '{key}': {str(e)}")
        return False
    except Exception as e:
        logger.error(
            f"Unexpected error when setting cache key '{key}': {str(e)}")
        return False


def safe_cache_delete(key):
    """
    Safely delete a value from cache, ignoring any Redis connection errors.

    Returns:
        bool: True if successful, False if an error occurred
    """
    try:
        cache.delete(key)
        return True
    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        logger.warning(
            f"Redis connection error when deleting key '{key}': {str(e)}")
        return False
    except Exception as e:
        logger.error(
            f"Unexpected error when deleting cache key '{key}': {str(e)}")
        return False


def safe_cache_clear():
    """
    Safely clear the entire cache, ignoring any Redis connection errors.

    Returns:
        bool: True if successful, False if an error occurred
    """
    try:
        cache.clear()
        return True
    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        logger.warning(f"Redis connection error when clearing cache: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error when clearing cache: {str(e)}")
        return False


def invalidate_cache_pattern(pattern: str) -> int:
    """
    Invalidate all cache keys matching the given pattern.

    This function finds and deletes all Redis keys matching the specified pattern.
    Useful for bulk cache invalidation when data sources are refreshed.

    Note: This function handles Django's cache key prefixing automatically.

    Args:
        pattern: Cache key pattern (e.g., "aba_tests_pattern:*", "llm:*")
                Supports wildcards: * (any characters), ? (single character)

    Returns:
        int: Number of keys invalidated, or 0 if error occurred

    Example:
        >>> invalidate_cache_pattern("aba_tests_pattern:*")
        15  # Invalidated 15 cache keys
    """
    try:
        # Get the Redis client from Django cache
        redis_client = cache.client.get_client()

        # Django cache may add a prefix to keys (e.g., ":1:" for default cache)
        # We need to account for this when searching for keys
        try:
            # Try to get the cache key prefix
            cache_key_prefix = cache.key_prefix if hasattr(cache, 'key_prefix') else ''
            if not cache_key_prefix and hasattr(cache, 'client'):
                # For redis cache backend
                cache_key_prefix = getattr(cache.client, 'key_prefix', '')
        except Exception:
            cache_key_prefix = ''

        # # Build the full pattern with prefix
        # if cache_key_prefix:
        #     full_pattern = f"*{pattern}*"
        # else:
        #     # Try common Django cache prefixes
        #     full_pattern = f"*{pattern}"

        # Find all keys matching the pattern
        full_pattern = f"*{pattern}"
        keys = redis_client.keys(full_pattern)

        if keys:
            # Delete all matching keys
            invalidated_count = redis_client.delete(*keys)
            logger.info(
                f"Invalidated {invalidated_count} cache keys matching pattern: '{pattern}' "
                f"(full pattern: '{full_pattern}')"
            )
            return invalidated_count
        else:
            logger.info(
                f"No cache keys found matching pattern: '{pattern}' "
                f"(full pattern: '{full_pattern}')"
            )
            return 0

    except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError) as e:
        logger.warning(f"Redis connection error when invalidating pattern '{pattern}': {str(e)}")
        return 0
    except Exception as e:
        logger.error(f"Unexpected error when invalidating cache pattern '{pattern}': {str(e)}")
        return 0


def is_redis_available():
    """
    Check if Redis is available.

    Returns:
        bool: True if Redis is available, False otherwise
    """
    try:
        # Try to ping Redis
        redis_client = cache.client.get_client()
        redis_client.ping()
        return True
    except Exception:
        return False


def generate_cache_key(prefix: str, *args, **kwargs) -> str:
    """
    Generate a consistent cache key using SHA256 hashing.

    This function creates cache keys from variable arguments using a deterministic
    hashing approach. It's useful for creating cache keys from complex data structures.

    Args:
        prefix: Cache key prefix (e.g., 'llm', 'embedding', 'visual_diff')
        *args: Variable positional arguments to include in key
        **kwargs: Variable keyword arguments to include in key (sorted for consistency)

    Returns:
        str: Cache key in format 'prefix:sha256_hash'

    Example:
        >>> generate_cache_key('llm', 'prompt text', model='gpt-4')
        'llm:a1b2c3d4...'
    """
    # Combine all arguments into a consistent string representation
    key_parts = [str(arg) for arg in args]

    # Sort kwargs for consistency
    if kwargs:
        sorted_kwargs = sorted(kwargs.items())
        key_parts.extend([f"{k}:{v}" for k, v in sorted_kwargs])

    # Create hash from combined parts
    combined = ":".join(key_parts)
    hash_digest = hashlib.sha256(combined.encode('utf-8')).hexdigest()

    return f"{prefix}:{hash_digest}"


def generate_llm_cache_key(operation: str, content: str, **params) -> str:
    """
    Generate a cache key specifically for LLM operations.

    This is a specialized version of generate_cache_key for LLM operations,
    providing a consistent format for LLM-related caching.

    Args:
        operation: Type of LLM operation (e.g., 'embedding', 'completion', 'summary')
        content: The main content to be processed (prompt, text, etc.)
        **params: Additional parameters (model, temperature, max_tokens, etc.)

    Returns:
        str: Cache key in format 'llm:operation:sha256_hash'

    Example:
        >>> generate_llm_cache_key('embedding', 'test text', model='text-embedding-ada-002')
        'llm:embedding:a1b2c3d4...'
    """
    return generate_cache_key(f"llm:{operation}", content, **params)
