# Get Page By ID Refactor - TDD Design Plan

## 1. Overview

### 1.1 Objective

Refactor `ConfluenceService.get_page_by_id_async()` to **optionally** invoke `extract_content_async()` and return an **enriched** `ConfluencePage` object that includes the extracted content. This completes the end-to-end content extraction workflow:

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

### 1.2 Scope

| In Scope | Out of Scope |
|----------|--------------|
| Extend `ConfluencePage` model with optional `extracted_content` field | Re-implementing pure extraction functions |
| Add optional `extract_content` parameter to `get_page_by_id_async` | Changes to `extract_content_async` internals |
| Integration between page retrieval and content extraction | New extraction types beyond current design |
| Backward compatibility with existing consumers | Breaking changes to existing API contracts |

### 1.3 Key Design Principles

- **Backward Compatible**: Default behavior unchanged; extraction is opt-in
- **Composable**: Uses existing `extract_content_async()` method
- **Immutable**: Returns new enriched `ConfluencePage` object
- **Functional**: Pure transformation from page data + extraction result
- **Configuration-Driven**: Respects existing extraction configuration

---

## 2. Architecture

### 2.1 Updated Data Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ConfluenceService                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  get_page_by_id_async(page_id, expand, use_cache, extract_content=True)    │
│                │                                                             │
│                ▼                                                             │
│  ┌───────────────────────────────────────────────────────────────────┐      │
│  │ 1. Fetch Page from API / Cache                                     │      │
│  │    - Existing logic unchanged                                      │      │
│  │    - Returns ConfluencePage with body_storage                      │      │
│  └───────────────────────────────────────────────────────────────────┘      │
│                │                                                             │
│                ▼                                                             │
│  ┌───────────────────────────────────────────────────────────────────┐      │
│  │ 2. Conditional: If extract_content=True                            │      │
│  │    - Build ContentExtractionRequest from page                      │      │
│  │    - Call extract_content_async(request)                           │      │
│  │    - Returns ExtractedPageContent                                  │      │
│  └───────────────────────────────────────────────────────────────────┘      │
│                │                                                             │
│                ▼                                                             │
│  ┌───────────────────────────────────────────────────────────────────┐      │
│  │ 3. Build Enriched ConfluencePage                                   │      │
│  │    - attach_extracted_content(page, extracted_content)             │      │
│  │    - Returns ConfluencePage with extracted_content field populated │      │
│  └───────────────────────────────────────────────────────────────────┘      │
│                │                                                             │
│                ▼                                                             │
│       ConfluencePage (with optional extracted_content)                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Module Dependencies

```
confluence_service.py
├── get_page_by_id_async()          # Modified - adds extract_content parameter
│   ├── (existing) _get_page()      # Unchanged
│   ├── (new) extract_content_async()  # Reused from EXTRACT_CONTENT_ASYNC_TDD_PLAN
│   └── (new) _attach_extracted_content()  # Pure function
├── models/
│   ├── confluence_page_model.py    # Modified - adds extracted_content field
│   └── extracted_content_models.py # Unchanged - ExtractedPageContent reused
└── content_extraction/
    └── (all modules unchanged)     # Reused via extract_content_async
```

---

## 3. Data Model Changes

### 3.1 ConfluencePage Model Enhancement

The `ConfluencePage` model needs to include an optional `extracted_content` field:

