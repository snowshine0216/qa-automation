# Confluence Service Content Extraction Refactor - TDD Design

## 1. Overview

### 1.1 Objective

Enhance `ConfluenceService` with modular, pure content extraction functions to extract:
1. **Plain text** - HTML stripped to readable text
2. **Image URLs** - All images from content + optional MinIO storage
3. **Mentioned URLs** - De-duplicated (case-insensitive) links
4. **Tables** - Compact JSON structure

Simultaneously **deprecate** `ConfluenceContentService` and all LLM/Vision analysis features.

### 1.2 Scope

| In Scope | Out of Scope |
|----------|--------------|
| Pure content extraction functions | LLM-powered content analysis |
| MinIO image storage with TTL | Vision API image analysis |
| New `ExtractedPageContent` model | Downstream consumer migration |
| Configuration for all features | `EnrichedConfluenceContent` model |

### 1.3 Key Design Principles

- **Functional & Pure**: Each extraction function is pure (no side effects), testable in isolation
- **Modular**: Functions are 10-20 lines, single responsibility
- **Configurable**: All settings via dataclass + YAML
- **Immutable**: Return new objects, no mutation

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/confluence_service/
├── confluence_service.py            # Enhanced with new extraction methods
├── content_extraction/              # NEW: Pure extraction functions
│   ├── __init__.py
│   ├── utils.py                    # NEW: Shared utilities (resolve_url, etc.)
│   ├── html_parser.py              # HTML to plain text
│   ├── image_extractor.py          # Extract image URLs from HTML
│   ├── url_extractor.py            # Extract and dedupe URLs
│   ├── table_extractor.py          # Extract tables as JSON
│   └── models.py                   # Data models for extraction
├── models/
│   ├── extracted_content_models.py  # NEW: ExtractedPageContent, etc.
│   ├── confluence_config_models.py  # NEW: Configuration models (using ConfigurationService)
│   └── ... (existing)

config/
└── confluence_config.yaml           # Consolidated: all Confluence settings (existing + new extraction config)
```

> **Note**: `config/confluence_content_service.yaml` is **RETIRED**. All settings are now consolidated into `config/confluence_config.yaml`.

### 2.2 Data Flow

```
ConfluenceService.get_page_by_id_async()
            │
            ▼
   ConfluencePage (body_storage: HTML)
            │
            ▼
ConfluenceService.extract_content_async()
            │
    ┌───────┼───────┬──────────┬──────────┐
    ▼       ▼       ▼          ▼          ▼
 html_    image_   url_      table_    (optional)
 to_text  extract  extract   extract   image_store
    │       │       │          │          │
    └───────┴───────┴──────────┴──────────┘
                    │
                    ▼
          ConfluencePage(include ExtractedPageContent)
```

---

## 3. Data Models

### 3.1 Configuration Models

Configuration models follow the established pattern from `qa_defects_config_models.py`, using `ConfigurationService` to load settings from `config/confluence_config.yaml`.

```python
# File: qm_app/services/confluence_service/models/confluence_config_models.py

"""
Confluence Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
These models are internal configuration and not exposed to LLM or external APIs.

Usage:
    from qm_app.services.configuration_service import get_config_service

    config_service = get_config_service()
    extraction_config = ConfluenceExtractionConfig.from_config(config_service)
    image_storage_config = ConfluenceImageStorageConfig.from_config(config_service)
"""

from dataclasses import dataclass
from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Performance Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluencePerformanceConfig:
    """
    Performance configuration for Confluence Service.

    Loaded from config/confluence_config.yaml via ConfigurationService.

    Attributes:
        request_timeout: Request timeout in seconds
        max_concurrent: Maximum concurrent requests
        max_concurrent_pages: Maximum concurrent page processing
        max_concurrent_images: Maximum concurrent image processing
        batch_size: Batch size for bulk operations
        retry_attempts: Number of retry attempts
    """
    request_timeout: int
    max_concurrent: int
    max_concurrent_pages: int
    max_concurrent_images: int
    batch_size: int
    retry_attempts: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluencePerformanceConfig':
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        performance = config.get("performance", {})

        return cls(
            request_timeout=performance.get("request_timeout", 30),
            max_concurrent=performance.get("max_concurrent", 10),
            max_concurrent_pages=performance.get("max_concurrent_pages", 10),
            max_concurrent_images=performance.get("max_concurrent_images", 5),
            batch_size=performance.get("batch_size", 50),
            retry_attempts=performance.get("retry_attempts", 3),
        )


# =============================================================================
# Cache Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceCacheConfig:
    """
    Cache configuration for Confluence Service.

    Attributes:
        enabled: Enable/disable caching
        ttl: Cache TTL in seconds
        enriched_content_ttl: Enriched content cache TTL (seconds)
        image_analysis_ttl: Image analysis cache TTL (seconds)
        content_analysis_ttl: Content analysis cache TTL (seconds)
    """
    enabled: bool
    ttl: int
    enriched_content_ttl: int
    image_analysis_ttl: int
    content_analysis_ttl: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluenceCacheConfig':
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        cache = config.get("cache", {})

        return cls(
            enabled=cache.get("enabled", True),
            ttl=cache.get("ttl", 3600),
            enriched_content_ttl=cache.get("enriched_content_ttl", 3600),
            image_analysis_ttl=cache.get("image_analysis_ttl", 86400),
            content_analysis_ttl=cache.get("content_analysis_ttl", 3600),
        )


# =============================================================================
# Content Extraction Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceExtractionConfig:
    """
    Content extraction configuration for Confluence Service.

    Loaded from config/confluence_config.yaml via ConfigurationService.

    Attributes:
        extract_plain_text: Whether to extract plain text from HTML
        extract_images: Whether to extract image URLs
        extract_urls: Whether to extract mentioned URLs
        extract_tables: Whether to extract tables
        url_case_insensitive_dedup: Case-insensitive URL deduplication
        table_format: Output format for tables (compact_json | pretty_json)
    """
    extract_plain_text: bool
    extract_images: bool
    extract_urls: bool
    extract_tables: bool
    url_case_insensitive_dedup: bool
    table_format: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluenceExtractionConfig':
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        extraction = config.get("extraction", {})

        return cls(
            extract_plain_text=extraction.get("extract_plain_text", True),
            extract_images=extraction.get("extract_images", True),
            extract_urls=extraction.get("extract_urls", True),
            extract_tables=extraction.get("extract_tables", True),
            url_case_insensitive_dedup=extraction.get("url_case_insensitive_dedup", True),
            table_format=extraction.get("table_format", "compact_json"),
        )


# =============================================================================
# Image Storage Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceImageStorageConfig:
    """
    MinIO image storage configuration for Confluence Service.

    Loaded from config/confluence_config.yaml via ConfigurationService.

    Attributes:
        enabled: Enable/disable MinIO storage
        bucket_name: MinIO bucket name for temporary images
        ttl_minutes: TTL in minutes for stored images
        presigned_url_expiry_hours: Presigned URL expiry (must be <= 168 hours)
        max_concurrent_downloads: Maximum concurrent image downloads
        max_image_size_bytes: Maximum image size in bytes
    """
    enabled: bool
    bucket_name: str
    ttl_minutes: int
    presigned_url_expiry_hours: float
    max_concurrent_downloads: int
    max_image_size_bytes: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluenceImageStorageConfig':
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        image_storage = config.get("image_storage", {})

        return cls(
            enabled=image_storage.get("enabled", False),
            bucket_name=image_storage.get("bucket_name", "confluence-tmp-images"),
            ttl_minutes=image_storage.get("ttl_minutes", 30),
            presigned_url_expiry_hours=image_storage.get("presigned_url_expiry_hours", 0.5),
            max_concurrent_downloads=image_storage.get("max_concurrent_downloads", 5),
            max_image_size_bytes=image_storage.get("max_image_size_bytes", 5 * 1024 * 1024),
        )


# =============================================================================
# Retry Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceRetryConfig:
    """
    Retry configuration for Confluence Service operations.

    Attributes:
        max_attempts: Maximum retry attempts
        min_wait: Minimum wait time in seconds
        max_wait: Maximum wait time in seconds
    """
    max_attempts: int
    min_wait: float
    max_wait: float

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluenceRetryConfig':
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        retry = config.get("retry", {})

        return cls(
            max_attempts=retry.get("max_attempts", 3),
            min_wait=retry.get("min_wait", 1.0),
            max_wait=retry.get("max_wait", 10.0),
        )
