# Jira Include Latest Status Feature Design

## Overview

This document describes the design for adding a `fetch_latest_status` flag to Jira data fetching functions. When enabled, this flag will fetch the "Latest Status[Paragraph]" custom field and store the **raw ADF (Atlassian Document Format) structure** in the model, preserving styles for future updates.

## Requirements

1. Add `fetch_latest_status: bool = False` parameter to:
   - `batch_get_data_async()`
   - `get_data()`
   - `get_issue_data()`
   - `get_issue_data_async()`
   - `get_issue_with_retry()`

2. When `fetch_latest_status=True`:
   - Fetch the "Latest Status[Paragraph]" custom field
   - Store the **raw ADF structure** (NOT extracted text) to preserve formatting/styles
   - Enable future updates to modify content while maintaining existing styles

3. Update `JiraIssue` model to include `latest_status` and `latest_status_raw` fields

## Background: ADF (Atlassian Document Format)

Jira's rich text fields use [Atlassian Document Format (ADF)](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/). The format is:

```json
{
    "type": "doc",
    "version": 1,
    "content": [
        {
            "type": "paragraph",
            "content": [
                {
                    "type": "text",
                    "text": "Some text content",
                    "marks": [
                        {"type": "strong"},
                        {"type": "textColor", "attrs": {"color": "#ff0000"}}
                    ]
                }
            ]
        }
    ]
}
```

### Why Preserve Raw ADF?

Unlike comments where we extract plain text using `_extract_text_from_struct()`, for Latest Status we need to preserve the raw ADF structure because:

1. **Style Preservation**: The `marks` array contains formatting (bold, italic, colors, links)
2. **Update Compatibility**: When updating the field, Jira expects ADF format
3. **Rich Content**: May contain bullet lists, headings, code blocks, tables, etc.

## API Reference

