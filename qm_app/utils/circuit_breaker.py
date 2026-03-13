"""
Circuit Breaker Module

Provides circuit breaker functionality to prevent cascading failures
when external services are unavailable. Integrates with the existing
retry mechanism for comprehensive fault tolerance.

The circuit breaker pattern monitors for failures and "trips" when a
threshold is exceeded, causing subsequent calls to fail immediately
rather than wasting resources on likely-to-fail requests.

States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Circuit tripped, requests fail immediately
    - HALF-OPEN: Testing recovery with limited requests

Usage:
    from qm_app.utils.circuit_breaker import (
        create_circuit_breaker,
        async_circuit_breaker,
        jira_breaker,
        openai_breaker,
    )

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def call_jira_api():
        ...

See Also:
    - qm_app/utils/retry.py for retry decorators
    - docs/migration/RETRY_WITH_CIRCUITBREAKER.md for design document
"""
import logging
from typing import Optional, Callable, Any, Type, Tuple, Dict, List
from functools import wraps

import pybreaker

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Circuit Breaker States (for type hints and comparisons)
# =============================================================================

STATE_CLOSED = pybreaker.STATE_CLOSED
STATE_OPEN = pybreaker.STATE_OPEN
STATE_HALF_OPEN = pybreaker.STATE_HALF_OPEN


# =============================================================================
# Circuit Breaker Listener for Observability
# =============================================================================

class LoggingCircuitBreakerListener(pybreaker.CircuitBreakerListener):
    """
    Listener that logs circuit breaker state changes and events.

    Provides visibility into circuit breaker transitions for monitoring
    and debugging purposes. All events are logged with structured data
    for integration with log aggregation systems.

    Attributes:
        name: Name of the circuit breaker for logging context.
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

        This is called whenever the circuit breaker changes state,
        which is critical information for operational monitoring.

        Args:
            cb: The circuit breaker instance.
            old_state: Previous state.
            new_state: New state.
        """
        log_level = logging.WARNING if new_state == STATE_OPEN else logging.INFO

        logger.log(
            log_level,
            f"Circuit breaker '{self.name}' state changed: {old_state.name} -> {new_state.name}",
            extra={
                "event_type": "circuit_breaker_state_change",
                "circuit_breaker": self.name,
                "old_state": old_state.name,
                "new_state": new_state.name,
            }
        )

    def failure(self, cb: pybreaker.CircuitBreaker, exc: Exception) -> None:
        """
        Log failures recorded by the circuit breaker.

        Args:
            cb: The circuit breaker instance.
            exc: The exception that caused the failure.
        """
        logger.warning(
            f"Circuit breaker '{self.name}' recorded failure: {str(exc)[:100]} (fail_count={cb.fail_counter}/{cb.fail_max})",
            extra={
                "event_type": "circuit_breaker_failure",
                "circuit_breaker": self.name,
                "exception_type": type(exc).__name__,
                "exception_message": str(exc)[:200],
                "fail_count": cb.fail_counter,
                "fail_max": cb.fail_max,
            }
        )

    def success(self, cb: pybreaker.CircuitBreaker) -> None:
        """
        Log successful calls (debug level).

        Args:
            cb: The circuit breaker instance.
        """
        logger.debug(
            f"Circuit breaker '{self.name}' recorded success",
            extra={
                "event_type": "circuit_breaker_success",
                "circuit_breaker": self.name,
            }
        )


# =============================================================================
# Custom Circuit Breaker Error
# =============================================================================