```python
# File: qm_app/services/confluence_service/models/confluence_page_model.py

from dataclasses import dataclass, replace
from typing import Optional, Dict, Any, List, TYPE_CHECKING
from datetime import datetime

# Avoid circular import
if TYPE_CHECKING:
    from qm_app.services.confluence_service.models.extracted_content_models import (
        ExtractedPageContent,
    )


@dataclass
class ConfluencePage:
    """
    Complete Confluence page representation.
    
    Enhanced with optional extracted_content field for enriched pages.
    """

    # Core identifiers
    id: str
    type: str  # 'page' or 'blogpost'
    status: str  # 'current' or 'trashed'

    # Page metadata
    title: str
    space_key: str
    space_name: Optional[str] = None

    # Content
    body_storage: Optional[str] = None  # Storage format (HTML)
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

    # =============================================================================
    # NEW: Extracted Content (populated when extract_content=True)
    # =============================================================================
    extracted_content: Optional['ExtractedPageContent'] = None
    """
    Extracted content from the page body.
    
    Populated when get_page_by_id_async() is called with extract_content=True.
    Contains:
        - plain_text: HTML stripped to readable text
        - images: List of ExtractedImage objects
        - urls: List of ExtractedUrl objects
        - tables: List of ExtractedTable objects
    
    Reference: EXTRACT_CONTENT_ASYNC_TDD_PLAN.md, CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md
    """

    # ... (existing methods to_dict, from_dict, from_api_response unchanged)
    
    def with_extracted_content(
        self,
        extracted_content: 'ExtractedPageContent'
    ) -> 'ConfluencePage':
        """
        Return a new ConfluencePage with extracted_content attached.
        
        Pure function: Does not mutate self, returns new instance.
        
        Args:
            extracted_content: The extracted content to attach
            
        Returns:
            New ConfluencePage instance with extracted_content populated
        """
        return replace(self, extracted_content=extracted_content)

    @property
    def has_extracted_content(self) -> bool:
        """Check if page has extracted content attached."""
        return self.extracted_content is not None

    @property
    def plain_text(self) -> Optional[str]:
        """
        Convenience accessor for extracted plain text.
        
        Returns:
            Plain text content or None if not extracted
        """
        if self.extracted_content:
            return self.extracted_content.plain_text
        return None
```

### 3.2 ContentExtractionOptions (New)

A dataclass to configure extraction behavior within `get_page_by_id_async`:

```python
# File: qm_app/services/confluence_service/models/extracted_content_models.py (additions)

@dataclass(frozen=True)
class ContentExtractionOptions:
    """
    Options for content extraction in get_page_by_id_async.
    
    This allows fine-grained control over what content to extract
    when calling get_page_by_id_async with extract_content=True.
    
    Attributes:
        extract_plain_text: Extract plain text from HTML
        extract_images: Extract image URLs
        extract_urls: Extract mentioned URLs
        extract_tables: Extract tables as JSON
        store_images_to_minio: Store images to MinIO temporary storage
        use_cache: Use cached extraction results
    """
    extract_plain_text: bool = True
    extract_images: bool = True
    extract_urls: bool = True
    extract_tables: bool = True
    store_images_to_minio: bool = False
    use_cache: bool = True

    def to_extraction_request(self, page_id: str) -> 'ContentExtractionRequest':
        """
        Convert to ContentExtractionRequest for extract_content_async.
        
        Args:
            page_id: The page ID to extract content from
            
        Returns:
            ContentExtractionRequest with matching options
        """
        return ContentExtractionRequest(
            page_id=page_id,
            extract_plain_text=self.extract_plain_text,
            extract_images=self.extract_images,
            extract_urls=self.extract_urls,
            extract_tables=self.extract_tables,
            store_images_to_minio=self.store_images_to_minio,
            use_cache=self.use_cache,
        )
```

---

## 4. API Specification

### 4.1 Updated Method Signature

```python
# File: qm_app/services/confluence_service/confluence_service.py

async def get_page_by_id_async(
    self,
    page_id: str,
    expand: Optional[List[str]] = None,
    use_cache: bool = True,
    extract_content: bool = False,  # NEW
    extraction_options: Optional[ContentExtractionOptions] = None,  # NEW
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
                store_images_to_minio=True,
            )
        )
        
        # Convenience accessor
        print(page.plain_text)  # Same as page.extracted_content.plain_text
    """
```

### 4.2 Backward Compatibility Matrix

| Existing Call | New Behavior |
|---------------|--------------|
| `get_page_by_id_async("123")` | Unchanged, returns `ConfluencePage` without extracted_content |
| `get_page_by_id_async("123", expand=["version"])` | Unchanged |
| `get_page_by_id_async("123", use_cache=False)` | Unchanged |
| `get_page_by_id_async("123", extract_content=True)` | **New**: Returns `ConfluencePage` with `extracted_content` populated |

