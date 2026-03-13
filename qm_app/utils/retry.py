"""
Retry Mechanism Utilities

Provides exponential backoff retry with jitter using the tenacity library,
combined with circuit breaker pattern for comprehensive fault tolerance.
Designed for resilient HTTP operations with proper exception handling.

Features:
- Exponential backoff with jitter to prevent thundering herd
- Comprehensive HTTP status code filtering (retriable vs non-retriable)
- Structured logging for retry attempts
- Pre-configured decorators for common use cases
- Async-compatible HTTP client with proper resource management
- Circuit breaker integration for fail-fast behavior

Usage:
    # Basic retry
    from qm_app.utils.retry import default_retry, api_retry, RetryableHTTPClient

    @default_retry
    async def fetch_data(url: str) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()

    # With circuit breaker for external APIs
    from qm_app.utils.retry import async_circuit_breaker, jira_breaker, api_retry

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def call_jira_api(endpoint: str) -> dict:
        ...

See Also:
    - qm_app/utils/circuit_breaker.py for circuit breaker implementation
    - docs/migration/RETRY_WITH_CIRCUITBREAKER.md for design document
"""
import asyncio
import logging
from typing import Callable, Any, Optional, Tuple, Type, Set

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
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# HTTP Status Code Classification
# =============================================================================

# HTTP status codes that should NOT be retried (client errors, permanent failures)
NON_RETRIABLE_STATUS_CODES: Set[int] = {
    400,  # Bad Request - malformed request syntax
    401,  # Unauthorized - authentication required
    403,  # Forbidden - access denied permanently
    404,  # Not Found - resource doesn't exist
    405,  # Method Not Allowed - wrong HTTP method
    409,  # Conflict - requires client-side resolution
    410,  # Gone - resource permanently removed
    422,  # Unprocessable Entity - validation error
}

# HTTP status codes that SHOULD be retried (transient failures)
RETRIABLE_STATUS_CODES: Set[int] = {
    408,  # Request Timeout - server didn't receive complete request
    429,  # Too Many Requests - rate limited, retry after backoff
    500,  # Internal Server Error - server-side error, may recover
    502,  # Bad Gateway - upstream server issue
    503,  # Service Unavailable - temporary overload or maintenance
    504,  # Gateway Timeout - upstream server timeout
}

# Exception types that are generally retriable (network-level errors)
RETRIABLE_EXCEPTIONS: Tuple[Type[Exception], ...] = (
    httpx.RequestError,      # Base class for HTTPX request errors
    httpx.TimeoutException,  # Request timeout
    httpx.ConnectError,      # Connection establishment failure
    httpx.HTTPStatusError,   # HTTP error responses (filtered by status code)
    RequestException,        # Requests library exceptions
    ConnectionError,         # Python built-in connection error
    TimeoutError,            # Python built-in timeout error
)


# =============================================================================
# Retry Condition Functions
# =============================================================================

def should_retry_http_error(exception: Exception) -> bool:
    """
    Determine if an HTTP error should trigger a retry based on status code.

    This function categorizes HTTP status codes into retriable and non-retriable
    categories. Client errors (4xx) are generally not retried as they indicate
    issues that won't resolve with retry. Server errors (5xx) are typically
    retriable as they may be transient.

    Args:
        exception: The exception to evaluate.

    Returns:
        True if the exception is retriable, False otherwise.

    Examples:
        >>> should_retry_http_error(httpx.HTTPStatusError(..., status_code=500))
        True
        >>> should_retry_http_error(httpx.HTTPStatusError(..., status_code=404))
        False
    """
    if isinstance(exception, httpx.HTTPStatusError):
        status_code = exception.response.status_code

        # Explicitly non-retriable status codes
        if status_code in NON_RETRIABLE_STATUS_CODES:
            return False

        # Explicitly retriable status codes
        if status_code in RETRIABLE_STATUS_CODES:
            return True

        # Default: retry all 5xx errors
        return 500 <= status_code < 600

    # For non-HTTP errors, default to retry
    return True