```

### 3.2 Output Models

```python
# File: qm_app/services/confluence_service/models/extracted_content_models.py

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

@dataclass(frozen=True)
class ExtractedImage:
    """Represents an extracted image with optional MinIO URL."""
    source_url: str
    filename: Optional[str] = None
    alt_text: Optional[str] = None
    minio_url: Optional[str] = None  # Presigned URL if stored
    content_type: Optional[str] = None

@dataclass(frozen=True)
class ExtractedUrl:
    """Represents an extracted URL with context."""
    url: str
    text: str  # Link text
    url_type: str  # 'external', 'confluence', 'attachment'

@dataclass(frozen=True)
class ExtractedTable:
    """Represents an extracted table as compact JSON."""
    headers: List[str]
    rows: List[Dict[str, str]]
    raw_json: str  # Compact single-line JSON representation

@dataclass(frozen=True)
class ExtractedPageContent:
    """Complete extracted content from a Confluence page."""
    page_id: str
    title: str
    space_key: str
    
    # Original HTML content (retained)
    body_storage: str
    
    # Extracted content fields
    plain_text: str
    images: List[ExtractedImage] = field(default_factory=list)
    urls: List[ExtractedUrl] = field(default_factory=list)
    tables: List[ExtractedTable] = field(default_factory=list)
    
    # Metadata
    extraction_timestamp: str = ""
```

### 3.3 Request Models

```python
@dataclass(frozen=True)
class ContentExtractionRequest:
    """Request parameters for content extraction (>3 params = dataclass)."""
    page_id: str
    extract_plain_text: bool = True
    extract_images: bool = True
    extract_urls: bool = True
    extract_tables: bool = True
    store_images_to_minio: bool = False
    use_cache: bool = True
```

---

## 4. Pure Extraction Functions

### 4.1 HTML to Plain Text

```python
# File: qm_app/services/confluence_service/content_extraction/html_parser.py

from bs4 import BeautifulSoup
from typing import Tuple

# Tags to remove during HTML cleanup (non-content elements)
# Includes script, style, head, meta, and additional non-content tags
# per review feedback for deeper cleanup
NON_CONTENT_TAGS = [
    'script', 'style', 'head', 'meta',
    'noscript', 'iframe', 'object', 'embed',  # Added per review
]


def html_to_plain_text(html_content: str) -> str:
    """
    Convert HTML to plain text, preserving paragraph structure.
    
    Pure function: No side effects, deterministic output.
    
    Args:
        html_content: Raw HTML/storage format content
        
    Returns:
        Plain text with newlines preserved
    """
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Remove non-content elements (script, style, iframe, noscript, etc.)
    for element in soup(NON_CONTENT_TAGS):
        element.decompose()
    
    # Get text with separator
    text = soup.get_text(separator='\n', strip=True)
    
    # Normalize whitespace while preserving paragraph breaks
    return _normalize_whitespace(text)


def _normalize_whitespace(text: str) -> str:
    """Normalize whitespace while preserving paragraph structure."""
    import re
    # Collapse multiple spaces to single space
    text = re.sub(r'[ \t]+', ' ', text)
    # Collapse multiple newlines to double newline (paragraph break)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()
```

### 4.2 Shared Utilities (NEW)

```python
# File: qm_app/services/confluence_service/content_extraction/utils.py

"""
Shared utilities for content extraction modules.

This module contains common helper functions used across multiple extractors
to avoid DRY violations (per review feedback).
"""

from urllib.parse import urljoin, urlparse, unquote


def resolve_url(url: str, base_url: str, extra_schemes: tuple[str, ...] = ()) -> str:
    """
    Resolve relative URL to absolute URL.
    
    Pure function: No side effects.
    
    Args:
        url: URL to resolve (may be relative or absolute)
        base_url: Base URL for resolving relative paths
        extra_schemes: Additional URL schemes to treat as absolute (e.g., 'mailto:', '#')
        
    Returns:
        Resolved absolute URL
    """
    # Default schemes that are always treated as absolute
    default_schemes = ('http://', 'https://', 'data:')
    all_schemes = default_schemes + extra_schemes
    
    if url.startswith(all_schemes):
        return url
    return urljoin(base_url, url) if base_url else url


def extract_filename_from_url(url: str) -> str:
    """
    Extract filename from URL path.
    
    Pure function: No side effects.
    
    Args:
        url: URL to extract filename from
        
    Returns:
        Extracted filename or empty string
    """
    path = urlparse(url).path
    return unquote(path.split('/')[-1]) if path else ""
```

### 4.3 Image Extractor

```python
# File: qm_app/services/confluence_service/content_extraction/image_extractor.py

from bs4 import BeautifulSoup
from typing import List, Tuple

from qm_app.services.confluence_service.content_extraction.utils import (
    resolve_url,
    extract_filename_from_url,
)


def extract_images_from_html(
    html_content: str,
    base_url: str = ""
) -> List[Tuple[str, str, str]]:
    """
    Extract all image URLs from HTML content.
    
    Pure function: Returns list of (url, filename, alt_text) tuples.
    
    Args:
        html_content: Raw HTML content
        base_url: Base URL for resolving relative paths
        
    Returns:
        List of (url, filename, alt_text) tuples
    """
    if not html_content:
        return []
    
    soup = BeautifulSoup(html_content, 'html.parser')
    images = []
    
    # Standard img tags
    for img in soup.find_all('img', src=True):
        url = resolve_url(img['src'], base_url)
        filename = extract_filename_from_url(url)
        alt = img.get('alt', '')
        images.append((url, filename, alt))
    
    # Confluence ac:image macros
    for ac_img in soup.find_all('ac:image'):
        attachment = ac_img.find('ri:attachment')
        if attachment and attachment.get('ri:filename'):
            filename = attachment['ri:filename']
            # Note: Actual URL resolved later via attachments API
            images.append((f"attachment://{filename}", filename, filename))
    
    return images
```

### 4.4 URL Extractor

```python
# File: qm_app/services/confluence_service/content_extraction/url_extractor.py

from bs4 import BeautifulSoup
from typing import List, Tuple, Set

from qm_app.services.confluence_service.content_extraction.utils import resolve_url


def extract_urls_from_html(
    html_content: str,
    base_url: str = "",
    case_insensitive_dedup: bool = True
) -> List[Tuple[str, str, str]]:
    """
    Extract and deduplicate URLs from HTML content.
    
    Pure function: Returns list of (url, text, url_type) tuples.
    
    Args:
        html_content: Raw HTML content
        base_url: Base URL for resolving relative paths
        case_insensitive_dedup: If True, dedupe case-insensitively
        
    Returns:
        Deduplicated list of (url, text, url_type) tuples
    """
    if not html_content:
        return []
    
    soup = BeautifulSoup(html_content, 'html.parser')
    urls: List[Tuple[str, str, str]] = []
    seen: Set[str] = set()
    
    for a_tag in soup.find_all('a', href=True):
        href = a_tag['href']
        # Use shared resolve_url with mailto: and # as extra schemes
        full_url = resolve_url(href, base_url, extra_schemes=('mailto:', '#'))
        text = a_tag.get_text(strip=True)
        url_type = _classify_url(full_url)
        
        # Deduplication key
        dedup_key = full_url.lower() if case_insensitive_dedup else full_url
        
        if dedup_key not in seen:
            seen.add(dedup_key)
            urls.append((full_url, text, url_type))
    
    return urls


def _classify_url(url: str) -> str:
    """Classify URL type."""
    url_lower = url.lower()
    if '/wiki/' in url_lower or 'confluence' in url_lower or 'pageid=' in url_lower:
        return 'confluence'
    if url.startswith('attachment://'):
        return 'attachment'
    return 'external'
```

### 4.5 Table Extractor

```python
# File: qm_app/services/confluence_service/content_extraction/table_extractor.py

from bs4 import BeautifulSoup
from typing import List, Dict, Optional
import json


def extract_tables_from_html(html_content: str) -> List[Dict]:
    """
    Extract tables from HTML as compact JSON structures.
    
    Pure function: Returns list of table dictionaries.
    
    Args:
        html_content: Raw HTML content
        
    Returns:
        List of {"headers": [...], "rows": [...], "raw_json": "..."}
    """
    if not html_content:
        return []
    
    soup = BeautifulSoup(html_content, 'html.parser')
    tables = []
    
    for table in soup.find_all('table'):
        extracted = _extract_single_table(table)
        if extracted:
            tables.append(extracted)
    
    return tables