Based on [jira-python documentation](https://jira.readthedocs.io/api.html#):

- **Reading fields**: Access via `issue.fields.<field_name>` returns PropertyHolder with ADF structure
- **Updating fields**: Use `issue.update(fields={field_name: adf_dict})` with ADF format

## Implementation Design

### 1. Model Changes (`jira_issue_model.py`)

Add new dataclass for Latest Status and update JiraIssue:

```python
@dataclass
class JiraLatestStatus:
    """
    Represents the Latest Status field with both raw ADF and extracted text.
    
    Attributes:
        raw_adf: Raw Atlassian Document Format structure (for updates)
        text: Extracted plain text (for display/analysis)
        type: ADF document type (default: "doc")
        version: ADF version (default: 1)
    """
    raw_adf: Optional[Dict[str, Any]] = None  # Full ADF structure for updates
    text: str = ""  # Extracted text for display
    type: str = "doc"
    version: int = 1
    
    @classmethod
    def from_adf(cls, adf_data: Dict[str, Any], extracted_text: str = "") -> 'JiraLatestStatus':
        """Create JiraLatestStatus from raw ADF data."""
        if not adf_data:
            return cls()
        
        return cls(
            raw_adf=adf_data,
            text=extracted_text,
            type=adf_data.get('type', 'doc'),
            version=adf_data.get('version', 1)
        )
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraLatestStatus':
        """Create JiraLatestStatus from dictionary data."""
        if not data:
            return cls()
        return cls(
            raw_adf=data.get('raw_adf'),
            text=data.get('text', ''),
            type=data.get('type', 'doc'),
            version=data.get('version', 1)
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraLatestStatus to dictionary."""
        return {
            'raw_adf': self.raw_adf,
            'text': self.text,
            'type': self.type,
            'version': self.version
        }
    
    def get_adf_for_update(self) -> Optional[Dict[str, Any]]:
        """Get the ADF structure for Jira API update."""
        return self.raw_adf
    
    def has_content(self) -> bool:
        """Check if the latest status has any content."""
        return bool(self.raw_adf or self.text)


@dataclass
class JiraIssue:
    """Represents a complete Jira issue with all fields and comments."""
    # ... existing fields ...
    
    # Latest Status field (preserves ADF structure for style retention)
    latest_status: Optional[JiraLatestStatus] = None
    
    # ... rest of class ...
```

### 2. Service Changes (`jira_service.py`)

#### 2.1 Add Latest Status Extraction Method

```python
def _extract_latest_status(self, fields) -> Optional[JiraLatestStatus]:
    """
    Extract Latest Status field preserving raw ADF structure.
    
    Unlike _extract_text_from_struct which returns plain text,
    this method preserves the full ADF structure for style retention.
    
    Field ID is loaded from config/jira_custom_field.yaml via ConfigurationService.
    
    Args:
        fields: Jira issue fields object
    
    Returns:
        JiraLatestStatus with both raw ADF and extracted text
    """
    from qm_app.services.jira_service.models import JiraLatestStatus
    from qm_app.services.configuration_service.configuration_service import get_config_service
    
    try:
        # Get field ID from configuration
        config_service = get_config_service()
        field_id = config_service.get_value(
            'jira_custom_field',
            'latest_status.field_id',
            default='customfield_10050'
        )
        
        latest_status_field = self._safe_get_field(fields, field_id)
        
        if not latest_status_field:
            return None
        
        # Convert PropertyHolder to dict if needed
        if hasattr(latest_status_field, '__dict__'):
            # It's a PropertyHolder, convert to dict
            raw_adf = self._property_holder_to_dict(latest_status_field)
        elif isinstance(latest_status_field, dict):
            raw_adf = latest_status_field
        else:
            jira_logger.warning(f"Unexpected latest_status_field type: {type(latest_status_field)}")
            return None
        
        # Also extract plain text for display/analysis
        extracted_text = self._extract_text_from_struct(latest_status_field)
        
        return JiraLatestStatus.from_adf(raw_adf, extracted_text)
        
    except Exception as e:
        jira_logger.debug(f"Could not extract latest status: {e}")
        return None


def _property_holder_to_dict(self, obj) -> Dict[str, Any]:
    """
    Convert Jira PropertyHolder object to dictionary recursively.
    Preserves the full ADF structure including marks, attrs, etc.
    
    Args:
        obj: PropertyHolder or any object to convert
    
    Returns:
        Dictionary representation of the object
    """
    if obj is None:
        return None
    
    if isinstance(obj, (str, int, float, bool)):
        return obj
    
    if isinstance(obj, list):
        return [self._property_holder_to_dict(item) for item in obj]
    
    if isinstance(obj, dict):
        return {k: self._property_holder_to_dict(v) for k, v in obj.items()}
    
    # PropertyHolder or similar object with __dict__
    if hasattr(obj, '__dict__'):
        result = {}
        for key, value in obj.__dict__.items():
            if not key.startswith('_'):  # Skip private attributes
                result[key] = self._property_holder_to_dict(value)
        return result
    
    # Fallback: try to convert to string
    return str(obj)
```

#### 2.2 Update `get_data()` Method

```python
def get_data(self, issue_key: str, model: Type[T], 
             fetch_comments: bool = False,
             fetch_latest_status: bool = False) -> Optional[T]:
    """
    Generic method to get issue data and convert to specified model type.
    
    Args:
        issue_key: The issue key to fetch (e.g., 'PROJ-123')
        model: The model class to convert to (JiraIssue or TestSetData)
        fetch_comments: Whether to fetch comments (only applies to JiraIssue)
        fetch_latest_status: Whether to fetch Latest Status field (only applies to JiraIssue)
    
    Returns:
        Model object or None if not found
    """
    try:
        # ... existing cache logic ...
        
        # Generate cache key based on model type and options
        model_name = model.__name__.lower()
        cache_suffix_parts = []
        if fetch_comments and model == JiraIssue:
            cache_suffix_parts.append("with_comments")
        if fetch_latest_status and model == JiraIssue:
            cache_suffix_parts.append("with_latest_status")
        cache_suffix = "_".join(cache_suffix_parts) if cache_suffix_parts else "basic"
        
        # ... existing cache check logic ...
        
        # Use base service method to get raw issue
        raw_issue = self.get_issue_data_by_key(issue_key)
        if not raw_issue:
            return None
        
        # Convert to appropriate model
        if model == JiraIssue:
            # Handle comments
            jira_comments = []
            if fetch_comments:
                comments = self._jira.comments(raw_issue)
                jira_comments = [
                    JiraComment(
                        id=comment.id,
                        body=self._extract_text_from_struct(comment.body),
                        author=comment.author.displayName if comment.author else None,
                        created=comment.created,
                        updated=getattr(comment, 'updated', None)
                    )
                    for comment in comments
                ]
            
            # Handle latest status
            latest_status = None
            if fetch_latest_status:
                fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None
                if fields:
                    # Field ID loaded from config/jira_custom_field.yaml
                    latest_status = self._extract_latest_status(fields)
            
            result = self._raw_issue_to_jira_issue(
                raw_issue, 
                jira_comments, 
                latest_status
            )
        # ... rest of method ...
```

#### 2.3 Update `_raw_issue_to_jira_issue()` Method

```python
def _raw_issue_to_jira_issue(
    self, 
    raw_issue, 
    jira_comments: Optional[List[JiraComment]] = None,
    latest_status: Optional['JiraLatestStatus'] = None
) -> JiraIssue:
    """Convert raw Jira issue to JiraIssue model."""
    if jira_comments is None:
        jira_comments = []
    
    try:
        extract_description = self._extract_description_text(raw_issue)
    except Exception as e:
        jira_logger.debug(f"Could not extract description text: {e}")
        extract_description = ""
    
    return JiraIssue(
        key=raw_issue.key,
        id=raw_issue.id,
        summary=self._safe_get(raw_issue, 'summary') or "",
        description=extract_description or self._safe_get(raw_issue, 'description'),
        status=self._safe_get(raw_issue, 'status').name if self._safe_get(raw_issue, 'status') else None,
        priority=self._safe_get(raw_issue, 'priority').name if self._safe_get(raw_issue, 'priority') else None,
        assignee=self._safe_get(raw_issue, 'assignee').displayName if self._safe_get(raw_issue, 'assignee') else None,
        reporter=self._safe_get(raw_issue, 'reporter').displayName if self._safe_get(raw_issue, 'reporter') else None,
        created=self._safe_get(raw_issue, 'created'),
        updated=self._safe_get(raw_issue, 'updated'),
        issuetype=self._safe_get(raw_issue, 'issuetype').name if self._safe_get(raw_issue, 'issuetype') else None,
        project=self._safe_get(raw_issue, 'project').name if self._safe_get(raw_issue, 'project') else None,
        labels=self._safe_get(raw_issue, 'labels', []),
        components=[comp.name for comp in self._safe_get(raw_issue, 'components', [])] if self._safe_get(raw_issue, 'components') else [],
        fixVersions=[version.name for version in self._safe_get(raw_issue, 'fixVersions', [])] if self._safe_get(raw_issue, 'fixVersions') else [],
        resolution=self._safe_get(raw_issue, 'resolution').name if self._safe_get(raw_issue, 'resolution') else None,
        url=f"{settings.JIRA_SERVER}/browse/{raw_issue.key}",
        comments=jira_comments,
        latest_status=latest_status,  # New field
        fetch_timestamp=time.time(),
        cached_at=time.time()
    )
```

#### 2.4 Update Async Methods

```python
def get_issue_data(self, issue_key: str, 
                   fetch_comments: bool = False,
                   fetch_latest_status: bool = False) -> Optional[JiraIssue]:
    """
    Get complete issue data including comments and latest status.
    
    Args:
        issue_key: The issue key to fetch
        fetch_comments: Whether to fetch comments
        fetch_latest_status: Whether to fetch Latest Status field
    
    Returns:
        JiraIssue object or None if not found
    """
    return self.get_data(issue_key, JiraIssue, fetch_comments, fetch_latest_status)


async def get_issue_data_async(
    self, 
    issue_key: str, 
    fetch_comments: bool = False,
    fetch_latest_status: bool = False
) -> Optional[JiraIssue]:
    """Async version of get_issue_data."""
    return await sync_to_async(self.get_issue_data)(
        issue_key, fetch_comments, fetch_latest_status
    )


async def batch_get_data_async(
    self, 
    issue_keys: List[str],
    batch_size: int = 50,
    fetch_comments: bool = False,
    fetch_latest_status: bool = False,
    fetch_function: Optional[Callable[[str, bool, bool], Awaitable[Any]]] = None
) -> List[Optional[T]]:
    """
    Batch process multiple issues with concurrency control.
    
    Args:
        issue_keys: List of issue keys to fetch
        batch_size: Maximum concurrent requests
        fetch_comments: Whether to fetch comments for each issue
        fetch_latest_status: Whether to fetch Latest Status for each issue
        fetch_function: Optional custom fetch function
    
    Returns:
        List of issue objects
    """
    if not issue_keys:
        return []
    
    if fetch_function is None:
        # Create default fetch function with all parameters
        async def default_fetch(issue_key: str) -> JiraIssue | None:
            return await self.get_issue_data_async(
                issue_key, 
                fetch_comments, 
                fetch_latest_status
            )
        fetch_function = default_fetch
    
    # Call the base class batch method
    return await super().batch_get_issues_async(
        issue_keys=issue_keys,
        fetch_function=fetch_function,
        batch_size=batch_size
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
async def get_issue_with_retry(
    self, 
    issue_key: str, 
    fetch_comments: bool = False,
    fetch_latest_status: bool = False
) -> Optional[JiraIssue]:
    """
    Resilient issue fetching with exponential backoff retry.
    
    Args:
        issue_key: The issue key to fetch
        fetch_comments: Whether to fetch comments
        fetch_latest_status: Whether to fetch Latest Status
    
    Returns:
        JiraIssue object or None if all retries failed
    """
    return await self.get_issue_data_async(
        issue_key, fetch_comments, fetch_latest_status
    )
```

### 3. Update Model `__init__.py`

Add the new model to exports:

```python
from .jira_issue_model import (
    JiraIssue,
    JiraComment,
    JiraLatestStatus,  # New export
    JiraBatchResult,
    JiraSyncResult
)

__all__ = [
    'JiraIssue',
    'JiraComment',
    'JiraLatestStatus',  # New export
    # ... rest ...
]
```

## Usage Examples

### Fetching with Latest Status

```python
# Single issue
issue = await jira_service.get_issue_data_async(
    "BCVE-5106",
    fetch_comments=True,
    fetch_latest_status=True
)

if issue.latest_status and issue.latest_status.has_content():
    print(f"Latest Status Text: {issue.latest_status.text}")
    print(f"Latest Status ADF: {issue.latest_status.raw_adf}")

# Batch fetch
issues = await jira_service.batch_get_data_async(
    issue_keys=["BCVE-5106", "BCVE-5107"],
    fetch_comments=False,
    fetch_latest_status=True
)
```

### Updating with Preserved Styles

```python
from qm_app.services.jira_service.jira_update_service import JiraUpdateService
from qm_app.services.configuration_service.configuration_service import get_config_service

update_service = JiraUpdateService()
config_service = get_config_service()

# Get field ID from configuration
field_id = config_service.get_value(
    'jira_custom_field',
    'latest_status.field_id',
    default='customfield_10050'
)

# Get existing latest status
issue = await jira_service.get_issue_data_async("BCVE-5106", fetch_latest_status=True)

if issue.latest_status and issue.latest_status.raw_adf:
    # Modify the ADF content while preserving structure
    adf = issue.latest_status.raw_adf
    
    # Append new content to existing ADF
    new_paragraph = {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "RCA: Root cause identified.", "marks": [{"type": "strong"}]}
        ]
    }
    adf["content"].append(new_paragraph)
    
    # Update using the modified ADF (styles preserved)
    await update_service.update_issue_field_with_adf_async(
        issue_key="BCVE-5106",
        field_name=field_id,  # Uses configured field ID
        adf_content=adf
    )
```

## Configuration

### Custom Field YAML Configuration

Jira custom field configurations are stored in `config/jira_custom_field.yaml`:

```yaml
# Jira Custom Field Configuration
# config/jira_custom_field.yaml

# Latest Status Field Configuration
latest_status:
  # API field ID (custom field identifier)
  field_id: "customfield_10050"
  # Display name in Jira UI
  display_name: "Latest Status[Paragraph]"
  # Field type for validation
  field_type: "paragraph"
  # Whether this field uses ADF (Atlassian Document Format)
  uses_adf: true

# Affected Customers Field Configuration
affected_customers:
  field_id: "customfield_10049"
  display_name: "affected customers[paragraph]"
  field_type: "paragraph"
  uses_adf: true

# Release Field Configuration
release:
  field_id: "customfield_10044"
  display_name: "Release[Version Picker (single version)]"
  field_type: "version_picker"
  uses_adf: false
```

### Loading Configuration with ConfigurationService

Use the `ConfigurationService` to load custom field configurations:

```python
from qm_app.services.configuration_service.configuration_service import get_config_service

# Get configuration service instance
config_service = get_config_service()

# Load the entire jira_custom_field configuration
custom_field_config = config_service.get_config('jira_custom_field')

# Or get specific field values using dot notation
latest_status_field_id = config_service.get_value(
    'jira_custom_field', 
    'latest_status.field_id',
    default='customfield_10050'
)
latest_status_display_name = config_service.get_value(
    'jira_custom_field',
    'latest_status.display_name',
    default='Latest Status[Paragraph]'
)
uses_adf = config_service.get_value(
    'jira_custom_field',
    'latest_status.uses_adf',
    default=True
)
```

### Integration in JiraService

Update the `_extract_latest_status` method to use ConfigurationService:

```python
def _extract_latest_status(self, fields) -> Optional[JiraLatestStatus]:
    """
    Extract Latest Status field preserving raw ADF structure.
    Uses ConfigurationService for field ID configuration.
    """
    from qm_app.services.jira_service.models import JiraLatestStatus
    from qm_app.services.configuration_service.configuration_service import get_config_service
    
    try:
        # Get field ID from configuration
        config_service = get_config_service()
        field_id = config_service.get_value(
            'jira_custom_field',
            'latest_status.field_id',
            default='customfield_10050'
        )
        
        latest_status_field = self._safe_get_field(fields, field_id)
        
        if not latest_status_field:
            return None
        
        # Convert PropertyHolder to dict if needed
        if hasattr(latest_status_field, '__dict__'):
            raw_adf = self._property_holder_to_dict(latest_status_field)
        elif isinstance(latest_status_field, dict):
            raw_adf = latest_status_field
        else:
            jira_logger.warning(f"Unexpected latest_status_field type: {type(latest_status_field)}")
            return None
        
        # Extract plain text for display/analysis
        extracted_text = self._extract_text_from_struct(latest_status_field)
        
        return JiraLatestStatus.from_adf(raw_adf, extracted_text)
        
    except Exception as e:
        jira_logger.debug(f"Could not extract latest status: {e}")
        return None
```

### Configuration Values Reference

| Config Key | Description | Default Value |
|------------|-------------|---------------|
| `latest_status.field_id` | Jira API custom field ID | `customfield_10050` |
| `latest_status.display_name` | Field display name in Jira UI | `Latest Status[Paragraph]` |
| `latest_status.field_type` | Field type (paragraph, text, etc.) | `paragraph` |
| `latest_status.uses_adf` | Whether field uses ADF format | `true` |

## Testing Considerations

1. **Unit Tests**: Test `_extract_latest_status()` with various ADF structures
2. **Integration Tests**: Verify round-trip (fetch → modify → update) preserves styles
3. **Edge Cases**:
   - Empty Latest Status field
   - Latest Status with complex formatting (tables, code blocks, links)
   - Latest Status with nested content

## Migration Notes

- This is a **backward-compatible** change
- Default `fetch_latest_status=False` ensures existing code works unchanged
- No database migrations required (model-only change)

## References

- [Jira Python Library API Documentation](https://jira.readthedocs.io/api.html#)
- [Atlassian Document Format Structure](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/)
- [Jira REST API - Issue Fields](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/)
