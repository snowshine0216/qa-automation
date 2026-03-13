"""
Confluence Service Package

Provides a robust, production-ready interface for interacting with Atlassian Confluence Cloud/Server.
Implements singleton pattern with token authentication, connection reuse, and comprehensive page management capabilities.

Design Reference:
    - GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md
    - CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md
"""

from qm_app.services.confluence_service.confluence_base_service import ConfluenceBaseService
from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.confluence_service.confluence_search_service import ConfluenceSearchService
from qm_app.services.confluence_service.confluence_cache_service import ConfluenceCacheService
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
# NOTE: ExtractedImage is now in storage service - import from there
from qm_app.services.storage.models import ExtractedImage
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedUrl,
    ExtractedTable,
    ExtractedPageContent,
    ContentExtractionRequest,
    ContentExtractionOptions,
)
from qm_app.services.confluence_service.exceptions import (
    ConfluenceContentError,
    ImageProcessingError,
    ContentAnalysisError,
)

__all__ = [
    # Service classes
    'ConfluenceBaseService',
    'ConfluenceService',
    'ConfluenceSearchService',
    'ConfluenceCacheService',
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
    # Exceptions
    'ConfluenceContentError',
    'ImageProcessingError',
    'ContentAnalysisError',
]