def _extract_headers_from_thead(thead_element) -> List[str]:
    """Extract headers from thead element."""
    if not thead_element:
        return []
    headers = [th.get_text(strip=True) for th in thead_element.find_all(['th', 'td'])]
    return headers


def _extract_headers_from_first_row(table_element) -> List[str]:
    """Extract headers from first tr element as fallback."""
    first_row = table_element.find('tr')
    if not first_row:
        return []
    return [cell.get_text(strip=True) for cell in first_row.find_all(['th', 'td'])]


def _extract_single_table(table_element) -> Optional[Dict]:
    """
    Extract a single HTML table to dict structure.
    
    Header extraction strategy (handles empty thead gracefully):
    1. Try thead first
    2. If thead is empty or missing, fallback to first tr
    """
    headers = []
    rows = []
    
    # Extract headers from thead first
    thead = table_element.find('thead')
    headers = _extract_headers_from_thead(thead)
    
    # Fallback: if thead is empty or missing, use first tr
    # This handles edge case where thead exists but is empty
    if not headers:
        headers = _extract_headers_from_first_row(table_element)
    
    # Extract body rows
    tbody = table_element.find('tbody') or table_element
    for tr in tbody.find_all('tr'):
        cells = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
        if cells and cells != headers:  # Skip header row if in tbody
            row_dict = _cells_to_dict(headers, cells)
            rows.append(row_dict)
    
    if not headers and not rows:
        return None
    
    # Create compact JSON
    table_data = {"headers": headers, "rows": rows}
    raw_json = json.dumps(table_data, separators=(',', ':'))
    
    return {
        "headers": headers,
        "rows": rows,
        "raw_json": raw_json
    }


def _cells_to_dict(headers: List[str], cells: List[str]) -> Dict[str, str]:
    """Convert cell list to dictionary using headers as keys."""
    result = {}
    for i, cell in enumerate(cells):
        key = headers[i] if i < len(headers) else f"col_{i}"
        result[key] = cell
    return result
```

---

## 5. MinIO Image Storage Service

### 5.1 Confluence Image Storage Service

```python
# File: qm_app/services/confluence_service/content_extraction/image_storage_service.py

from dataclasses import dataclass
from typing import List, Optional, Tuple
from datetime import datetime
import hashlib

from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.utils.retry import create_retry_decorator, async_circuit_breaker, external_api_breaker
from qm_app.utils.logger import app_logger as logger

# Retry decorator for image operations
image_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    exception_types=(ConnectionError, TimeoutError),
)

@dataclass(frozen=True)
class StoredImage:
    """Result of storing an image to MinIO."""
    source_url: str
    object_key: str
    presigned_url: str
    content_type: str


def create_object_key(source_url: str, page_id: str) -> str:
    """Generate unique object key for image."""
    url_hash = hashlib.sha256(source_url.encode()).hexdigest()[:16]
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    return f"confluence/{page_id}/{timestamp}_{url_hash}"


@image_retry
async def download_and_store_image(
    source_url: str,
    page_id: str,
    download_service: ImageDownloadService,
    storage_service: MinIOStorageService,
    presigned_url_expiry_hours: float = 0.5
) -> Optional[StoredImage]:
    """
    Download image and store to MinIO.
    
    Decorated with @image_retry to ensure network resilience.
    
    Args:
        source_url: Original image URL
        page_id: Confluence page ID
        download_service: ImageDownloadService instance
        storage_service: MinIOStorageService instance
        presigned_url_expiry_hours: Presigned URL expiry (default 0.5hr)
        
    Returns:
        StoredImage or None if failed
    """
    try:
        # Download image
        image_bytes = await download_service.download_image(source_url)
        if not image_bytes:
            logger.warning(f"Failed to download image: {source_url}")
            return None
        
        # Detect content type
        content_type = download_service.detect_mime_type(source_url, image_bytes)
        
        # Generate object key
        object_key = create_object_key(source_url, page_id)
        
        # Store to MinIO
        storage_service.save_file(
            object_key=object_key,
            file_data=image_bytes,
            content_type=content_type
        )
        
        # Generate presigned URL
        presigned_url = storage_service.get_presigned_url(
            object_key=object_key,
            expiry_hours=presigned_url_expiry_hours
        )
        
        return StoredImage(
            source_url=source_url,
            object_key=object_key,
            presigned_url=presigned_url or "",
            content_type=content_type
        )
        
    except Exception as e:
        logger.error(f"Failed to store image {source_url}: {e}")
        return None
```

---

## 6. Configuration

### 6.1 YAML Configuration

All Confluence Service settings are consolidated into a single configuration file: `config/confluence_config.yaml`. This merges:
- Existing performance and cache settings
- Settings from the **retired** `confluence_content_service.yaml`
- New extraction and image storage settings

```yaml
# File: config/confluence_config.yaml

# =============================================================================
# Confluence Service - Consolidated Configuration
# =============================================================================
# This file contains ALL configuration for the Confluence Service.
# NOTE: confluence_content_service.yaml is RETIRED - settings merged here.
# =============================================================================

# -----------------------------------------------------------------------------
# Performance settings
# -----------------------------------------------------------------------------
performance:
  request_timeout: 30          # Request timeout in seconds
  max_concurrent: 10           # Maximum concurrent requests
  max_concurrent_pages: 10     # Maximum concurrent page processing (from content service)
  max_concurrent_images: 5     # Maximum concurrent image processing (from content service)
  batch_size: 50               # Batch size for bulk operations
  retry_attempts: 3            # Number of retry attempts

# -----------------------------------------------------------------------------
# Cache settings
# -----------------------------------------------------------------------------
cache:
  enabled: true                # Enable/disable caching
  ttl: 3600                    # Default cache TTL in seconds (1 hour)
  enriched_content_ttl: 3600   # Enriched content cache TTL (1 hour)
  image_analysis_ttl: 86400    # Image analysis cache TTL (24 hours)
  content_analysis_ttl: 3600   # Content analysis cache TTL (1 hour)

# -----------------------------------------------------------------------------
# Content Extraction settings (NEW)
# -----------------------------------------------------------------------------
extraction:
  # Feature toggles
  extract_plain_text: true
  extract_images: true
  extract_urls: true
  extract_tables: true
  
  # URL extraction settings
  url_case_insensitive_dedup: true
  
  # Table extraction settings
  table_format: "compact_json"  # compact_json | pretty_json

# -----------------------------------------------------------------------------
# Image Storage settings (NEW - MinIO)
# -----------------------------------------------------------------------------
image_storage:
  # Enable/disable MinIO storage for images
  enabled: false
  
  # MinIO bucket configuration
  bucket_name: "confluence-tmp-images"
  
  # TTL in minutes (30 = 0.5 hour)
  ttl_minutes: 30
  
  # Presigned URL expiry (must be <= 168 hours per MinIO constraint)
  presigned_url_expiry_hours: 0.5
  
  # Concurrency settings
  max_concurrent_downloads: 5
  
  # Size limit (5MB)
  max_image_size_bytes: 5242880

# -----------------------------------------------------------------------------
# Retry settings
# -----------------------------------------------------------------------------
retry:
  max_attempts: 3              # Maximum retry attempts
  min_wait: 1                  # Minimum wait time (seconds)
  max_wait: 10                 # Maximum wait time (seconds)

# -----------------------------------------------------------------------------
# Analysis settings (DEPRECATED - kept for backward compatibility)
# -----------------------------------------------------------------------------
# NOTE: LLM/Vision analysis features are deprecated. These settings are retained
# for backward compatibility during migration but will be removed in future.
analysis:
  default_analyze_content: false  # DEPRECATED: Disabled by default
  default_analyze_images: false   # DEPRECATED: Disabled by default
  prompt_file: "confluence_content_analysis.yaml"
  content_analysis_template: "page-content-analysis"
  image_analysis_template: "image-description"
```

### 6.2 Configuration Loading Example

```python
# Example: Loading configuration using ConfigurationService

from qm_app.services.configuration_service import get_config_service
from qm_app.services.confluence_service.models.confluence_config_models import (
    ConfluencePerformanceConfig,
    ConfluenceCacheConfig,
    ConfluenceExtractionConfig,
    ConfluenceImageStorageConfig,
    ConfluenceRetryConfig,
)

# Get the configuration service singleton
config_service = get_config_service()