class CircuitBreakerOpenError(Exception):
    """
    Exception raised when the circuit breaker is open.

    This provides more context than pybreaker.CircuitBreakerError
    for better error handling in calling code.

    Attributes:
        breaker_name: Name of the circuit breaker that is open.
        message: Human-readable error message.
    """

    def __init__(self, breaker_name: str):
        self.breaker_name = breaker_name
        self.message = f"Circuit breaker '{breaker_name}' is open. Service is unavailable."
        super().__init__(self.message)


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
        name: Unique name for the circuit breaker (used in logging and
            identification). Should be descriptive, e.g., "jira_api".
        fail_max: Number of failures before opening the circuit.
            Default is 5. Lower values provide faster failure detection
            but may cause false positives.
        reset_timeout: Seconds to wait before attempting recovery
            (transitioning from OPEN to HALF-OPEN). Default is 30.
        exclude: Exception types that should not count as failures.
            These are typically client-side errors (4xx) that won't be
            fixed by retrying, e.g., (ValidationError, AuthenticationError).

    Returns:
        A configured pybreaker.CircuitBreaker instance.

    Example:
        >>> jira_breaker = create_circuit_breaker(
        ...     name="jira_api",
        ...     fail_max=5,
        ...     reset_timeout=60,
        ...     exclude=(ValidationError, AuthenticationError),
        ... )

    Note:
        The circuit breaker is thread-safe and can be shared across
        multiple coroutines or threads.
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

    The decorator should be applied OUTSIDE the retry decorator to ensure
    that the circuit breaker can fail fast when the service is known to
    be unavailable.

    Args:
        breaker: The circuit breaker instance to use.

    Returns:
        A decorator that applies circuit breaker logic to async functions.

    Example:
        >>> @async_circuit_breaker(jira_breaker)
        ... @api_retry
        ... async def call_jira():
        ...     async with httpx.AsyncClient() as client:
        ...         response = await client.get("https://jira.example.com/api")
        ...         response.raise_for_status()
        ...         return response.json()

    Note:
        When the circuit is open, calls will raise CircuitBreakerOpenError
        immediately without executing the wrapped function.
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            # Check if circuit is open - fail fast
            if breaker.current_state == STATE_OPEN:
                logger.warning(
                    f"Circuit breaker '{breaker.name}' is OPEN, failing fast for '{func.__name__}'",
                    extra={
                        "event_type": "circuit_breaker_rejected",
                        "circuit_breaker": breaker.name,
                        "function_name": func.__name__,
                    }
                )
                raise CircuitBreakerOpenError(breaker.name)

            try:
                # Use pybreaker's call_async to properly track success/failure
                result = await breaker.call_async(func, *args, **kwargs)
                return result
            except pybreaker.CircuitBreakerError:
                # Convert to our custom error for consistency
                raise CircuitBreakerOpenError(breaker.name)
            except tuple(breaker.excluded_exceptions) if breaker.excluded_exceptions else ():
                # Don't count excluded exceptions as failures (already handled by pybreaker)
                raise
            except Exception as exc:
                # Log if this failure opened the circuit
                if breaker.current_state == STATE_OPEN:
                    logger.error(
                        f"Circuit breaker '{breaker.name}' has OPENED after failure in '{func.__name__}': {str(exc)[:100]}",
                        extra={
                            "event_type": "circuit_breaker_opened",
                            "circuit_breaker": breaker.name,
                            "function_name": func.__name__,
                            "exception_type": type(exc).__name__,
                        }
                    )
                raise

        # Attach breaker reference for inspection
        wrapper._circuit_breaker = breaker
        return wrapper
    return decorator