def should_retry_exception(exception: Exception) -> bool:
    """
    Comprehensive retry condition that evaluates both exception type and HTTP status.

    This function combines exception type checking with HTTP status code evaluation
    to provide a complete retry decision.

    Args:
        exception: The exception to evaluate.

    Returns:
        True if the exception should trigger a retry, False otherwise.
    """
    # First check if it's a retriable exception type
    if not isinstance(exception, RETRIABLE_EXCEPTIONS):
        return False

    # For HTTP status errors, also check the status code
    return should_retry_http_error(exception)


# =============================================================================
# Custom Wait Strategies
# =============================================================================

class WaitRetryAfter:
    """
    Custom wait strategy that respects Retry-After header from exceptions.

    When an exception has a `retry_after` attribute (e.g., from HTTP 429 response),
    this strategy will use that value (capped at max_retry_after) instead of
    falling back to exponential backoff.

    This is particularly useful for rate-limited APIs like Figma, JIRA, or GitHub
    that return Retry-After headers indicating when the client should retry.

    Usage:
        from qm_app.utils.retry import WaitRetryAfter, create_retry_decorator_with_retry_after

        # Option 1: Use the pre-configured factory
        retry_decorator = create_retry_decorator_with_retry_after(
            max_attempts=5,
            max_retry_after=300.0,  # Cap at 5 minutes
        )

        # Option 2: Use WaitRetryAfter directly with tenacity
        from tenacity import retry, stop_after_attempt

        @retry(
            stop=stop_after_attempt(5),
            wait=WaitRetryAfter(max_retry_after=60.0),
        )
        async def call_api():
            ...

    Attributes:
        fallback_initial: Initial wait time for exponential backoff fallback.
        fallback_max: Maximum wait time for exponential backoff fallback.
        fallback_exp_base: Exponential base for backoff calculation.
        max_retry_after: Maximum Retry-After value to respect. Values above
            this threshold indicate quota exhaustion and should not be retried.
        jitter: Random jitter to add to wait times (prevents thundering herd).
    """

    def __init__(
        self,
        fallback_initial: float = 1.0,
        fallback_max: float = 60.0,
        fallback_exp_base: float = 2.0,
        max_retry_after: float = 300.0,
        jitter: float = 1.0,
    ):
        """
        Initialize the WaitRetryAfter strategy.

        Args:
            fallback_initial: Initial wait time in seconds for exponential
                backoff when Retry-After is not available. Default: 1.0s.
            fallback_max: Maximum wait time in seconds for exponential backoff.
                Default: 60.0s.
            fallback_exp_base: Base for exponential calculation. Default: 2.0.
            max_retry_after: Maximum Retry-After value to respect in seconds.
                If Retry-After exceeds this, the exception's `is_quota_exhausted`
                property should return True to skip retries. Default: 300.0s (5 min).
            jitter: Maximum random jitter to add to wait time in seconds.
                Helps prevent thundering herd. Default: 1.0s.
        """
        self.fallback_initial = fallback_initial
        self.fallback_max = fallback_max
        self.fallback_exp_base = fallback_exp_base
        self.max_retry_after = max_retry_after
        self.jitter = jitter

    def __call__(self, retry_state: RetryCallState) -> float:
        """
        Calculate wait time based on Retry-After header or exponential backoff.

        Args:
            retry_state: Tenacity retry state containing attempt info and exception.

        Returns:
            Wait time in seconds before the next retry attempt.
        """
        import random

        exception = retry_state.outcome.exception() if retry_state.outcome else None

        # Check if exception has retry_after attribute
        retry_after = getattr(exception, "retry_after", None)

        if retry_after is not None and 0 < retry_after <= self.max_retry_after:
            # Respect server's Retry-After, capped at max_retry_after
            wait_time = min(retry_after, self.max_retry_after)
            logger.info(
                "Using Retry-After header: %.2fs (capped at %.2fs)",
                retry_after,
                self.max_retry_after,
            )
        else:
            # Fall back to exponential backoff
            attempt = retry_state.attempt_number
            wait_time = min(
                self.fallback_initial * (self.fallback_exp_base ** (attempt - 1)),
                self.fallback_max,
            )

        # Add jitter to prevent thundering herd
        if self.jitter > 0:
            wait_time += random.uniform(0, self.jitter)

        return wait_time