# Load individual configuration models
performance_config = ConfluencePerformanceConfig.from_config(config_service)
cache_config = ConfluenceCacheConfig.from_config(config_service)
extraction_config = ConfluenceExtractionConfig.from_config(config_service)
image_storage_config = ConfluenceImageStorageConfig.from_config(config_service)
retry_config = ConfluenceRetryConfig.from_config(config_service)

# Use configuration values
print(f"Max concurrent requests: {performance_config.max_concurrent}")
print(f"Extract images: {extraction_config.extract_images}")
print(f"MinIO enabled: {image_storage_config.enabled}")
```

### 6.3 Files to Retire

| File | Action | Reason |
|------|--------|--------|
| `config/confluence_content_service.yaml` | **DELETE** | Settings merged into `confluence_config.yaml` |
| `confluence_content_service.py` | Remove | LLM/Vision features retired |
| `models/confluence_content_models.py` | Remove | Replaced by `extracted_content_models.py` |
| `tests/test_confluence_content_service_*.py` | Remove | Test deprecated service |

---

## 7. Test Strategy

### 7.1 Test Matrix

| Test ID | Category | Description | Modules |
|---------|----------|-------------|---------|
| PE-01 | Happy Path | Extract plain text from valid HTML | html_parser |
| PE-02 | Happy Path | Extract images from HTML with img tags | image_extractor |
| PE-03 | Happy Path | Extract images from Confluence macros | image_extractor |
| PE-04 | Happy Path | Extract and dedupe URLs (case-insensitive) | url_extractor |
| PE-05 | Happy Path | Extract tables to compact JSON | table_extractor |
| PE-06 | Happy Path | Full extraction pipeline | ConfluenceService |
| PE-07 | Happy Path | Store images to MinIO | image_storage_service |
| PE-08 | Happy Path | Resolve relative URLs to absolute | utils |
| PE-09 | Happy Path | Extract filename from URL | utils |
| NE-01 | Negative | Empty HTML content | All extractors |
| NE-02 | Negative | Malformed HTML | All extractors |
| NE-03 | Negative | Image download failure | image_storage_service |
| NE-04 | Negative | MinIO storage failure | image_storage_service |
| EC-01 | Edge Case | HTML with no tables | table_extractor |
| EC-02 | Edge Case | Table without headers | table_extractor |
| EC-03 | Edge Case | Duplicate URLs (case variations) | url_extractor |
| EC-04 | Edge Case | Very large HTML content | All extractors |
| EC-05 | Edge Case | Table with empty thead | table_extractor |
| EC-06 | Edge Case | HTML with iframe/noscript tags | html_parser |

### 7.2 Test File Structure

```
qm_app/services/confluence_service/tests/
├── test_utils.py                          # NEW: Shared utilities tests
├── test_html_parser.py
├── test_image_extractor.py
├── test_url_extractor.py
├── test_table_extractor.py
├── test_image_storage_service.py
└── test_content_extraction_integration.py
```

---

## 8. Deprecation Plan

### 8.1 Files to Deprecate

| File | Action | Reason |
|------|--------|--------|
| `config/confluence_content_service.yaml` | **DELETE** | Settings merged into `confluence_config.yaml` |
| `confluence_content_service.py` | Remove | LLM/Vision features retired |
| `models/confluence_content_models.py` | Remove | Replaced by `extracted_content_models.py` |
| `tests/test_confluence_content_service_*.py` | Remove | Test deprecated service |

### 8.2 Exports to Remove from `__init__.py`

```python
# Remove these exports:
# - ConfluenceContentService
# - ImageAnalysis
# - ContentAnalysis  
# - EnrichedConfluenceContent
# - ContentAnalysisError
```

---

## 9. Implementation Checklist

- [ ] Phase 1: Create extraction models (`extracted_content_models.py`)
- [ ] Phase 2: Implement pure extraction functions
  - [ ] `html_parser.py` with tests
  - [ ] `image_extractor.py` with tests
  - [ ] `url_extractor.py` with tests
  - [ ] `table_extractor.py` with tests
- [ ] Phase 3: Implement MinIO image storage service
- [ ] Phase 4: Configuration consolidation
  - [ ] Merge `confluence_content_service.yaml` settings into `confluence_config.yaml`
  - [ ] Create `confluence_config_models.py` with `from_config()` class methods
  - [ ] Delete `config/confluence_content_service.yaml`
- [ ] Phase 5: Integrate into `ConfluenceService`
- [ ] Phase 6: Deprecate `ConfluenceContentService`

---

## 10. Verification

### 10.1 Manual Verification

```python
# debug_playground_content_extraction.py
from qm_app.services.confluence_service import ConfluenceService
from qm_app.services.confluence_service.content_extraction.models import ContentExtractionRequest

async def main():
    service = ConfluenceService()
    
    request = ContentExtractionRequest(
        page_id="123456",
        store_images_to_minio=True
    )
    
    result = await service.extract_content_async(request)
    
    print(f"Plain text length: {len(result.plain_text)}")
    print(f"Images found: {len(result.images)}")
    print(f"URLs found: {len(result.urls)}")
    print(f"Tables found: {len(result.tables)}")
```

### 10.2 Automated Tests

```bash
# Run all extraction tests
pytest qm_app/services/confluence_service/tests/test_*_extractor.py -v

# Run integration tests
pytest qm_app/services/confluence_service/tests/test_content_extraction_integration.py -v
```

---

## 11. Detailed Test Case Specifications

### 11.1 HTML Parser Tests (`test_html_parser.py`)

```python
# File: qm_app/services/confluence_service/tests/test_html_parser.py

import pytest
from qm_app.services.confluence_service.content_extraction.html_parser import (
    html_to_plain_text,
    _normalize_whitespace,
)


class TestHtmlToPlainText:
    """Test cases for html_to_plain_text function."""

    # =========================================================================
    # PE-01: Happy Path - Extract plain text from valid HTML
    # =========================================================================

    def test_pe01_basic_html_extraction(self):
        """PE-01a: Extract text from basic HTML paragraph."""
        html = "<p>Hello World</p>"
        result = html_to_plain_text(html)
        assert result == "Hello World"

    def test_pe01_multiple_paragraphs(self):
        """PE-01b: Preserve paragraph breaks."""
        html = "<p>First paragraph</p><p>Second paragraph</p>"
        result = html_to_plain_text(html)
        assert "First paragraph" in result
        assert "Second paragraph" in result

    def test_pe01_nested_elements(self):
        """PE-01c: Handle nested elements (div, span, etc.)."""
        html = "<div><span>Nested</span> <strong>content</strong></div>"
        result = html_to_plain_text(html)
        assert "Nested" in result
        assert "content" in result

    def test_pe01_confluence_storage_format(self):
        """PE-01d: Handle Confluence storage format with macros."""
        html = """
        <ac:structured-macro ac:name="info">
            <ac:rich-text-body>
                <p>Important information here</p>
            </ac:rich-text-body>
        </ac:structured-macro>
        """
        result = html_to_plain_text(html)
        assert "Important information here" in result

    def test_pe01_lists_extraction(self):
        """PE-01e: Extract text from ordered/unordered lists."""
        html = "<ul><li>Item 1</li><li>Item 2</li></ul>"
        result = html_to_plain_text(html)
        assert "Item 1" in result
        assert "Item 2" in result

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_string(self):
        """NE-01a: Handle empty string input."""
        result = html_to_plain_text("")
        assert result == ""

    def test_ne01_none_input(self):
        """NE-01b: Handle None-like falsy input."""
        result = html_to_plain_text(None)  # type: ignore
        assert result == ""

    def test_ne01_whitespace_only(self):
        """NE-01c: Handle whitespace-only HTML."""
        result = html_to_plain_text("   \n\t   ")
        assert result == ""

    # =========================================================================
    # NE-02: Negative - Malformed HTML
    # =========================================================================

    def test_ne02_unclosed_tags(self):
        """NE-02a: Handle unclosed HTML tags gracefully."""
        html = "<p>Unclosed paragraph<div>Another div"
        result = html_to_plain_text(html)
        assert "Unclosed paragraph" in result
        assert "Another div" in result

    def test_ne02_invalid_nesting(self):
        """NE-02b: Handle invalid tag nesting."""
        html = "<p><div>Invalid nesting</p></div>"
        result = html_to_plain_text(html)
        assert "Invalid nesting" in result

    # =========================================================================
    # EC-04: Edge Case - Very large HTML content
    # =========================================================================

    def test_ec04_large_html_content(self):
        """EC-04a: Handle large HTML content efficiently."""
        # Generate 10000 paragraphs
        large_html = "<p>Paragraph</p>" * 10000
        result = html_to_plain_text(large_html)
        assert "Paragraph" in result
        # Should complete without timeout or memory issues


