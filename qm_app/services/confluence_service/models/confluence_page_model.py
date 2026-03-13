"""
Confluence Page Data Models

Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 3.1
"""

from dataclasses import dataclass, replace
from typing import Optional, Dict, Any, List, TYPE_CHECKING
from datetime import datetime

# Avoid circular import - ExtractedPageContent is only used for type hints
if TYPE_CHECKING:
    from qm_app.services.confluence_service.models.extracted_content_models import (
        ExtractedPageContent,
    )


@dataclass
class ConfluencePage:
    """
    Complete Confluence page representation.

    Enhanced with optional extracted_content field for enriched pages.
    When get_page_by_id_async() is called with extract_content=True,
    the extracted_content field will be populated with extraction results.

    Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 3.1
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

    # ==========================================================================
    # NEW: Extracted Content (populated when extract_content=True)
    # Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 3.1
    # ==========================================================================
    extracted_content: Optional['ExtractedPageContent'] = None
    """
    Extracted content from the page body.

    Populated when get_page_by_id_async() is called with extract_content=True.
    Contains:
        - plain_text: HTML stripped to readable text
        - images: List of ExtractedImage objects
        - urls: List of ExtractedUrl objects
        - tables: List of ExtractedTable objects

    Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md
    """

    # ==========================================================================
    # Extracted Content Methods
    # ==========================================================================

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

        Example:
            enriched_page = page.with_extracted_content(extracted_content)
            assert enriched_page is not page  # New instance
            assert page.extracted_content is None  # Original unchanged
        """
        return replace(self, extracted_content=extracted_content)

    @property
    def has_extracted_content(self) -> bool:
        """
        Check if page has extracted content attached.

        Returns:
            True if extracted_content is populated, False otherwise
        """
        return self.extracted_content is not None

    @property
    def plain_text(self) -> Optional[str]:
        """
        Convenience accessor for extracted plain text.

        Returns:
            Plain text content or None if not extracted

        Example:
            page = await service.get_page_by_id_async("123", extract_content=True)
            print(page.plain_text)  # Same as page.extracted_content.plain_text
        """
        if self.extracted_content:
            return self.extracted_content.plain_text
        return None

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary representation.

        Includes extracted_content when present, serializing nested objects.
        """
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

        # Include extracted_content if present
        if self.extracted_content:
            result['extracted_content'] = {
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
                        'headers': list(table.headers),
                        'rows': list(table.rows),
                        'raw_json': table.raw_json,
                    }
                    for table in self.extracted_content.tables
                ],
                'extraction_timestamp': self.extracted_content.extraction_timestamp,
            }
        else:
            result['extracted_content'] = None

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConfluencePage':
        """Create ConfluencePage from dictionary."""
        # Parse datetime strings if present
        version_when = None
        if data.get('version_when'):
            if isinstance(data['version_when'], str):
                try:
                    version_when = datetime.fromisoformat(data['version_when'].replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    pass
            elif isinstance(data['version_when'], datetime):
                version_when = data['version_when']

        created_date = None
        if data.get('created_date'):
            if isinstance(data['created_date'], str):
                try:
                    created_date = datetime.fromisoformat(data['created_date'].replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    pass
            elif isinstance(data['created_date'], datetime):
                created_date = data['created_date']

        last_updated = None
        if data.get('last_updated'):
            if isinstance(data['last_updated'], str):
                try:
                    last_updated = datetime.fromisoformat(data['last_updated'].replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    pass
            elif isinstance(data['last_updated'], datetime):
                last_updated = data['last_updated']

        return cls(
            id=str(data['id']),
            type=data.get('type', 'page'),
            status=data.get('status', 'current'),
            title=data['title'],
            space_key=data['space_key'],
            space_name=data.get('space_name'),
            body_storage=data.get('body_storage'),
            body_view=data.get('body_view'),
            version_number=data.get('version_number'),
            version_message=data.get('version_message'),
            version_when=version_when,
            version_by=data.get('version_by'),
            parent_id=data.get('parent_id'),
            parent_title=data.get('parent_title'),
            ancestors=data.get('ancestors'),
            web_ui_url=data.get('web_ui_url'),
            edit_url=data.get('edit_url'),
            tinyui_url=data.get('tinyui_url'),
            created_date=created_date,
            last_updated=last_updated,
            labels=data.get('labels'),
            metadata=data.get('metadata')
        )

    @classmethod
    def from_api_response(cls, data: Dict[str, Any]) -> 'ConfluencePage':
        """Create ConfluencePage from Confluence API response."""
        # Extract basic fields
        page_id = str(data.get('id', ''))
        title = data.get('title', '')
        space_key = data.get('space', {}).get('key', '') if isinstance(data.get('space'), dict) else ''
        space_name = data.get('space', {}).get('name') if isinstance(data.get('space'), dict) else None

        # Extract body content
        body_storage = None
        body_view = None
        if 'body' in data:
            body = data['body']
            if 'storage' in body:
                body_storage = body['storage'].get('value', '')
            if 'view' in body:
                body_view = body['view'].get('value', '')

        # Extract version information
        version_number = None
        version_message = None
        version_when = None
        version_by = None
        if 'version' in data:
            version = data['version']
            version_number = version.get('number')
            version_message = version.get('message')
            if 'when' in version:
                try:
                    version_when = datetime.fromisoformat(version['when'].replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    pass
            if 'by' in version:
                version_by = version['by'].get('accountId') or version['by'].get('userKey')

        # Extract hierarchy
        parent_id = None
        parent_title = None
        ancestors = None
        if 'ancestors' in data:
            ancestors = data['ancestors']
            if ancestors and len(ancestors) > 0:
                parent = ancestors[-1]
                parent_id = str(parent.get('id', ''))
                parent_title = parent.get('title', '')

        # Extract URLs
        web_ui_url = None
        edit_url = None
        tinyui_url = None
        if '_links' in data:
            links = data['_links']
            web_ui_url = links.get('webui')
            edit_url = links.get('editui')
            tinyui_url = links.get('tinyui')

        # Extract timestamps
        created_date = None
        if 'createdDate' in data:
            try:
                created_date = datetime.fromisoformat(data['createdDate'].replace('Z', '+00:00'))
            except (ValueError, AttributeError):
                pass

        last_updated = None
        if 'lastUpdatedDate' in data:
            try:
                last_updated = datetime.fromisoformat(data['lastUpdatedDate'].replace('Z', '+00:00'))
            except (ValueError, AttributeError):
                pass

        # Extract labels
        labels = None
        if 'metadata' in data and 'labels' in data['metadata']:
            labels = [label.get('name', '') for label in data['metadata']['labels'].get('results', [])]

        return cls(
            id=page_id,
            type=data.get('type', 'page'),
            status=data.get('status', 'current'),
            title=title,
            space_key=space_key,
            space_name=space_name,
            body_storage=body_storage,
            body_view=body_view,
            version_number=version_number,
            version_message=version_message,
            version_when=version_when,
            version_by=version_by,
            parent_id=parent_id,
            parent_title=parent_title,
            ancestors=ancestors,
            web_ui_url=web_ui_url,
            edit_url=edit_url,
            tinyui_url=tinyui_url,
            created_date=created_date,
            last_updated=last_updated,
            labels=labels,
            metadata=data.get('metadata')
        )


@dataclass
class ConfluencePageMeta:
    """Lightweight page metadata for operations."""

    title: str
    space_key: str
    parent_id: Optional[str] = None
    body: Optional[str] = None
    representation: str = "storage"
    labels: Optional[List[str]] = None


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