---

## 5. Skeleton Implementation

### 5.1 Updated confluence_service.py

```python
# File: qm_app/services/confluence_service/confluence_service.py (updated)

from typing import Optional, List
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionRequest,
    ContentExtractionOptions,
    ExtractedPageContent,
)
from qm_app.utils.logger import app_logger as logger


class ConfluenceService(ConfluenceBaseService):
    """High-level service for Confluence page and content operations."""

    async def get_page_by_id_async(
        self,
        page_id: str,
        expand: Optional[List[str]] = None,
        use_cache: bool = True,
        extract_content: bool = False,
        extraction_options: Optional[ContentExtractionOptions] = None,
    ) -> Optional[ConfluencePage]:
        """
        Get a Confluence page by ID with optional expansion and content extraction.
        
        See API Specification for full documentation.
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
                    # Fall through to extraction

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

            # =============================================================
            # NEW: Optional Content Extraction
            # =============================================================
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

    async def enrich_page_with_extraction(
        self,
        page: ConfluencePage,
        extraction_options: Optional[ContentExtractionOptions],
        use_cache: bool,
    ) -> ConfluencePage:
        """
        Enrich a ConfluencePage with extracted content.
        
        Pure function wrapper: Calls extract_content_async and attaches result.
        
        Args:
            page: The ConfluencePage to enrich
            extraction_options: Custom extraction options (or None for defaults)
            use_cache: Whether to use cache for extraction
            
        Returns:
            New ConfluencePage with extracted_content populated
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

            # Call extract_content_async
            extracted_content = await self.extract_content_async(request)

            if extracted_content:
                # Return new page with extracted content attached
                return page.with_extracted_content(extracted_content)
            else:
                logger.warning(f"Content extraction returned None for page {page.id}")
                return page

        except Exception as e:
            logger.error(f"Error during content extraction for page {page.id}: {e}")
            # Return original page on extraction failure (graceful degradation)
            return page
```

### 5.2 Updated to_dict / from_dict Methods

```python
# In confluence_page_model.py

def to_dict(self) -> Dict[str, Any]:
    """Convert to dictionary representation."""
    result = {
        'id': self.id,
        'type': self.type,
        'status': self.status,
        'title': self.title,
        'space_key': self.space_key,
        'space_name': self.space_name,
        'body_storage': self.body_storage,
        'body_view': self.body_view,
        'version_number': self.version_number,
        'version_message': self.version_message,
        'version_when': self.version_when.isoformat() if self.version_when else None,
        'version_by': self.version_by,
        'parent_id': self.parent_id,
        'parent_title': self.parent_title,
        'ancestors': self.ancestors,
        'web_ui_url': self.web_ui_url,
        'edit_url': self.edit_url,
        'tinyui_url': self.tinyui_url,
        'created_date': self.created_date.isoformat() if self.created_date else None,
        'last_updated': self.last_updated.isoformat() if self.last_updated else None,
        'labels': self.labels,
        'metadata': self.metadata,
    }
    
    # NEW: Include extracted_content if present
    if self.extracted_content:
        result['extracted_content'] = {
            'page_id': self.extracted_content.page_id,
            'title': self.extracted_content.title,
            'space_key': self.extracted_content.space_key,
            'plain_text': self.extracted_content.plain_text,
            'images': [
                {
                    'source_url': img.source_url,
                    'filename': img.filename,
                    'alt_text': img.alt_text,
                    'minio_url': img.minio_url,
                    'content_type': img.content_type,
                }
                for img in self.extracted_content.images
            ],
            'urls': [
                {
                    'url': url.url,
                    'text': url.text,
                    'url_type': url.url_type,
                }
                for url in self.extracted_content.urls
            ],
            'tables': [
                {
                    'headers': table.headers,
                    'rows': table.rows,
                    'raw_json': table.raw_json,
                }
                for table in self.extracted_content.tables
            ],
            'extraction_timestamp': self.extracted_content.extraction_timestamp,
        }
    else:
        result['extracted_content'] = None
    
    return result
```

