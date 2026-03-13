"""
Tavily Service - Exception Re-exports and Custom Validation

Re-exports the official tavily-python SDK exceptions for consistent error handling,
plus adds our own validation exception for input validation.

SDK Exceptions (from tavily.errors):
- MissingAPIKeyError: No API key provided
- InvalidAPIKeyError: API key is invalid (401)
- UsageLimitExceededError: Rate limit or quota exceeded (429/432/433)
- BadRequestError: Invalid request parameters (400)
- ForbiddenError: Access forbidden (403)
- TimeoutError: Request timed out
"""

# Re-export SDK exceptions for consistent error handling
try:
    from tavily.errors import (
        BadRequestError,
        ForbiddenError,
        InvalidAPIKeyError,
        MissingAPIKeyError,
        UsageLimitExceededError,
    )
    from tavily.errors import TimeoutError as TavilyTimeoutError
except ImportError:
    # Fallback if tavily-python is not installed
    class MissingAPIKeyError(Exception):
        """No API key provided."""

        pass

    class InvalidAPIKeyError(Exception):
        """API key is invalid."""

        pass

    class UsageLimitExceededError(Exception):
        """Rate limit or quota exceeded."""

        pass

    class BadRequestError(Exception):
        """Invalid request parameters."""

        pass

    class ForbiddenError(Exception):
        """Access forbidden."""

        pass

    class TavilyTimeoutError(Exception):
        """Request timed out."""

        pass


class TavilyServiceError(Exception):
    """Base exception for our service-level errors."""

    def __init__(self, message: str, request_id: str | None = None):
        self.message = message
        self.request_id = request_id
        super().__init__(message)


class TavilyValidationError(TavilyServiceError):
    """Input validation error (before API call)."""

    pass


class TavilyCircuitBreakerError(TavilyServiceError):
    """Circuit breaker is open, failing fast."""

    pass


# Aliases for backward compatibility and cleaner imports
TavilyAuthError = InvalidAPIKeyError
TavilyRateLimitError = UsageLimitExceededError
TavilyBadRequestError = BadRequestError

__all__ = [
    # SDK exceptions
    "MissingAPIKeyError",
    "InvalidAPIKeyError",
    "UsageLimitExceededError",
    "BadRequestError",
    "ForbiddenError",
    "TavilyTimeoutError",
    # Custom exceptions
    "TavilyServiceError",
    "TavilyValidationError",
    "TavilyCircuitBreakerError",
    # Aliases
    "TavilyAuthError",
    "TavilyRateLimitError",
    "TavilyBadRequestError",
]