def create_retry_decorator_with_retry_after(
    max_attempts: int = 5,
    fallback_initial: float = 1.0,
    fallback_max: float = 60.0,
    max_retry_after: float = 300.0,
    jitter: float = 1.0,
    exception_types: Optional[Tuple[Type[Exception], ...]] = None,
    retry_condition: Optional[Callable[[Exception], bool]] = None,
):
    """
    Create a retry decorator that respects Retry-After headers.

    This factory creates a tenacity retry decorator configured with WaitRetryAfter,
    which uses the Retry-After header value from exceptions when available.

    Particularly useful for APIs with rate limiting (429 responses) that include
    Retry-After headers, such as Figma, GitHub, or JIRA.

    Args:
        max_attempts: Maximum number of retry attempts including initial attempt.
            Default: 5.
        fallback_initial: Initial wait time for exponential backoff fallback.
            Default: 1.0s.
        fallback_max: Maximum wait time for exponential backoff fallback.
            Default: 60.0s.
        max_retry_after: Maximum Retry-After value to respect. Values above this
            indicate quota exhaustion. Default: 300.0s (5 minutes).
        jitter: Random jitter to add to wait times. Default: 1.0s.
        exception_types: Tuple of exception types to retry on. If None, uses
            RETRIABLE_EXCEPTIONS.
        retry_condition: Optional custom retry condition function. If provided,
            this function is called with the exception to determine if retry
            should occur. The function should return False for exceptions that
            should not be retried (e.g., quota exhaustion).

    Returns:
        A tenacity retry decorator configured with Retry-After awareness.

    Example:
        from qm_app.utils.retry import create_retry_decorator_with_retry_after

        # Basic usage
        @create_retry_decorator_with_retry_after(max_attempts=5)
        async def call_rate_limited_api():
            response = await client.get("/api/data")
            if response.status_code == 429:
                retry_after = float(response.headers.get("Retry-After", 60))
                raise RateLimitError("Rate limited", retry_after=retry_after)
            return response.json()

        # With custom retry condition (skip quota exhaustion)
        def should_retry(exc):
            if hasattr(exc, 'is_quota_exhausted'):
                return not exc.is_quota_exhausted
            return True

        @create_retry_decorator_with_retry_after(
            max_attempts=5,
            retry_condition=should_retry,
        )
        async def call_api_with_quota_check():
            ...
    """
    if exception_types is None:
        exception_types = RETRIABLE_EXCEPTIONS

    def custom_retry_condition(exception: Exception) -> bool:
        """Combined retry condition: exception type + HTTP status + custom condition."""
        # First check exception type
        if not isinstance(exception, exception_types):
            return False

        # Check HTTP status if applicable
        if not should_retry_http_error(exception):
            return False

        # Apply custom retry condition if provided
        if retry_condition is not None:
            return retry_condition(exception)

        return True

    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=WaitRetryAfter(
            fallback_initial=fallback_initial,
            fallback_max=fallback_max,
            max_retry_after=max_retry_after,
            jitter=jitter,
        ),
        retry=custom_retry_condition,
        before_sleep=log_retry_attempt,
        after=after_log(logger, logging.DEBUG),
        reraise=True,
    )


# =============================================================================
# Logging Callbacks
# =============================================================================

def log_retry_attempt(retry_state: RetryCallState) -> None:
    """
    Callback to log retry attempts with structured information.

    This function is called before each sleep between retry attempts,
    providing visibility into the retry process for monitoring and debugging.

    Args:
        retry_state: The current retry state from tenacity, containing
            information about the attempt number, outcome, and next action.
    """
    exception = retry_state.outcome.exception() if retry_state.outcome else None
    wait_time = retry_state.next_action.sleep if retry_state.next_action else 0
    func_name = retry_state.fn.__name__ if retry_state.fn else "unknown"

    # Log with structured extra data for log aggregation systems
    logger.warning(
        "Retry attempt %d for '%s': %s. Waiting %.2f seconds before next attempt.",
        retry_state.attempt_number,
        func_name,
        str(exception) if exception else "unknown error",
        wait_time,
        extra={
            "retry_attempt": retry_state.attempt_number,
            "function_name": func_name,
            "exception_type": type(exception).__name__ if exception else None,
            "exception_message": str(exception) if exception else None,
            "wait_seconds": wait_time,
        }
    )