---

## 6. Test Strategy

### 6.1 Test File Structure

```
qm_app/services/confluence_service/tests/
├── test_get_page_by_id_refactor.py      # New tests for this refactor
├── test_extract_content_async.py        # Existing (from previous plan)
└── debug_playground_enriched_page.py    # Manual verification
```

### 6.2 Test Matrix

| Test ID | Category | Description | Dependencies |
|---------|----------|-------------|--------------|
| **Happy Path** |
| HP-01 | Happy Path | get_page_by_id without extract_content (backward compat) | None |
| HP-02 | Happy Path | get_page_by_id with extract_content=True | extract_content_async |
| HP-03 | Happy Path | get_page_by_id with custom extraction_options | ContentExtractionOptions |
| HP-04 | Happy Path | Access extracted content via convenience accessors | ConfluencePage model |
| **Configuration Tests** |
| CF-01 | Config | extraction_options overrides default config | ContentExtractionOptions |
| CF-02 | Config | extract_content=False ignores extraction_options | None |
| **Negative Path** |
| NE-01 | Negative | Page not found with extract_content=True returns None | get_page_by_id_async |
| NE-02 | Negative | Extraction failure returns page without extracted_content | extract_content_async |
| NE-03 | Negative | Empty page_id with extract_content=True handles gracefully | Validation |
| **Edge Cases** |
| EC-01 | Edge Case | Page with empty body_storage still extracts (empty results) | html_parser |
| EC-02 | Edge Case | Cached page + extract_content=True still extracts | Cache + extraction |
| EC-03 | Edge Case | with_extracted_content returns new immutable instance | ConfluencePage |
| **Model Tests** |
| MD-01 | Model | ConfluencePage.with_extracted_content returns new instance | dataclass replace |
| MD-02 | Model | ConfluencePage.has_extracted_content property | None |
| MD-03 | Model | ConfluencePage.plain_text convenience accessor | None |
| MD-04 | Model | to_dict includes extracted_content when present | Serialization |
| MD-05 | Model | from_dict handles extracted_content (future) | Deserialization |

### 6.3 Detailed Test Cases