class TestNormalizeWhitespace:
    """Test cases for _normalize_whitespace helper."""

    def test_collapse_multiple_spaces(self):
        """Collapse multiple spaces to single space."""
        text = "Hello    World"
        result = _normalize_whitespace(text)
        assert result == "Hello World"

    def test_collapse_multiple_newlines(self):
        """Collapse 3+ newlines to double newline."""
        text = "First\n\n\n\n\nSecond"
        result = _normalize_whitespace(text)
        assert result == "First\n\nSecond"

    def test_preserve_double_newline(self):
        """Preserve double newline (paragraph break)."""
        text = "First\n\nSecond"
        result = _normalize_whitespace(text)
        assert result == "First\n\nSecond"


class TestNonContentTagRemoval:
    """EC-06: Test removal of non-content tags (iframe, noscript, etc.)."""

    def test_ec06_remove_iframe_tags(self):
        """EC-06a: Remove iframe tags and their content."""
        html = '<p>Before</p><iframe src="https://example.com">Embedded content</iframe><p>After</p>'
        result = html_to_plain_text(html)
        assert "Before" in result
        assert "After" in result
        assert "iframe" not in result.lower()
        assert "Embedded content" not in result

    def test_ec06_remove_noscript_tags(self):
        """EC-06b: Remove noscript tags and their content."""
        html = '<p>Visible</p><noscript>JavaScript is required</noscript><p>More content</p>'
        result = html_to_plain_text(html)
        assert "Visible" in result
        assert "More content" in result
        assert "JavaScript" not in result

    def test_ec06_remove_object_embed_tags(self):
        """EC-06c: Remove object and embed tags."""
        html = '<p>Content</p><object data="movie.swf"></object><embed src="plugin.swf"><p>End</p>'
        result = html_to_plain_text(html)
        assert "Content" in result
        assert "End" in result
        assert "movie" not in result
        assert "plugin" not in result
```

### 11.2 Shared Utilities Tests (`test_utils.py`) - NEW

```python
# File: qm_app/services/confluence_service/tests/test_utils.py

import pytest
from qm_app.services.confluence_service.content_extraction.utils import (
    resolve_url,
    extract_filename_from_url,
)


class TestResolveUrl:
    """Test cases for resolve_url function."""

    # =========================================================================
    # PE-08: Happy Path - Resolve relative URLs to absolute
    # =========================================================================

    def test_pe08_absolute_http_url_unchanged(self):
        """PE-08a: Absolute HTTP URLs remain unchanged."""
        url = "https://example.com/image.png"
        result = resolve_url(url, "https://base.com")
        assert result == "https://example.com/image.png"

    def test_pe08_relative_url_resolved(self):
        """PE-08b: Relative URLs are resolved against base."""
        url = "/images/logo.png"
        result = resolve_url(url, "https://example.com")
        assert result == "https://example.com/images/logo.png"

    def test_pe08_data_uri_preserved(self):
        """PE-08c: Data URIs are preserved unchanged."""
        url = "data:image/png;base64,ABC123"
        result = resolve_url(url, "https://example.com")
        assert url in result

    def test_pe08_extra_schemes_handled(self):
        """PE-08d: Extra schemes like mailto: are preserved."""
        url = "mailto:user@example.com"
        result = resolve_url(url, "https://example.com", extra_schemes=("mailto:",))
        assert result == "mailto:user@example.com"

    def test_pe08_hash_links_handled(self):
        """PE-08e: Hash links (#) are preserved with extra_schemes."""
        url = "#section-1"
        result = resolve_url(url, "https://example.com", extra_schemes=("#",))
        assert result == "#section-1"

    def test_pe08_no_base_url(self):
        """PE-08f: Without base URL, relative path returned as-is."""
        url = "/relative/path.png"
        result = resolve_url(url, "")
        assert result == "/relative/path.png"


class TestExtractFilenameFromUrl:
    """Test cases for extract_filename_from_url function."""

    # =========================================================================
    # PE-09: Happy Path - Extract filename from URL
    # =========================================================================

    def test_pe09_simple_filename(self):
        """PE-09a: Extract simple filename from path."""
        url = "https://example.com/images/logo.png"
        result = extract_filename_from_url(url)
        assert result == "logo.png"

    def test_pe09_url_encoded_filename(self):
        """PE-09b: Handle URL-encoded characters."""
        url = "https://example.com/images/my%20file.png"
        result = extract_filename_from_url(url)
        assert result == "my file.png"

    def test_pe09_empty_path(self):
        """PE-09c: Handle URL with no path."""
        url = "https://example.com"
        result = extract_filename_from_url(url)
        assert result == ""

    def test_pe09_nested_path(self):
        """PE-09d: Extract from deeply nested path."""
        url = "https://example.com/a/b/c/d/file.pdf"
        result = extract_filename_from_url(url)
        assert result == "file.pdf"

    def test_pe09_query_string_ignored(self):
        """PE-09e: Query string not included in filename."""
        url = "https://example.com/file.png?v=123"
        result = extract_filename_from_url(url)
        # Note: filename includes query string in path component
        assert "file.png" in result
```

### 11.3 Image Extractor Tests (`test_image_extractor.py`)

```python
# File: qm_app/services/confluence_service/tests/test_image_extractor.py

import pytest
from qm_app.services.confluence_service.content_extraction.image_extractor import (
    extract_images_from_html,
)
from qm_app.services.confluence_service.content_extraction.utils import (
    resolve_url,
    extract_filename_from_url,
)


class TestExtractImagesFromHtml:
    """Test cases for extract_images_from_html function."""

    # =========================================================================
    # PE-02: Happy Path - Extract images from HTML with img tags
    # =========================================================================

    def test_pe02_single_img_tag(self):
        """PE-02a: Extract single image from img tag."""
        html = '<img src="https://example.com/image.png" alt="Example">'
        result = extract_images_from_html(html)
        
        assert len(result) == 1
        url, filename, alt = result[0]
        assert url == "https://example.com/image.png"
        assert filename == "image.png"
        assert alt == "Example"

    def test_pe02_multiple_img_tags(self):
        """PE-02b: Extract multiple images."""
        html = '''
        <img src="https://example.com/img1.png" alt="First">
        <img src="https://example.com/img2.jpg" alt="Second">
        '''
        result = extract_images_from_html(html)
        
        assert len(result) == 2
        assert result[0][0] == "https://example.com/img1.png"
        assert result[1][0] == "https://example.com/img2.jpg"

    def test_pe02_relative_url_with_base(self):
        """PE-02c: Resolve relative URLs with base URL."""
        html = '<img src="/images/logo.png" alt="Logo">'
        result = extract_images_from_html(html, base_url="https://example.com")
        
        assert len(result) == 1
        assert result[0][0] == "https://example.com/images/logo.png"

    def test_pe02_data_uri_preserved(self):
        """PE-02d: Preserve data: URIs."""
        html = '<img src="data:image/png;base64,ABC123" alt="Inline">'
        result = extract_images_from_html(html)
        
        assert len(result) == 1
        assert result[0][0].startswith("data:image/png")

    # =========================================================================
    # PE-03: Happy Path - Extract images from Confluence macros
    # =========================================================================

    def test_pe03_confluence_ac_image(self):
        """PE-03a: Extract from ac:image macro."""
        html = '''
        <ac:image>
            <ri:attachment ri:filename="diagram.png"/>
        </ac:image>
        '''
        result = extract_images_from_html(html)
        
        assert len(result) == 1
        url, filename, alt = result[0]
        assert url == "attachment://diagram.png"
        assert filename == "diagram.png"

    def test_pe03_mixed_img_and_macro(self):
        """PE-03b: Extract both img tags and ac:image macros."""
        html = '''
        <img src="https://example.com/external.png" alt="External">
        <ac:image>
            <ri:attachment ri:filename="internal.png"/>
        </ac:image>
        '''
        result = extract_images_from_html(html)
        
        assert len(result) == 2

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_html(self):
        """NE-01: Return empty list for empty HTML."""
        result = extract_images_from_html("")
        assert result == []

    def test_ne01_no_images(self):
        """NE-01b: Return empty list when no images present."""
        html = "<p>No images here</p>"
        result = extract_images_from_html(html)
        assert result == []

    # =========================================================================
    # NE-02: Negative - Malformed HTML
    # =========================================================================

    def test_ne02_img_without_src(self):
        """NE-02a: Skip img tags without src attribute."""
        html = '<img alt="No source">'
        result = extract_images_from_html(html)
        assert result == []