# =============================================================================
# Retry Decorator Factory
# =============================================================================

def create_retry_decorator(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 60.0,
    jitter: float = 1.0,
    exception_types: Optional[Tuple[Type[Exception], ...]] = None,
):
    """
    Create a configurable retry decorator with exponential backoff and jitter.

    This factory function creates a tenacity retry decorator with sensible
    defaults for HTTP operations. The decorator uses exponential backoff
    with jitter to prevent thundering herd issues.

    Retry Schedule Example (with default settings):
        - Attempt 1: Immediate
        - Attempt 2: ~1.0s wait (with ±1.0s jitter)
        - Attempt 3: ~2.0s wait (with ±1.0s jitter)

    Args:
        max_attempts: Maximum number of retry attempts including the initial
            attempt. Default is 3 (1 initial + 2 retries).
        min_wait: Minimum wait time in seconds before first retry.
            Default is 1.0 seconds.
        max_wait: Maximum wait time in seconds between retries.
            Default is 60.0 seconds.
        jitter: Maximum random jitter to add to wait time in seconds.
            Helps prevent thundering herd. Default is 1.0 seconds.
        exception_types: Tuple of exception types to retry on.
            If None, uses RETRIABLE_EXCEPTIONS.

    Returns:
        A tenacity retry decorator configured with the specified parameters.

    Example:
        @create_retry_decorator(max_attempts=5, min_wait=0.5)
        async def fetch_data(url: str) -> dict:
            async with httpx.AsyncClient() as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
    """
    if exception_types is None:
        exception_types = RETRIABLE_EXCEPTIONS

    def custom_retry_condition(exception: Exception) -> bool:
        """Custom retry condition combining exception type and HTTP status checks."""
        if not isinstance(exception, exception_types):
            return False
        return should_retry_http_error(exception)

    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential_jitter(
            initial=min_wait,
            max=max_wait,
            jitter=jitter,
        ),
        retry=custom_retry_condition,
        before_sleep=log_retry_attempt,
        after=after_log(logger, logging.DEBUG),
        reraise=True,  # Re-raise the last exception after all retries are exhausted
    )


# =============================================================================
# Pre-configured Retry Decorators
# =============================================================================

# Default retry decorator for general use
# 3 attempts with 1-30 second exponential backoff
default_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=1.0,
    max_wait=30.0,
    jitter=1.0,
)

# API retry decorator for external API calls
# 5 attempts with longer backoff for rate-limited services
api_retry = create_retry_decorator(
    max_attempts=5,
    min_wait=0.5,
    max_wait=60.0,
    jitter=2.0,
)

# Quick retry decorator for fast operations
# 2 attempts with minimal delay for low-latency scenarios
quick_retry = create_retry_decorator(
    max_attempts=2,
    min_wait=0.1,
    max_wait=1.0,
    jitter=0.1,
)


# =============================================================================
# Retryable HTTP Client
# =============================================================================

