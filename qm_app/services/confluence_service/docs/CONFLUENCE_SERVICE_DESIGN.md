# Confluence Service Design Document

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Core Components](#core-components)
4. [Implementation Details](#implementation-details)
5. [API Specifications](#api-specifications)
6. [Data Models](#data-models)
7. [Error Handling](#error-handling)
8. [Performance Optimization](#performance-optimization)
9. [Testing Strategy](#testing-strategy)
10. [Usage Examples](#usage-examples)

## Overview

### Purpose
The Confluence Service provides a robust, production-ready interface for interacting with Atlassian Confluence Cloud/Server. It implements singleton pattern with token authentication, connection reuse, and comprehensive page management capabilities.

### Key Features
- **Singleton Pattern**: Single persistent connection per application instance
- **Token Authentication**: Secure authentication using Confluence API tokens
- **Connection Reuse**: Optimized performance through connection pooling
- **Async/Sync Support**: Both synchronous and asynchronous operations
- **Page Management**: Create, read, update, delete, and search Confluence pages
- **URL Parsing**: Extract page content directly from Confluence URLs
- **Image Extraction**: Extract image references, URLs, and metadata from page content
- **Content Operations**: Rich content handling with HTML/Storage format support
- **Batch Operations**: Efficient batch processing for bulk operations
- **Error Resilience**: Retry mechanisms with exponential backoff
- **Caching Strategy**: Redis-based caching for frequently accessed data

### Design Principles
- Follow `JiraBaseService` pattern for consistency
- Modular architecture with separation of concerns
- Graceful degradation and error handling
- Performance optimization through caching and connection reuse
- Comprehensive logging and monitoring

## Architecture

### System Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                     QA Plan Service                          │
│                   (Agent Orchestration)                      │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ├──────────────┬───────────────┐
                       ▼              ▼               ▼
         ┌─────────────────┐  ┌─────────────┐  ┌─────────────┐
         │ Confluence       │  │    Jira     │  │     LLM     │
         │   Service        │  │  Service    │  │   Service   │
         └────────┬─────────┘  └──────┬──────┘  └──────┬──────┘
                  │                   │                 │
                  ▼                   ▼                 ▼
         ┌─────────────────┐  ┌─────────────┐  ┌─────────────┐
         │ Confluence API   │  │  Jira API   │  │ Azure OpenAI│
         │  (atlassian-py)  │  │  (jira-py)  │  │     API     │
         └─────────────────┘  └─────────────┘  └─────────────┘
```

### Service Layer Architecture
```
ConfluenceBaseService (Base Layer)
├── Connection Management
├── Authentication (Token)
├── Singleton Pattern
├── Retry Logic
└── Usage Statistics

ConfluenceService (Operations Layer)
├── Page Operations
│   ├── create_page()
│   ├── update_page()
│   ├── get_page_by_id()
│   ├── get_page_by_title()
│   ├── get_page_by_url()      # NEW: Extract content from URL
│   └── delete_page()
├── Content Operations
│   ├── get_page_content()
│   ├── update_page_content()
│   ├── extract_images_from_page()  # NEW: Extract images
│   └── convert_format()
├── Search Operations
│   ├── search_pages()
│   └── search_by_cql()
└── Batch Operations
    ├── batch_get_pages()
    └── batch_update_pages()

Utils (Utility Layer)
├── url_parser.py
│   ├── extract_page_id_from_url()
│   ├── extract_space_key_from_url()
│   ├── parse_confluence_url()
│   └── validate_confluence_url()
└── image_extractor.py
    ├── extract_images_from_storage_format()
    ├── extract_images_from_view_format()
    └── extract_all_images()
```

## Core Components

### 1. ConfluenceBaseService

**Purpose**: Base service implementing singleton pattern, connection management, and authentication.

**Key Responsibilities**:
- Singleton instance management
- Token-based authentication
- Connection lifecycle management
- Retry logic with exponential backoff
- Usage statistics tracking
- Error handling

**Design Pattern**: Singleton with thread-safe initialization

```python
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
            
        # Initialize Confluence client
        self._confluence = Confluence(
            url=settings.CONFLUENCE_SERVER,
            username=settings.CONFLUENCE_EMAIL,
            password=settings.CONFLUENCE_API_TOKEN,
            cloud=True  # Set to True for Confluence Cloud
        )
        
        # Mark as initialized
        self._initialized_flags[self.__class__] = True
        self._created_at = time.time()
        self._operation_count = 0
```

### 2. ConfluenceService

**Purpose**: High-level service for Confluence page and content operations.

**Key Features**:
- Page CRUD operations (Create, Read, Update, Delete)
- Content management (HTML, Storage format)
- Search and query operations
- Batch processing capabilities
- Parent-child page relationships
- Attachment handling

### 3. Data Models

**Purpose**: Type-safe data structures for Confluence operations.

**Models**:
- `ConfluencePage`: Complete page representation
- `ConfluenceContent`: Page content with format support
- `ConfluencePageMeta`: Page metadata (title, space, parent)
- `ConfluenceSearchResult`: Search operation results
- `ConfluenceBatchResult`: Batch operation results

## Implementation Details

### File Structure
```
qm_app/services/confluence_service/
├── __init__.py                        # Package initialization
├── confluence_base_service.py         # Base service (singleton, connection)
├── confluence_service.py              # Main service (page operations)
├── confluence_content_service.py      # Content operations
├── confluence_search_service.py       # Search operations
├── models/
│   ├── __init__.py
│   ├── confluence_page_model.py      # Page data models
│   └── confluence_operation_model.py # Operation result models
├── utils/
│   ├── __init__.py
│   ├── content_converter.py          # Format conversion utilities
│   ├── cql_builder.py                # CQL query builder
│   ├── url_parser.py                  # URL parsing utilities (extract page ID from URL)
│   └── image_extractor.py            # Image extraction utilities
├── docs/
│   ├── CONFLUENCE_SERVICE_DESIGN.md  # This document
│   └── API_REFERENCE.md              # API documentation
    └── tests/
    ├── __init__.py
    ├── test_base_service.py
    ├── test_page_operations.py
    └── test_search_operations.py
```

### Utility Functions

#### URL Parser Utility (`utils/url_parser.py`)

**Purpose**: Extract page ID, space key, and other information from Confluence URLs.

```python
from typing import Optional, Dict
import re
from urllib.parse import urlparse, unquote

def extract_page_id_from_url(url: str) -> Optional[str]:
    """
    Extract page ID from a Confluence URL.
    
    Args:
        url: Confluence page URL (e.g., 'https://domain.atlassian.net/wiki/spaces/SPACE/pages/123456/Page+Title')
        
    Returns:
        Page ID as string, or None if not found
        
    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        page_id = extract_page_id_from_url(url)  # Returns '5347214603'
    """
    # Pattern: /pages/{page_id}/
    pattern = r'/pages/(\d+)/'
    match = re.search(pattern, url)
    return match.group(1) if match else None


def extract_space_key_from_url(url: str) -> Optional[str]:
    """
    Extract space key from a Confluence URL.
    
    Args:
        url: Confluence page URL
        
    Returns:
        Space key as string, or None if not found
        
    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        space_key = extract_space_key_from_url(url)  # Returns 'CQT'
    """
    # Pattern: /spaces/{space_key}/
    pattern = r'/spaces/([^/]+)/'
    match = re.search(pattern, url)
    return match.group(1) if match else None


def parse_confluence_url(url: str) -> Dict[str, Optional[str]]:
    """
    Parse a Confluence URL and extract all available information.
    
    Args:
        url: Confluence page URL
        
    Returns:
        Dictionary with:
        - page_id: Page ID
        - space_key: Space key
        - page_title: Page title (from URL slug)
        - base_url: Confluence base URL
        - full_url: Original URL
        
    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156+Create+Reports'
        parsed = parse_confluence_url(url)
        # Returns: {
        #     'page_id': '5347214603',
        #     'space_key': 'CQT',
        #     'page_title': 'BCIN-156 Create Reports',
        #     'base_url': 'https://microstrategy.atlassian.net',
        #     'full_url': url
        # }
    """
    parsed_url = urlparse(url)
    base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # Extract page ID
    page_id = extract_page_id_from_url(url)
    
    # Extract space key
    space_key = extract_space_key_from_url(url)
    
    # Extract page title from URL slug
    page_title = None
    if page_id:
        # Pattern: /pages/{page_id}/{title-slug}
        pattern = rf'/pages/{re.escape(page_id)}/([^/?]+)'
        match = re.search(pattern, url)
        if match:
            # Decode URL-encoded title and replace + with spaces
            page_title = unquote(match.group(1)).replace('+', ' ')
    
    return {
        'page_id': page_id,
        'space_key': space_key,
        'page_title': page_title,
        'base_url': base_url,
        'full_url': url
    }


def validate_confluence_url(url: str) -> bool:
    """
    Validate if a URL is a valid Confluence page URL.
    
    Args:
        url: URL to validate
        
    Returns:
        True if valid Confluence URL, False otherwise
    """
    if not url or not isinstance(url, str):
        return False
    
    # Check for Confluence URL patterns
    confluence_patterns = [
        r'/wiki/spaces/[^/]+/pages/\d+',
        r'/pages/viewpage\.action\?pageId=\d+',
    ]
    
    return any(re.search(pattern, url) for pattern in confluence_patterns)
```

#### Image Extractor Utility (`utils/image_extractor.py`)

**Purpose**: Extract image references, URLs, and metadata from Confluence page content.

```python
from typing import List, Dict, Optional
from dataclasses import dataclass
import re
from xml.etree import ElementTree as ET
import html

@dataclass
class ConfluenceImage:
    """Represents an image found in Confluence content."""
    url: str                    # Full image URL
    filename: Optional[str]    # Original filename
    attachment_id: Optional[str]  # Attachment ID if available
    alt_text: Optional[str]     # Alt text
    width: Optional[int]        # Image width
    height: Optional[int]       # Image height
    content_type: Optional[str] # MIME type (image/png, image/jpeg, etc.)


def extract_images_from_storage_format(content: str) -> List[ConfluenceImage]:
    """
    Extract images from Confluence storage format (XML).
    
    Args:
        content: Confluence storage format content (XML)
        
    Returns:
        List of ConfluenceImage objects
        
    Example:
        storage_content = '<ac:image><ri:attachment ri:filename="screenshot.png"/></ac:image>'
        images = extract_images_from_storage_format(storage_content)
    """
    images = []
    
    try:
        # Parse XML content
        root = ET.fromstring(f'<root>{content}</root>')
        
        # Find all ac:image elements
        for image_elem in root.findall('.//ac:image', namespaces={'ac': 'http://atlassian.com/content'}):
            image = ConfluenceImage(
                url='',
                filename=None,
                attachment_id=None,
                alt_text=None,
                width=None,
                height=None,
                content_type=None
            )
            
            # Extract attachment reference
            attachment = image_elem.find('.//ri:attachment', namespaces={'ri': 'http://atlassian.com/resource'})
            if attachment is not None:
                image.filename = attachment.get('ri:filename')
                image.attachment_id = attachment.get('ri:attachment-id')
            
            # Extract URL reference
            url_elem = image_elem.find('.//ri:url', namespaces={'ri': 'http://atlassian.com/resource'})
            if url_elem is not None:
                image.url = url_elem.get('ri:value')
            
            # Extract dimensions
            width = image_elem.get('ac:width')
            height = image_elem.get('ac:height')
            if width:
                image.width = int(width.replace('px', ''))
            if height:
                image.height = int(height.replace('px', ''))
            
            # Extract alt text
            alt_elem = image_elem.find('ac:alt')
            if alt_elem is not None:
                image.alt_text = alt_elem.text
            
            if image.url or image.filename:
                images.append(image)
    
    except ET.ParseError:
        # Fallback to regex if XML parsing fails
        images = _extract_images_with_regex(content)
    
    return images


def extract_images_from_view_format(content: str, base_url: str = '') -> List[ConfluenceImage]:
    """
    Extract images from Confluence view format (rendered HTML).
    
    Args:
        content: Confluence view format content (HTML)
        base_url: Base URL for resolving relative image URLs
        
    Returns:
        List of ConfluenceImage objects
        
    Example:
        html_content = '<img src="/wiki/download/attachments/123/image.png" alt="Screenshot" />'
        images = extract_images_from_view_format(html_content, 'https://domain.atlassian.net')
    """
    images = []
    
    # Pattern to match img tags
    img_pattern = r'<img[^>]+>'
    
    for img_match in re.finditer(img_pattern, content, re.IGNORECASE):
        img_tag = img_match.group(0)
        
        # Extract src
        src_match = re.search(r'src=["\']([^"\']+)["\']', img_tag)
        if not src_match:
            continue
        
        url = src_match.group(1)
        
        # Resolve relative URLs
        if url.startswith('/'):
            url = f"{base_url}{url}" if base_url else url
        elif not url.startswith('http'):
            url = f"{base_url}/{url}" if base_url else url
        
        # Extract other attributes
        alt_match = re.search(r'alt=["\']([^"\']*)["\']', img_tag)
        width_match = re.search(r'width=["\']?(\d+)["\']?', img_tag)
        height_match = re.search(r'height=["\']?(\d+)["\']?', img_tag)
        
        # Extract filename from URL
        filename = None
        filename_match = re.search(r'/([^/]+\.(?:png|jpg|jpeg|gif|svg|webp))', url, re.IGNORECASE)
        if filename_match:
            filename = filename_match.group(1)
        
        # Extract attachment ID from URL
        attachment_id = None
        attachment_match = re.search(r'/attachments/(\d+)/', url)
        if attachment_match:
            attachment_id = attachment_match.group(1)
        
        image = ConfluenceImage(
            url=url,
            filename=filename,
            attachment_id=attachment_id,
            alt_text=alt_match.group(1) if alt_match else None,
            width=int(width_match.group(1)) if width_match else None,
            height=int(height_match.group(1)) if height_match else None,
            content_type=None  # Could be determined from filename extension
        )
        
        images.append(image)
    
    return images


def extract_all_images(
    storage_content: Optional[str] = None,
    view_content: Optional[str] = None,
    base_url: str = ''
) -> List[ConfluenceImage]:
    """
    Extract images from both storage and view format content.
    Deduplicates images based on URL or filename.
    
    Args:
        storage_content: Confluence storage format content
        view_content: Confluence view format content
        base_url: Base URL for resolving relative URLs
        
    Returns:
        List of unique ConfluenceImage objects
    """
    images = []
    seen_urls = set()
    seen_filenames = set()
    
    if storage_content:
        storage_images = extract_images_from_storage_format(storage_content)
        for img in storage_images:
            if img.url and img.url not in seen_urls:
                images.append(img)
                seen_urls.add(img.url)
            elif img.filename and img.filename not in seen_filenames:
                images.append(img)
                seen_filenames.add(img.filename)
    
    if view_content:
        view_images = extract_images_from_view_format(view_content, base_url)
        for img in view_images:
            if img.url and img.url not in seen_urls:
                images.append(img)
                seen_urls.add(img.url)
            elif img.filename and img.filename not in seen_filenames:
                images.append(img)
                seen_filenames.add(img.filename)
    
    return images


def _extract_images_with_regex(content: str) -> List[ConfluenceImage]:
    """Fallback regex-based extraction if XML parsing fails."""
    images = []
    
    # Pattern for ac:image with ri:attachment
    pattern = r'<ac:image[^>]*>.*?<ri:attachment[^>]*ri:filename=["\']([^"\']+)["\'][^>]*/>.*?</ac:image>'
    
    for match in re.finditer(pattern, content, re.DOTALL):
        filename = match.group(1)
        images.append(ConfluenceImage(
            url='',
            filename=filename,
            attachment_id=None,
            alt_text=None,
            width=None,
            height=None,
            content_type=None
        ))
    
    return images
```

### Configuration (settings.py)

The Confluence service uses Django settings from `quality_management/settings.py`. The configuration follows the project's standard pattern of using environment variables with sensible defaults.

**Current Configuration** (as defined in `quality_management/settings.py`):

```python
# Confluence settings
CONFLUENCE_SERVER = os.environ.get('CONFLUENCE_SERVER', 'https://strategyagile.atlassian.net/confluence')

# JIRA settings (shared with Confluence)
JIRA_SERVER = os.environ.get('JIRA_SERVER', 'https://strategyagile.atlassian.net/jira')
JIRA_EMAIL = os.environ.get('JIRA_EMAIL', 'xuyin@strategy.com')
JIRA_API_TOKEN = os.environ.get('JIRA_API_TOKEN', None)
if not JIRA_API_TOKEN:
    raise ValueError('JIRA_API_TOKEN is not set')

# Confluence uses JIRA credentials
CONFLUENCE_API_TOKEN = JIRA_API_TOKEN
CONFLUENCE_EMAIL = JIRA_EMAIL
```

**Performance and Caching Settings** (stored in YAML config file):

Performance and caching settings are stored in `config/confluence_config.yaml` and loaded using the `ConfigurationService`. This follows the project's pattern of using YAML configuration files for feature-specific settings.

**Configuration File Structure** (`config/confluence_config.yaml`):

```yaml
# Confluence Service Configuration
# Performance settings
performance:
  request_timeout: 30  # Request timeout in seconds
  max_concurrent: 10   # Maximum concurrent requests
  batch_size: 50       # Batch size for bulk operations
  retry_attempts: 3    # Number of retry attempts

# Caching settings
cache:
  ttl: 3600           # Cache TTL in seconds (1 hour)
  enabled: true       # Enable/disable caching
```

**Usage in Service Code**:

The service accesses configuration using `ConfigurationService` for performance settings and Django `settings` for authentication:

```python
from django.conf import settings
from qm_app.services.configuration_service.configuration_service import ConfigurationService

# Initialize configuration service
config_service = ConfigurationService()

# Load Confluence configuration
confluence_config = config_service.get_config('confluence_config')

# Get performance settings with defaults
request_timeout = config_service.get_value('confluence_config', 'performance.request_timeout', 30)
max_concurrent = config_service.get_value('confluence_config', 'performance.max_concurrent', 10)
batch_size = config_service.get_value('confluence_config', 'performance.batch_size', 50)
retry_attempts = config_service.get_value('confluence_config', 'performance.retry_attempts', 3)

# Get caching settings with defaults
cache_ttl = config_service.get_value('confluence_config', 'cache.ttl', 3600)
cache_enabled = config_service.get_value('confluence_config', 'cache.enabled', True)

# In confluence_base_service.py - authentication from Django settings
self._confluence = Confluence(
    url=settings.CONFLUENCE_SERVER,
    username=settings.CONFLUENCE_EMAIL,
    password=settings.CONFLUENCE_API_TOKEN,
    cloud=True
)
```

**Configuration File Location**:

- **Path**: `config/confluence_config.yaml` (relative to project root)
- **Service**: Uses `ConfigurationService` to load and cache configuration
- **Caching**: Configuration is cached by `ConfigurationService` for performance
- **Reload**: Use `config_service.reload_config('confluence_config')` to reload without restart

**Environment Variables** (for Django settings):

The following environment variables are used in `settings.py` for authentication:

- `CONFLUENCE_SERVER`: Confluence server URL (default: `https://strategyagile.atlassian.net/confluence`)
- `JIRA_API_TOKEN`: API token for authentication (required, shared with JIRA)
- `JIRA_EMAIL`: Email address for authentication (default: `xuyin@strategy.com`)

**Note**: Performance and caching settings are now managed through the YAML configuration file (`config/confluence_config.yaml`) rather than environment variables, following the project's configuration service pattern.

## API Specifications

### ConfluenceBaseService API

#### Connection Management

```python
def get_confluence_client(self) -> Confluence:
    """
    Get the underlying Confluence client.
    
    Returns:
        Confluence: The Confluence API client instance
    """
    
def close(self) -> None:
    """
    Close the Confluence connection and log usage statistics.
    Resets singleton state for this specific class.
    """
    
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
```

#### Retry Operations

```python
async def retry_operation_async(
    self,
    operation_func: Callable,
    *args,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    retry_on_exceptions: tuple = (Exception,),
    operation_name: str = "operation",
    **kwargs
) -> Any:
    """
    Generic retry method for Confluence operations with exponential backoff.
    
    Args:
        operation_func: The async function to retry
        max_retries: Maximum number of retry attempts (default: 3)
        base_delay: Base delay in seconds (default: 1.0)
        max_delay: Maximum delay in seconds (default: 60.0)
        exponential_base: Base for exponential backoff (default: 2.0)
        retry_on_exceptions: Tuple of exception types to retry on
        operation_name: Name for logging
        
    Returns:
        Result of the operation function
        
    Raises:
        The last exception if all retries are exhausted
    """
```

### ConfluenceService API

#### Page Operations

```python
async def get_page_by_id_async(
    self, 
    page_id: str,
    expand: Optional[List[str]] = None
) -> Optional[ConfluencePage]:
    """
    Get a Confluence page by ID with optional expansion.
    
    Args:
        page_id: The page ID to fetch
        expand: List of fields to expand (body.storage, version, etc.)
        
    Returns:
        ConfluencePage object or None if not found
    """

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
        url: Confluence page URL (e.g., 'https://domain.atlassian.net/wiki/spaces/SPACE/pages/123456/Title')
        expand: List of fields to expand (body.storage, version, etc.)
        
    Returns:
        ConfluencePage object or None if URL is invalid or page not found
        
    Example:
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        page = await service.get_page_by_url_async(url)
        
    Raises:
        ValueError: If URL is not a valid Confluence URL
    """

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
        title: Optional new title
        body: Optional new content
        version_number: Optional version number (fetched if not provided)
        representation: Content format ('storage' or 'view')
        
    Returns:
        Updated ConfluencePage object or None on failure
    """

async def delete_page_async(self, page_id: str) -> bool:
    """
    Delete a Confluence page.
    
    Args:
        page_id: The page ID to delete
        
    Returns:
        True if successful, False otherwise
    """
```

#### Content Operations

```python
async def extract_images_from_page_async(
    self,
    page_id: str,
    start: int = 0,
    limit: int = 50
) -> List[ConfluenceImage]:
    """
    Extract all image attachments from a Confluence page.
    
    Uses the Confluence attachments API to get image attachments directly,
    which is more reliable than parsing HTML content.
    
    Args:
        page_id: The page ID
        start: Starting index for pagination (default: 0)
        limit: Maximum number of attachments to fetch (default: 50)
        
    Returns:
        List of ConfluenceImage objects with URLs, filenames, and metadata
        
    Example:
        images = await service.extract_images_from_page_async('123456')
        for img in images:
            print(f"Image: {img.filename}, URL: {img.url}")
    """
```

#### Search Operations

```python
async def search_pages_async(
    self,
    cql: str,
    limit: int = 25,
    expand: Optional[List[str]] = None
) -> List[ConfluencePage]:
    """
    Search pages using CQL (Confluence Query Language).
    
    Args:
        cql: CQL query string
        limit: Maximum results to return
        expand: List of fields to expand
        
    Returns:
        List of matching ConfluencePage objects
        
    Example:
        cql = "space = TEAM and title ~ 'QA Plan'"
    """

async def get_child_pages_async(
    self,
    parent_id: str,
    expand: Optional[List[str]] = None
) -> List[ConfluencePage]:
    """
    Get all child pages of a parent page.
    
    Args:
        parent_id: The parent page ID
        expand: List of fields to expand
        
    Returns:
        List of child ConfluencePage objects
    """
```

#### Batch Operations

```python
async def batch_get_pages_async(
    self,
    page_ids: List[str],
    expand: Optional[List[str]] = None,
    batch_size: int = 50
) -> List[Optional[ConfluencePage]]:
    """
    Batch fetch multiple pages with concurrency control.
    
    Args:
        page_ids: List of page IDs to fetch
        expand: List of fields to expand
        batch_size: Maximum concurrent requests
        
    Returns:
        List of ConfluencePage objects (excludes failed requests)
    """
```

## Data Models

### ConfluencePage Model

```python
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from datetime import datetime

@dataclass
class ConfluencePage:
    """Complete Confluence page representation."""
    
    # Core identifiers
    id: str
    type: str  # 'page' or 'blogpost'
    status: str  # 'current' or 'trashed'
    
    # Page metadata
    title: str
    space_key: str
    space_name: Optional[str] = None
    
    # Content
    body_storage: Optional[str] = None  # Storage format
    body_view: Optional[str] = None  # View format (rendered HTML)
    
    # Version information
    version_number: Optional[int] = None
    version_message: Optional[str] = None
    version_when: Optional[datetime] = None
    version_by: Optional[str] = None
    
    # Hierarchy
    parent_id: Optional[str] = None
    parent_title: Optional[str] = None
    ancestors: Optional[List[Dict[str, Any]]] = None
    
    # URLs
    web_ui_url: Optional[str] = None
    edit_url: Optional[str] = None
    tinyui_url: Optional[str] = None
    
    # Timestamps
    created_date: Optional[datetime] = None
    last_updated: Optional[datetime] = None
    
    # Additional metadata
    labels: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            'id': self.id,
            'type': self.type,
            'status': self.status,
            'title': self.title,
            'space_key': self.space_key,
            'space_name': self.space_name,
            'body_storage': self.body_storage,
            'body_view': self.body_view,
            'version_number': self.version_number,
            'parent_id': self.parent_id,
            'web_ui_url': self.web_ui_url,
            'created_date': self.created_date.isoformat() if self.created_date else None,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None,
            'labels': self.labels
        }
    
    @classmethod
    def from_api_response(cls, data: Dict[str, Any]) -> 'ConfluencePage':
        """Create ConfluencePage from API response."""
        # Implementation details for parsing API response
        pass
```

### ConfluencePageMeta Model

```python
@dataclass
class ConfluencePageMeta:
    """Lightweight page metadata for operations."""
    
    title: str
    space_key: str
    parent_id: Optional[str] = None
    body: Optional[str] = None
    representation: str = "storage"
    labels: Optional[List[str]] = None
```

### ConfluenceBatchResult Model

```python
@dataclass
class ConfluenceBatchResult:
    """Results from batch operations."""
    
    total_requested: int
    successful: int
    failed: int
    pages: List[ConfluencePage]
    errors: List[Dict[str, str]]  # page_id -> error message
    
    def success_rate(self) -> float:
        """Calculate success rate."""
        return self.successful / self.total_requested if self.total_requested > 0 else 0.0
```

### ConfluenceSearchResult Model

```python
@dataclass
class ConfluenceSearchResult:
    """Search operation results."""
    
    cql_query: str
    total_results: int
    limit: int
    pages: List[ConfluencePage]
    has_more: bool
    
    def __len__(self) -> int:
        return len(self.pages)
```

### ConfluenceImage Model

```python
@dataclass
class ConfluenceImage:
    """Represents an image found in Confluence content."""
    
    url: str                    # Full image URL
    filename: Optional[str] = None           # Original filename
    attachment_id: Optional[str] = None      # Attachment ID if available
    alt_text: Optional[str] = None          # Alt text
    width: Optional[int] = None             # Image width in pixels
    height: Optional[int] = None            # Image height in pixels
    content_type: Optional[str] = None      # MIME type (image/png, image/jpeg, etc.)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            'url': self.url,
            'filename': self.filename,
            'attachment_id': self.attachment_id,
            'alt_text': self.alt_text,
            'width': self.width,
            'height': self.height,
            'content_type': self.content_type
        }
```

## Error Handling

### Exception Hierarchy

```python
class ConfluenceServiceException(Exception):
    """Base exception for Confluence service."""
    pass

class ConfluenceAuthenticationError(ConfluenceServiceException):
    """Authentication failed."""
    pass

class ConfluencePageNotFoundError(ConfluenceServiceException):
    """Page not found."""
    pass

class ConfluencePermissionError(ConfluenceServiceException):
    """Insufficient permissions."""
    pass

class ConfluenceValidationError(ConfluenceServiceException):
    """Invalid input data."""
    pass

class ConfluenceRateLimitError(ConfluenceServiceException):
    """Rate limit exceeded."""
    pass

class ConfluenceBatchOperationError(ConfluenceServiceException):
    """Batch operation failed."""
    def __init__(self, message: str, partial_results: List[Any]):
        super().__init__(message)
        self.partial_results = partial_results
```

### Error Handling Patterns

```python
from asgiref.sync import sync_to_async

# Pattern 1: Graceful degradation
async def get_page_with_fallback(page_id: str) -> Optional[ConfluencePage]:
    """Get page with graceful fallback."""
    cache_service = ConfluenceCacheService()
    
    try:
        # Try from cache first (wrap sync call for async context)
        get_page_async = sync_to_async(cache_service.get_page, thread_sensitive=False)
        cached = await get_page_async(page_id)
        if cached:
            return cached
        
        # Fetch from API
        page = await confluence_service.get_page_by_id_async(page_id)
        
        # Cache for future use (wrap sync call for async context)
        if page:
            set_page_async = sync_to_async(cache_service.set_page, thread_sensitive=False)
            await set_page_async(page)
        
        return page
        
    except ConfluencePageNotFoundError:
        logger.warning(f"Page {page_id} not found")
        return None
    except ConfluenceServiceException as e:
        logger.error(f"Confluence error: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return None

# Pattern 2: Retry with exponential backoff
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception_type(ConfluenceRateLimitError)
)
async def resilient_update_page(page_id: str, **kwargs) -> ConfluencePage:
    """Update page with automatic retry on rate limits."""
    return await confluence_service.update_page_async(page_id, **kwargs)

# Pattern 3: Batch operation error handling
async def batch_create_pages_safe(
    pages_meta: List[ConfluencePageMeta]
) -> ConfluenceBatchResult:
    """Batch create with per-item error tracking."""
    successful = []
    errors = []
    
    for meta in pages_meta:
        try:
            page = await confluence_service.create_page_async(
                space_key=meta.space_key,
                title=meta.title,
                body=meta.body,
                parent_id=meta.parent_id
            )
            if page:
                successful.append(page)
        except Exception as e:
            errors.append({
                'title': meta.title,
                'error': str(e)
            })
    
    return ConfluenceBatchResult(
        total_requested=len(pages_meta),
        successful=len(successful),
        failed=len(errors),
        pages=successful,
        errors=errors
    )
```

## Performance Optimization

### Caching Strategy

```python
import json
import hashlib
import logging
from typing import Optional, List
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    safe_cache_delete
)

logger = logging.getLogger(__name__)

class ConfluenceCacheService:
    """Redis-based caching for Confluence data using safe cache utilities."""
    
    def __init__(self):
        # Load cache TTL from configuration service
        config_service = ConfigurationService()
        self.default_ttl = config_service.get_value(
            'confluence_config', 
            'cache.ttl', 
            3600  # Default: 1 hour
        )
        self.cache_enabled = config_service.get_value(
            'confluence_config',
            'cache.enabled',
            True  # Default: enabled
        )
    
    def get_page(self, page_id: str) -> Optional[ConfluencePage]:
        """Get cached page."""
        if not self.cache_enabled:
            return None
            
        key = f"confluence:page:{page_id}"
        cached_data = safe_cache_get(key)
        
        if cached_data:
            try:
                if isinstance(cached_data, str):
                    return ConfluencePage.from_dict(json.loads(cached_data))
                elif isinstance(cached_data, dict):
                    return ConfluencePage.from_dict(cached_data)
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Failed to deserialize cached page {page_id}: {e}")
                # Invalidate corrupted cache entry
                safe_cache_delete(key)
        
        return None
    
    def set_page(
        self, 
        page: ConfluencePage, 
        ttl: Optional[int] = None
    ) -> bool:
        """Cache page data."""
        if not self.cache_enabled:
            return False
            
        key = f"confluence:page:{page.id}"
        page_dict = page.to_dict()
        
        return safe_cache_set(
            key,
            page_dict,
            timeout=ttl or self.default_ttl
        )
    
    def invalidate_page(self, page_id: str) -> bool:
        """Invalidate cached page."""
        key = f"confluence:page:{page_id}"
        return safe_cache_delete(key)
    
    def get_search_results(self, cql: str) -> Optional[List[ConfluencePage]]:
        """Get cached search results."""
        if not self.cache_enabled:
            return None
            
        key = f"confluence:search:{hashlib.md5(cql.encode()).hexdigest()}"
        cached_data = safe_cache_get(key)
        
        if cached_data:
            try:
                if isinstance(cached_data, list):
                    return [ConfluencePage.from_dict(p) for p in cached_data]
                elif isinstance(cached_data, str):
                    pages_data = json.loads(cached_data)
                    return [ConfluencePage.from_dict(p) for p in pages_data]
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Failed to deserialize cached search results: {e}")
                # Invalidate corrupted cache entry
                safe_cache_delete(key)
        
        return None
    
    def set_search_results(
        self,
        cql: str,
        pages: List[ConfluencePage],
        ttl: int = 300  # 5 minutes for search results
    ) -> bool:
        """Cache search results."""
        if not self.cache_enabled:
            return False
            
        key = f"confluence:search:{hashlib.md5(cql.encode()).hexdigest()}"
        pages_data = [p.to_dict() for p in pages]
        
        return safe_cache_set(key, pages_data, timeout=ttl)
```

### Batch Processing Optimization

```python
from asgiref.sync import sync_to_async

async def optimized_batch_get_pages(
    page_ids: List[str],
    use_cache: bool = True,
    batch_size: int = 50
) -> List[ConfluencePage]:
    """
    Optimized batch fetch with caching and concurrency control.
    Note: Cache operations are synchronous, so we wrap them for async contexts.
    """
    cache_service = ConfluenceCacheService()
    
    # Step 1: Try to get from cache
    cached_pages = {}
    uncached_ids = []
    
    if use_cache:
        # Wrap sync cache calls for async context
        get_page_async = sync_to_async(cache_service.get_page, thread_sensitive=False)
        
        for page_id in page_ids:
            cached_page = await get_page_async(page_id)
            if cached_page:
                cached_pages[page_id] = cached_page
            else:
                uncached_ids.append(page_id)
    else:
        uncached_ids = page_ids
    
    logger.info(f"Cache hit: {len(cached_pages)}/{len(page_ids)} pages")
    
    # Step 2: Fetch uncached pages from API
    if uncached_ids:
        fetched_pages = await confluence_service.batch_get_pages_async(
            uncached_ids,
            batch_size=batch_size
        )
        
        # Step 3: Cache newly fetched pages
        # Wrap sync cache calls for async context
        set_page_async = sync_to_async(cache_service.set_page, thread_sensitive=False)
        
        for page in fetched_pages:
            if page:
                await set_page_async(page)
                cached_pages[page.id] = page
    
    # Step 4: Return in original order
    return [cached_pages.get(pid) for pid in page_ids if pid in cached_pages]
```

### Connection Pooling

```python
# In confluence_base_service.py
def __init__(self):
    """Initialize with connection pooling."""
    if self._initialized_flags.get(self.__class__, False):
        return
    
    # Configure requests session with connection pooling
    session = requests.Session()
    adapter = HTTPAdapter(
        pool_connections=10,
        pool_maxsize=20,
        max_retries=3,
        pool_block=False
    )
    session.mount('https://', adapter)
    session.mount('http://', adapter)
    
    # Initialize Confluence client with custom session
    self._confluence = Confluence(
        url=settings.CONFLUENCE_SERVER,
        username=settings.CONFLUENCE_EMAIL,
        password=settings.CONFLUENCE_API_TOKEN,
        cloud=True,
        session=session
    )
    
    self._initialized_flags[self.__class__] = True
```

## Testing Strategy

### Unit Tests

```python
# tests/test_base_service.py
import pytest
from qm_app.services.confluence_service import ConfluenceBaseService

class TestConfluenceBaseService:
    """Unit tests for ConfluenceBaseService."""
    
    def test_singleton_pattern(self):
        """Test singleton pattern implementation."""
        service1 = ConfluenceBaseService()
        service2 = ConfluenceBaseService()
        assert service1 is service2
    
    def test_initialization(self):
        """Test service initialization."""
        service = ConfluenceBaseService()
        assert service._confluence is not None
        assert service._initialized_flags[ConfluenceBaseService] is True
    
    def test_usage_stats(self):
        """Test usage statistics tracking."""
        service = ConfluenceBaseService()
        stats = service.get_usage_stats()
        assert 'operations_count' in stats
        assert 'duration_seconds' in stats
    
    @pytest.mark.asyncio
    async def test_retry_operation(self):
        """Test retry mechanism."""
        service = ConfluenceBaseService()
        
        call_count = 0
        async def flaky_operation():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary error")
            return "success"
        
        result = await service.retry_operation_async(
            flaky_operation,
            max_retries=3,
            operation_name="test_operation"
        )
        
        assert result == "success"
        assert call_count == 3
```

### Integration Tests

```python
# tests/test_page_operations.py
import pytest
from qm_app.services.confluence_service import ConfluenceService

class TestPageOperations:
    """Integration tests for page operations."""
    
    @pytest.fixture
    def service(self):
        """Get service instance."""
        return ConfluenceService()
    
    @pytest.fixture
    def test_space_key(self):
        """Test space key."""
        return "TEST"
    
    @pytest.mark.asyncio
    async def test_create_and_delete_page(self, service, test_space_key):
        """Test page creation and deletion."""
        # Create page
        page = await service.create_page_async(
            space_key=test_space_key,
            title="Test Page",
            body="<p>Test content</p>"
        )
        
        assert page is not None
        assert page.title == "Test Page"
        assert page.space_key == test_space_key
        
        # Delete page
        deleted = await service.delete_page_async(page.id)
        assert deleted is True
    
    @pytest.mark.asyncio
    async def test_update_page(self, service, test_space_key):
        """Test page update."""
        # Create page
        page = await service.create_page_async(
            space_key=test_space_key,
            title="Test Update Page",
            body="<p>Original content</p>"
        )
        
        # Update page
        updated_page = await service.update_page_async(
            page_id=page.id,
            body="<p>Updated content</p>"
        )
        
        assert updated_page is not None
        assert updated_page.version_number > page.version_number
        
        # Cleanup
        await service.delete_page_async(page.id)
    
    @pytest.mark.asyncio
    async def test_search_pages(self, service, test_space_key):
        """Test page search."""
        # Create test pages
        pages = []
        for i in range(3):
            page = await service.create_page_async(
                space_key=test_space_key,
                title=f"Search Test {i}",
                body=f"<p>Content {i}</p>"
            )
            pages.append(page)
        
        # Search for pages
        cql = f"space = {test_space_key} and title ~ 'Search Test'"
        results = await service.search_pages_async(cql, limit=10)
        
        assert len(results) >= 3
        
        # Cleanup
        for page in pages:
            await service.delete_page_async(page.id)
    
    @pytest.mark.asyncio
    async def test_batch_operations(self, service, test_space_key):
        """Test batch page fetching."""
        # Create test pages
        created_pages = []
        for i in range(5):
            page = await service.create_page_async(
                space_key=test_space_key,
                title=f"Batch Test {i}",
                body=f"<p>Content {i}</p>"
            )
            created_pages.append(page)
        
        # Batch fetch
        page_ids = [p.id for p in created_pages]
        fetched_pages = await service.batch_get_pages_async(page_ids)
        
        assert len(fetched_pages) == 5
        
        # Cleanup
        for page in created_pages:
            await service.delete_page_async(page.id)
```

### Performance Tests

```python
# tests/test_performance.py
import pytest
import time
from qm_app.services.confluence_service import ConfluenceService

class TestPerformance:
    """Performance tests for Confluence service."""
    
    @pytest.mark.asyncio
    async def test_batch_performance(self):
        """Test batch operation performance."""
        service = ConfluenceService()
        
        # Create 50 test pages
        page_ids = []
        for i in range(50):
            page = await service.create_page_async(
                space_key="TEST",
                title=f"Perf Test {i}",
                body=f"<p>Content {i}</p>"
            )
            page_ids.append(page.id)
        
        # Test batch fetch performance
        start_time = time.time()
        fetched_pages = await service.batch_get_pages_async(page_ids)
        duration = time.time() - start_time
        
        assert len(fetched_pages) == 50
        assert duration < 30  # Should complete within 30 seconds
        
        print(f"Batch fetch of 50 pages completed in {duration:.2f} seconds")
        print(f"Average: {duration/50:.2f} seconds per page")
        
        # Cleanup
        for page_id in page_ids:
            await service.delete_page_async(page_id)
    
    @pytest.mark.asyncio
    async def test_cache_performance(self):
        """Test caching performance improvement."""
        service = ConfluenceService()
        
        # Create test page
        page = await service.create_page_async(
            space_key="TEST",
            title="Cache Test",
            body="<p>Test content</p>"
        )
        
        # First fetch (not cached)
        start_time = time.time()
        page1 = await service.get_page_by_id_async(page.id)
        first_duration = time.time() - start_time
        
        # Second fetch (cached)
        start_time = time.time()
        page2 = await service.get_page_by_id_async(page.id)
        second_duration = time.time() - start_time
        
        # Cache should be significantly faster
        assert second_duration < first_duration
        print(f"First fetch: {first_duration:.3f}s, Cached fetch: {second_duration:.3f}s")
        print(f"Speed improvement: {first_duration/second_duration:.1f}x")
        
        # Cleanup
        await service.delete_page_async(page.id)
```

## Usage Examples

### Example 1: Basic Page Operations

```python
import asyncio
from qm_app.services.confluence_service import ConfluenceService

async def basic_page_operations():
    """Basic page CRUD operations."""
    service = ConfluenceService()
    
    try:
        # Create a new page
        page = await service.create_page_async(
            space_key="TEAM",
            title="My Test Page",
            body="<p>This is the page content</p>",
            parent_id="123456"  # Optional parent page
        )
        print(f"Created page: {page.title} (ID: {page.id})")
        
        # Get page by ID
        fetched_page = await service.get_page_by_id_async(
            page.id,
            expand=['body.storage', 'version', 'ancestors']
        )
        print(f"Fetched page version: {fetched_page.version_number}")
        
        # Update page
        updated_page = await service.update_page_async(
            page_id=page.id,
            body="<p>Updated content</p>"
        )
        print(f"Updated page to version: {updated_page.version_number}")
        
        # Delete page
        deleted = await service.delete_page_async(page.id)
        print(f"Page deleted: {deleted}")
        
    except Exception as e:
        print(f"Error: {str(e)}")
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(basic_page_operations())
```

### Example 2: Search and Content Operations

```python
async def search_and_content_operations():
    """Search pages and manipulate content."""
    service = ConfluenceService()
    
    try:
        # Search for pages
        cql = "space = TEAM and title ~ 'QA Plan'"
        pages = await service.search_pages_async(cql, limit=10)
        print(f"Found {len(pages)} pages")
        
        for page in pages:
            print(f"- {page.title} (ID: {page.id})")
            
            # Access page content directly from the page object
            if page.body_storage:
                print(f"  Content length: {len(page.body_storage)} characters")
        
        # Get child pages
        parent_id = "123456"
        children = await service.get_child_pages_async(parent_id)
        print(f"Parent page has {len(children)} children")
        
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(search_and_content_operations())
```

### Example 3: Batch Operations

```python
async def batch_operations_example():
    """Batch processing for efficiency."""
    service = ConfluenceService()
    
    try:
        # Batch fetch multiple pages
        page_ids = ["123456", "123457", "123458", "123459"]
        pages = await service.batch_get_pages_async(
            page_ids,
            expand=['body.storage', 'version'],
            batch_size=50
        )
        
        print(f"Fetched {len(pages)} pages")
        
        # Process pages
        for page in pages:
            if page:
                print(f"- {page.title}: Version {page.version_number}")
            else:
                print("- Failed to fetch page")
        
        # Batch create pages (custom implementation)
        pages_to_create = [
            {"title": "Page 1", "body": "<p>Content 1</p>"},
            {"title": "Page 2", "body": "<p>Content 2</p>"},
            {"title": "Page 3", "body": "<p>Content 3</p>"}
        ]
        
        created_pages = []
        for page_data in pages_to_create:
            page = await service.create_page_async(
                space_key="TEAM",
                title=page_data["title"],
                body=page_data["body"]
            )
            created_pages.append(page)
        
        print(f"Created {len(created_pages)} pages")
        
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(batch_operations_example())
```

### Example 4: Error Handling and Retry

```python
from tenacity import retry, stop_after_attempt, wait_exponential

async def resilient_operations_example():
    """Operations with error handling and retry."""
    service = ConfluenceService()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def create_page_with_retry(title: str):
        """Create page with automatic retry."""
        return await service.create_page_async(
            space_key="TEAM",
            title=title,
            body="<p>Content</p>"
        )
    
    try:
        # Create page with retry
        page = await create_page_with_retry("Resilient Page")
        print(f"Created page: {page.id}")
        
        # Access content directly from page object
        content = page.body_storage or "<p>Default content</p>"
        print(f"Content fetched: {len(content)} characters")
        
        # Update with fallback
        try:
            updated = await service.update_page_async(
                page_id=page.id,
                body=content + "<p>Additional content</p>"
            )
            print(f"Updated to version: {updated.version_number}")
        except Exception as e:
            print(f"Failed to update: {str(e)}")
        
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(resilient_operations_example())
```

### Example 5: Working with Page Hierarchy

```python
async def page_hierarchy_example():
    """Working with page parent-child relationships."""
    service = ConfluenceService()
    
    try:
        # Create parent page
        parent = await service.create_page_async(
            space_key="TEAM",
            title="Parent Page",
            body="<p>This is the parent page</p>"
        )
        print(f"Created parent: {parent.title} (ID: {parent.id})")
        
        # Create child pages
        children = []
        for i in range(3):
            child = await service.create_page_async(
                space_key="TEAM",
                title=f"Child Page {i+1}",
                body=f"<p>This is child page {i+1}</p>",
                parent_id=parent.id
            )
            children.append(child)
            print(f"Created child: {child.title} (ID: {child.id})")
        
        # Fetch all children
        fetched_children = await service.get_child_pages_async(parent.id)
        print(f"Parent has {len(fetched_children)} children")
        
        # Get page with ancestors
        child_with_ancestors = await service.get_page_by_id_async(
            children[0].id,
            expand=['ancestors']
        )
        print(f"Ancestors: {[a['title'] for a in child_with_ancestors.ancestors]}")
        
        # Cleanup
        for child in children:
            await service.delete_page_async(child.id)
        await service.delete_page_async(parent.id)
        
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(page_hierarchy_example())
```

### Example 6: Reading Content from URL and Extracting Images

```python
import asyncio
from qm_app.services.confluence_service import ConfluenceService
from qm_app.services.confluence_service.utils.url_parser import (
    extract_page_id_from_url,
    parse_confluence_url,
    validate_confluence_url
)
from qm_app.services.confluence_service.utils.image_extractor import (
    extract_all_images,
    ConfluenceImage
)

async def read_content_from_url_example():
    """Read Confluence page content from URL and extract images."""
    service = ConfluenceService()
    
    try:
        # Example URL
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156+Create+Reports+Using+MDX+Data+Sources+in+Workstation'
        
        # Validate URL
        if not validate_confluence_url(url):
            print(f"Invalid Confluence URL: {url}")
            return
        
        # Parse URL to extract information
        parsed = parse_confluence_url(url)
        print(f"Parsed URL:")
        print(f"  Page ID: {parsed['page_id']}")
        print(f"  Space Key: {parsed['space_key']}")
        print(f"  Page Title: {parsed['page_title']}")
        print(f"  Base URL: {parsed['base_url']}")
        
        # Method 1: Get page directly from URL
        page = await service.get_page_by_url_async(
            url,
            expand=['body.storage', 'body.view', 'version']
        )
        
        if not page:
            print("Page not found or access denied")
            return
        
        print(f"\nPage Retrieved:")
        print(f"  Title: {page.title}")
        print(f"  ID: {page.id}")
        print(f"  Version: {page.version_number}")
        print(f"  Web UI URL: {page.web_ui_url}")
        
        # Get page content
        if page.body_storage:
            print(f"\nStorage Content Length: {len(page.body_storage)} characters")
        
        if page.body_view:
            print(f"View Content Length: {len(page.body_view)} characters")
        
        # Method 2: Extract page ID and use it directly
        page_id = extract_page_id_from_url(url)
        if page_id:
            page_by_id = await service.get_page_by_id_async(
                page_id,
                expand=['body.storage', 'body.view']
            )
            print(f"\nRetrieved by ID: {page_by_id.title if page_by_id else 'Not found'}")
        
        # Extract images from the page using attachments API
        print(f"\nExtracting Images:")
        images = await service.extract_images_from_page_async(
            page.id,
            start=0,
            limit=50
        )
        
        print(f"Found {len(images)} image(s)")
        for i, img in enumerate(images, 1):
            print(f"\n  Image {i}:")
            print(f"    Filename: {img.filename}")
            print(f"    URL: {img.url}")
            print(f"    Attachment ID: {img.attachment_id}")
            print(f"    Alt Text: {img.alt_text}")
            if img.width and img.height:
                print(f"    Dimensions: {img.width}x{img.height}")
        
        # Alternative: Extract images directly from content
        if page.body_storage or page.body_view:
            images_from_content = extract_all_images(
                storage_content=page.body_storage,
                view_content=page.body_view,
                base_url=parsed['base_url']
            )
            print(f"\nExtracted {len(images_from_content)} image(s) from content")
        
        # Access content directly from page object
        print(f"\nContent Formats:")
        print(f"  Storage format: {len(page.body_storage) if page.body_storage else 0} chars")
        print(f"  View format: {len(page.body_view) if page.body_view else 0} chars")
        
    except ValueError as e:
        print(f"URL validation error: {str(e)}")
    except Exception as e:
        print(f"Error: {str(e)}")
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(read_content_from_url_example())
```

---

## Dependencies

### Required Packages

```python
# requirements.txt
atlassian-python-api>=3.41.0  # Confluence API client
aiohttp>=3.9.0  # Async HTTP client
requests>=2.31.0  # HTTP client with connection pooling
tenacity>=8.2.0  # Retry mechanisms
redis>=5.0.0  # Caching
asyncio  # Async support (built-in)
```

### Configuration Validation

The configuration validation should be performed in the service initialization. Since `JIRA_API_TOKEN` is already validated in `settings.py` (raises `ValueError` if not set), and `CONFLUENCE_API_TOKEN` and `CONFLUENCE_EMAIL` are derived from JIRA settings, the validation focuses on Confluence-specific settings:

```python
# In confluence_base_service.py
from django.conf import settings

def validate_configuration():
    """Validate required Confluence configuration settings."""
    # CONFLUENCE_API_TOKEN and CONFLUENCE_EMAIL are derived from JIRA settings
    # JIRA_API_TOKEN is already validated in settings.py
    
    # Validate CONFLUENCE_SERVER
    if not settings.CONFLUENCE_SERVER:
        raise ValueError("CONFLUENCE_SERVER is not set in Django settings")
    
    # Validate server URL format
    if not settings.CONFLUENCE_SERVER.startswith(('http://', 'https://')):
        raise ValueError("CONFLUENCE_SERVER must start with http:// or https://")
    
    # Validate that credentials are available (should already be set via JIRA settings)
    if not settings.CONFLUENCE_API_TOKEN:
        raise ValueError("CONFLUENCE_API_TOKEN is not set (derived from JIRA_API_TOKEN)")
    
    if not settings.CONFLUENCE_EMAIL:
        raise ValueError("CONFLUENCE_EMAIL is not set (derived from JIRA_EMAIL)")
```

**Note**: The validation can be called during service initialization to ensure all required settings are properly configured before attempting to connect to Confluence.

---

## Monitoring and Logging

### Logging Configuration

```python
# In qm_app/utils/logger.py
confluence_logger = get_logger(
    module_name='confluence_service',
    log_file='confluence_service.log'
)
```

### Usage Monitoring

```python
def log_operation_metrics(self, operation_name: str, duration: float, success: bool):
    """Log operation metrics for monitoring."""
    self._operation_count += 1
    
    metrics = {
        'operation': operation_name,
        'duration_ms': duration * 1000,
        'success': success,
        'timestamp': time.time()
    }
    
    if success:
        confluence_logger.info(f"Operation succeeded: {operation_name} in {duration:.3f}s")
    else:
        confluence_logger.error(f"Operation failed: {operation_name}")
    
    # Could also send to monitoring system (e.g., Prometheus, DataDog)
    # self.metrics_client.record(metrics)
```

---

## Migration and Deployment

### Migration Checklist

1. **Environment Setup**
   - [ ] Verify `JIRA_API_TOKEN` is set in environment variables (shared with Confluence)
   - [ ] Verify `JIRA_EMAIL` is set in environment variables (shared with Confluence)
   - [ ] Configure `CONFLUENCE_SERVER` URL in environment variables (or use default)
   - [ ] Verify settings are properly loaded in `quality_management/settings.py`

2. **Configuration File Setup**
   - [ ] Create `config/confluence_config.yaml` with performance and caching settings
   - [ ] Configure performance settings (request_timeout, max_concurrent, batch_size, retry_attempts)
   - [ ] Configure caching settings (ttl, enabled)
   - [ ] Verify configuration loads correctly using `ConfigurationService`

3. **Code Integration**
   - [ ] Install `atlassian-python-api` package
   - [ ] Create service files (base_service, service, models)
   - [ ] Update service code to use `ConfigurationService` for performance/caching settings
   - [ ] Add logging configuration
   - [ ] Implement error handling

4. **Testing**
   - [ ] Run unit tests
   - [ ] Run integration tests with test space
   - [ ] Perform performance testing
   - [ ] Validate caching behavior

5. **Deployment**
   - [ ] Deploy to staging environment
   - [ ] Monitor logs and metrics
   - [ ] Perform smoke tests
   - [ ] Deploy to production

### Deployment Commands

```bash
# Activate conda environment
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations (if any)
python manage.py migrate

# Run tests
pytest qm_app/services/confluence_service/tests/

# Start application
docker compose up -d --build
```

---

## Appendix

### A. CQL (Confluence Query Language) Examples

```python
# Search by space and title
cql = "space = TEAM and title ~ 'QA Plan'"

# Search by label
cql = "label = qa-automation"

# Search by creator
cql = "creator = currentUser()"

# Search with date range
cql = "created >= '2024-01-01' and created <= '2024-12-31'"

# Complex query
cql = """
space = TEAM 
and type = page 
and title ~ 'QA' 
and created >= '2024-01-01'
order by created desc
"""
```

### B. Content Format Examples

**Storage Format (for API operations):**
```html
<ac:structured-macro ac:name="info">
  <ac:rich-text-body>
    <p>This is an info panel</p>
  </ac:rich-text-body>
</ac:structured-macro>
```

**View Format (rendered HTML):**
```html
<div class="confluence-information-macro">
  <p>This is an info panel</p>
</div>
```

### C. Rate Limiting Guidelines

- **Cloud**: 200 requests per minute per API token
- **Server**: Varies by installation settings
- **Best Practice**: Use batch operations and caching to minimize API calls

---

## Change Log

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2024-11-14 | AI Assistant | Initial design document |

---

## References

1. [Atlassian Python API Documentation](https://atlassian-python-api.readthedocs.io/)
2. [Confluence REST API Reference](https://developer.atlassian.com/cloud/confluence/rest/v1/intro/)
3. [Confluence Query Language (CQL)](https://developer.atlassian.com/server/confluence/advanced-searching-using-cql/)
4. Django Project Settings: `quality_management/settings.py`
5. Jira Base Service: `qm_app/services/jira_service/jira_base_service.py`

