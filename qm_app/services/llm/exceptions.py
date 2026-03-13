"""
Custom exceptions for OpenRouter and Vision API services.
"""


class OpenRouterError(Exception):
    """Base exception for OpenRouter errors"""
    pass


class OpenRouterAPIError(OpenRouterError):
    """API-level errors (4xx, 5xx)"""
    pass


class OpenRouterRateLimitError(OpenRouterAPIError):
    """Rate limit exceeded (429)"""
    pass


class OpenRouterProviderError(OpenRouterAPIError):
    """Provider-level errors returned in response (e.g., invalid_request_error)"""
    pass


class OpenRouterTimeoutError(OpenRouterError):
    """Request timeout"""
    pass


class VisionAPIError(Exception):
    """Vision API errors"""
    pass
