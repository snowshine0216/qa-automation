"""
Confluence Base Service

Singleton base service implementing connection management, authentication, and retry logic.
"""

import asyncio
import time
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from asgiref.sync import sync_to_async
from django.conf import settings
from atlassian import Confluence

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.utils.logger import app_logger as logger
# NOTE: ExtractedImage is now in storage service
from qm_app.services.storage.models import ExtractedImage
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionRequest,
    ContentExtractionOptions,
)

if TYPE_CHECKING:
    from qm_app.services.confluence_service.models.confluence_page_model import ConfluencePage


class ConfluenceBaseService:
    """
    Singleton Confluence API service for interacting with Confluence Cloud/Server.
    Uses token authentication and implements connection reuse for better performance.
    """

    _instances = {}
    _locks = {}
    _initialized_flags = {}

    def __new__(cls):
        """Implement singleton pattern to ensure single instance per class."""
        if cls not in cls._instances:
            cls._instances[cls] = super().__new__(cls)
            cls._locks[cls] = asyncio.Lock()
            cls._initialized_flags[cls] = False
        return cls._instances[cls]

    def __init__(self):
        """Initialize Confluence API client with token authentication."""
        if self._initialized_flags.get(self.__class__, False):
            return

        try:
            # Validate configuration
            self._validate_configuration()

            # Initialize Confluence client
            self._confluence = Confluence(
                url=settings.CONFLUENCE_SERVER,
                username=settings.CONFLUENCE_EMAIL,
                password=settings.CONFLUENCE_API_TOKEN,
                cloud=True  # Set to True for Confluence Cloud
            )

            logger.info(f"Successfully connected to Confluence server: {settings.CONFLUENCE_SERVER}")

            # Mark as initialized
            self._initialized_flags[self.__class__] = True
            self._created_at = time.time()
            self._operation_count = 0

        except Exception as e:
            logger.error(f"Failed to initialize Confluence client: {str(e)}")
            raise

    def _validate_configuration(self):
        """Validate required Confluence configuration settings."""
        if not hasattr(settings, 'CONFLUENCE_SERVER') or not settings.CONFLUENCE_SERVER:
            raise ValueError("CONFLUENCE_SERVER is not set in Django settings")

        if not settings.CONFLUENCE_SERVER.startswith(('http://', 'https://')):
            raise ValueError("CONFLUENCE_SERVER must start with http:// or https://")

        if not hasattr(settings, 'CONFLUENCE_API_TOKEN') or not settings.CONFLUENCE_API_TOKEN:
            raise ValueError("CONFLUENCE_API_TOKEN is not set (derived from JIRA_API_TOKEN)")

        if not hasattr(settings, 'CONFLUENCE_EMAIL') or not settings.CONFLUENCE_EMAIL:
            raise ValueError("CONFLUENCE_EMAIL is not set (derived from JIRA_EMAIL)")

    def get_confluence_client(self) -> Confluence:
        """
        Get the underlying Confluence client.

        Returns:
            Confluence: The Confluence API client instance
        """
        return self._confluence

    def close(self) -> None:
        """
        Close the Confluence connection and log usage statistics.
        Resets singleton state for this specific class.
        """
        try:
            if hasattr(self, '_confluence') and self._confluence:
                # Log usage statistics before closing
                if hasattr(self, '_created_at') and hasattr(self, '_operation_count'):
                    duration = time.time() - self._created_at
                    logger.info(
                        f"Confluence connection usage: {self._operation_count} operations "
                        f"over {duration:.2f} seconds"
                    )

                # Note: atlassian-python-api Confluence doesn't have a close() method
                # Connection cleanup is handled automatically
                logger.info("Confluence connection closed successfully")

                # Reset singleton state for this specific class
                self._initialized_flags[self.__class__] = False
                if self.__class__ in self._instances:
                    del self._instances[self.__class__]
                if self.__class__ in self._locks:
                    del self._locks[self.__class__]

        except Exception as e:
            logger.error(f"Error closing Confluence connection: {str(e)}")

    def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get usage statistics for monitoring purposes.

        Returns:
            Dictionary with:
            - operations_count: Total operations performed
            - duration_seconds: Time since initialization
            - operations_per_second: Average operation rate
            - is_initialized: Initialization status
        """
        if not hasattr(self, '_created_at') or not hasattr(self, '_operation_count'):
            return {'error': 'Statistics not available'}

        duration = time.time() - self._created_at
        return {
            'operations_count': self._operation_count,
            'duration_seconds': duration,
            'operations_per_second': self._operation_count / duration if duration > 0 else 0,
            'is_initialized': self._initialized_flags.get(self.__class__, False)
        }

    # ==========================================================================
    # Image Extraction Operations
    # ==========================================================================

    async def extract_images_from_page_async(
        self,
        page_id: str,
        start: int = 0,
        limit: int = 100,
    ) -> List[ExtractedImage]:
        """
        Extract all image attachments from a Confluence page.

        Uses the Confluence attachments API to get image attachments directly,
        which is more reliable than parsing HTML content.

        Supports all image types: png, jpeg, gif, webp, svg, bmp, tiff, etc.

        Args:
            page_id: The page ID
            start: Starting index for pagination (default: 0)
            limit: Maximum number of attachments to fetch (default: 100)

        Returns:
            List of ExtractedImage objects with full download URLs and metadata
        """
        try:
            self._operation_count += 1

            # Get base URL from Confluence client
            base_url = self._confluence.url.rstrip("/") if hasattr(self._confluence, 'url') else ""

            # Get all attachments from Confluence API (no media_type filter)
            def _get_attachments():
                return self._confluence.get_attachments_from_content(
                    page_id=page_id,
                    start=start,
                    limit=limit,
                )

            attachments_data = await sync_to_async(_get_attachments, thread_sensitive=False)()

            if not attachments_data:
                return []

            results = attachments_data.get("results", [])
            if not results:
                return []

            images: List[ExtractedImage] = []
            for att in results:
                # Extract metadata from attachment
                metadata = att.get("metadata", {})
                media_type = metadata.get("mediaType", "")

                # Filter for image media types only
                if not media_type.startswith("image/"):
                    continue

                # Get download link from attachment
                download_rel = att.get("_links", {}).get("download")
                if not download_rel:
                    continue

                # Build FULL download URL with base_url
                full_url = base_url + download_rel

                # Create ExtractedImage object
                image = ExtractedImage(
                    source_url=full_url,
                    filename=att.get("title"),
                    alt_text=att.get("title"),  # Use title as alt text
                    content_type=media_type,
                )
                images.append(image)

            logger.info(f"Extracted {len(images)} image attachments from page {page_id}")
            return images

        except Exception as e:
            logger.error(f"Error extracting images from page {page_id}: {str(e)}")
            return []

    async def enrich_page_with_extraction(
        self,
        page: "ConfluencePage",
        extraction_options: Optional[ContentExtractionOptions],
        use_cache: bool,
    ) -> "ConfluencePage":
        """
        Enrich a ConfluencePage with extracted content.

        Pure function wrapper: Calls extract_content_async and attaches result.
        Passes the page directly to avoid redundant API calls.

        Args:
            page: The ConfluencePage to enrich
            extraction_options: Custom extraction options (or None for defaults)
            use_cache: Whether to use cache for extraction

        Returns:
            New ConfluencePage with extracted_content populated

        Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 5.1
        """
        try:
            # Build extraction request
            if extraction_options:
                request = extraction_options.to_extraction_request(page.id)
            else:
                request = ContentExtractionRequest(
                    page_id=page.id,
                    use_cache=use_cache,
                )

            # Call extract_content_async with the page directly (avoids redundant API call)
            # Note: extract_content_async is expected to be implemented in subclass
            extracted_content = await self.extract_content_async(request, page=page)

            if extracted_content:
                # Return new page with extracted content attached (immutable)
                return page.with_extracted_content(extracted_content)
            else:
                logger.warning(f"Content extraction returned None for page {page.id}")
                return page

        except Exception as e:
            logger.error(f"Error during content extraction for page {page.id}: {e}")
            # Return original page on extraction failure (graceful degradation)
            return page
