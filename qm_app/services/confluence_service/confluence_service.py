"""
Confluence Service

Main service for Confluence page and content operations.

Design Reference:
    - GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md
    - CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md
"""

import asyncio
from datetime import datetime, timezone
from asgiref.sync import sync_to_async
from typing import Optional, List, Dict

from atlassian.typehints import T_resp_json
from django.conf import settings
from qm_app.services.confluence_service.confluence_base_service import ConfluenceBaseService
from qm_app.services.confluence_service.models.confluence_page_model import (
    ConfluencePage,
)
from qm_app.services.confluence_service.utils.url_parser import (
    extract_page_id_from_url,
    validate_confluence_url,
)

# NOTE: ExtractedImage is now in storage service
from qm_app.services.storage.models import ExtractedImage
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionRequest,
    ContentExtractionOptions,
    ExtractedPageContent,
    ExtractedUrl,
    ExtractedTable,
)
from qm_app.services.confluence_service.content_extraction import (
    html_to_plain_text,
    extract_urls_from_html,
    extract_tables_from_html,
)
from qm_app.services.confluence_service.confluence_cache_service import ConfluenceCacheService
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig
from qm_app.utils.logger import app_logger as logger

DEFAULT_EXPAND_STR = 'body.storage'


class ConfluenceService(ConfluenceBaseService):
    """
    High-level service for Confluence page and content operations.
    Extends ConfluenceBaseService for singleton pattern and connection management.
    """

    def __init__(self):
        """Initialize Confluence service with cache support and image storage."""
        super().__init__()
        self.cache_service = ConfluenceCacheService()
        self._operation_count = 0
        # Initialize image storage service with default config
        self._image_storage_service = None  # Lazy initialization

    @property
    def image_storage_service(self) -> ImageStorageService:
        """Lazy-load image storage service."""
        if self._image_storage_service is None:
            config = ImageStorageConfig(
                enabled=True,
                bucket_name='confluence-tmp-images',
                object_key_prefix='confluence-images',
                ttl_minutes=30,
                presigned_url_expiry_hours=0.5,
                max_concurrent_downloads=5,
                max_image_size_bytes=5 * 1024 * 1024,
            )
            self._image_storage_service = ImageStorageService(config)
        return self._image_storage_service

    def _get_confluence_credentials(self) -> Dict[str, str]:
        """Get Confluence credentials for authenticated image downloads."""
        return {
            'username': settings.CONFLUENCE_EMAIL,
            'password': settings.CONFLUENCE_API_TOKEN,
        }

    # Page Operations

    async def get_page_by_id_async(
        self,
        page_id: str,
        expand: Optional[List[str]] = None,
        use_cache: bool = True,
        extract_content: bool = True,
        extraction_options: Optional[ContentExtractionOptions] = None,
    ) -> Optional[ConfluencePage]:
        """
        Get a Confluence page by ID with optional expansion and content extraction.

        Args:
            page_id: The page ID to fetch
            expand: List of fields to expand (body.storage, version, etc.)
            use_cache: Whether to use cache (default: True)
            extract_content: If True, extract content using extract_content_async()
                             and attach to returned ConfluencePage (default: False)
            extraction_options: Optional ContentExtractionOptions to customize extraction.
                                If not provided, uses defaults from configuration.

        Returns:
            ConfluencePage object (with extracted_content if extract_content=True)
            or None if not found

        Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 4.1

        Example:
            # Basic usage (backward compatible)
            page = await service.get_page_by_id_async("123456")

            # With content extraction
            page = await service.get_page_by_id_async(
                "123456",
                extract_content=True
            )
            print(page.extracted_content.plain_text)
            print(len(page.extracted_content.images))

            # With custom extraction options
            page = await service.get_page_by_id_async(
                "123456",
                extract_content=True,
                extraction_options=ContentExtractionOptions(
                    extract_plain_text=True,
                    extract_images=False,  # Skip images
                )
            )

            # Convenience accessor
            print(page.plain_text)  # Same as page.extracted_content.plain_text
        """
        try:
            self._operation_count += 1

            # Try cache first
            if use_cache:
                cached_page = self.cache_service.get_page(page_id)
                if cached_page:
                    logger.debug(f"Cache hit for page {page_id}")
                    # If extraction requested, still need to extract (cache doesn't include extraction)
                    if not extract_content:
                        return cached_page
                    # Fall through to extraction with cached page
                    return await self.enrich_page_with_extraction(
                        page=cached_page,
                        extraction_options=extraction_options,
                        use_cache=use_cache,
                    )

            # Build expand parameter
            expand_str = ','.join(expand) if expand else DEFAULT_EXPAND_STR

            # Fetch from API (sync call wrapped in async)
            def _get_page():
                return self._confluence.get_page_by_id(
                    page_id=page_id,
                    expand=expand_str
                )

            page_data = await sync_to_async(_get_page, thread_sensitive=False)()

            if not page_data:
                return None

            # Convert to ConfluencePage model
            page = ConfluencePage.from_api_response(page_data)

            # Cache the result (without extraction)
            if use_cache:
                self.cache_service.set_page(page)

            # =================================================================
            # NEW: Optional Content Extraction
            # Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 5.1
            # =================================================================
            if extract_content:
                page = await self.enrich_page_with_extraction(
                    page=page,
                    extraction_options=extraction_options,
                    use_cache=use_cache,
                )

            return page

        except Exception as e:
            logger.error(f"Error fetching page {page_id}: {str(e)}")
            return None

    async def get_page_by_title_async(
        self,
        space_key: str,
        title: str,
        expand: Optional[List[str]] = None
    ) -> Optional[ConfluencePage]:
        """
        Get a Confluence page by space and title.

        Args:
            space_key: The space key (e.g., 'TEAM')
            title: The page title
            expand: List of fields to expand

        Returns:
            ConfluencePage object or None if not found
        """
        try:
            self._operation_count += 1

            # Build expand parameter
            expand_str = ','.join(expand) if expand else DEFAULT_EXPAND_STR

            # Fetch from API
            def _get_page():
                return self._confluence.get_page_by_title(
                    space=space_key,
                    title=title,
                    expand=expand_str
                )

            page_data = await sync_to_async(_get_page, thread_sensitive=False)()

            if not page_data:
                return None

            # Convert to ConfluencePage model
            page = ConfluencePage.from_api_response(page_data)

            # Cache the result
            self.cache_service.set_page(page)

            return page

        except Exception as e:
            logger.error(f"Error fetching page by title '{title}' in space '{space_key}': {str(e)}")
            return None

    async def get_page_by_url_async(
        self,
        url: str,
        expand: Optional[List[str]] = None
    ) -> Optional[ConfluencePage]:
        """
        Get a Confluence page by URL.

        Extracts the page ID from the URL and fetches the page content.
        Supports both modern Confluence URLs (/wiki/spaces/.../pages/...)
        and legacy URLs (/pages/viewpage.action?pageId=...).

        Args:
            url: Confluence page URL
            expand: List of fields to expand (body.storage, version, etc.)

        Returns:
            ConfluencePage object or None if URL is invalid or page not found

        Raises:
            ValueError: If URL is not a valid Confluence URL
        """
        # Validate URL
        if not validate_confluence_url(url):
            raise ValueError(f"Invalid Confluence URL: {url}")

        # Extract page ID
        page_id = extract_page_id_from_url(url)
        if not page_id:
            logger.warning(f"Could not extract page ID from URL: {url}")
            return None

        # Fetch page by ID
        return await self.get_page_by_id_async(page_id, expand=expand)

    async def create_page_async(
        self,
        space_key: str,
        title: str,
        body: str,
        parent_id: Optional[str] = None,
        representation: str = "storage"
    ) -> Optional[ConfluencePage]:
        """
        Create a new Confluence page.

        Args:
            space_key: The space key where page will be created
            title: The page title
            body: The page content (HTML or storage format)
            parent_id: Optional parent page ID
            representation: Content format ('storage' or 'view')

        Returns:
            Created ConfluencePage object or None on failure
        """
        try:
            self._operation_count += 1

            def _create_page():
                return self._confluence.create_page(
                    space=space_key,
                    title=title,
                    body=body,
                    parent_id=parent_id,
                    representation=representation
                )

            page_data = await sync_to_async(_create_page, thread_sensitive=False)()

            if not page_data:
                return None

            # Convert to ConfluencePage model
            page = ConfluencePage.from_api_response(page_data)

            # Cache the result
            self.cache_service.set_page(page)

            logger.info(f"Created page '{title}' (ID: {page.id}) in space '{space_key}'")
            return page

        except Exception as e:
            logger.error(f"Error creating page '{title}' in space '{space_key}': {str(e)}")
            return None

    async def update_page_async(
        self,
        page_id: str,
        title: Optional[str] = None,
        body: Optional[str] = None,
        version_number: Optional[int] = None,
        representation: str = "storage"
    ) -> Optional[ConfluencePage]:
        """
        Update an existing Confluence page.

        Args:
            page_id: The page ID to update
            title: Optional new title (uses current title if not provided)
            body: Optional new content
            version_number: Optional version number (library handles this automatically)
            representation: Content format ('storage' or 'view')

        Returns:
            Updated ConfluencePage object or None on failure
        """
        try:
            self._operation_count += 1

            # Fetch current page to get required fields (title, space, type)
            current_page = await self.get_page_by_id_async(
                page_id,
                expand=['version', 'space', 'type', 'body.storage', 'body.view']
            )
            if not current_page:
                logger.error(f"Could not fetch page {page_id} for update")
                return None

            # Use current title if not provided
            if title is None:
                if not current_page.title:
                    logger.error(f"Page {page_id} has no title and none provided")
                    return None
                title = current_page.title

            # Ensure we have a title (required by update_page)
            if not title:
                logger.error(f"Title is required for updating page {page_id}")
                return None

            def _update_page():
                return self._confluence.update_page(
                    page_id=page_id,
                    title=title,
                    body=body,
                    type='page',  # Explicitly set type
                    representation=representation
                )

            page_data = await sync_to_async(_update_page, thread_sensitive=False)()

            if not page_data:
                return None

            # Convert to ConfluencePage model
            page = ConfluencePage.from_api_response(page_data)

            # Invalidate cache and update
            self.cache_service.invalidate_page(page_id)
            self.cache_service.set_page(page)

            logger.info(f"Updated page {page_id} to version {page.version_number}")
            return page

        except Exception as e:
            logger.error(f"Error updating page {page_id}: {str(e)}")
            return None

    async def delete_page_async(self, page_id: str) -> T_resp_json | bool:
        """
        Delete a Confluence page.

        Args:
            page_id: The page ID to delete

        Returns:
            True if successful, False otherwise
        """
        try:
            self._operation_count += 1

            def _delete_page():
                return self._confluence.remove_page(page_id=page_id)

            result = await sync_to_async(_delete_page, thread_sensitive=False)()

            # Invalidate cache
            self.cache_service.invalidate_page(page_id)

            logger.info(f"Deleted page {page_id}")
            return result

        except Exception as e:
            logger.error(f"Error deleting page {page_id}: {str(e)}")
            return False

    # ==========================================================================
    # Content Extraction Operations
    # Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 5
    # ==========================================================================

    async def extract_content_async(
        self,
        request: ContentExtractionRequest,
        page: Optional[ConfluencePage] = None,
    ) -> Optional[ExtractedPageContent]:
        """
        Extract content from a Confluence page using pure extraction functions.

        This method orchestrates the extraction pipeline:
        1. Use provided page or fetch page HTML (body_storage) if not provided
        2. Apply pure extraction functions based on request options
        3. Return immutable ExtractedPageContent

        Args:
            request: ContentExtractionRequest with extraction options
            page: Optional ConfluencePage object. If provided, uses this directly
                  instead of fetching from API (avoids redundant API calls).

        Returns:
            ExtractedPageContent or None if page not found

        Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 5

        Example:
            # Standalone usage (will fetch page)
            request = ContentExtractionRequest(
                page_id="123456",
                extract_plain_text=True,
                extract_images=True,
            )
            result = await service.extract_content_async(request)

            # With pre-fetched page (avoids redundant API call)
            page = await service.get_page_by_id_async("123456", extract_content=False)
            result = await service.extract_content_async(request, page=page)
        """
        try:
            self._operation_count += 1

            # Use provided page or fetch if not provided
            if page is None:
                page = await self.get_page_by_id_async(
                    page_id=request.page_id,
                    expand=['body.storage', 'space'],
                    use_cache=request.use_cache,
                    extract_content=False,  # Avoid infinite recursion
                )

            if not page:
                logger.warning(f"Page not found for extraction: {request.page_id}")
                return None

            if not page.body_storage:
                logger.warning(f"Page {request.page_id} has no body_storage content")
                # Return empty extraction result
                return ExtractedPageContent(
                    plain_text="",
                    images=[],
                    urls=[],
                    tables=[],
                    extraction_timestamp=datetime.now(timezone.utc).isoformat(),
                )

            # Get base URL for resolving relative URLs
            base_url = self._confluence.url.rstrip("/") if hasattr(self._confluence, 'url') else ""

            # Apply pure extraction functions based on request options
            plain_text = ""
            images: List[ExtractedImage] = []
            urls: List[ExtractedUrl] = []
            tables: List[ExtractedTable] = []

            # Extract plain text
            if request.extract_plain_text:
                plain_text = html_to_plain_text(page.body_storage)

            # Extract images via Confluence Attachments API and convert to base64
            if request.extract_images:
                confluence_images = await self.extract_images_from_page_async(request.page_id)
                # Convert to ExtractedImage objects first
                images = [
                    ExtractedImage(
                        source_url=img.source_url,
                        filename=img.filename,
                        alt_text=img.alt_text,
                        content_type=img.content_type,
                    )
                    for img in confluence_images
                ]
                # Download and convert to base64 using ImageStorageService
                if images:
                    credentials = self._get_confluence_credentials()
                    images = await self.image_storage_service.store_images_batch(
                        images=images,
                        context_id=f"page-{request.page_id}",
                        credentials=credentials,
                    )

            # Extract URLs
            if request.extract_urls:
                raw_urls = extract_urls_from_html(page.body_storage, base_url)
                urls = [
                    ExtractedUrl(
                        url=url,
                        text=text,
                        url_type=url_type,
                    )
                    for url, text, url_type in raw_urls
                ]

            # Extract tables
            if request.extract_tables:
                raw_tables = extract_tables_from_html(page.body_storage)
                tables = [
                    ExtractedTable(
                        headers=table['headers'],
                        rows=table['rows'],
                        raw_json=table['raw_json'],
                    )
                    for table in raw_tables
                ]

            return ExtractedPageContent(
                plain_text=plain_text,
                images=images,
                urls=urls,
                tables=tables,
                extraction_timestamp=datetime.now(timezone.utc).isoformat(),
            )

        except Exception as e:
            logger.error(f"Error during content extraction for page {request.page_id}: {e}")
            return None

    # Batch Operations

    async def batch_get_pages_async(
        self,
        page_identifiers: List[str],
        expand: Optional[List[str]] = None,
        batch_size: int = 50
    ) -> List[Optional[ConfluencePage]]:
        """
        Batch fetch multiple pages with concurrency control.

        Supports functional programming style - accepts either page IDs or page URLs,
        automatically detecting the input type and using the appropriate fetch method.

        Args:
            page_identifiers: List of page IDs or page URLs to fetch
            expand: List of fields to expand (body.storage, version, etc.)
            batch_size: Maximum concurrent requests

        Returns:
            List of ConfluencePage objects (excludes failed requests)

        Examples:
            # Fetch by page IDs
            pages = await service.batch_get_pages_async(
                page_identifiers=["123456", "789012"],
                expand=["body.storage", "version"]
            )

            # Fetch by page URLs
            pages = await service.batch_get_pages_async(
                page_identifiers=[
                    "https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
                    "https://confluence.example.com/pages/viewpage.action?pageId=789012"
                ]
            )

            # Mixed IDs and URLs (automatically detected)
            pages = await service.batch_get_pages_async(
                page_identifiers=[
                    "123456",
                    "https://confluence.example.com/wiki/spaces/TEAM/pages/789012"
                ]
            )
        """
        if not page_identifiers:
            return []

        # Get batch size from configuration
        from qm_app.services.configuration_service.configuration_service import ConfigurationService
        config_service = ConfigurationService()
        configured_batch_size = config_service.get_value(
            'confluence_config',
            'performance.batch_size',
            batch_size
        )
        batch_size = configured_batch_size

        # Get max concurrent from configuration
        max_concurrent = config_service.get_value(
            'confluence_config',
            'performance.max_concurrent',
            10
        )

        semaphore = asyncio.Semaphore(max_concurrent)

        async def fetch_single_page_with_semaphore(identifier: str) -> Optional[ConfluencePage]:
            """
            Fetch single page with semaphore control.
            Automatically detects if identifier is a URL or ID.
            """
            async with semaphore:
                try:
                    # Detect if identifier is a URL or ID
                    if validate_confluence_url(identifier):
                        # It's a URL, use get_page_by_url_async
                        return await self.get_page_by_url_async(identifier, expand=expand)
                    else:
                        # It's an ID, use get_page_by_id_async
                        return await self.get_page_by_id_async(identifier, expand=expand)
                except Exception as e:
                    logger.error(f"Failed to fetch page {identifier}: {str(e)}")
                    return None

        logger.info(
            f"Starting batch fetch of {len(page_identifiers)} pages with max {max_concurrent} concurrent requests"
        )

        # Process in batches
        results = []
        for i in range(0, len(page_identifiers), batch_size):
            batch = page_identifiers[i:i + batch_size]
            logger.info(f"Processing batch {i // batch_size + 1}: {len(batch)} pages")

            # Create tasks for current batch
            tasks = [fetch_single_page_with_semaphore(identifier) for identifier in batch]

            # Execute batch
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            # Filter out None results and exceptions
            valid_results = [
                result for result in batch_results
                if result is not None and not isinstance(result, Exception)
            ]
            results.extend(valid_results)

            # Small delay between batches
            if i + batch_size < len(page_identifiers):
                await asyncio.sleep(0.1)

        logger.info(
            f"Batch fetch completed: {len(results)}/{len(page_identifiers)} pages successfully fetched"
        )
        return results
