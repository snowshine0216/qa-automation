# Circuit Breaker Integration Design Document

> Design document for integrating the Circuit Breaker pattern with the existing retry mechanism in the Quality Management application.

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Circuit Breaker Pattern](#circuit-breaker-pattern)
- [Proposed Architecture](#proposed-architecture)
- [Implementation Plan](#implementation-plan)
- [API Reference](#api-reference)
- [Usage Examples](#usage-examples)
- [Configuration](#configuration)
- [Monitoring & Observability](#monitoring--observability)
- [Migration Strategy](#migration-strategy)
- [References](#references)

---

## Overview

### Current State

The Quality Management application currently implements a **Retry with Exponential Backoff + Jitter** pattern using the `tenacity` library. This handles transient failures well but lacks the ability to:

1. **Detect prolonged service outages** - Retries continue even when a service is clearly down
2. **Fail fast** - Clients waste resources waiting for inevitable failures
3. **Protect downstream services** - Continued retries can overwhelm a recovering service

### Proposed Enhancement

Integrate the **Circuit Breaker** pattern to complement the existing retry mechanism, creating a more resilient fault-tolerance strategy.

### Technology Stack

| Component | Library | Status |
|-----------|---------|--------|
| Retry | `tenacity` | ✅ Implemented |
| Circuit Breaker | `pybreaker` | 📋 Proposed |
| Metrics | Prometheus | 📋 Optional |
| Configuration | Pydantic Settings | ✅ Implemented |

---

## Problem Statement

### Why Retry Alone Is Not Enough

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Current Retry Behavior                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Service Down Scenario:                                                     │
│                                                                             │
│  Request 1 ──→ Retry ──→ Retry ──→ Retry ──→ FAIL (wasted ~30sec)          │
│  Request 2 ──→ Retry ──→ Retry ──→ Retry ──→ FAIL (wasted ~30sec)          │
│  Request 3 ──→ Retry ──→ Retry ──→ Retry ──→ FAIL (wasted ~30sec)          │
│  Request 4 ──→ Retry ──→ Retry ──→ Retry ──→ FAIL (wasted ~30sec)          │
│  ...                                                                        │
│                                                                             │
│  Each request independently wastes time and resources on retries           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### What Circuit Breaker Provides

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                   With Circuit Breaker Pattern                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Service Down Scenario:                                                     │
│                                                                             │
│  Request 1 ──→ Retry ──→ Retry ──→ FAIL                                    │
│  Request 2 ──→ Retry ──→ Retry ──→ FAIL  ──→ Circuit OPENS!               │
│  Request 3 ──→ IMMEDIATE FAIL (circuit open)                               │
│  Request 4 ──→ IMMEDIATE FAIL (circuit open)                               │
│  ... (30 sec cooldown)                                                      │
│  Request N ──→ PROBE (half-open) ──→ Success? ──→ Circuit CLOSES          │
│                                     └─→ Fail? ──→ Circuit stays OPEN       │
│                                                                             │
│  Subsequent requests fail fast, protecting resources                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Circuit Breaker Pattern

### State Machine

```
                    ┌──────────────────────────────────────────────────┐
                    │                                                  │
                    │                 ┌─────────────┐                  │
                    │  Success        │   CLOSED    │   Failure count  │
                    │  (reset count)  │ (Normal Op) │   < threshold    │
                    │       │         └──────┬──────┘        │         │
                    │       │                │               │         │
                    │       │                │ Failure count │         │
                    │       │                │ >= threshold  │         │
                    │       │                │               │         │
                    │       │                ▼               │         │
                    │       │         ┌─────────────┐        │         │
                    │       └─────────│    OPEN     │────────┘         │
                    │                 │ (Fail Fast) │                  │
                    │                 └──────┬──────┘                  │
                    │                        │                         │
                    │                        │ Timeout expires         │
                    │                        │                         │
                    │                        ▼                         │
                    │                 ┌─────────────┐                  │
                    │                 │  HALF-OPEN  │                  │
                    │  Success        │   (Probe)   │       Failure    │
                    └─────────────────┴──────┬──────┴──────────────────┘
                                             │
                             Allows limited test requests
```

### States Explained

| State | Description | Behavior |
|-------|-------------|----------|
| **CLOSED** | Normal operation | All requests pass through; failures are counted |
| **OPEN** | Circuit is tripped | All requests fail immediately with `CircuitBreakerError` |
| **HALF-OPEN** | Recovery test | Limited requests allowed to test if service recovered |

### Key Parameters

| Parameter | Description | Recommended Value |
|-----------|-------------|-------------------|
| `fail_max` | Failures before opening circuit | 5 |
| `reset_timeout` | Seconds before attempting recovery | 30 |
| `exclude` | Exceptions that don't count as failures | `[ClientError, ValidationError]` |

---

## Proposed Architecture

### Layer Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Application Layer                            │
│                                                                     │
│    Service A          Service B          Service C                  │
│        │                   │                  │                     │
└────────┼───────────────────┼──────────────────┼─────────────────────┘
         │                   │                  │
         ▼                   ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Resilience Layer                                 │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Circuit Breaker                            │   │
│  │  ┌─────────────────────────────────────────────────────┐    │   │
│  │  │                    Retry Logic                       │    │   │
│  │  │  ┌───────────────────────────────────────────────┐  │    │   │
│  │  │  │              HTTP Client (httpx)              │  │    │   │
│  │  │  └───────────────────────────────────────────────┘  │    │   │
│  │  └─────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
         │                   │                  │
         ▼                   ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    External Services                                │
│                                                                     │
│      Jira API         OpenAI API        Third-party APIs           │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### Decorator Stack Order

```python
@circuit_breaker      # Outer layer: fail fast if circuit is open
@api_retry            # Inner layer: retry transient failures
async def call_external_api():
    ...
```

**Why this order?**
1. Circuit breaker first checks if we should even attempt the call
2. If circuit is closed, retry handles transient failures
3. Retry failures are counted by the circuit breaker
4. If failures exceed threshold, circuit opens for fast failure

---

## Implementation Plan

### Phase 1: Install Dependencies

```bash
source .venv/bin/activate && pip install pybreaker
```

Add to `requirements.txt`:
```
pybreaker>=1.0.0
```

### Phase 2: Create Circuit Breaker Module

#### File: `qm_app/utils/circuit_breaker.py`

```python
"""
Circuit Breaker Module

Provides circuit breaker functionality to prevent cascading failures
when external services are unavailable.

Usage:
    from qm_app.utils.circuit_breaker import (
        create_circuit_breaker,
        jira_breaker,
        openai_breaker,
    )

    @jira_breaker
    @api_retry
    async def call_jira_api():
        ...
"""
import logging
from typing import Optional, Callable, Any, Type, Tuple
from functools import wraps

import pybreaker

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.getLogger(__name__)


# =============================================================================
# Circuit Breaker Listener for Observability
# =============================================================================

class LoggingCircuitBreakerListener(pybreaker.CircuitBreakerListener):
    """
    Listener that logs circuit breaker state changes.
    
    Provides visibility into circuit breaker transitions for monitoring
    and debugging purposes.
    """
    
    def __init__(self, name: str):
        """
        Initialize the listener with a circuit breaker name.
        
        Args:
            name: Name of the circuit breaker for logging context.
        """
        self.name = name
    
    def state_change(
        self,
        cb: pybreaker.CircuitBreaker,
        old_state: pybreaker.CircuitBreakerState,
        new_state: pybreaker.CircuitBreakerState,
    ) -> None:
        """
        Log state transitions.
        
        Args:
            cb: The circuit breaker instance.
            old_state: Previous state.
            new_state: New state.
        """
        logger.warning(
            "Circuit breaker '%s' state changed: %s -> %s",
            self.name,
            old_state.name,
            new_state.name,
            extra={
                "circuit_breaker": self.name,
                "old_state": old_state.name,
                "new_state": new_state.name,
            }
        )
    
    def failure(self, cb: pybreaker.CircuitBreaker, exc: Exception) -> None:
        """
        Log failures.
        
        Args:
            cb: The circuit breaker instance.
            exc: The exception that caused the failure.
        """
        logger.warning(
            "Circuit breaker '%s' recorded failure: %s (fail_count=%d/%d)",
            self.name,
            str(exc)[:100],
            cb.fail_counter,
            cb.fail_max,
            extra={
                "circuit_breaker": self.name,
                "exception_type": type(exc).__name__,
                "fail_count": cb.fail_counter,
                "fail_max": cb.fail_max,
            }
        )
    
    def success(self, cb: pybreaker.CircuitBreaker) -> None:
        """
        Log successful calls (optional, for debugging).
        
        Args:
            cb: The circuit breaker instance.
        """
        logger.debug(
            "Circuit breaker '%s' recorded success",
            self.name,
            extra={"circuit_breaker": self.name}
        )


# =============================================================================
# Circuit Breaker Factory
# =============================================================================

def create_circuit_breaker(
    name: str,
    fail_max: int = 5,
    reset_timeout: int = 30,
    exclude: Optional[Tuple[Type[Exception], ...]] = None,
) -> pybreaker.CircuitBreaker:
    """
    Create a configured circuit breaker instance.
    
    The circuit breaker will open (start rejecting requests) after
    `fail_max` consecutive failures, and will attempt to close after
    `reset_timeout` seconds.
    
    Args:
        name: Unique name for the circuit breaker (used in logging).
        fail_max: Number of failures before opening the circuit.
            Default is 5.
        reset_timeout: Seconds to wait before attempting recovery.
            Default is 30.
        exclude: Exception types that should not count as failures.
            These are typically client-side errors that won't be fixed
            by retrying.
    
    Returns:
        A configured pybreaker.CircuitBreaker instance.
    
    Example:
        >>> jira_breaker = create_circuit_breaker(
        ...     name="jira_api",
        ...     fail_max=5,
        ...     reset_timeout=60,
        ...     exclude=(ValidationError, AuthenticationError),
        ... )
    """
    if exclude is None:
        exclude = ()
    
    return pybreaker.CircuitBreaker(
        fail_max=fail_max,
        reset_timeout=reset_timeout,
        exclude=list(exclude),
        listeners=[LoggingCircuitBreakerListener(name)],
        name=name,
    )


# =============================================================================
# Async Circuit Breaker Decorator
# =============================================================================

def async_circuit_breaker(breaker: pybreaker.CircuitBreaker):
    """
    Decorator that wraps an async function with circuit breaker protection.
    
    pybreaker's built-in decorator doesn't work with async functions,
    so this provides an async-compatible wrapper.
    
    Args:
        breaker: The circuit breaker instance to use.
    
    Returns:
        A decorator that applies circuit breaker logic to async functions.
    
    Example:
        >>> @async_circuit_breaker(jira_breaker)
        ... @api_retry
        ... async def call_jira():
        ...     ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            # Check if circuit is open
            if breaker.current_state == pybreaker.STATE_OPEN:
                logger.warning(
                    "Circuit breaker '%s' is OPEN, failing fast",
                    breaker.name,
                )
                raise pybreaker.CircuitBreakerError(breaker)
            
            try:
                result = await func(*args, **kwargs)
                breaker.call_succeeded()
                return result
            except breaker.excluded_exceptions:
                # Don't count excluded exceptions as failures
                raise
            except Exception as exc:
                breaker.call_failed()
                
                # Check if this failure opened the circuit
                if breaker.current_state == pybreaker.STATE_OPEN:
                    logger.error(
                        "Circuit breaker '%s' has OPENED after failure",
                        breaker.name,
                    )
                
                raise
        
        return wrapper
    return decorator


# =============================================================================
# Combined Resilience Decorator
# =============================================================================

def with_resilience(
    circuit_breaker: pybreaker.CircuitBreaker,
    retry_decorator: Callable,
):
    """
    Create a combined decorator that applies both circuit breaker and retry.
    
    This is a convenience function that combines circuit breaker and retry
    decorators in the correct order.
    
    Args:
        circuit_breaker: The circuit breaker to use.
        retry_decorator: The retry decorator to use (e.g., api_retry).
    
    Returns:
        A combined decorator.
    
    Example:
        >>> from qm_app.utils.retry import api_retry
        >>> 
        >>> jira_resilient = with_resilience(
        ...     circuit_breaker=jira_breaker,
        ...     retry_decorator=api_retry,
        ... )
        >>> 
        >>> @jira_resilient
        ... async def call_jira():
        ...     ...
    """
    def decorator(func: Callable) -> Callable:
        # Apply retry first (inner), then circuit breaker (outer)
        return async_circuit_breaker(circuit_breaker)(retry_decorator(func))
    return decorator


# =============================================================================
# Pre-configured Circuit Breakers
# =============================================================================

# Jira API circuit breaker
# Opens after 5 failures, resets after 60 seconds
jira_breaker = create_circuit_breaker(
    name="jira_api",
    fail_max=5,
    reset_timeout=60,
)

# OpenAI API circuit breaker
# Opens after 3 failures, resets after 30 seconds (expensive API, fail faster)
openai_breaker = create_circuit_breaker(
    name="openai_api",
    fail_max=3,
    reset_timeout=30,
)

# Generic external API circuit breaker
# Opens after 5 failures, resets after 30 seconds
external_api_breaker = create_circuit_breaker(
    name="external_api",
    fail_max=5,
    reset_timeout=30,
)


# =============================================================================
# Circuit Breaker Status Utilities
# =============================================================================

def get_breaker_status(breaker: pybreaker.CircuitBreaker) -> dict:
    """
    Get the current status of a circuit breaker.
    
    Args:
        breaker: The circuit breaker to check.
    
    Returns:
        Dictionary containing circuit breaker status information.
    
    Example:
        >>> status = get_breaker_status(jira_breaker)
        >>> print(status)
        {
            "name": "jira_api",
            "state": "closed",
            "fail_count": 2,
            "fail_max": 5,
            "reset_timeout": 60,
        }
    """
    return {
        "name": breaker.name,
        "state": breaker.current_state.name.lower(),
        "fail_count": breaker.fail_counter,
        "fail_max": breaker.fail_max,
        "reset_timeout": breaker.reset_timeout,
    }


def get_all_breaker_statuses() -> dict:
    """
    Get status of all pre-configured circuit breakers.
    
    Returns:
        Dictionary mapping breaker names to their statuses.
    """
    breakers = [jira_breaker, openai_breaker, external_api_breaker]
    return {b.name: get_breaker_status(b) for b in breakers}


def reset_breaker(breaker: pybreaker.CircuitBreaker) -> None:
    """
    Manually reset a circuit breaker to closed state.
    
    Use this for administrative purposes when you know a service
    has recovered.
    
    Args:
        breaker: The circuit breaker to reset.
    """
    breaker.close()
    logger.info(
        "Circuit breaker '%s' manually reset to CLOSED",
        breaker.name,
    )
```

### Phase 3: Update Retry Module

Update `qm_app/utils/retry.py` to include circuit breaker exports:

```python
# Add to existing retry.py

# =============================================================================
# Circuit Breaker Integration
# =============================================================================

from qm_app.utils.circuit_breaker import (
    create_circuit_breaker,
    async_circuit_breaker,
    with_resilience,
    jira_breaker,
    openai_breaker,
    external_api_breaker,
    get_breaker_status,
    get_all_breaker_statuses,
    reset_breaker,
)

# Re-export for convenience
__all__ = [
    # Retry exports
    "default_retry",
    "api_retry",
    "quick_retry",
    "create_retry_decorator",
    "retry_async_call",
    "with_retry",
    "RetryableHTTPClient",
    # Circuit breaker exports
    "create_circuit_breaker",
    "async_circuit_breaker",
    "with_resilience",
    "jira_breaker",
    "openai_breaker",
    "external_api_breaker",
    "get_breaker_status",
    "get_all_breaker_statuses",
    "reset_breaker",
]
```

---

## API Reference

### Circuit Breaker Factory

```python
create_circuit_breaker(
    name: str,
    fail_max: int = 5,
    reset_timeout: int = 30,
    exclude: Optional[Tuple[Type[Exception], ...]] = None,
) -> pybreaker.CircuitBreaker
```

### Async Decorator

```python
@async_circuit_breaker(breaker)
async def my_function():
    ...
```

### Combined Resilience Decorator

```python
from qm_app.utils.retry import api_retry, with_resilience

resilient = with_resilience(
    circuit_breaker=my_breaker,
    retry_decorator=api_retry,
)

@resilient
async def my_function():
    ...
```

### Pre-configured Breakers

| Breaker | `fail_max` | `reset_timeout` | Use Case |
|---------|------------|-----------------|----------|
| `jira_breaker` | 5 | 60s | Jira API calls |
| `openai_breaker` | 3 | 30s | OpenAI API calls |
| `external_api_breaker` | 5 | 30s | Generic external APIs |

---

## Usage Examples

### Basic Usage

```python
from qm_app.utils.retry import (
    api_retry,
    async_circuit_breaker,
    jira_breaker,
)

@async_circuit_breaker(jira_breaker)
@api_retry
async def create_jira_issue(issue_data: dict) -> dict:
    """
    Create a Jira issue with circuit breaker and retry protection.
    
    The circuit breaker will:
    - Open after 5 consecutive failures
    - Immediately reject requests for 60 seconds
    - Allow a test request after timeout
    
    The retry will:
    - Retry up to 5 times
    - Use exponential backoff with jitter
    """
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://jira.example.com/rest/api/2/issue",
            json=issue_data,
            headers={"Authorization": f"Bearer {JIRA_TOKEN}"},
        )
        response.raise_for_status()
        return response.json()
```

### Using Combined Decorator

```python
from qm_app.utils.retry import api_retry, with_resilience
from qm_app.utils.circuit_breaker import openai_breaker

# Create combined decorator
openai_resilient = with_resilience(
    circuit_breaker=openai_breaker,
    retry_decorator=api_retry,
)

@openai_resilient
async def call_openai(prompt: str) -> str:
    """Call OpenAI API with full resilience."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            json={"model": "gpt-4", "messages": [{"role": "user", "content": prompt}]},
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
```

### Handling Circuit Breaker Errors

```python
import pybreaker
from qm_app.utils.retry import jira_breaker, async_circuit_breaker

@async_circuit_breaker(jira_breaker)
@api_retry
async def risky_operation():
    ...

async def safe_wrapper():
    """Handle circuit breaker failures gracefully."""
    try:
        return await risky_operation()
    except pybreaker.CircuitBreakerError:
        logger.warning("Jira service is currently unavailable")
        # Return cached data or fallback
        return get_cached_data()
    except Exception as e:
        logger.error("Operation failed: %s", e)
        raise
```

### Monitoring Circuit Breaker Status

```python
from qm_app.utils.retry import get_all_breaker_statuses

# In a health check endpoint
async def health_check() -> dict:
    """Return health status including circuit breakers."""
    breaker_statuses = get_all_breaker_statuses()
    
    # Check if any breakers are open
    open_breakers = [
        name for name, status in breaker_statuses.items()
        if status["state"] == "open"
    ]
    
    return {
        "status": "degraded" if open_breakers else "healthy",
        "circuit_breakers": breaker_statuses,
        "open_breakers": open_breakers,
    }
```

---

## Configuration

### Pydantic Settings

```python
# quality_management/config.py

from pydantic_settings import BaseSettings


class CircuitBreakerSettings(BaseSettings):
    """Circuit breaker configuration settings."""
    
    # Jira API settings
    JIRA_CB_FAIL_MAX: int = 5
    JIRA_CB_RESET_TIMEOUT: int = 60
    
    # OpenAI API settings
    OPENAI_CB_FAIL_MAX: int = 3
    OPENAI_CB_RESET_TIMEOUT: int = 30
    
    # Generic API settings
    EXTERNAL_CB_FAIL_MAX: int = 5
    EXTERNAL_CB_RESET_TIMEOUT: int = 30
    
    class Config:
        env_prefix = "CB_"


circuit_breaker_settings = CircuitBreakerSettings()
```

### Environment Variables

```bash
# .env

# Jira Circuit Breaker
CB_JIRA_CB_FAIL_MAX=5
CB_JIRA_CB_RESET_TIMEOUT=60

# OpenAI Circuit Breaker
CB_OPENAI_CB_FAIL_MAX=3
CB_OPENAI_CB_RESET_TIMEOUT=30

# External API Circuit Breaker
CB_EXTERNAL_CB_FAIL_MAX=5
CB_EXTERNAL_CB_RESET_TIMEOUT=30
```

---

## Monitoring & Observability

### Structured Logging

All circuit breaker events are logged with structured data:

```python
# Example log output
{
    "level": "WARNING",
    "message": "Circuit breaker 'jira_api' state changed: closed -> open",
    "circuit_breaker": "jira_api",
    "old_state": "closed",
    "new_state": "open",
    "timestamp": "2024-01-15T10:30:45Z"
}
```

### Prometheus Metrics (Optional)

```python
from prometheus_client import Counter, Gauge

# Circuit breaker metrics
CB_STATE = Gauge(
    "circuit_breaker_state",
    "Current state of circuit breaker (0=closed, 1=open, 0.5=half-open)",
    ["name"],
)

CB_FAILURES = Counter(
    "circuit_breaker_failures_total",
    "Total failures recorded by circuit breaker",
    ["name"],
)

CB_STATE_CHANGES = Counter(
    "circuit_breaker_state_changes_total",
    "Total state changes",
    ["name", "from_state", "to_state"],
)
```

### Health Check Endpoint

```python
# In your FastAPI/Django app

@app.get("/health/circuit-breakers")
async def circuit_breaker_health():
    """Return circuit breaker statuses."""
    return get_all_breaker_statuses()
```

---

## Migration Strategy

### Phase 1: Add Dependencies (Week 1)

1. Add `pybreaker` to `requirements.txt`
2. Create `qm_app/utils/circuit_breaker.py`
3. Add unit tests for circuit breaker logic

### Phase 2: Integration Testing (Week 2)

1. Apply circuit breakers to non-critical paths first
2. Monitor logging and metrics
3. Tune thresholds based on actual failure patterns

### Phase 3: Critical Path Migration (Week 3)

1. Apply to Jira API calls
2. Apply to OpenAI API calls
3. Apply to other external service calls

### Phase 4: Monitoring & Tuning (Ongoing)

1. Set up alerts for circuit breaker opens
2. Review and adjust thresholds
3. Add dashboards for visibility

### Migration Example

```python
# Before
@api_retry
async def call_jira():
    ...

# After
@async_circuit_breaker(jira_breaker)
@api_retry
async def call_jira():
    ...
```

---

## Testing

### Unit Tests

```python
# tests/unit/test_circuit_breaker.py

import pytest
import pybreaker
from qm_app.utils.circuit_breaker import (
    create_circuit_breaker,
    async_circuit_breaker,
)


@pytest.mark.asyncio
async def test_circuit_opens_after_failures():
    """Circuit should open after fail_max failures."""
    breaker = create_circuit_breaker("test", fail_max=2, reset_timeout=1)
    
    @async_circuit_breaker(breaker)
    async def failing_func():
        raise Exception("Service error")
    
    # First two failures
    with pytest.raises(Exception):
        await failing_func()
    with pytest.raises(Exception):
        await failing_func()
    
    # Circuit should now be open
    assert breaker.current_state == pybreaker.STATE_OPEN
    
    # Next call should fail immediately
    with pytest.raises(pybreaker.CircuitBreakerError):
        await failing_func()


@pytest.mark.asyncio
async def test_circuit_closes_after_success():
    """Circuit should close after successful call in half-open state."""
    breaker = create_circuit_breaker("test", fail_max=1, reset_timeout=0)
    
    call_count = 0
    
    @async_circuit_breaker(breaker)
    async def sometimes_fails():
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise Exception("First call fails")
        return "success"
    
    # First call fails, opens circuit
    with pytest.raises(Exception):
        await sometimes_fails()
    
    # Wait for reset timeout
    import asyncio
    await asyncio.sleep(0.1)
    
    # Next call should succeed and close circuit
    result = await sometimes_fails()
    assert result == "success"
    assert breaker.current_state == pybreaker.STATE_CLOSED
```

---

## References

- [Circuit Breaker Pattern - Martin Fowler](https://martinfowler.com/bliki/CircuitBreaker.html)
- [pybreaker Documentation](https://github.com/danielfm/pybreaker)
- [Release It! - Michael Nygard](https://www.oreilly.com/library/view/release-it/9781680500264/)
- [Microsoft - Circuit Breaker Pattern](https://docs.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)
- [AWS - Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)

---

## Appendix: Decision Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2024-01 | Use `pybreaker` over custom implementation | Mature library, well-tested, minimal dependencies |
| 2024-01 | Apply CB outside retry (as outer decorator) | Fail fast when service is known to be down |
| 2024-01 | Default 5 failures / 30s timeout | Balance between fast detection and avoiding false positives |
| 2024-01 | Log all state changes | Critical for operational visibility |

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2024-12-19 | - | Initial design document |

---

## Questions?

For questions about this design:
1. Review existing retry implementation in `qm_app/utils/retry.py`
2. Check retry best practices in `docs/best_practices/RETRY_BEST_PRACTICES.md`
3. Consult with the team lead

**Remember:** Circuit breakers protect your system from cascading failures. Use them wisely on all external dependencies!