class RetryableHTTPClient:
    """
    Async HTTP client with built-in retry capabilities.

    This client wraps httpx.AsyncClient and applies the api_retry decorator
    to all HTTP methods, providing automatic retry with exponential backoff
    for transient failures.

    Features:
        - Automatic retry on transient failures
        - Proper async context manager support
        - Configurable timeout and base URL
        - Structured logging for all requests

    Usage:
        async with RetryableHTTPClient(base_url="https://api.example.com") as client:
            response = await client.get("/users/123")
            data = response.json()

    Attributes:
        base_url: Base URL for all requests.
        timeout: Request timeout in seconds.
        client: The underlying httpx.AsyncClient instance.
    """

    def __init__(
        self,
        base_url: str = "",
        timeout: float = 30.0,
        connect_timeout: float = 10.0,
    ):
        """
        Initialize the retryable HTTP client.

        Args:
            base_url: Base URL to prepend to all relative URLs.
            timeout: Total request timeout in seconds. Default is 30.0.
            connect_timeout: Connection timeout in seconds. Default is 10.0.
        """
        self.base_url = base_url
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
        self._timeout_config = httpx.Timeout(
            timeout=timeout,
            connect=connect_timeout,
        )

    @property
    def client(self) -> httpx.AsyncClient:
        """Lazy initialization of the HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self._timeout_config,
            )
        return self._client

    @api_retry
    async def get(self, url: str, **kwargs) -> httpx.Response:
        """
        Perform GET request with automatic retry.

        Args:
            url: The URL to request (relative or absolute).
            **kwargs: Additional arguments passed to httpx.AsyncClient.get().

        Returns:
            The HTTP response object.

        Raises:
            httpx.HTTPStatusError: If the response has an error status code
                after all retry attempts are exhausted.
        """
        logger.debug("Initiating GET request: %s", url)
        try:
            response = await self.client.get(url, **kwargs)
            response.raise_for_status()
            logger.debug(
                "GET request successful: %s -> %d",
                url,
                response.status_code,
            )
            return response
        except Exception as e:
            logger.error("GET request failed: %s -> %s", url, str(e))
            raise

    @api_retry
    async def post(self, url: str, **kwargs) -> httpx.Response:
        """
        Perform POST request with automatic retry.

        Args:
            url: The URL to request (relative or absolute).
            **kwargs: Additional arguments passed to httpx.AsyncClient.post().

        Returns:
            The HTTP response object.

        Raises:
            httpx.HTTPStatusError: If the response has an error status code
                after all retry attempts are exhausted.
        """
        logger.debug("Initiating POST request: %s", url)
        try:
            response = await self.client.post(url, **kwargs)
            response.raise_for_status()
            logger.debug(
                "POST request successful: %s -> %d",
                url,
                response.status_code,
            )
            return response
        except Exception as e:
            logger.error("POST request failed: %s -> %s", url, str(e))
            raise

    @api_retry
    async def put(self, url: str, **kwargs) -> httpx.Response:
        """
        Perform PUT request with automatic retry.

        Args:
            url: The URL to request (relative or absolute).
            **kwargs: Additional arguments passed to httpx.AsyncClient.put().

        Returns:
            The HTTP response object.
        """
        logger.debug("Initiating PUT request: %s", url)
        try:
            response = await self.client.put(url, **kwargs)
            response.raise_for_status()
            logger.debug(
                "PUT request successful: %s -> %d",
                url,
                response.status_code,
            )
            return response
        except Exception as e:
            logger.error("PUT request failed: %s -> %s", url, str(e))
            raise

    @api_retry
    async def delete(self, url: str, **kwargs) -> httpx.Response:
        """
        Perform DELETE request with automatic retry.

        Args:
            url: The URL to request (relative or absolute).
            **kwargs: Additional arguments passed to httpx.AsyncClient.delete().

        Returns:
            The HTTP response object.
        """
        logger.debug("Initiating DELETE request: %s", url)
        try:
            response = await self.client.delete(url, **kwargs)
            response.raise_for_status()
            logger.debug(
                "DELETE request successful: %s -> %d",
                url,
                response.status_code,
            )
            return response
        except Exception as e:
            logger.error("DELETE request failed: %s -> %s", url, str(e))
            raise

    async def close(self) -> None:
        """
        Close the HTTP client and release resources.

        This method should be called when the client is no longer needed,
        or use the async context manager which handles this automatically.
        """
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            logger.debug("HTTP client closed")

    async def __aenter__(self) -> "RetryableHTTPClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit with automatic cleanup."""
        await self.close()


# =============================================================================
# Utility Functions
# =============================================================================

async def retry_async_call(
    func: Callable,
    *args,
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    jitter: float = 1.0,
    **kwargs
) -> Any:
    """
    Execute an async function with retry logic.

    This utility function wraps any async callable with retry logic,
    useful when you can't decorate the function directly.

    Args:
        func: The async function to execute with retry.
        *args: Positional arguments to pass to the function.
        max_attempts: Maximum number of retry attempts.
        min_wait: Minimum wait time between retries in seconds.
        max_wait: Maximum wait time between retries in seconds.
        jitter: Maximum jitter to add to wait time in seconds.
        **kwargs: Keyword arguments to pass to the function.

    Returns:
        The return value of the function.

    Raises:
        The last exception raised by the function after all retries.

    Example:
        result = await retry_async_call(
            fetch_data,
            "https://api.example.com/data",
            max_attempts=5,
            headers={"Authorization": "Bearer token"},
        )
    """
    retry_decorator = create_retry_decorator(
        max_attempts=max_attempts,
        min_wait=min_wait,
        max_wait=max_wait,
        jitter=jitter,
    )

    @retry_decorator
    async def _wrapped_func():
        return await func(*args, **kwargs)

    return await _wrapped_func()