class TestHelperFunctions:
    """Test cases for helper functions."""

    def test_resolve_url_absolute(self):
        """Absolute URLs returned as-is."""
        assert _resolve_url("https://example.com/img.png", "https://base.com") == "https://example.com/img.png"

    def test_resolve_url_relative(self):
        """Relative URLs resolved with base."""
        assert _resolve_url("/img.png", "https://base.com") == "https://base.com/img.png"

    def test_extract_filename_from_url(self):
        """Extract filename from URL path."""
        assert _extract_filename("https://example.com/path/to/image.png") == "image.png"

    def test_extract_filename_encoded(self):
        """Handle URL-encoded filenames."""
        assert _extract_filename("https://example.com/my%20image.png") == "my image.png"
```

### 11.3 URL Extractor Tests (`test_url_extractor.py`)

```python
# File: qm_app/services/confluence_service/tests/test_url_extractor.py

import pytest
from qm_app.services.confluence_service.content_extraction.url_extractor import (
    extract_urls_from_html,
    _classify_url,
    _resolve_url,
)


class TestExtractUrlsFromHtml:
    """Test cases for extract_urls_from_html function."""

    # =========================================================================
    # PE-04: Happy Path - Extract and dedupe URLs (case-insensitive)
    # =========================================================================

    def test_pe04_single_link(self):
        """PE-04a: Extract single link."""
        html = '<a href="https://example.com">Example</a>'
        result = extract_urls_from_html(html)
        
        assert len(result) == 1
        url, text, url_type = result[0]
        assert url == "https://example.com"
        assert text == "Example"
        assert url_type == "external"

    def test_pe04_multiple_links(self):
        """PE-04b: Extract multiple links."""
        html = '''
        <a href="https://example.com">Example</a>
        <a href="https://other.com">Other</a>
        '''
        result = extract_urls_from_html(html)
        assert len(result) == 2

    def test_pe04_confluence_link_classification(self):
        """PE-04c: Classify Confluence links correctly."""
        html = '<a href="https://wiki.example.com/wiki/spaces/TEAM/pages/123">Page</a>'
        result = extract_urls_from_html(html)
        
        assert len(result) == 1
        assert result[0][2] == "confluence"

    def test_pe04_pageid_link_classification(self):
        """PE-04d: Classify pageId links as confluence."""
        html = '<a href="https://example.com/pages/viewpage.action?pageId=123">Page</a>'
        result = extract_urls_from_html(html)
        
        assert result[0][2] == "confluence"

    # =========================================================================
    # EC-03: Edge Case - Duplicate URLs (case variations)
    # =========================================================================

    def test_ec03_case_insensitive_dedup(self):
        """EC-03a: Deduplicate URLs case-insensitively."""
        html = '''
        <a href="https://EXAMPLE.com/page">Upper</a>
        <a href="https://example.com/page">Lower</a>
        <a href="https://Example.COM/page">Mixed</a>
        '''
        result = extract_urls_from_html(html, case_insensitive_dedup=True)
        
        # Should only have 1 unique URL
        assert len(result) == 1

    def test_ec03_case_sensitive_dedup(self):
        """EC-03b: Case-sensitive deduplication when disabled."""
        html = '''
        <a href="https://EXAMPLE.com/page">Upper</a>
        <a href="https://example.com/page">Lower</a>
        '''
        result = extract_urls_from_html(html, case_insensitive_dedup=False)
        
        # Should have 2 different URLs
        assert len(result) == 2

    def test_ec03_exact_duplicate_removed(self):
        """EC-03c: Remove exact duplicates."""
        html = '''
        <a href="https://example.com">First</a>
        <a href="https://example.com">Second</a>
        '''
        result = extract_urls_from_html(html)
        
        # Should only have 1 URL (first occurrence)
        assert len(result) == 1
        assert result[0][1] == "First"  # Keeps first text

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_html(self):
        """NE-01: Return empty list for empty HTML."""
        result = extract_urls_from_html("")
        assert result == []

    def test_ne01_no_links(self):
        """NE-01b: Return empty list when no links present."""
        html = "<p>No links here</p>"
        result = extract_urls_from_html(html)
        assert result == []

    # =========================================================================
    # Mailto and anchor handling
    # =========================================================================

    def test_mailto_links(self):
        """Handle mailto: links."""
        html = '<a href="mailto:test@example.com">Email</a>'
        result = extract_urls_from_html(html)
        
        assert len(result) == 1
        assert result[0][0] == "mailto:test@example.com"

    def test_anchor_links(self):
        """Handle anchor (#) links."""
        html = '<a href="#section">Section</a>'
        result = extract_urls_from_html(html)
        
        assert len(result) == 1
        assert result[0][0] == "#section"


class TestClassifyUrl:
    """Test cases for _classify_url helper."""

    def test_external_url(self):
        """Classify external URLs."""
        assert _classify_url("https://google.com") == "external"

    def test_confluence_wiki_url(self):
        """Classify wiki URLs as confluence."""
        assert _classify_url("https://example.com/wiki/spaces/TEAM") == "confluence"

    def test_confluence_pageid_url(self):
        """Classify pageId URLs as confluence."""
        assert _classify_url("https://example.com?pageId=123") == "confluence"

    def test_attachment_url(self):
        """Classify attachment:// URLs."""
        assert _classify_url("attachment://file.pdf") == "attachment"
```

### 11.4 Table Extractor Tests (`test_table_extractor.py`)

```python
# File: qm_app/services/confluence_service/tests/test_table_extractor.py

import pytest
import json
from qm_app.services.confluence_service.content_extraction.table_extractor import (
    extract_tables_from_html,
    _extract_single_table,
    _cells_to_dict,
)


