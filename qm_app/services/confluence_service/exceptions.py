"""
Confluence Service Exceptions

Custom exceptions for Confluence service operations.
"""


# ============================================================================
# Custom Exceptions
# ============================================================================

class ConfluenceContentError(Exception):
    """Base exception for content service errors."""
    pass


class ImageProcessingError(ConfluenceContentError):
    """Error during image processing."""
    pass


class ContentAnalysisError(ConfluenceContentError):
    """Error during content analysis."""
    pass