def with_retry(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    jitter: float = 1.0,
    exceptions: Optional[Tuple[Type[Exception], ...]] = None,
):
    """
    Decorator factory for adding retry logic to synchronous functions.

    This is a convenience wrapper around create_retry_decorator for
    synchronous functions that need retry capabilities.

    Args:
        max_attempts: Maximum number of retry attempts.
        min_wait: Minimum wait time between retries in seconds.
        max_wait: Maximum wait time between retries in seconds.
        jitter: Maximum jitter to add to wait time in seconds.
        exceptions: Tuple of exception types to retry on.

    Returns:
        A decorator that adds retry logic to the decorated function.

    Example:
        @with_retry(max_attempts=5, min_wait=0.5)
        def call_external_service(payload: dict) -> dict:
            response = requests.post(API_URL, json=payload)
            response.raise_for_status()
            return response.json()
    """
    return create_retry_decorator(
        max_attempts=max_attempts,
        min_wait=min_wait,
        max_wait=max_wait,
        jitter=jitter,
        exception_types=exceptions,
    )


# =============================================================================
# Circuit Breaker Integration
# =============================================================================

# Import circuit breaker utilities for convenience
# Users can import from either module:
#   from qm_app.utils.retry import jira_breaker, async_circuit_breaker
#   from qm_app.utils.circuit_breaker import jira_breaker, async_circuit_breaker

from qm_app.utils.circuit_breaker import (
    # Factory
    create_circuit_breaker,
    # Decorators
    async_circuit_breaker,
    sync_circuit_breaker,
    with_resilience,
    # Pre-configured breakers
    jira_breaker,
    openai_breaker,
    external_api_breaker,
    image_service_breaker,
    # Status utilities
    get_breaker_status,
    get_all_breaker_statuses,
    get_unhealthy_breakers,
    reset_breaker,
    reset_all_breakers,
    # Registry
    register_circuit_breaker,
    get_registered_breakers,
    # Health check
    circuit_breaker_health_check,
    # Error
    CircuitBreakerOpenError,
    # States
    STATE_CLOSED,
    STATE_OPEN,
    STATE_HALF_OPEN,
)


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Retry decorators
    "default_retry",
    "api_retry",
    "quick_retry",
    "create_retry_decorator",
    "create_retry_decorator_with_retry_after",
    "with_retry",
    # Wait strategies
    "WaitRetryAfter",
    # Retry utilities
    "retry_async_call",
    "RetryableHTTPClient",
    # Exception classification
    "should_retry_http_error",
    "should_retry_exception",
    "NON_RETRIABLE_STATUS_CODES",
    "RETRIABLE_STATUS_CODES",
    "RETRIABLE_EXCEPTIONS",
    # Circuit breaker factory
    "create_circuit_breaker",
    # Circuit breaker decorators
    "async_circuit_breaker",
    "sync_circuit_breaker",
    "with_resilience",
    # Pre-configured circuit breakers
    "jira_breaker",
    "openai_breaker",
    "external_api_breaker",
    "image_service_breaker",
    # Circuit breaker status
    "get_breaker_status",
    "get_all_breaker_statuses",
    "get_unhealthy_breakers",
    "reset_breaker",
    "reset_all_breakers",
    # Circuit breaker registry
    "register_circuit_breaker",
    "get_registered_breakers",
    # Circuit breaker health
    "circuit_breaker_health_check",
    # Circuit breaker error
    "CircuitBreakerOpenError",
    # Circuit breaker states
    "STATE_CLOSED",
    "STATE_OPEN",
    "STATE_HALF_OPEN",
]