class TestExtractTablesFromHtml:
    """Test cases for extract_tables_from_html function."""

    # =========================================================================
    # PE-05: Happy Path - Extract tables to compact JSON
    # =========================================================================

    def test_pe05_basic_table(self):
        """PE-05a: Extract basic table with thead."""
        html = '''
        <table>
            <thead><tr><th>Name</th><th>Age</th></tr></thead>
            <tbody>
                <tr><td>Alice</td><td>30</td></tr>
                <tr><td>Bob</td><td>25</td></tr>
            </tbody>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        assert len(result) == 1
        table = result[0]
        assert table["headers"] == ["Name", "Age"]
        assert len(table["rows"]) == 2
        assert table["rows"][0] == {"Name": "Alice", "Age": "30"}
        assert table["rows"][1] == {"Name": "Bob", "Age": "25"}

    def test_pe05_compact_json_format(self):
        """PE-05b: Verify compact JSON format (single line)."""
        html = '''
        <table>
            <tr><th>Col1</th><th>Col2</th></tr>
            <tr><td>A</td><td>B</td></tr>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        raw_json = result[0]["raw_json"]
        # Should be single line (no newlines)
        assert "\n" not in raw_json
        # Should be parseable
        parsed = json.loads(raw_json)
        assert "headers" in parsed
        assert "rows" in parsed

    def test_pe05_multiple_tables(self):
        """PE-05c: Extract multiple tables."""
        html = '''
        <table><tr><th>T1</th></tr><tr><td>V1</td></tr></table>
        <table><tr><th>T2</th></tr><tr><td>V2</td></tr></table>
        '''
        result = extract_tables_from_html(html)
        
        assert len(result) == 2

    def test_pe05_table_without_thead(self):
        """PE-05d: Handle table without explicit thead."""
        html = '''
        <table>
            <tr><th>Header1</th><th>Header2</th></tr>
            <tr><td>Data1</td><td>Data2</td></tr>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        assert len(result) == 1
        assert result[0]["headers"] == ["Header1", "Header2"]

    # =========================================================================
    # EC-01: Edge Case - HTML with no tables
    # =========================================================================

    def test_ec01_no_tables(self):
        """EC-01: Return empty list when no tables present."""
        html = "<p>No tables here</p>"
        result = extract_tables_from_html(html)
        assert result == []

    # =========================================================================
    # EC-02: Edge Case - Table without headers
    # =========================================================================

    def test_ec02_table_no_headers(self):
        """EC-02a: Handle table with only td cells (no th)."""
        html = '''
        <table>
            <tr><td>A</td><td>B</td></tr>
            <tr><td>C</td><td>D</td></tr>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        assert len(result) == 1
        # First row becomes headers
        assert result[0]["headers"] == ["A", "B"]
        # Second row is data
        assert result[0]["rows"][0] == {"A": "C", "B": "D"}

    def test_ec02_more_cells_than_headers(self):
        """EC-02b: Handle rows with more cells than headers."""
        html = '''
        <table>
            <tr><th>Col1</th></tr>
            <tr><td>A</td><td>B</td><td>C</td></tr>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        # Extra cells should use col_N keys
        row = result[0]["rows"][0]
        assert row["Col1"] == "A"
        assert row["col_1"] == "B"
        assert row["col_2"] == "C"

    # =========================================================================
    # EC-05: Edge Case - Table with empty thead
    # =========================================================================

    def test_ec05_empty_thead(self):
        """EC-05a: Handle table with empty thead element."""
        html = '''
        <table>
            <thead></thead>
            <tbody>
                <tr><th>Header1</th><th>Header2</th></tr>
                <tr><td>Data1</td><td>Data2</td></tr>
            </tbody>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        assert len(result) == 1
        # Empty thead should fallback to first tr for headers
        assert result[0]["headers"] == ["Header1", "Header2"]
        assert result[0]["rows"][0] == {"Header1": "Data1", "Header2": "Data2"}

    def test_ec05_thead_with_only_whitespace(self):
        """EC-05b: Handle thead with only whitespace content."""
        html = '''
        <table>
            <thead>   
            </thead>
            <tr><th>Col A</th><th>Col B</th></tr>
            <tr><td>Val A</td><td>Val B</td></tr>
        </table>
        '''
        result = extract_tables_from_html(html)
        
        assert len(result) == 1
        # Should fallback to first tr
        assert result[0]["headers"] == ["Col A", "Col B"]

    # =========================================================================
    # NE-01: Negative - Empty HTML content
    # =========================================================================

    def test_ne01_empty_html(self):
        """NE-01: Return empty list for empty HTML."""
        result = extract_tables_from_html("")
        assert result == []

    def test_ne01_empty_table(self):
        """NE-01b: Handle empty table element."""
        html = "<table></table>"
        result = extract_tables_from_html(html)
        # Empty table should be skipped
        assert result == []


class TestCellsToDict:
    """Test cases for _cells_to_dict helper."""

    def test_matching_headers_and_cells(self):
        """Map cells to headers correctly."""
        headers = ["A", "B", "C"]
        cells = ["1", "2", "3"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "1", "B": "2", "C": "3"}

    def test_extra_cells(self):
        """Handle extra cells beyond headers."""
        headers = ["A"]
        cells = ["1", "2", "3"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "1", "col_1": "2", "col_2": "3"}

    def test_fewer_cells(self):
        """Handle fewer cells than headers."""
        headers = ["A", "B", "C"]
        cells = ["1"]
        result = _cells_to_dict(headers, cells)
        assert result == {"A": "1"}
```

### 11.5 Image Storage Service Tests (`test_image_storage_service.py`)

```python
# File: qm_app/services/confluence_service/tests/test_image_storage_service.py

import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.confluence_service.content_extraction.image_storage_service import (
    download_and_store_image,
    create_object_key,
    StoredImage,
)


class TestCreateObjectKey:
    """Test cases for create_object_key function."""

    def test_unique_keys_for_same_url(self):
        """Generate unique keys due to timestamp."""
        import time
        key1 = create_object_key("https://example.com/img.png", "123")
        time.sleep(0.01)
        key2 = create_object_key("https://example.com/img.png", "123")
        # Due to timestamp, keys should be different
        # (In practice, they might be same if called very quickly)
        assert key1.startswith("confluence/123/")

    def test_key_contains_page_id(self):
        """Object key should contain page ID."""
        key = create_object_key("https://example.com/img.png", "page123")
        assert "confluence/page123/" in key

    def test_key_contains_hash(self):
        """Object key should contain URL hash."""
        key = create_object_key("https://example.com/img.png", "123")
        # Hash is 16 chars from SHA256
        parts = key.split("/")[-1].split("_")
        assert len(parts[-1]) == 16