```python
# File: qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py

import pytest
from unittest.mock import Mock, AsyncMock, patch
from dataclasses import replace

from qm_app.services.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.confluence_page_model import ConfluencePage
from qm_app.services.confluence_service.models.extracted_content_models import (
    ExtractedPageContent,
    ExtractedImage,
    ExtractedUrl,
    ExtractedTable,
    ContentExtractionRequest,
    ContentExtractionOptions,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def mock_config_service():
    """Mock configuration service with default settings."""
    config_service = Mock()
    config_service.get_config.return_value = {
        "extraction": {
            "extract_plain_text": True,
            "extract_images": True,
            "extract_urls": True,
            "extract_tables": True,
        },
        "image_storage": {"enabled": False},
        "performance": {
            "max_concurrent_images": 5,
        },
    }
    return config_service


@pytest.fixture
def sample_page():
    """Sample ConfluencePage for testing."""
    return ConfluencePage(
        id="123456",
        type="page",
        status="current",
        title="Test Page",
        space_key="TEST",
        body_storage="<p>Hello World</p>",
    )


@pytest.fixture
def sample_extracted_content():
    """Sample ExtractedPageContent for testing."""
    return ExtractedPageContent(
        page_id="123456",
        title="Test Page",
        space_key="TEST",
        body_storage="<p>Hello World</p>",
        plain_text="Hello World",
        images=[
            ExtractedImage(source_url="https://example.com/img.png", filename="img.png"),
        ],
        urls=[
            ExtractedUrl(url="https://example.com", text="Example", url_type="external"),
        ],
        tables=[
            ExtractedTable(headers=["Col1"], rows=[{"Col1": "A"}], raw_json='{"headers":["Col1"],"rows":[{"Col1":"A"}]}'),
        ],
        extraction_timestamp="2026-01-23T08:00:00Z",
    )


# =============================================================================
# HP-01: Happy Path - Backward Compatibility
# =============================================================================

class TestBackwardCompatibility:
    """Tests for backward compatibility without extract_content."""

    @pytest.mark.asyncio
    async def test_hp01_get_page_without_extract_content(
        self, mock_config_service, sample_page
    ):
        """HP-01: get_page_by_id without extract_content returns page without extraction."""
        with patch(
            'qm_app.services.confluence_service.confluence_service.get_config_service',
            return_value=mock_config_service
        ):
            service = ConfluenceService()
            service._confluence = Mock()
            service._confluence.get_page_by_id = Mock(return_value={
                'id': '123456',
                'type': 'page',
                'status': 'current',
                'title': 'Test Page',
                'space': {'key': 'TEST'},
                'body': {'storage': {'value': '<p>Hello World</p>'}},
            })

            page = await service.get_page_by_id_async("123456")

            assert page is not None
            assert page.id == "123456"
            assert page.extracted_content is None  # Not extracted
            assert page.has_extracted_content is False


# =============================================================================
# HP-02: Happy Path - With Content Extraction
# =============================================================================

class TestWithContentExtraction:
    """Tests for get_page_by_id with extract_content=True."""

    @pytest.mark.asyncio
    async def test_hp02_get_page_with_extract_content(
        self, mock_config_service, sample_page, sample_extracted_content
    ):
        """HP-02: get_page_by_id with extract_content=True returns enriched page."""
        with patch(
            'qm_app.services.confluence_service.confluence_service.get_config_service',
            return_value=mock_config_service
        ):
            service = ConfluenceService()
            service._confluence = Mock()
            service._confluence.get_page_by_id = Mock(return_value={
                'id': '123456',
                'type': 'page',
                'status': 'current',
                'title': 'Test Page',
                'space': {'key': 'TEST'},
                'body': {'storage': {'value': '<p>Hello World</p>'}},
            })
            service._confluence.url = "https://confluence.example.com"
            
            # Mock extract_content_async
            service.extract_content_async = AsyncMock(return_value=sample_extracted_content)

            page = await service.get_page_by_id_async(
                "123456",
                extract_content=True
            )

            assert page is not None
            assert page.id == "123456"
            assert page.extracted_content is not None
            assert page.has_extracted_content is True
            assert page.extracted_content.plain_text == "Hello World"
            assert len(page.extracted_content.images) == 1
            assert len(page.extracted_content.urls) == 1
            assert len(page.extracted_content.tables) == 1
            
            # Verify extract_content_async was called
            service.extract_content_async.assert_called_once()

    @pytest.mark.asyncio
    async def test_hp03_get_page_with_custom_extraction_options(
        self, mock_config_service, sample_extracted_content
    ):
        """HP-03: get_page_by_id with custom extraction_options."""
        with patch(
            'qm_app.services.confluence_service.confluence_service.get_config_service',
            return_value=mock_config_service
        ):
            service = ConfluenceService()
            service._confluence = Mock()
            service._confluence.get_page_by_id = Mock(return_value={
                'id': '123456',
                'type': 'page',
                'status': 'current',
                'title': 'Test Page',
                'space': {'key': 'TEST'},
                'body': {'storage': {'value': '<p>Hello World</p>'}},
            })
            service._confluence.url = "https://confluence.example.com"
            service.extract_content_async = AsyncMock(return_value=sample_extracted_content)

            custom_options = ContentExtractionOptions(
                extract_plain_text=True,
                extract_images=False,  # Skip images
                extract_urls=False,    # Skip URLs
                extract_tables=True,
                store_images_to_minio=True,
            )

            page = await service.get_page_by_id_async(
                "123456",
                extract_content=True,
                extraction_options=custom_options,
            )

            assert page is not None
            assert page.has_extracted_content is True
            
            # Verify extraction request matches options
            call_args = service.extract_content_async.call_args
            request = call_args[0][0]
            assert request.extract_images is False
            assert request.extract_urls is False
            assert request.store_images_to_minio is True


# =============================================================================
# HP-04: Convenience Accessors
# =============================================================================

class TestConvenienceAccessors:
    """Tests for convenience accessors on ConfluencePage."""

    def test_hp04_plain_text_accessor_with_extraction(
        self, sample_page, sample_extracted_content
    ):
        """HP-04: plain_text accessor returns extracted plain text."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)
        
        assert enriched_page.plain_text == "Hello World"

    def test_plain_text_accessor_without_extraction(self, sample_page):
        """plain_text accessor returns None without extraction."""
        assert sample_page.plain_text is None


# =============================================================================
# NE-01: Negative Path - Page Not Found
# =============================================================================

class TestNegativePath:
    """Negative path tests for error handling."""

    @pytest.mark.asyncio
    async def test_ne01_page_not_found_with_extract_content(
        self, mock_config_service
    ):
        """NE-01: Page not found with extract_content=True returns None."""
        with patch(
            'qm_app.services.confluence_service.confluence_service.get_config_service',
            return_value=mock_config_service
        ):
            service = ConfluenceService()
            service._confluence = Mock()
            service._confluence.get_page_by_id = Mock(return_value=None)

            page = await service.get_page_by_id_async(
                "nonexistent",
                extract_content=True
            )

            assert page is None

    @pytest.mark.asyncio
    async def test_ne02_extraction_failure_returns_page_without_content(
        self, mock_config_service
    ):
        """NE-02: Extraction failure returns page without extracted_content."""
        with patch(
            'qm_app.services.confluence_service.confluence_service.get_config_service',
            return_value=mock_config_service
        ):
            service = ConfluenceService()
            service._confluence = Mock()
            service._confluence.get_page_by_id = Mock(return_value={
                'id': '123456',
                'type': 'page',
                'status': 'current',
                'title': 'Test Page',
                'space': {'key': 'TEST'},
                'body': {'storage': {'value': '<p>Hello World</p>'}},
            })
            service._confluence.url = "https://confluence.example.com"
            
            # Mock extraction to raise exception
            service.extract_content_async = AsyncMock(
                side_effect=Exception("Extraction failed")
            )

            page = await service.get_page_by_id_async(
                "123456",
                extract_content=True
            )

            # Page should still be returned, but without extracted_content
            assert page is not None
            assert page.id == "123456"
            assert page.extracted_content is None  # Graceful degradation


# =============================================================================
# MD-01 to MD-05: Model Tests
# =============================================================================

class TestConfluencePageModel:
    """Tests for ConfluencePage model enhancements."""

    def test_md01_with_extracted_content_returns_new_instance(
        self, sample_page, sample_extracted_content
    ):
        """MD-01: with_extracted_content returns new instance (immutability)."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)
        
        # Should be different object
        assert enriched_page is not sample_page
        
        # Original should be unchanged
        assert sample_page.extracted_content is None
        
        # New page should have extracted content
        assert enriched_page.extracted_content is sample_extracted_content

    def test_md02_has_extracted_content_property(
        self, sample_page, sample_extracted_content
    ):
        """MD-02: has_extracted_content property works correctly."""
        assert sample_page.has_extracted_content is False
        
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)
        assert enriched_page.has_extracted_content is True

    def test_md04_to_dict_includes_extracted_content(
        self, sample_page, sample_extracted_content
    ):
        """MD-04: to_dict includes extracted_content when present."""
        enriched_page = sample_page.with_extracted_content(sample_extracted_content)
        
        page_dict = enriched_page.to_dict()
        
        assert 'extracted_content' in page_dict
        assert page_dict['extracted_content'] is not None
        assert page_dict['extracted_content']['plain_text'] == "Hello World"
        assert len(page_dict['extracted_content']['images']) == 1

    def test_to_dict_extracted_content_none_when_not_present(self, sample_page):
        """to_dict has extracted_content=None when not extracted."""
        page_dict = sample_page.to_dict()
        
        assert 'extracted_content' in page_dict
        assert page_dict['extracted_content'] is None


# =============================================================================
# EC-02: Edge Case - Cached Page + Extraction
# =============================================================================

class TestEdgeCases:
    """Edge case tests."""

    @pytest.mark.asyncio
    async def test_ec02_cached_page_with_extract_content_still_extracts(
        self, mock_config_service, sample_page, sample_extracted_content
    ):
        """EC-02: Cached page + extract_content=True still performs extraction."""
        with patch(
            'qm_app.services.confluence_service.confluence_service.get_config_service',
            return_value=mock_config_service
        ):
            service = ConfluenceService()
            
            # Pre-populate cache
            service.cache_service.get_page = Mock(return_value=sample_page)
            
            # Mock extraction
            service.extract_content_async = AsyncMock(return_value=sample_extracted_content)
            service._confluence = Mock(url="https://confluence.example.com")

            page = await service.get_page_by_id_async(
                "123456",
                extract_content=True,
                use_cache=True,
            )

            # Should return enriched page despite cache hit
            assert page is not None
            assert page.has_extracted_content is True
            
            # Extraction should have been called
            service.extract_content_async.assert_called_once()
```

