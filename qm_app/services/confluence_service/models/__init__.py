"""
Confluence Service Data Models
"""

from qm_app.services.confluence_service.models.confluence_page_model import (
    ConfluencePage,
    ConfluencePageMeta,
    ConfluenceSearchResult,
    ConfluenceBatchResult,
)
from qm_app.services.confluence_service.models.confluence_content_models import (
    ImageAnalysis,
    ContentAnalysis,
    EnrichedConfluenceContent,
    ContentAnalysisOutput,
)
# New extraction models
# NOTE: ExtractedImage is now in storage service - import from there
from qm_app.services.storage.models import ExtractedImage
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedUrl,
    ExtractedTable,
    ExtractedPageContent,
    ContentExtractionRequest,
    ContentExtractionOptions,
)
# Configuration models
from qm_app.services.confluence_service.models.confluence_config_models import (
    ConfluencePerformanceConfig,
    ConfluenceCacheConfig,
    ConfluenceExtractionConfig,
    ConfluenceRetryConfig,
)

__all__ = [
    # Page models
    'ConfluencePage',
    'ConfluencePageMeta',
    'ConfluenceSearchResult',
    'ConfluenceBatchResult',
    # Legacy content models (deprecated)
    'ImageAnalysis',
    'ContentAnalysis',
    'EnrichedConfluenceContent',
    'ContentAnalysisOutput',
    # New extraction models
    'ExtractedImage',
    'ExtractedUrl',
    'ExtractedTable',
    'ExtractedPageContent',
    'ContentExtractionRequest',
    'ContentExtractionOptions',
    # Configuration models
    'ConfluencePerformanceConfig',
    'ConfluenceCacheConfig',
    'ConfluenceExtractionConfig',
    'ConfluenceRetryConfig',
]
