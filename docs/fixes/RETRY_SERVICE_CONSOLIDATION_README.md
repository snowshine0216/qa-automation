# Retry Service Consolidation Refactor

## Overview

This document describes the consolidation of retry logic across the codebase by replacing custom implementations with the unified `qm_app/utils/retry.py` module.

## Changes Summary

### Files Modified

1. **`qm_app/services/jira_service/jira_base_service.py`**
   - Removed `retry_operation_sync()` method (~62 lines)
   - Removed `retry_operation_async()` method (~80 lines)
   - These custom retry methods are now replaced by importing retry utilities

2. **`qm_app/services/github_service/github_auto_approve_service.py`**
   - Updated imports: replaced `retry_with_backoff` and `retry_with_backoff_async`
   - Refactored `approve_pull_request()` to use `@with_retry` decorator
   - Refactored `approve_pull_request_async()` to use `retry_async_call()` utility

3. **`qm_app/services/rca_automation_service/rca_base_service.py`**
   - Updated imports: replaced `retry_with_backoff_async`
   - Refactored `_summarize_github_pr_async()` to use `@api_retry` decorator
   - Refactored `_summarize_jira_issue_async()` to use `@api_retry` decorator
   - Refactored `_generate_rca_content_async()` to use `@api_retry` decorator

4. **`qm_app/services/github_service/tests/test_github_auto_approve_service.py`**
   - Updated test mocks to use `with_retry` instead of `retry_with_backoff`
   - Fixed import path for `PRData` and `ApprovalResult` models

### Files Deleted

1. **`qm_app/services/retry_service/retry_service.py`**
   - This deprecated file (118 lines) contained:
     - `retry_with_backoff()` (sync)
     - `retry_with_backoff_async()` (async)
     - Helper functions

## Benefits

1. **Single Source of Truth**: All retry logic now lives in `qm_app/utils/retry.py`
2. **Better Configurability**: Tenacity-based decorators with more options
3. **Circuit Breaker Integration**: Can combine retry with circuit breaker
4. **Standardized HTTP Handling**: Status code classification for retriable errors
5. **Reduced Code Duplication**: Deleted ~260 lines of deprecated/duplicated code
6. **Improved Testability**: Decorator pattern easier to mock/test
7. **Better Logging**: Built-in structured logging with retry state

## Retry Utilities Available

### Pre-configured Decorators

```python
from qm_app.utils.retry import default_retry, api_retry, quick_retry

@default_retry  # 3 attempts, 1-30s backoff
async def some_function():
    ...

@api_retry  # 5 attempts, 0.5-60s backoff (for external APIs)
async def call_external_api():
    ...

@quick_retry  # 2 attempts, 0.1-1s backoff (fast operations)
def fast_operation():
    ...
```

### Decorator Factory

```python
from qm_app.utils.retry import with_retry

# For sync functions
@with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0, jitter=1.0)
def my_sync_function():
    ...

# Also works for async functions
@with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0, jitter=1.0)
async def my_async_function():
    ...
```

### Utility Function for Async

```python
from qm_app.utils.retry import retry_async_call

# Use when you can't decorate the function directly
result = await retry_async_call(
    some_async_function,
    arg1, arg2,
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    jitter=1.0,
    kwarg1=value1
)
```

## Migration Examples

### Before (Old)

```python
from qm_app.services.retry_service.retry_service import retry_with_backoff_async

async def fetch_data():
    async def _fetch():
        # ... implementation
        return data

    return await retry_with_backoff_async(
        func=_fetch,
        logger_func=logger,
        max_retries=3
    )
```

### After (New)

```python
from qm_app.utils.retry import api_retry

@api_retry  # Simpler and more declarative
async def fetch_data():
    # ... implementation
    return data
```

## Testing

### Running Unit Tests

```bash
source .venv/bin/activate
python -m pytest qm_app/services/github_service/tests/test_github_auto_approve_service.py -xvs
```

### Running Debug Playground

For manual verification of the refactored retry logic:

```bash
source .venv/bin/activate
python debug_playground_retry_consolidation.py
```

The debug playground tests:

- Basic sync retry with `with_retry` decorator
- Async retry with `retry_async_call`
- GitHub Auto-Approve Service integration
- RCA Service integration (if configured)
- Jira Service integration (if configured)

## Implementation Notes

### Functional Programming Principles

The refactoring follows functional programming principles:

- Pure functions with no side effects
- Immutable data structures
- Decorator pattern for composability
- Higher-order functions for retry logic

### Exception Handling

The new retry utilities automatically handle:

- `httpx.HTTPStatusError` (with status code filtering)
- `RequestException`
- `ConnectionError`
- `TimeoutError`

HTTP status codes are classified into:

- **Retriable**: 408, 429, 500-504, 507
- **Non-retriable**: 400, 401, 403, 404, 405, 409, 410, 422

### Retry Configuration

Default retry parameters:

- `max_attempts`: Number of attempts (including initial)
- `min_wait`: Minimum wait time between retries
- `max_wait`: Maximum wait time between retries
- `jitter`: Random jitter to prevent thundering herd

## Rollback Plan

If issues are discovered:

1. Revert the committed changes:

   ```bash
   git revert <commit-hash>
   ```

2. Re-add the deleted file if needed:
   ```bash
   git checkout <previous-commit> -- qm_app/services/retry_service/retry_service.py
   ```

## Future Enhancements

1. **Rate Limiting**: Add support for Retry-After headers (already available via `create_retry_decorator_with_retry_after`)
2. **Metrics**: Add Prometheus metrics for retry attempts
3. **Circuit Breaker**: Integrate circuit breaker pattern for cascading failures
4. **Distributed Tracing**: Add OpenTelemetry spans for retry operations

## References

- Design Document: `docs/fixes/RETRY_SERVICE_CONSOLIDATION_REFACTOR.md`
- Retry Utilities: `qm_app/utils/retry.py`
- Circuit Breaker: `qm_app/utils/circuit_breaker.py`
- Tenacity Documentation: https://tenacity.readthedocs.io/

---

**Status**: ✅ Implemented  
**Date**: 2026-01-30  
**Author**: AI Assistant  
**Reviewed By**: [Pending]