def sync_circuit_breaker(breaker: pybreaker.CircuitBreaker):
    """
    Decorator that wraps a synchronous function with circuit breaker protection.

    Similar to async_circuit_breaker but for synchronous functions.

    Args:
        breaker: The circuit breaker instance to use.

    Returns:
        A decorator that applies circuit breaker logic to sync functions.

    Example:
        >>> @sync_circuit_breaker(external_api_breaker)
        ... @with_retry()
        ... def call_external_api():
        ...     response = requests.get("https://api.example.com")
        ...     response.raise_for_status()
        ...     return response.json()
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # Check if circuit is open - fail fast
            if breaker.current_state == STATE_OPEN:
                logger.warning(
                    f"Circuit breaker '{breaker.name}' is OPEN, failing fast for '{func.__name__}'",
                    extra={
                        "event_type": "circuit_breaker_rejected",
                        "circuit_breaker": breaker.name,
                        "function_name": func.__name__,
                    }
                )
                raise CircuitBreakerOpenError(breaker.name)

            try:
                # Use pybreaker's call to properly track success/failure
                result = breaker.call(func, *args, **kwargs)
                return result
            except pybreaker.CircuitBreakerError:
                # Convert to our custom error for consistency
                raise CircuitBreakerOpenError(breaker.name)
            except tuple(breaker.excluded_exceptions) if breaker.excluded_exceptions else ():
                # Don't count excluded exceptions as failures (already handled by pybreaker)
                raise
            except Exception as exc:
                # Log if this failure opened the circuit
                if breaker.current_state == STATE_OPEN:
                    logger.error(
                        f"Circuit breaker '{breaker.name}' has OPENED after failure in '{func.__name__}': {str(exc)[:100]}",
                        extra={
                            "event_type": "circuit_breaker_opened",
                            "circuit_breaker": breaker.name,
                            "function_name": func.__name__,
                            "exception_type": type(exc).__name__,
                        }
                    )
                raise

        wrapper._circuit_breaker = breaker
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
    decorators in the correct order (circuit breaker as outer wrapper).

    The order matters:
    1. Circuit breaker checks if we should even attempt the call
    2. If circuit is closed/half-open, retry handles transient failures
    3. Retry failures are counted by the circuit breaker
    4. If failures exceed threshold, circuit opens for fast failure

    Args:
        circuit_breaker: The circuit breaker to use.
        retry_decorator: The retry decorator to use (e.g., api_retry).

    Returns:
        A combined decorator that provides comprehensive fault tolerance.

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
        # This means: CB(retry(func))
        return async_circuit_breaker(circuit_breaker)(retry_decorator(func))
    return decorator


# =============================================================================
# Pre-configured Circuit Breakers
# =============================================================================

# Jira API circuit breaker
# Opens after 5 failures, resets after 60 seconds
# Jira API can be slow to recover, so longer reset timeout
jira_breaker = create_circuit_breaker(
    name="jira_api",
    fail_max=5,
    reset_timeout=60,
)

# OpenAI API circuit breaker
# Opens after 5 failures, resets after 30 seconds
# OpenAI API is expensive, so fail faster to save costs
openai_breaker = create_circuit_breaker(
    name="openai_api",
    fail_max=5,
    reset_timeout=30,
)

# Generic external API circuit breaker
# Opens after 5 failures, resets after 30 seconds
# Default settings for miscellaneous external services
external_api_breaker = create_circuit_breaker(
    name="external_api",
    fail_max=5,
    reset_timeout=30,
)

# Image processing service circuit breaker
# Opens after 5 failures, resets after 45 seconds
# Image services may need time to recover from load
image_service_breaker = create_circuit_breaker(
    name="image_service",
    fail_max=5,
    reset_timeout=45,
)

# Confluence API circuit breaker
# Opens after 5 failures, resets after 60 seconds
# Confluence API can be slow, similar to JIRA
confluence_breaker = create_circuit_breaker(
    name="confluence_api",
    fail_max=5,
    reset_timeout=60,
)


# =============================================================================
# Circuit Breaker Registry
# =============================================================================

# Registry of all circuit breakers for monitoring
_BREAKER_REGISTRY: Dict[str, pybreaker.CircuitBreaker] = {
    "jira_api": jira_breaker,
    "openai_api": openai_breaker,
    "external_api": external_api_breaker,
    "image_service": image_service_breaker,
    "confluence_api": confluence_breaker,
}


def register_circuit_breaker(breaker: pybreaker.CircuitBreaker) -> None:
    """
    Register a circuit breaker for monitoring.

    Args:
        breaker: The circuit breaker to register.
    """
    _BREAKER_REGISTRY[breaker.name] = breaker


def get_registered_breakers() -> Dict[str, pybreaker.CircuitBreaker]:
    """
    Get all registered circuit breakers.

    Returns:
        Dictionary mapping breaker names to instances.
    """
    return _BREAKER_REGISTRY.copy()


# =============================================================================
# Circuit Breaker Status Utilities
# =============================================================================

def get_breaker_status(breaker: pybreaker.CircuitBreaker) -> Dict[str, Any]:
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
            "is_healthy": True,
        }
    """
    state = breaker.current_state
    return {
        "name": breaker.name,
        "state": state.name.lower() if hasattr(state, 'name') else str(state),
        "fail_count": breaker.fail_counter,
        "fail_max": breaker.fail_max,
        "reset_timeout": breaker.reset_timeout,
        "is_healthy": breaker.current_state != STATE_OPEN,
    }


