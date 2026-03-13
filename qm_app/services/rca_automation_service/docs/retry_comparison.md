# Retry Mechanisms Comparison

## Overview

This document compares two retry mechanisms used in the codebase:
1. **`retry_with_backoff_async`** - Custom retry service
2. **`@retry` decorator** - Tenacity library decorator

## 1. `retry_with_backoff_async` (Custom Service)

### Location
`qm_app/services/retry_service/retry_service.py`

### Implementation
```python
async def retry_with_backoff_async(func, logger_func, max_retries=3, initial_delay=1, backoff_factor=2):
    """
    Retry a function with exponential backoff (asynchronous).
    
    Args:
        func: Async function to retry
        logger_func: Logger instance with warning/error methods
        max_retries: Maximum number of retry attempts (default: 3)
        initial_delay: Initial delay in seconds (default: 1)
        backoff_factor: Multiplier for exponential backoff (default: 2)
    
    Returns:
        Result of func execution
    """
    return await _execute_retry_loop_async(
        func=func,
        logger_func=logger_func,
        sleep_func=asyncio.sleep,
        max_retries=max_retries,
        initial_delay=initial_delay,
        backoff_factor=backoff_factor,
    )
```

### Usage Pattern
```python
async def _approve():
    # Your async logic here
    return result

result = await retry_with_backoff_async(
    func=_approve,
    logger_func=logger,
    max_retries=3,
    initial_delay=1,
    backoff_factor=2
)
```

### Characteristics
- ✅ **Custom logging**: Integrates with project logger
- ✅ **Simple implementation**: Easy to understand and modify
- ✅ **Wrapper function required**: Must wrap logic in a separate function
- ❌ **Not declarative**: Retry logic is in the function body, not signature
- ❌ **Verbose**: Requires nested function definition
- ✅ **Custom delay calculation**: `initial_delay * backoff_factor ** attempt`

### Delay Pattern
- Attempt 1: 1s (1 * 2^0)
- Attempt 2: 2s (1 * 2^1)
- Attempt 3: 4s (1 * 2^2)

## 2. `@retry` Decorator (Tenacity)

### Location
External library: `tenacity`

### Implementation
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def fetch_pr_data_async(self, pr_url: str) -> GitHubPRData:
    """Fetch PR data with automatic retry."""
    # Your async logic here directly
    return result
```

### Usage Pattern
```python
# Just call the decorated function
result = await fetch_pr_data_async(pr_url)
```

### Characteristics
- ✅ **Declarative**: Retry behavior visible in method signature
- ✅ **Clean code**: No wrapper function needed
- ✅ **Industry standard**: Well-tested library used widely
- ✅ **Rich features**: Many built-in strategies (jitter, conditional retry, etc.)
- ❌ **Less custom logging**: Uses tenacity's logging (can be configured)
- ✅ **Configurable wait strategy**: `wait_exponential(multiplier=1, min=4, max=15)`

### Delay Pattern
With `wait_exponential(multiplier=1, min=4, max=15)`:
- Attempt 1: 4s (min constraint)
- Attempt 2: 4s (2^1 = 2, but min=4)
- Attempt 3: 8s (2^2 = 4, multiplier=1, so 4s, but capped at max=15)

## Comparison Table

| Feature | `retry_with_backoff_async` | `@retry` Decorator |
|---------|---------------------------|-------------------|
| **Syntax** | Wrapper function | Decorator |
| **Declarative** | ❌ No | ✅ Yes |
| **Code Clarity** | ⚠️ Verbose | ✅ Clean |
| **Custom Logging** | ✅ Full control | ⚠️ Configurable |
| **Flexibility** | ⚠️ Limited | ✅ Very flexible |
| **Learning Curve** | ✅ Simple | ⚠️ Moderate |
| **Maintenance** | ⚠️ Custom code | ✅ Library maintained |
| **Features** | ⚠️ Basic | ✅ Rich (jitter, conditions, etc.) |
| **Current Usage** | ✅ Used in codebase | ✅ Used in codebase |

## Current Usage in Codebase

### `retry_with_backoff_async` is used in:
1. `github_auto_approve_service.py` - PR approval
2. `image_download_service.py` - Image downloads
3. `openrouter_service.py` - LLM API calls

### `@retry` decorator is used in:
1. `test_result_service.py` - SSH operations
2. `jira_service.py` - Jira API calls
3. `web_scraper.py` - Web scraping

## Recommendation

### **Use `@retry` decorator for new code**

**Reasons:**
1. **Cleaner Code**: No need for nested function definitions
2. **Declarative**: Retry behavior is immediately visible
3. **Industry Standard**: Well-tested, widely used library
4. **Rich Features**: Supports jitter, conditional retry, custom callbacks
5. **Consistency**: Already used in multiple services

### **When to use `retry_with_backoff_async`:**
- When you need very specific custom logging format
- When you want to avoid external dependencies (rare)
- For consistency with existing code that already uses it

## Migration Strategy

### Option 1: Keep Both (Current State)
- Continue using both based on existing patterns
- Use `@retry` for new services
- Keep `retry_with_backoff_async` for existing code

### Option 2: Gradual Migration
- Use `@retry` for all new code
- Gradually refactor existing code to use `@retry`
- Eventually deprecate `retry_with_backoff_async`

### Option 3: Enhance `retry_with_backoff_async` to Support Decorator Pattern

Create a decorator version of the custom retry service:

```python
from functools import wraps

def retry_async(max_retries=3, initial_delay=1, backoff_factor=2):
    """Decorator version of retry_with_backoff_async."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get logger from self if it's a method
            logger_func = getattr(args[0], 'logger', None) if args else None
            
            async def _execute():
                return await func(*args, **kwargs)
            
            return await retry_with_backoff_async(
                func=_execute,
                logger_func=logger_func,
                max_retries=max_retries,
                initial_delay=initial_delay,
                backoff_factor=backoff_factor
            )
        return wrapper
    return decorator
```

Usage:
```python
@retry_async(max_retries=3, initial_delay=1, backoff_factor=2)
async def fetch_pr_data_async(self, pr_url: str) -> GitHubPRData:
    # Your logic here
    return result
```

## Conclusion

**For `GitHubPRService.fetch_pr_data_async`:**

**Recommended: Use `@retry` decorator**

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def fetch_pr_data_async(self, pr_url: str) -> GitHubPRData:
    """Fetch PR data with automatic retry."""
    # Direct implementation - no wrapper needed
    ...
```

**Benefits:**
- ✅ Cleaner, more maintainable code
- ✅ Consistent with `test_result_service.py` pattern
- ✅ Industry-standard approach
- ✅ Better for team collaboration (well-known library)

**Alternative: Enhance custom retry service**

If you prefer to keep custom retry service for consistency, enhance it with decorator support as shown above.