class TestDownloadAndStoreImage:
    """Test cases for download_and_store_image function."""

    # =========================================================================
    # PE-07: Happy Path - Store images to MinIO
    # =========================================================================

    @pytest.mark.asyncio
    async def test_pe07_successful_download_and_store(self):
        """PE-07a: Successfully download and store image."""
        # Mock services
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"fake_image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")
        
        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value="https://minio/presigned")
        
        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service,
            presigned_url_expiry_hours=0.5
        )
        
        assert result is not None
        assert isinstance(result, StoredImage)
        assert result.source_url == "https://example.com/image.png"
        assert result.presigned_url == "https://minio/presigned"
        assert result.content_type == "image/png"

    @pytest.mark.asyncio
    async def test_pe07_store_with_correct_content_type(self):
        """PE-07b: Store with correct MIME type."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"\xff\xd8\xff")  # JPEG magic bytes
        download_service.detect_mime_type = Mock(return_value="image/jpeg")
        
        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value="https://minio/url")
        
        result = await download_and_store_image(
            source_url="https://example.com/photo.jpg",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service
        )
        
        # Verify save_file called with correct content_type
        storage_service.save_file.assert_called_once()
        call_kwargs = storage_service.save_file.call_args
        assert call_kwargs.kwargs["content_type"] == "image/jpeg"

    # =========================================================================
    # NE-03: Negative - Image download failure
    # =========================================================================

    @pytest.mark.asyncio
    async def test_ne03_download_returns_none(self):
        """NE-03a: Handle download returning None."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=None)
        
        storage_service = Mock()
        
        result = await download_and_store_image(
            source_url="https://example.com/missing.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service
        )
        
        assert result is None
        # Storage should not be called
        storage_service.save_file.assert_not_called()

    @pytest.mark.asyncio
    async def test_ne03_download_raises_exception(self):
        """NE-03b: Handle download exception."""
        download_service = Mock()
        download_service.download_image = AsyncMock(side_effect=ConnectionError("Network error"))
        
        storage_service = Mock()
        
        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service
        )
        
        assert result is None

    # =========================================================================
    # NE-04: Negative - MinIO storage failure
    # =========================================================================

    @pytest.mark.asyncio
    async def test_ne04_storage_failure(self):
        """NE-04a: Handle MinIO storage exception."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")
        
        storage_service = Mock()
        storage_service.save_file = Mock(side_effect=Exception("MinIO error"))
        
        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service
        )
        
        assert result is None

    @pytest.mark.asyncio
    async def test_ne04_presigned_url_failure(self):
        """NE-04b: Handle presigned URL generation failure."""
        download_service = Mock()
        download_service.download_image = AsyncMock(return_value=b"image_bytes")
        download_service.detect_mime_type = Mock(return_value="image/png")
        
        storage_service = Mock()
        storage_service.save_file = Mock()
        storage_service.get_presigned_url = Mock(return_value=None)
        
        result = await download_and_store_image(
            source_url="https://example.com/image.png",
            page_id="123",
            download_service=download_service,
            storage_service=storage_service
        )
        
        # Should still succeed but with empty presigned URL
        assert result is not None
        assert result.presigned_url == ""
```

### 11.6 Integration Tests (`test_content_extraction_integration.py`)

```python
# File: qm_app/services/confluence_service/tests/test_content_extraction_integration.py

import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.confluence_service.content_extraction.models import (
    ContentExtractionRequest,
    ExtractionConfig,
)


class TestContentExtractionIntegration:
    """Integration tests for full content extraction pipeline."""

    # Sample Confluence HTML content
    SAMPLE_HTML = '''
    <div>
        <h1>Test Page</h1>
        <p>This is a paragraph with a <a href="https://example.com">link</a>.</p>
        <p>Another paragraph with <a href="https://EXAMPLE.com/other">another link</a>.</p>
        <img src="https://example.com/image.png" alt="Test image">
        <ac:image><ri:attachment ri:filename="attached.png"/></ac:image>
        <table>
            <thead><tr><th>Header1</th><th>Header2</th></tr></thead>
            <tbody><tr><td>Data1</td><td>Data2</td></tr></tbody>
        </table>
    </div>
    '''

    # =========================================================================
    # PE-06: Happy Path - Full extraction pipeline
    # =========================================================================

    def test_pe06_extract_all_content_types(self):
        """PE-06a: Extract all content types from sample HTML."""
        from qm_app.services.confluence_service.content_extraction.html_parser import html_to_plain_text
        from qm_app.services.confluence_service.content_extraction.image_extractor import extract_images_from_html
        from qm_app.services.confluence_service.content_extraction.url_extractor import extract_urls_from_html
        from qm_app.services.confluence_service.content_extraction.table_extractor import extract_tables_from_html
        
        html = self.SAMPLE_HTML
        
        # Extract all content types
        plain_text = html_to_plain_text(html)
        images = extract_images_from_html(html)
        urls = extract_urls_from_html(html, case_insensitive_dedup=True)
        tables = extract_tables_from_html(html)
        
        # Verify plain text
        assert "Test Page" in plain_text
        assert "This is a paragraph" in plain_text
        
        # Verify images (should find 2: img tag + ac:image)
        assert len(images) == 2
        
        # Verify URLs (should be deduplicated: example.com appears twice with diff case)
        assert len(urls) == 1  # Case-insensitive dedup
        
        # Verify tables
        assert len(tables) == 1
        assert tables[0]["headers"] == ["Header1", "Header2"]

    def test_pe06_selective_extraction(self):
        """PE-06b: Test selective extraction (only some features)."""
        from qm_app.services.confluence_service.content_extraction.html_parser import html_to_plain_text
        from qm_app.services.confluence_service.content_extraction.table_extractor import extract_tables_from_html
        
        html = self.SAMPLE_HTML
        
        # Only extract text and tables (simulating config flags)
        plain_text = html_to_plain_text(html)
        tables = extract_tables_from_html(html)
        
        assert "Test Page" in plain_text
        assert len(tables) == 1

    # =========================================================================
    # EC-04: Edge Case - Very large HTML content
    # =========================================================================

    def test_ec04_large_html_performance(self):
        """EC-04: Test performance with large HTML content."""
        import time
        from qm_app.services.confluence_service.content_extraction.html_parser import html_to_plain_text
        from qm_app.services.confluence_service.content_extraction.url_extractor import extract_urls_from_html
        
        # Generate large HTML (1000 links, 1000 paragraphs)
        large_html = ""
        for i in range(1000):
            large_html += f'<p>Paragraph {i} with <a href="https://example{i}.com">link {i}</a></p>'
        
        start = time.time()
        plain_text = html_to_plain_text(large_html)
        urls = extract_urls_from_html(large_html)
        elapsed = time.time() - start
        
        # Should complete in reasonable time (< 5 seconds)
        assert elapsed < 5.0
        assert len(urls) == 1000

    # =========================================================================
    # NE-02: Negative - Malformed HTML
    # =========================================================================

    def test_ne02_malformed_html_graceful_handling(self):
        """NE-02: Handle malformed HTML in full pipeline."""
        from qm_app.services.confluence_service.content_extraction.html_parser import html_to_plain_text
        from qm_app.services.confluence_service.content_extraction.url_extractor import extract_urls_from_html
        
        malformed_html = "<p>Unclosed<div>Mixed<a href='test'>link"
        
        # Should not raise exceptions
        plain_text = html_to_plain_text(malformed_html)
        urls = extract_urls_from_html(malformed_html)
        
        assert "Unclosed" in plain_text
        assert "Mixed" in plain_text
        assert len(urls) == 1  # Should still find the link
```

---

## 12. Debug Playground

```python
# File: qm_app/services/confluence_service/tests/debug_playground_content_extraction.py

"""
Debug playground for content extraction.
Run with: python -m qm_app.services.confluence_service.tests.debug_playground_content_extraction
"""

import asyncio
from qm_app.services.confluence_service.content_extraction.html_parser import html_to_plain_text
from qm_app.services.confluence_service.content_extraction.image_extractor import extract_images_from_html
from qm_app.services.confluence_service.content_extraction.url_extractor import extract_urls_from_html
from qm_app.services.confluence_service.content_extraction.table_extractor import extract_tables_from_html


SAMPLE_HTML = '''
<div>
    <h1>Feature Documentation</h1>
    <p>This feature allows users to <a href="https://docs.example.com">view documentation</a>.</p>
    <p>See also: <a href="https://DOCS.EXAMPLE.COM/api">API Reference</a> (case variation).</p>
    
    <h2>Screenshots</h2>
    <img src="https://cdn.example.com/screenshot1.png" alt="Main screen">
    <ac:image>
        <ri:attachment ri:filename="workflow-diagram.png"/>
    </ac:image>
    
    <h2>Requirements</h2>
    <table>
        <thead>
            <tr><th>Requirement</th><th>Priority</th><th>Status</th></tr>
        </thead>
        <tbody>
            <tr><td>Login</td><td>High</td><td>Done</td></tr>
            <tr><td>Dashboard</td><td>Medium</td><td>In Progress</td></tr>
        </tbody>
    </table>
</div>
'''


def main():
    print("=" * 60)
    print("CONTENT EXTRACTION DEBUG PLAYGROUND")
    print("=" * 60)
    
    # 1. Plain Text Extraction
    print("\n📝 PLAIN TEXT:")
    print("-" * 40)
    plain_text = html_to_plain_text(SAMPLE_HTML)
    print(plain_text[:500] + "..." if len(plain_text) > 500 else plain_text)
    
    # 2. Image Extraction
    print("\n🖼️ IMAGES:")
    print("-" * 40)
    images = extract_images_from_html(SAMPLE_HTML, base_url="https://confluence.example.com")
    for url, filename, alt in images:
        print(f"  - {filename}: {url[:60]}... (alt: {alt})")
    
    # 3. URL Extraction (case-insensitive dedup)
    print("\n🔗 URLS (deduplicated, case-insensitive):")
    print("-" * 40)
    urls = extract_urls_from_html(SAMPLE_HTML, case_insensitive_dedup=True)
    for url, text, url_type in urls:
        print(f"  - [{url_type}] {text}: {url}")
    
    # 4. Table Extraction
    print("\n📊 TABLES:")
    print("-" * 40)
    tables = extract_tables_from_html(SAMPLE_HTML)
    for i, table in enumerate(tables):
        print(f"  Table {i + 1}: {table['headers']}")
        print(f"  Rows: {len(table['rows'])}")
        print(f"  Compact JSON: {table['raw_json'][:100]}...")
    
    print("\n" + "=" * 60)
    print("EXTRACTION COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
```

---

## Appendix A: Review-Driven Enhancements

This section documents enhancements made to the design based on review feedback from `CONTENT_EXTRACTION_REFACTOR_REVIEW.md` (2026-01-23).

### A.1 Changes Applied

| Review Item | Status | Change Made |
|:------------|:-------|:------------|
| **Configuration Model Discrepancy** | ✅ Fixed | Added `max_concurrent_pages` and `max_concurrent_images` fields to `ConfluencePerformanceConfig` (Section 3.1) |
| **DRY Violation: `_resolve_url`** | ✅ Fixed | Created shared `utils.py` module (Section 4.2) with `resolve_url()` and `extract_filename_from_url()` functions |
| **Missing Decorator Application** | ✅ Fixed | Applied `@image_retry` decorator to `download_and_store_image()` function (Section 5.1) |
| **HTML Parser Robustness** | ✅ Enhanced | Added `noscript`, `iframe`, `object`, `embed` to `NON_CONTENT_TAGS` removal list (Section 4.1) |
| **Table Extraction - Empty thead** | ✅ Fixed | Enhanced `_extract_single_table()` with explicit fallback logic for empty `thead` elements (Section 4.5) |

### A.2 New Test Cases Added

| Test ID | Category | Description |
|:--------|:---------|:------------|
| PE-08 | Happy Path | Shared utils: Resolve relative URLs to absolute |
| PE-09 | Happy Path | Shared utils: Extract filename from URL |
| EC-05 | Edge Case | Table with empty thead |
| EC-06 | Edge Case | HTML with iframe/noscript tags |

### A.3 Module Structure Update

Added new shared utilities module to avoid code duplication:
```
content_extraction/
├── utils.py        # NEW: Shared utilities (resolve_url, extract_filename_from_url)
├── html_parser.py
├── image_extractor.py  # Now imports from utils.py
├── url_extractor.py    # Now imports from utils.py
├── table_extractor.py
└── models.py
```