def get_all_breaker_statuses() -> Dict[str, Dict[str, Any]]:
    """
    Get status of all registered circuit breakers.

    Returns:
        Dictionary mapping breaker names to their statuses.

    Example:
        >>> statuses = get_all_breaker_statuses()
        >>> if not all(s["is_healthy"] for s in statuses.values()):
        ...     print("Some services are degraded!")
    """
    return {name: get_breaker_status(breaker) for name, breaker in _BREAKER_REGISTRY.items()}


def get_unhealthy_breakers() -> List[str]:
    """
    Get names of circuit breakers that are currently open.

    Returns:
        List of names of open circuit breakers.
    """
    return [
        name for name, breaker in _BREAKER_REGISTRY.items()
        if breaker.current_state == STATE_OPEN
    ]


def reset_breaker(breaker: pybreaker.CircuitBreaker) -> None:
    """
    Manually reset a circuit breaker to closed state.

    Use this for administrative purposes when you know a service
    has recovered and want to bypass the normal reset timeout.

    Args:
        breaker: The circuit breaker to reset.

    Warning:
        Use with caution. Resetting a breaker for a service that is
        still down will cause users to experience failures again.
    """
    breaker.close()
    logger.info(
        f"Circuit breaker '{breaker.name}' manually reset to CLOSED",
        extra={
            "event_type": "circuit_breaker_manual_reset",
            "circuit_breaker": breaker.name,
        }
    )


def reset_all_breakers() -> None:
    """
    Reset all registered circuit breakers to closed state.

    Warning:
        Use with extreme caution. This should only be used in
        administrative/maintenance scenarios.
    """
    for name, breaker in _BREAKER_REGISTRY.items():
        reset_breaker(breaker)


# =============================================================================
# Health Check Support
# =============================================================================

def circuit_breaker_health_check() -> Dict[str, Any]:
    """
    Generate a health check response for circuit breakers.

    This can be integrated into your application's health check endpoint.

    Returns:
        Dictionary with health status and details.

    Example:
        >>> @app.get("/health/circuits")
        ... async def circuit_health():
        ...     return circuit_breaker_health_check()
    """
    statuses = get_all_breaker_statuses()
    unhealthy = get_unhealthy_breakers()

    return {
        "status": "degraded" if unhealthy else "healthy",
        "total_breakers": len(statuses),
        "healthy_breakers": len(statuses) - len(unhealthy),
        "unhealthy_breakers": unhealthy,
        "details": statuses,
    }


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Factory
    "create_circuit_breaker",
    # Decorators
    "async_circuit_breaker",
    "sync_circuit_breaker",
    "with_resilience",
    # Pre-configured breakers
    "jira_breaker",
    "openai_breaker",
    "external_api_breaker",
    "image_service_breaker",
    "confluence_breaker",
    # Status utilities
    "get_breaker_status",
    "get_all_breaker_statuses",
    "get_unhealthy_breakers",
    "reset_breaker",
    "reset_all_breakers",
    # Registry
    "register_circuit_breaker",
    "get_registered_breakers",
    # Health check
    "circuit_breaker_health_check",
    # Error
    "CircuitBreakerOpenError",
    # States
    "STATE_CLOSED",
    "STATE_OPEN",
    "STATE_HALF_OPEN",
]
