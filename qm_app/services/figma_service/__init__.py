"""
Figma Service Package

Provides integration with Figma API for fetching design files and exporting images.
Images are converted to base64 data URIs for LLM vision model processing.

Features (Rate Limit Optimization):
- Adaptive batching: Dynamically adjusts batch size based on API response
- Proactive throttling: Inter-batch delays to prevent 429 errors
- Cache-first strategy: Redis + MinIO caching to avoid redundant API calls
- Lazy fetching: On-demand image fetching for large files

Usage:
    from qm_app.services.figma_service import (
        FigmaService,
        parse_figma_url,
        is_valid_figma_url,
    )

    # Parse Figma URL
    parsed = parse_figma_url("https://figma.com/file/abc123/Design")

    # Fetch complete design with images (lazy mode by default)
    service = FigmaService()
    result = await service.fetch_design_complete(
        "https://figma.com/file/abc123/Design",
    )

    # Lazy fetch: Get specific image on demand
    image = await result.get_node_image("1-234")

    # Or get all images at once
    all_images = await result.get_all_images()

    # Access images with base64 data URIs
    for image in result.images:
        print(image.base64_data_uri)

Design Reference:
    - qm_app/services/figma_service/docs/FIGMA_SERVICE_TDD_DESIGN.md
    - qm_app/services/figma_service/docs/FIGMA_RATE_LIMIT_OPTIMIZATION_TDD_PLAN.md
"""

from qm_app.services.figma_service.url_parser import (
    parse_figma_url,
    is_valid_figma_url,
)
from qm_app.services.figma_service.exceptions import (
    FigmaServiceError,
    FigmaAuthError,
    FigmaNotFoundError,
    FigmaRateLimitError,
    FigmaInvalidUrlError,
)
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaNode,
    FigmaImage,
    FigmaDesignResult,
    ParsedFigmaUrl,
)
from qm_app.services.figma_service.models.figma_config_models import (
    FigmaConfig,
    FigmaRateLimitConfig,
    FigmaRetryConfig,
    FigmaCircuitBreakerConfig,
    # Rate Limit Optimization configs
    FigmaAdaptiveBatchingConfig,
    FigmaThrottlingConfig,
    FigmaImageCacheConfig,
    FigmaLazyFetchingConfig,
)
from qm_app.services.figma_service.rate_limiter import TokenBucketRateLimiter
from qm_app.services.figma_service.figma_base_service import FigmaBaseService
from qm_app.services.figma_service.figma_service import FigmaService
from qm_app.services.figma_service.adaptive_batch_controller import AdaptiveBatchController
from qm_app.services.figma_service.figma_image_cache import (
    FigmaImageCache,
    FigmaCacheKey,
    ExportContext,
)

__all__ = [
    # Main service
    "FigmaService",
    "FigmaBaseService",
    # URL parsing
    "parse_figma_url",
    "is_valid_figma_url",
    # Models
    "FigmaNode",
    "FigmaImage",
    "FigmaDesignResult",
    "ParsedFigmaUrl",
    # Config
    "FigmaConfig",
    "FigmaRateLimitConfig",
    "FigmaRetryConfig",
    "FigmaCircuitBreakerConfig",
    # Rate Limit Optimization configs
    "FigmaAdaptiveBatchingConfig",
    "FigmaThrottlingConfig",
    "FigmaImageCacheConfig",
    "FigmaLazyFetchingConfig",
    # Rate Limit Optimization components
    "AdaptiveBatchController",
    "FigmaImageCache",
    "FigmaCacheKey",
    "ExportContext",
    # Rate limiter
    "TokenBucketRateLimiter",
    # Exceptions
    "FigmaServiceError",
    "FigmaAuthError",
    "FigmaNotFoundError",
    "FigmaRateLimitError",
    "FigmaInvalidUrlError",
]
