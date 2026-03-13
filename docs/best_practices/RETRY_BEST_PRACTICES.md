# Retry Mechanism Best Practices

> A comprehensive guide for implementing robust retry mechanisms in the Quality Management application.

## Table of Contents

- [Overview](#overview)
- [Current Implementation Analysis](#current-implementation-analysis)
- [Recommended Architecture](#recommended-architecture)
- [Configuration](#configuration)
- [Usage Patterns](#usage-patterns)
- [Best Practices](#best-practices)
- [Anti-Patterns](#anti-patterns)
- [Migration Guide](#migration-guide)

---

## Overview

Retry mechanisms are essential for building resilient applications that can gracefully handle transient failures. This document outlines the best practices for implementing retry logic using the `tenacity` library, which is the recommended approach for the qanalyst project.

### Recommended Stack

| Component | Current | Recommended |
|-----------|---------|-------------|
| Library | `tenacity` | `tenacity` ✅ |
| Configuration | Hardcoded values | Pydantic Settings |
| Backoff Strategy | Exponential | Exponential with jitter |
| Logging | Chinese comments | English + structured logging |
| Exception Handling | Basic filtering | Comprehensive filtering with callbacks |

---

## Current Implementation Analysis

### 📍 File: `qm_app/utils/retry.py`

The current implementation has several strengths and areas for improvement:

### ✅ What's Good

1. **Uses `tenacity` library** - Industry-standard retry library
2. **Exponential backoff** - Proper wait strategy implementation
3. **HTTP status filtering** - Correctly avoids retrying 404 errors
4. **Async client support** - `RetryableHTTPClient` with async context manager

### ❌ Areas for Improvement

#### 1. Chinese Comments ❌

**Problem:** All docstrings and comments are in Chinese.

```python
# Current (problematic)
"""
重试机制工具
使用tenacity库实现指数级退避重试
"""
```

**Impact:** Reduces code accessibility for international team members and AI tools.

---

#### 2. No Jitter in Backoff ❌

**Problem:** Pure exponential backoff without jitter can cause thundering herd.

```python
# Current
wait=wait_exponential(
    multiplier=multiplier,
    min=min_wait,
    max=max_wait
)
```

**Impact:** Multiple clients retrying at the same intervals can overwhelm the target service.

---

#### 3. Global HTTP Client Instance ❌

**Problem:** Module-level client instance with no lifecycle management.

```python
# Current (problematic)
http_client = RetryableHTTPClient()  # Never closed!
```

**Impact:** Potential connection leaks, no proper resource cleanup.

---

#### 4. Missing Rate Limiting Categories ❌

**Problem:** No distinction between retriable and non-retriable HTTP status codes.

```python
# Current - only checks 404
if exception.response.status_code == 404:
    return False
```

**Impact:** May retry 400, 401, 403 errors which are typically non-retriable.

---

#### 5. No Circuit Breaker Pattern ❌

**Problem:** Continuous retries even when service is clearly down.

**Impact:** Wasted resources, delayed failure detection.

---

#### 6. Limited Retry Statistics ❌

**Problem:** No metrics collection for retry attempts.

**Impact:** Difficulty in monitoring and alerting on high retry rates.

---

## Recommended Architecture

### Enhanced Retry Module

```python
"""
Retry Mechanism Utilities
Provides exponential backoff retry with jitter using tenacity library.
"""
import asyncio
import logging
from typing import Callable, Any, Optional, Tuple, Type, Set
from functools import wraps

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
    before_sleep_log,
    after_log,
    RetryCallState,
)
import httpx
from requests.exceptions import RequestException

logger = logging.getLogger(__name__)


# HTTP status codes that should NOT be retried
NON_RETRIABLE_STATUS_CODES: Set[int] = {
    400,  # Bad Request - client error, won't change
    401,  # Unauthorized - need new credentials
    403,  # Forbidden - access denied
    404,  # Not Found - resource doesn't exist
    405,  # Method Not Allowed - wrong HTTP method
    409,  # Conflict - requires client-side resolution
    422,  # Unprocessable Entity - validation error
}

# HTTP status codes that SHOULD be retried
RETRIABLE_STATUS_CODES: Set[int] = {
    408,  # Request Timeout
    429,  # Too Many Requests (rate limited)
    500,  # Internal Server Error
    502,  # Bad Gateway
    503,  # Service Unavailable
    504,  # Gateway Timeout
}


def should_retry_exception(exception: Exception) -> bool:
    """
    Determine if an exception should trigger a retry.
    
    Args:
        exception: The exception to evaluate.
        
    Returns:
        True if the exception is retriable, False otherwise.
    """
    # Network-level errors are always retriable
    if isinstance(exception, (
        httpx.RequestError,
        httpx.TimeoutException,
        httpx.ConnectError,
        ConnectionError,
        TimeoutError,
    )):
        return True
    
    # HTTP status errors need status code evaluation
    if isinstance(exception, httpx.HTTPStatusError):
        status_code = exception.response.status_code
        
        # Explicitly non-retriable
        if status_code in NON_RETRIABLE_STATUS_CODES:
            return False
        
        # Explicitly retriable
        if status_code in RETRIABLE_STATUS_CODES:
            return True
        
        # Default: retry 5xx errors
        return 500 <= status_code < 600
    
    # Requests library exceptions
    if isinstance(exception, RequestException):
        return True
    
    return False


def log_retry_attempt(retry_state: RetryCallState) -> None:
    """
    Callback to log retry attempts with structured information.
    
    Args:
        retry_state: The current retry state from tenacity.
    """
    exception = retry_state.outcome.exception() if retry_state.outcome else None
    wait_time = retry_state.next_action.sleep if retry_state.next_action else 0
    
    logger.warning(
        "Retry attempt %d for %s: %s. Waiting %.2f seconds before next attempt.",
        retry_state.attempt_number,
        retry_state.fn.__name__ if retry_state.fn else "unknown",
        str(exception) if exception else "unknown error",
        wait_time,
        extra={
            "attempt_number": retry_state.attempt_number,
            "exception_type": type(exception).__name__ if exception else None,
            "wait_seconds": wait_time,
            "function_name": retry_state.fn.__name__ if retry_state.fn else None,
        }
    )


def create_retry_decorator(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 60.0,
    jitter: float = 1.0,
    retriable_exceptions: Optional[Tuple[Type[Exception], ...]] = None,
):
    """
    Create a configurable retry decorator with exponential backoff and jitter.
    
    Args:
        max_attempts: Maximum number of retry attempts (default: 3).
        min_wait: Minimum wait time in seconds (default: 1.0).
        max_wait: Maximum wait time in seconds (default: 60.0).
        jitter: Maximum jitter to add to wait time (default: 1.0).
        retriable_exceptions: Tuple of exception types to retry on.
            If None, uses default RETRIABLE_EXCEPTIONS.
    
    Returns:
        A tenacity retry decorator.
        
    Example:
        @create_retry_decorator(max_attempts=5, min_wait=0.5)
        async def fetch_data(url: str) -> dict:
            ...
    """
    if retriable_exceptions is None:
        retriable_exceptions = (
            httpx.RequestError,
            httpx.TimeoutException,
            httpx.ConnectError,
            httpx.HTTPStatusError,
            RequestException,
            ConnectionError,
            TimeoutError,
        )
    
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential_jitter(
            initial=min_wait,
            max=max_wait,
            jitter=jitter,
        ),
        retry=lambda e: (
            isinstance(e, retriable_exceptions) and should_retry_exception(e)
        ),
        before_sleep=log_retry_attempt,
        after=after_log(logger, logging.DEBUG),
        reraise=True,
    )


# Pre-configured retry decorators for common use cases
default_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=1.0,
    max_wait=30.0,
)

api_retry = create_retry_decorator(
    max_attempts=5,
    min_wait=0.5,
    max_wait=60.0,
    jitter=2.0,
)

quick_retry = create_retry_decorator(
    max_attempts=2,
    min_wait=0.1,
    max_wait=1.0,
    jitter=0.1,
)
```

---

## Configuration

### Environment-Based Configuration

```python
# quality_management/config.py
from pydantic_settings import BaseSettings


class RetrySettings(BaseSettings):
    """Retry mechanism configuration settings."""
    
    # Default retry settings
    RETRY_MAX_ATTEMPTS: int = 3
    RETRY_MIN_WAIT: float = 1.0
    RETRY_MAX_WAIT: float = 60.0
    RETRY_JITTER: float = 1.0
    
    # API-specific retry settings
    API_RETRY_MAX_ATTEMPTS: int = 5
    API_RETRY_MIN_WAIT: float = 0.5
    API_RETRY_MAX_WAIT: float = 60.0
    
    # HTTP client settings
    HTTP_TIMEOUT: float = 30.0
    HTTP_CONNECT_TIMEOUT: float = 10.0
    
    class Config:
        env_prefix = "RETRY_"
```

### Environment Variables

```bash
# .env
RETRY_MAX_ATTEMPTS=3
RETRY_MIN_WAIT=1.0
RETRY_MAX_WAIT=60.0
RETRY_JITTER=1.0

# API-specific
RETRY_API_RETRY_MAX_ATTEMPTS=5
RETRY_API_RETRY_MIN_WAIT=0.5
```

---

## Usage Patterns

### Basic Decorator Usage

```python
from qm_app.utils.retry import default_retry, api_retry

# Simple function with default retry
@default_retry
async def fetch_user_data(user_id: int) -> dict:
    """Fetch user data with automatic retry on failure."""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"/api/users/{user_id}")
        response.raise_for_status()
        return response.json()


# API call with extended retry
@api_retry
async def call_external_api(endpoint: str, payload: dict) -> dict:
    """Call external API with extended retry settings."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(endpoint, json=payload)
        response.raise_for_status()
        return response.json()
```

### Custom Retry Configuration

```python
from qm_app.utils.retry import create_retry_decorator

# Custom retry for specific use case
image_fetch_retry = create_retry_decorator(
    max_attempts=5,
    min_wait=0.5,
    max_wait=30.0,
    jitter=1.0,
)

@image_fetch_retry
async def fetch_image(url: str) -> bytes:
    """Fetch image with custom retry settings."""
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.content
```

### Using RetryableHTTPClient

```python
from qm_app.utils.retry import RetryableHTTPClient

async def process_images(image_urls: list[str]) -> list[bytes]:
    """Process multiple images using retryable HTTP client."""
    results = []
    
    async with RetryableHTTPClient(timeout=30.0) as client:
        for url in image_urls:
            try:
                response = await client.get(url)
                results.append(response.content)
            except httpx.HTTPStatusError as e:
                logger.error(f"Failed to fetch {url}: {e}")
                results.append(None)
    
    return results
```

### Retry with Context Manager

```python
from qm_app.utils.retry import retry_async_call

async def resilient_operation():
    """Execute operation with retry wrapper."""
    result = await retry_async_call(
        fetch_data,
        url="https://api.example.com/data",
        max_attempts=5,
        min_wait=1.0,
    )
    return result
```

---

## Best Practices

### 1. Always Use Jitter ✅

```python
# ✅ Good: Exponential backoff with jitter
wait=wait_exponential_jitter(
    initial=1.0,
    max=60.0,
    jitter=1.0,  # Adds randomness to prevent thundering herd
)

# ❌ Bad: Pure exponential backoff
wait=wait_exponential(
    multiplier=2.0,
    min=1.0,
    max=60.0,
)
```

### 2. Categorize HTTP Status Codes ✅

```python
# ✅ Good: Explicit status code handling
NON_RETRIABLE_STATUS_CODES = {400, 401, 403, 404, 405, 409, 422}
RETRIABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}

def should_retry(status_code: int) -> bool:
    if status_code in NON_RETRIABLE_STATUS_CODES:
        return False
    if status_code in RETRIABLE_STATUS_CODES:
        return True
    return 500 <= status_code < 600

# ❌ Bad: Only checking specific codes
if status_code == 404:
    return False
return True  # Retries 400, 401, etc.
```

### 3. Use Async Context Managers ✅

```python
# ✅ Good: Proper resource cleanup
async with RetryableHTTPClient() as client:
    response = await client.get(url)

# ❌ Bad: Manual client management
client = RetryableHTTPClient()
response = await client.get(url)
# Forgotten: await client.close()
```

### 4. Log Retry Attempts ✅

```python
# ✅ Good: Structured logging with context
def log_retry_attempt(retry_state):
    logger.warning(
        "Retry attempt %d for %s",
        retry_state.attempt_number,
        retry_state.fn.__name__,
        extra={
            "attempt_number": retry_state.attempt_number,
            "exception_type": type(retry_state.outcome.exception()).__name__,
        }
    )

# ❌ Bad: Simple print statements
print(f"Retrying... attempt {i}")
```

### 5. Set Reasonable Timeouts ✅

```python
# ✅ Good: Explicit timeout configuration
client = httpx.AsyncClient(
    timeout=httpx.Timeout(
        connect=10.0,
        read=30.0,
        write=10.0,
        pool=5.0,
    )
)

# ❌ Bad: No timeout (can hang forever)
client = httpx.AsyncClient()
```

### 6. Handle Rate Limiting (429) ✅

```python
from tenacity import wait_chain, wait_fixed

# ✅ Good: Respect Retry-After header
def get_wait_time(retry_state):
    exception = retry_state.outcome.exception()
    if isinstance(exception, httpx.HTTPStatusError):
        if exception.response.status_code == 429:
            retry_after = exception.response.headers.get("Retry-After")
            if retry_after:
                return float(retry_after)
    return None  # Use default backoff
```

---

## Anti-Patterns

### ❌ Never Do This

#### 1. Catching All Exceptions

```python
# ❌ Bad: Catches and retries everything
@retry(retry=retry_if_exception_type(Exception))
def do_something():
    ...
```

#### 2. No Maximum Attempts

```python
# ❌ Bad: Infinite retries
@retry(stop=stop_never())
def do_something():
    ...
```

#### 3. Fixed Delay Without Backoff

```python
# ❌ Bad: Same delay every time
for i in range(3):
    try:
        return do_something()
    except:
        time.sleep(1)  # Always 1 second
```

#### 4. Ignoring Non-Retriable Errors

```python
# ❌ Bad: Retries authentication errors
@retry(retry=retry_if_exception_type(httpx.HTTPStatusError))
def authenticate():
    ...  # Will retry 401 errors endlessly
```

#### 5. Global Mutable State

```python
# ❌ Bad: Module-level client without cleanup
http_client = RetryableHTTPClient()  # Never closed!

def get_data():
    return http_client.get(url)
```

---

## Migration Guide

### Phase 1: Update Imports

```python
# Before
from qm_app.utils.retry import default_retry

# After (no change needed, but use English comments)
from qm_app.utils.retry import default_retry, api_retry, create_retry_decorator
```

### Phase 2: Replace Manual Retry Logic

```python
# Before (manual retry)
for i in range(3):
    try:
        response = await client.get(url)
        break
    except Exception as e:
        if i == 2:
            raise
        await asyncio.sleep(1 * (2 ** i))

# After (using decorator)
@default_retry
async def fetch_data(url: str):
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        response.raise_for_status()
        return response
```

### Phase 3: Use Context Managers

```python
# Before
client = RetryableHTTPClient()
response = await client.get(url)
await client.close()

# After
async with RetryableHTTPClient() as client:
    response = await client.get(url)
```

---

## Retry Schedule Reference

### Default Retry (3 attempts)

| Attempt | Wait Time (base) | With Jitter (±1s) |
|---------|------------------|-------------------|
| 1 | Immediate | Immediate |
| 2 | 1.0s | 0.0s - 2.0s |
| 3 | 2.0s | 1.0s - 3.0s |

### API Retry (5 attempts)

| Attempt | Wait Time (base) | With Jitter (±2s) |
|---------|------------------|-------------------|
| 1 | Immediate | Immediate |
| 2 | 0.5s | 0.0s - 2.5s |
| 3 | 1.0s | 0.0s - 3.0s |
| 4 | 2.0s | 0.0s - 4.0s |
| 5 | 4.0s | 2.0s - 6.0s |

---

## References

- [Tenacity Documentation](https://tenacity.readthedocs.io/)
- [Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)
- [HTTPX Documentation](https://www.python-httpx.org/)
- [Circuit Breaker Pattern](https://martinfowler.com/bliki/CircuitBreaker.html)

---

## Questions or Concerns?

If you have questions about retry implementation or need clarification:

1. Review the existing retry module in `qm_app/utils/retry.py`
2. Check the logging best practices in `docs/best_practices/LOGGING_BEST_PRACTICES.md`
3. Consult with the team lead

Remember: **Proper retry logic is essential for building resilient, production-ready applications.**
