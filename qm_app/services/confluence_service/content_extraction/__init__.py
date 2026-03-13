"""
Confluence Content Extraction Module

Pure functions for extracting content from Confluence HTML.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md

Modules:
    - html_parser: HTML to plain text conversion
    - url_extractor: Extract and deduplicate URLs
    - table_extractor: Extract tables as compact JSON
    - image_storage_service: MinIO storage for images
    - utils: Shared utility functions

Note: Image extraction is now handled via Confluence Attachments API
      in ConfluenceService._get_image_attachments_as_extracted()

Usage:
    from qm_app.services.confluence_service.content_extraction import (
        # HTML parsing
        html_to_plain_text,
        # URL extraction
        extract_urls_from_html,
        # Table extraction
        extract_tables_from_html,
        # Utilities
        resolve_url,
        extract_filename_from_url,
        # Image storage
        download_and_store_image,
        StoredImage,
    )
"""

# HTML Parser
from qm_app.services.confluence_service.content_extraction.html_parser import (
    html_to_plain_text,
    NON_CONTENT_TAGS,
)

# URL Extractor
from qm_app.services.confluence_service.content_extraction.url_extractor import (
    extract_urls_from_html,
)

# Table Extractor
from qm_app.services.confluence_service.content_extraction.table_extractor import (
    extract_tables_from_html,
)

# Shared Utilities
from qm_app.services.confluence_service.content_extraction.utils import (
    resolve_url,
    extract_filename_from_url,
)

# Image Storage Service
from qm_app.services.confluence_service.content_extraction.image_storage_service import (
    download_and_store_image,
    create_object_key,
    StoredImage,
)


__all__ = [
    # HTML Parser
    "html_to_plain_text",
    "NON_CONTENT_TAGS",
    # URL Extractor
    "extract_urls_from_html",
    # Table Extractor
    "extract_tables_from_html",
    # Utilities
    "resolve_url",
    "extract_filename_from_url",
    # Image Storage
    "download_and_store_image",
    "create_object_key",
    "StoredImage",
]