### 6.4 Test Execution Commands

```bash
# Run all refactor tests
pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py -v

# Run with coverage
pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py \
    --cov=qm_app/services/confluence_service -v

# Run specific test category
pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py \
    -k "TestWithContentExtraction" -v
```

---

## 7. Debug Playground

```python
# File: qm_app/services/confluence_service/tests/debug_playground_enriched_page.py

"""
Debug playground for get_page_by_id_async with extract_content.

Usage:
    # Set environment variables for Confluence connection first
    cd /path/to/qanalyst
    source .venv/bin/activate
    python -m qm_app.services.confluence_service.tests.debug_playground_enriched_page
"""

import asyncio
from qm_app.services.confluence_service import ConfluenceService
from qm_app.services.confluence_service.models.extracted_content_models import (
    ContentExtractionOptions,
)


async def demo_basic_enriched_page():
    """Demo: Basic page retrieval with content extraction."""
    print("=" * 60)
    print("Demo 1: Basic Enriched Page")
    print("=" * 60)
    
    service = ConfluenceService()
    
    # Replace with actual page ID
    page_id = "123456"
    
    page = await service.get_page_by_id_async(
        page_id,
        extract_content=True,
    )
    
    if page:
        print(f"✅ Page: {page.title}")
        print(f"   Has Extracted Content: {page.has_extracted_content}")
        
        if page.extracted_content:
            print(f"   Plain Text (first 200 chars): {page.plain_text[:200] if page.plain_text else 'N/A'}...")
            print(f"   Images: {len(page.extracted_content.images)}")
            print(f"   URLs: {len(page.extracted_content.urls)}")
            print(f"   Tables: {len(page.extracted_content.tables)}")
            print(f"   Extraction Timestamp: {page.extracted_content.extraction_timestamp}")
    else:
        print(f"❌ Page not found: {page_id}")


async def demo_custom_extraction_options():
    """Demo: Page retrieval with custom extraction options."""
    print("\n" + "=" * 60)
    print("Demo 2: Custom Extraction Options")
    print("=" * 60)
    
    service = ConfluenceService()
    page_id = "123456"
    
    # Only extract plain text and tables
    options = ContentExtractionOptions(
        extract_plain_text=True,
        extract_images=False,
        extract_urls=False,
        extract_tables=True,
        store_images_to_minio=False,
    )
    
    page = await service.get_page_by_id_async(
        page_id,
        extract_content=True,
        extraction_options=options,
    )
    
    if page and page.extracted_content:
        print(f"✅ Page: {page.title}")
        print(f"   Plain Text Length: {len(page.plain_text) if page.plain_text else 0}")
        print(f"   Images: {len(page.extracted_content.images)} (should be 0)")
        print(f"   URLs: {len(page.extracted_content.urls)} (should be 0)")
        print(f"   Tables: {len(page.extracted_content.tables)}")


async def demo_backward_compatibility():
    """Demo: Backward compatibility - no extraction."""
    print("\n" + "=" * 60)
    print("Demo 3: Backward Compatibility (No Extraction)")
    print("=" * 60)
    
    service = ConfluenceService()
    page_id = "123456"
    
    # Original API - no extract_content parameter
    page = await service.get_page_by_id_async(page_id)
    
    if page:
        print(f"✅ Page: {page.title}")
        print(f"   Has Extracted Content: {page.has_extracted_content}")
        print(f"   plain_text accessor: {page.plain_text}")  # Should be None


async def main():
    """Run all demos."""
    await demo_basic_enriched_page()
    await demo_custom_extraction_options()
    await demo_backward_compatibility()


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 8. Implementation Checklist

### Phase 1: Model Changes
- [ ] Update `ConfluencePage` dataclass with `extracted_content` field
- [ ] Add `with_extracted_content()` method
- [ ] Add `has_extracted_content` property
- [ ] Add `plain_text` convenience accessor
- [ ] Update `to_dict()` to include extracted_content
- [ ] Create `ContentExtractionOptions` dataclass

### Phase 2: Service Changes
- [ ] Add `extract_content` parameter to `get_page_by_id_async`
- [ ] Add `extraction_options` parameter to `get_page_by_id_async`
- [ ] Implement `enrich_page_with_extraction()` helper method (in `ConfluenceBaseService`)
- [ ] Handle extraction failure gracefully (return page without extracted_content)

### Phase 3: Testing
- [ ] Create `test_get_page_by_id_refactor.py`
- [ ] Implement all HP-xx test cases
- [ ] Implement all NE-xx test cases
- [ ] Implement all EC-xx test cases
- [ ] Implement all MD-xx test cases
- [ ] Create debug playground

### Phase 4: Documentation
- [ ] Update `README.md` with new API examples
- [ ] Update `QUICK_REFERENCE.md`
- [ ] Add docstrings to all new methods

---

## 9. Dependencies

### Prerequisite: `extract_content_async` Implementation

This refactor **depends on** `extract_content_async()` being implemented as per `EXTRACT_CONTENT_ASYNC_TDD_PLAN.md`.

| Dependency | Status | Reference |
|------------|--------|-----------|
| `extract_content_async()` | Pending/Implemented | `EXTRACT_CONTENT_ASYNC_TDD_PLAN.md` |
| `ExtractedPageContent` model | ✅ Implemented | `extracted_content_models.py` |
| `ContentExtractionRequest` model | ✅ Implemented | `extracted_content_models.py` |
| Pure extraction functions | ✅ Implemented | `content_extraction/*.py` |

---

## 10. Verification

### 10.1 Manual Verification Steps

1. **Backward Compatibility**
   ```python
   page = await service.get_page_by_id_async("123456")
   assert page.extracted_content is None
   ```

2. **With Extraction**
   ```python
   page = await service.get_page_by_id_async("123456", extract_content=True)
   assert page.extracted_content is not None
   assert page.plain_text  # Convenience accessor works
   ```

3. **Custom Options**
   ```python
   options = ContentExtractionOptions(extract_images=False)
   page = await service.get_page_by_id_async("123456", extract_content=True, extraction_options=options)
   assert len(page.extracted_content.images) == 0
   ```

### 10.2 Automated Verification

```bash
# All tests pass
pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py -v

# Coverage > 90%
pytest qm_app/services/confluence_service/tests/test_get_page_by_id_refactor.py \
    --cov=qm_app/services/confluence_service --cov-report=term-missing
```

---

## 11. References

| Document | Description |
|----------|-------------|
| `CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md` | Overall content extraction design |
| `EXTRACT_CONTENT_ASYNC_TDD_PLAN.md` | extract_content_async implementation plan |
| `CONFLUENCE_SERVICE_DESIGN.md` | ConfluenceService architecture |
| `extracted_content_models.py` | ExtractedPageContent model definition |
| `confluence_page_model.py` | ConfluencePage model definition |
