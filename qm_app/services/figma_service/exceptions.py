"""
Figma Service - Custom Exceptions

Provides specific exception types for Figma API errors.
"""


class FigmaServiceError(Exception):
    """Base exception for Figma service errors."""

    pass


class FigmaAuthError(FigmaServiceError):
    """Authentication/authorization error (401/403)."""

    pass


class FigmaNotFoundError(FigmaServiceError):
    """Resource not found (404)."""

    pass


class FigmaRateLimitError(FigmaServiceError):
    """
    Rate limit exceeded (429).

    Supports tiered classification:
    - Temporary rate limit: retry_after <= quota_threshold (worth retrying)
    - Quota exhaustion: retry_after > quota_threshold (don't retry, fail fast)

    Attributes:
        retry_after: Seconds to wait before retry (from Retry-After header).
        quota_threshold: Threshold in seconds above which rate limit is
            considered quota exhaustion. Default: 300s (5 minutes).
    """

    # Default threshold: retry_after > 5 minutes = quota exhaustion
    DEFAULT_QUOTA_THRESHOLD: float = 300.0

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: float | None = None,
        quota_threshold: float | None = None,
    ):
        super().__init__(message)
        self.retry_after = retry_after
        self.quota_threshold = quota_threshold or self.DEFAULT_QUOTA_THRESHOLD

    @property
    def is_quota_exhausted(self) -> bool:
        """
        Determine if this is a quota exhaustion (not worth retrying).

        Returns True if retry_after exceeds the quota threshold, indicating
        this is a daily/monthly quota limit rather than a temporary rate limit.

        Returns:
            True if quota exhausted (don't retry), False if temporary (retry).
        """
        if self.retry_after is None:
            return False
        return self.retry_after > self.quota_threshold

    @property
    def is_temporary(self) -> bool:
        """
        Determine if this is a temporary rate limit (worth retrying).

        Returns:
            True if temporary rate limit (retry), False if quota exhausted.
        """
        return not self.is_quota_exhausted

    def __str__(self) -> str:
        base_msg = super().__str__()
        if self.retry_after is not None:
            status = "quota exhausted" if self.is_quota_exhausted else "temporary"
            return f"{base_msg} (retry_after={self.retry_after}s, {status})"
        return base_msg


class FigmaQuotaExhaustedError(FigmaServiceError):
    """
    Figma API quota exhausted (429 with very large Retry-After).

    This exception is raised when Figma returns a rate limit error with a
    Retry-After value that exceeds the quota threshold, indicating a
    daily/monthly quota has been exhausted rather than a temporary rate limit.

    This exception should NOT be retried - the client should fail fast and
    notify the user/operator about the quota exhaustion.

    Attributes:
        retry_after: Seconds until quota resets (from Retry-After header).
        retry_after_hours: Human-readable hours until quota resets.
    """

    def __init__(
        self,
        message: str = "Figma API quota exhausted",
        retry_after: float | None = None,
    ):
        super().__init__(message)
        self.retry_after = retry_after

    @property
    def retry_after_hours(self) -> float | None:
        """Return retry_after in hours for human readability."""
        if self.retry_after is None:
            return None
        return round(self.retry_after / 3600, 2)

    def __str__(self) -> str:
        base_msg = super().__str__()
        if self.retry_after is not None:
            hours = self.retry_after_hours
            return f"{base_msg} (retry in {self.retry_after}s / ~{hours}h)"
        return base_msg


class FigmaInvalidUrlError(FigmaServiceError):
    """Invalid Figma URL or file key."""

    pass
