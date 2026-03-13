# Customer Defects - Affected Customers Column Enhancement Design

## Overview

This document describes the design for adding an "Affected Customers" column to the **Defect Analysis Results** table on the Customer Defects page. This enhancement involves changes across the entire stack: data model, Jira service, database model, backend API, and frontend UI.

## Requirements

1. **Add `custom_fields` dictionary to `JiraIssue` model** to store configurable custom fields including `affected_customers`
2. **Read `affected_customers` field from Jira** using configuration from `config/jira_custom_field.yaml`
3. **Update database model** `CustomerDefectDetails` to persist the `custom_fields` dictionary
4. **Enhance backend services** to fetch and process the `affected_customers` field
5. **Update frontend UI** to display the new "Affected Customers" column in the Defect Analysis Results table

## Current State Analysis

### Current Table Columns (from screenshot)
| Column | Description |
|--------|-------------|
| Issue Key | Jira issue key (e.g., BCED-3586) |
| Summary | Issue description |
| Category | REQUIRES RCA, URGENT RESEARCH, etc. |
| Priority | LOW, HIGH, LOWEST |
| Status | DONE, TO DO |
| Proposed Owner | Assigned team member |
| Actions | View, Edit buttons |

### Target State - New Column: Affected Customers
The new column will be inserted after "Summary" and before "Category" to show customer impact information.

## Implementation Design

### 1. Model Changes (`jira_issue_model.py`)

#### 1.1 Add `JiraCustomFields` Dataclass

```python
@dataclass
class JiraCustomFields:
    """
    Represents a collection of Jira custom fields.
    
    This dataclass provides a flexible container for storing custom field values
    fetched from Jira. Each custom field can be configured in jira_custom_field.yaml.
    
    Attributes:
        affected_customers: Affected customers field (ADF format with extracted text)
        additional_fields: Dictionary for future custom fields
    """
    affected_customers: Optional['JiraADFField'] = None
    additional_fields: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraCustomFields':
        """Create JiraCustomFields from dictionary data."""
        if not data:
            return cls()
        
        affected_customers = None
        if 'affected_customers' in data and data['affected_customers']:
            affected_customers = JiraADFField.from_dict(data['affected_customers'])
        
        return cls(
            affected_customers=affected_customers,
            additional_fields=data.get('additional_fields', {})
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraCustomFields to dictionary."""
        result = {
            'additional_fields': self.additional_fields
        }
        if self.affected_customers:
            result['affected_customers'] = self.affected_customers.to_dict()
        return result


@dataclass
class JiraADFField:
    """
    Represents a Jira field with ADF (Atlassian Document Format) content.
    
    Similar to JiraLatestStatus but more generic for any ADF-based custom field.
    
    Attributes:
        raw_adf: Raw Atlassian Document Format structure (for updates)
        text: Extracted plain text (for display/analysis)
        field_id: The custom field ID (e.g., 'customfield_10049')
    """
    raw_adf: Optional[Dict[str, Any]] = None
    text: str = ""
    field_id: str = ""
    
    @classmethod
    def from_adf(cls, adf_data: Dict[str, Any], extracted_text: str = "", field_id: str = "") -> 'JiraADFField':
        """Create JiraADFField from raw ADF data."""
        if not adf_data:
            return cls(field_id=field_id)
        
        return cls(
            raw_adf=adf_data,
            text=extracted_text,
            field_id=field_id
        )
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraADFField':
        """Create JiraADFField from dictionary data."""
        if not data:
            return cls()
        return cls(
            raw_adf=data.get('raw_adf'),
            text=data.get('text', ''),
            field_id=data.get('field_id', '')
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraADFField to dictionary."""
        return {
            'raw_adf': self.raw_adf,
            'text': self.text,
            'field_id': self.field_id
        }
    
    def has_content(self) -> bool:
        """Check if the field has any content."""
        return bool(self.raw_adf or self.text)
```

#### 1.2 Update `JiraIssue` Dataclass

Add the `custom_fields` field to the existing `JiraIssue` class:

```python
@dataclass
class JiraIssue:
    """
    Represents a complete Jira issue with all fields and comments.
    This dataclass wraps the dictionary structure for better type safety.
    """
    key: str
    id: str
    summary: str
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    created: Optional[str] = None
    updated: Optional[str] = None
    issuetype: Optional[str] = None
    project: Optional[str] = None
    labels: List[str] = field(default_factory=list)
    components: List[str] = field(default_factory=list)
    fixVersions: List[str] = field(default_factory=list)
    resolution: Optional[str] = None
    url: str = ""
    comments: List[JiraComment] = field(default_factory=list)
    proposed_owner: Optional[str] = None
    owner_assignment: Optional['OwnerAssignment'] = None
    latest_status: Optional['JiraLatestStatus'] = None
    
    # NEW: Custom fields container for extensible field storage
    custom_fields: Optional['JiraCustomFields'] = None
    
    # Metadata
    cached_at: Optional[float] = None
    fetch_timestamp: Optional[float] = None
    
    @classmethod
    def from_dict(cls, issue_data: Dict[str, Any]) -> 'JiraIssue':
        """Create JiraIssue from dictionary data (from API response)."""
        # ... existing code ...
        
        # Parse custom_fields if present
        custom_fields = None
        if 'custom_fields' in issue_data:
            custom_fields_data = issue_data['custom_fields']
            if custom_fields_data:
                custom_fields = JiraCustomFields.from_dict(custom_fields_data)
        
        return cls(
            # ... existing fields ...
            custom_fields=custom_fields,
            # ... rest ...
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraIssue to dictionary format."""
        result = {
            # ... existing fields ...
        }
        
        # Include custom_fields if present
        if self.custom_fields:
            result['custom_fields'] = self.custom_fields.to_dict()
        
        return result
```

### 2. Configuration (`config/jira_custom_field.yaml`)

The `affected_customers` field is already configured in `jira_custom_field.yaml`:

```yaml
# Affected Customers Field Configuration
# Used for tracking customer impact information
affected_customers:
  field_id: "customfield_10049"
  display_name: "affected customers[paragraph]"
  field_type: "paragraph"
  uses_adf: true
```

### 3. Service Changes (`jira_service.py`)

#### 3.1 Add `JiraFetchOptions` Dataclass (Generalized Approach)

Instead of adding individual boolean flags for each field, we use a `JiraFetchOptions` dataclass that consolidates all fetch options. This makes the API **extensible** for future fields without changing method signatures.

```python
# In jira_data_model.py (qm_app/services/jira_service/models/jira_data_model.py)

from dataclasses import dataclass, field
from typing import List, Set, Optional


@dataclass
class JiraFetchOptions:
    """
    Configuration options for fetching Jira issue data.
    
    This dataclass consolidates all fetch options into a single object,
    making it easy to add new options without changing method signatures.
    
    Usage:
        # Default options (fetch nothing extra)
        options = JiraFetchOptions()
        
        # Fetch specific fields
        options = JiraFetchOptions(
            comments=True,
            latest_status=True,
            custom_fields=['affected_customers', 'release']
        )
        
        # Use preset for customer defects
        options = JiraFetchOptions.for_customer_defects()
        
        # Use preset for RCA workflow
        options = JiraFetchOptions.for_rca_workflow()
    
    Attributes:
        comments: Whether to fetch issue comments
        latest_status: Whether to fetch the Latest Status[Paragraph] field
        custom_fields: List of custom field keys to fetch (from jira_custom_field.yaml)
                       E.g., ['affected_customers', 'release', 'my_custom_field']
        include_raw_adf: Whether to include raw ADF structure (for update operations)
    """
    comments: bool = False
    latest_status: bool = False
    custom_fields: List[str] = field(default_factory=list)
    include_raw_adf: bool = True  # Include raw ADF for custom fields by default
    
    def __post_init__(self):
        """Validate and normalize options."""
        # Convert custom_fields to list if it's a set or tuple
        if isinstance(self.custom_fields, (set, tuple)):
            self.custom_fields = list(self.custom_fields)
    
    @property
    def fetch_any_custom_fields(self) -> bool:
        """Check if any custom fields are requested."""
        return len(self.custom_fields) > 0
    
    @property
    def fetch_affected_customers(self) -> bool:
        """Check if affected_customers field is requested."""
        return 'affected_customers' in self.custom_fields
    
    def with_custom_field(self, field_name: str) -> 'JiraFetchOptions':
        """
        Return a new JiraFetchOptions with an additional custom field.
        Fluent builder pattern for chaining.
        
        Args:
            field_name: Custom field key from jira_custom_field.yaml
        
        Returns:
            New JiraFetchOptions instance with the field added
        """
        new_fields = self.custom_fields.copy()
        if field_name not in new_fields:
            new_fields.append(field_name)
        return JiraFetchOptions(
            comments=self.comments,
            latest_status=self.latest_status,
            custom_fields=new_fields,
            include_raw_adf=self.include_raw_adf
        )
    
    def with_comments(self) -> 'JiraFetchOptions':
        """Return a new JiraFetchOptions with comments enabled."""
        return JiraFetchOptions(
            comments=True,
            latest_status=self.latest_status,
            custom_fields=self.custom_fields.copy(),
            include_raw_adf=self.include_raw_adf
        )
    
    def with_latest_status(self) -> 'JiraFetchOptions':
        """Return a new JiraFetchOptions with latest_status enabled."""
        return JiraFetchOptions(
            comments=self.comments,
            latest_status=True,
            custom_fields=self.custom_fields.copy(),
            include_raw_adf=self.include_raw_adf
        )
    
    # ============================================================
    # FACTORY METHODS (Presets for common use cases)
    # Add new presets here when adding new workflows
    # ============================================================
    
    @classmethod
    def default(cls) -> 'JiraFetchOptions':
        """Default options - fetch basic issue data only."""
        return cls()
    
    @classmethod
    def for_customer_defects(cls) -> 'JiraFetchOptions':
        """
        Preset for Customer Defects workflow.
        Fetches affected_customers custom field.
        """
        return cls(
            comments=False,
            latest_status=False,
            custom_fields=['affected_customers']
        )
    
    @classmethod
    def for_rca_workflow(cls) -> 'JiraFetchOptions':
        """
        Preset for RCA (Root Cause Analysis) workflow.
        Fetches comments and latest_status for RCA generation.
        """
        return cls(
            comments=True,
            latest_status=True,
            custom_fields=['affected_customers']
        )
    
    @classmethod
    def for_full_details(cls) -> 'JiraFetchOptions':
        """
        Preset for fetching full issue details.
        Use sparingly as this is more expensive.
        """
        return cls(
            comments=True,
            latest_status=True,
            custom_fields=['affected_customers', 'release']
        )
    
    def to_cache_key_suffix(self) -> str:
        """
        Generate a cache key suffix based on fetch options.
        This ensures different fetch configurations have different cache entries.
        
        Returns:
            String suffix for cache key
        """
        parts = []
        if self.comments:
            parts.append('comments')
        if self.latest_status:
            parts.append('latest_status')
        if self.custom_fields:
            # Sort for consistent cache keys
            parts.append(f"cf:{','.join(sorted(self.custom_fields))}")
        
        return '_'.join(parts) if parts else 'basic'
    
    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"JiraFetchOptions(comments={self.comments}, "
            f"latest_status={self.latest_status}, "
            f"custom_fields={self.custom_fields})"
        )
```

#### 3.2 Add Generalized Custom Fields Extraction Method

```python
def _extract_custom_fields(
    self, 
    fields, 
    options: JiraFetchOptions
) -> Optional[JiraCustomFields]:
    """
    Extract custom fields from Jira issue fields object based on fetch options.
    
    This method reads field IDs from config/jira_custom_field.yaml via ConfigurationService
    and extracts only the requested custom fields specified in options.custom_fields.
    
    Args:
        fields: Jira issue fields object
        options: JiraFetchOptions specifying which custom fields to fetch
    
    Returns:
        JiraCustomFields object or None if no custom fields requested
    
    Example:
        options = JiraFetchOptions(custom_fields=['affected_customers', 'release'])
        custom_fields = self._extract_custom_fields(raw_issue.fields, options)
    """
    from qm_app.services.jira_service.models import JiraCustomFields, JiraADFField
    from qm_app.services.configuration_service.configuration_service import get_config_service
    
    if not options.fetch_any_custom_fields:
        return None
    
    try:
        config_service = get_config_service()
        custom_fields = JiraCustomFields()
        
        # Iterate over requested custom fields
        for field_key in options.custom_fields:
            try:
                # Get field configuration from jira_custom_field.yaml
                field_config = config_service.get_value(
                    'jira_custom_field',
                    field_key,
                    default=None
                )
                
                if not field_config:
                    jira_logger.warning(
                        f"Custom field '{field_key}' not found in jira_custom_field.yaml"
                    )
                    continue
                
                field_id = field_config.get('field_id')
                uses_adf = field_config.get('uses_adf', False)
                
                if not field_id:
                    jira_logger.warning(
                        f"Custom field '{field_key}' has no field_id configured"
                    )
                    continue
                
                # Extract the field value
                field_value = self._safe_get_field(fields, field_id)
                
                if field_value:
                    if uses_adf:
                        # Handle ADF field
                        raw_adf = None
                        if options.include_raw_adf:
                            if hasattr(field_value, '__dict__'):
                                raw_adf = self._property_holder_to_dict(field_value)
                            elif isinstance(field_value, dict):
                                raw_adf = field_value
                        
                        extracted_text = self._extract_text_from_struct(field_value)
                        
                        adf_field = JiraADFField.from_adf(
                            raw_adf, 
                            extracted_text, 
                            field_id
                        )
                        
                        # Set the field on JiraCustomFields using field_key
                        if field_key == 'affected_customers':
                            custom_fields.affected_customers = adf_field
                        else:
                            # Store in additional_fields for future custom fields
                            custom_fields.additional_fields[field_key] = adf_field.to_dict()
                    else:
                        # Handle non-ADF field (simple value)
                        custom_fields.additional_fields[field_key] = field_value
                        
            except Exception as field_error:
                jira_logger.debug(
                    f"Could not extract custom field '{field_key}': {field_error}"
                )
                continue
        
        # Return None if no fields were actually extracted
        has_content = (
            custom_fields.affected_customers is not None or 
            len(custom_fields.additional_fields) > 0
        )
        return custom_fields if has_content else None
        
    except Exception as e:
        jira_logger.debug(f"Could not extract custom fields: {e}")
        return None
```

#### 3.3 Update Method Signatures (Generalized)

Replace individual boolean flags with a single `JiraFetchOptions` parameter:

```python
def get_data(
    self,
    issue_key: str,
    model: Type[T],
    options: Optional[JiraFetchOptions] = None  # REPLACES individual flags
) -> Optional[T]:
    """
    Generic method to get issue data and convert to specified model type.
    
    Args:
        issue_key: The issue key to fetch (e.g., 'PROJ-123')
        model: The model class to convert to (JiraIssue or TestSetData)
        options: JiraFetchOptions specifying what additional data to fetch.
                 If None, uses JiraFetchOptions.default() (basic data only).
    
    Returns:
        Model object or None if not found
    
    Example:
        # Basic fetch
        issue = service.get_data('PROJ-123', JiraIssue)
        
        # With custom options
        options = JiraFetchOptions(comments=True, custom_fields=['affected_customers'])
        issue = service.get_data('PROJ-123', JiraIssue, options)
        
        # With preset
        issue = service.get_data('PROJ-123', JiraIssue, JiraFetchOptions.for_customer_defects())
    """
    if options is None:
        options = JiraFetchOptions.default()
    
    # Generate cache key based on options
    cache_suffix = options.to_cache_key_suffix()
    # ... cache logic using cache_suffix ...
    
    # Fetch issue data
    raw_issue = self.get_issue_data_by_key(issue_key)
    if not raw_issue:
        return None
    
    if model == JiraIssue:
        # Fetch comments if requested
        jira_comments = []
        if options.comments:
            comments = self._jira.comments(raw_issue)
            jira_comments = [
                JiraComment(
                    id=c.id,
                    body=self._extract_text_from_struct(c.body),
                    author=c.author.displayName if c.author else None,
                    created=c.created,
                    updated=getattr(c, 'updated', None)
                )
                for c in comments
            ]
        
        # Fetch latest_status if requested
        latest_status = None
        if options.latest_status:
            fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None
            if fields:
                latest_status = self._extract_latest_status(fields)
        
        # Fetch custom fields if requested
        custom_fields = None
        if options.fetch_any_custom_fields:
            fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None
            if fields:
                custom_fields = self._extract_custom_fields(fields, options)
        
        return self._raw_issue_to_jira_issue(
            raw_issue, 
            jira_comments, 
            latest_status,
            custom_fields
        )
    
    # ... handle other model types ...


def get_issue_data(
    self,
    issue_key: str,
    options: Optional[JiraFetchOptions] = None  # REPLACES individual flags
) -> Optional[JiraIssue]:
    """
    Get complete issue data with configurable fetch options.
    
    Args:
        issue_key: The issue key to fetch
        options: JiraFetchOptions specifying what additional data to fetch
    
    Returns:
        JiraIssue object or None if not found
    
    Example:
        # Using preset
        issue = service.get_issue_data('PROJ-123', JiraFetchOptions.for_rca_workflow())
        
        # Using builder pattern
        options = JiraFetchOptions().with_comments().with_custom_field('affected_customers')
        issue = service.get_issue_data('PROJ-123', options)
    """
    return self.get_data(issue_key, JiraIssue, options)


async def get_issue_data_async(
    self, 
    issue_key: str, 
    options: Optional[JiraFetchOptions] = None  # REPLACES individual flags
) -> Optional[JiraIssue]:
    """Async version of get_issue_data."""
    return await sync_to_async(self.get_issue_data)(issue_key, options)


async def batch_get_data_async(
    self, 
    issue_keys: List[str],
    batch_size: int = 50,
    options: Optional[JiraFetchOptions] = None  # REPLACES individual flags
) -> List[Optional[JiraIssue]]:
    """
    Batch process multiple issues with configurable fetch options.
    
    Args:
        issue_keys: List of issue keys to fetch
        batch_size: Maximum concurrent requests
        options: JiraFetchOptions specifying what additional data to fetch
    
    Returns:
        List of JiraIssue objects (None for failed fetches)
    
    Example:
        options = JiraFetchOptions.for_customer_defects()
        issues = await service.batch_get_data_async(
            ['PROJ-1', 'PROJ-2', 'PROJ-3'],
            options=options
        )
    """
    if options is None:
        options = JiraFetchOptions.default()
    
    async def fetch_single(issue_key: str) -> Optional[JiraIssue]:
        return await self.get_issue_data_async(issue_key, options)
    
    return await super().batch_get_issues_async(
        issue_keys=issue_keys,
        fetch_function=fetch_single,
        batch_size=batch_size
    )
```

#### 3.4 Backward Compatibility Wrapper (Optional - NO NEED TO DO THIS)

For backward compatibility with existing code using boolean flags:

```python
def get_issue_data_legacy(
    self,
    issue_key: str,
    fetch_comments: bool = False,
    fetch_latest_status: bool = False,
    fetch_custom_fields: bool = False
) -> Optional[JiraIssue]:
    """
    Legacy method signature for backward compatibility.
    
    DEPRECATED: Use get_issue_data(issue_key, options) instead.
    
    This method converts boolean flags to JiraFetchOptions internally.
    """
    import warnings
    warnings.warn(
        "get_issue_data_legacy is deprecated. Use get_issue_data with JiraFetchOptions.",
        DeprecationWarning,
        stacklevel=2
    )
    
    options = JiraFetchOptions(
        comments=fetch_comments,
        latest_status=fetch_latest_status,
        custom_fields=['affected_customers'] if fetch_custom_fields else []
    )
    return self.get_issue_data(issue_key, options)
```

#### 3.5 Update `_raw_issue_to_jira_issue()` Method

```python
def _raw_issue_to_jira_issue(
    self,
    raw_issue,
    jira_comments: Optional[List[JiraComment]] = None,
    latest_status: Optional[JiraLatestStatus] = None,
    custom_fields: Optional[JiraCustomFields] = None
) -> JiraIssue:
    """
    Convert raw Jira issue to JiraIssue model.
    
    Args:
        raw_issue: Raw Jira issue object from API
        jira_comments: List of JiraComment objects (optional)
        latest_status: JiraLatestStatus object (optional)
        custom_fields: JiraCustomFields object (optional)
    
    Returns:
        JiraIssue model instance
    """
    if jira_comments is None:
        jira_comments = []
    
    return JiraIssue(
        key=raw_issue.key,
        id=raw_issue.id,
        # ... existing fields ...
        latest_status=latest_status,
        custom_fields=custom_fields,
        fetch_timestamp=time.time(),
        cached_at=time.time()
    )
```

### Usage Examples

#### Example 1: Customer Defects Search

```python
# In CustomerDefectSearchService

async def search_unscheduled_defects_async(self) -> List[JiraIssue]:
    """Search for unscheduled defects with affected customers."""
    
    # Use preset for customer defects workflow
    options = JiraFetchOptions.for_customer_defects()
    
    search_result = await self.search_issues_async(custom_jql=jql)
    
    results = await self.jira_service.batch_get_data_async(
        search_result.issue_keys,
        options=options  # Single options parameter
    )
    return [r for r in results if r is not None]
```

#### Example 2: RCA Workflow

```python
# Fetch issues for RCA generation with comments and latest_status

options = JiraFetchOptions.for_rca_workflow()
issue = await jira_service.get_issue_data_async('BCVE-5106', options)

if issue.latest_status:
    print(f"Latest Status: {issue.latest_status.text}")
if issue.custom_fields and issue.custom_fields.affected_customers:
    print(f"Affected Customers: {issue.custom_fields.affected_customers.text}")
```

#### Example 3: Builder Pattern

```python
# Build options step by step using fluent API

options = (
    JiraFetchOptions()
    .with_comments()
    .with_latest_status()
    .with_custom_field('affected_customers')
    .with_custom_field('release')
)

issue = await jira_service.get_issue_data_async('BCVE-5106', options)
```

#### Example 4: Adding a New Custom Field in the Future

When adding a new custom field (e.g., `customer_priority`):

1. **Add to config/jira_custom_field.yaml**:
```yaml
customer_priority:
  field_id: "customfield_10051"
  display_name: "Customer Priority"
  field_type: "select"
  uses_adf: false
```

2. **Use immediately without code changes**:
```python
options = JiraFetchOptions(custom_fields=['affected_customers', 'customer_priority'])
issue = await jira_service.get_issue_data_async('BCVE-5106', options)

# Access via additional_fields
priority = issue.custom_fields.additional_fields.get('customer_priority')
```

3. **(Optional) Add named property to JiraCustomFields** for type safety:
```python
@dataclass
class JiraCustomFields:
    affected_customers: Optional[JiraADFField] = None
    customer_priority: Optional[str] = None  # Add when needed
    additional_fields: Dict[str, Any] = field(default_factory=dict)
```

4. **(Optional) Add new preset**:
```python
@classmethod
def for_priority_analysis(cls) -> 'JiraFetchOptions':
    return cls(custom_fields=['affected_customers', 'customer_priority'])
```

### 4. Database Changes (`customer_defect_service_model.py`)

#### 4.1 Update `CustomerDefectDetails` Model

```python
class CustomerDefectDetails(models.Model):
    """
    Stores detailed information about customer defects.
    """
    job_id = models.CharField(max_length=100, db_index=True)
    category = models.CharField(max_length=100, db_index=True)

    # Jira issue fields
    key = models.CharField(max_length=50, db_index=True, help_text="Jira issue key")
    defect_id = models.CharField(max_length=50, help_text="Defect ID")
    summary = models.TextField()
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=100)
    priority = models.CharField(max_length=50, blank=True, null=True)
    assignee = models.CharField(max_length=255, blank=True, null=True)
    reporter = models.CharField(max_length=255, blank=True, null=True)
    defect_created = models.DateTimeField(blank=True, null=True)
    defect_updated = models.DateTimeField(blank=True, null=True)
    issuetype = models.CharField(max_length=50)
    project = models.CharField(max_length=100)

    # JSON fields
    labels = models.JSONField(default=list)
    components = models.JSONField(default=list)
    fix_versions = models.JSONField(default=list)
    comments = models.JSONField(default=list)
    
    # NEW: Custom fields storage (includes affected_customers, etc.)
    custom_fields = models.JSONField(
        default=dict,
        help_text="Stores custom fields like affected_customers as JSON"
    )

    # Additional fields
    resolution = models.CharField(max_length=100, blank=True, null=True)
    url = models.URLField(max_length=500)

    # Owner assignment fields
    proposed_owner = models.CharField(max_length=255, blank=True, null=True)
    new_proposed_owner = models.CharField(max_length=255, blank=True, null=True)
    reason = models.TextField(blank=True, null=True, help_text="LLM-generated assignment reason")
    confidence = models.FloatField(blank=True, null=True, help_text="Assignment confidence score")

    # Tracking fields
    cached_at = models.DateTimeField(blank=True, null=True)
    fetch_timestamp = models.DateTimeField(auto_now_add=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'qm_app_customer_defect_details'
        ordering = ['-defect_updated']
        indexes = [
            models.Index(fields=['job_id', 'category']),
            models.Index(fields=['key']),
            models.Index(fields=['defect_updated']),
        ]

    def __str__(self):
        return f"{self.key} - {self.summary[:50]}"
    
    @property
    def affected_customers_text(self) -> str:
        """Extract affected customers text from custom_fields."""
        if not self.custom_fields:
            return ""
        affected = self.custom_fields.get('affected_customers', {})
        return affected.get('text', '') if affected else ""
```

#### 4.2 Database Migration

Generate and apply migration:

```bash
source .venv/bin/activate
python manage.py makemigrations qm_app --name add_custom_fields_to_customer_defect_details
python manage.py migrate
```

### 5. CustomerDefectSearchService Changes

Update `CustomerDefectSearchService` to use `JiraFetchOptions`:

```python
from qm_app.services.jira_service.models import JiraFetchOptions

class CustomerDefectSearchService(JiraSearchService):
    """
    Specialized search service for customer defect workflows.
    """
    
    # Default options for all customer defect searches
    DEFAULT_OPTIONS = JiraFetchOptions.for_customer_defects()
    
    async def search_unscheduled_defects_async(
        self,
        options: Optional[JiraFetchOptions] = None
    ) -> List[JiraIssue]:
        """
        Search for defects with Unscheduled or Empty release.
        
        Args:
            options: JiraFetchOptions for data fetching. 
                     Defaults to JiraFetchOptions.for_customer_defects()
        """
        if options is None:
            options = self.DEFAULT_OPTIONS
        
        base_jql = self._build_base_jql()
        # ... build JQL ...
        
        search_result = await self.search_issues_async(
            custom_jql=jql,
            fields=['key']
        )
        
        # Fetch with options
        results = await self.jira_service.batch_get_data_async(
            search_result.issue_keys,
            options=options  # Uses JiraFetchOptions
        )
        return [r for r in results if r is not None]
    
    async def search_urgent_research_defects_async(
        self,
        no_update_days: int = 14,
        options: Optional[JiraFetchOptions] = None
    ) -> List[JiraIssue]:
        """Search for urgent research defects."""
        if options is None:
            options = self.DEFAULT_OPTIONS
        # ... implementation using options ...
    
    async def search_future_release_defects_async(
        self,
        release_versions: List[str],
        options: Optional[JiraFetchOptions] = None
    ) -> List[JiraIssue]:
        """Search for future release defects."""
        if options is None:
            options = self.DEFAULT_OPTIONS
        # ... implementation using options ...
    
    async def search_defects_requiring_rca_async(
        self,
        tracking_start_date: str = '',
        lookback_months: int = 3,
        options: Optional[JiraFetchOptions] = None
    ) -> List[JiraIssue]:
        """
        Search for defects requiring RCA.
        Uses RCA workflow options by default.
        """
        if options is None:
            # RCA workflow needs comments and latest_status
            options = JiraFetchOptions.for_rca_workflow()
        # ... implementation using options ...
```

### 6. Customer Defect Processing Service Changes

Update the processing service to handle custom fields when saving to database:

```python
# In customer_defect_processing_service.py

def _jira_issue_to_defect_details(
    self, 
    jira_issue: JiraIssue, 
    job_id: str, 
    category: str
) -> CustomerDefectDetails:
    """Convert JiraIssue to CustomerDefectDetails for database storage."""
    
    # Extract custom fields for storage
    custom_fields_dict = {}
    if jira_issue.custom_fields:
        custom_fields_dict = jira_issue.custom_fields.to_dict()
    
    return CustomerDefectDetails(
        job_id=job_id,
        category=category,
        key=jira_issue.key,
        defect_id=jira_issue.id,
        summary=jira_issue.summary,
        # ... other fields ...
        custom_fields=custom_fields_dict,  # NEW
        # ... rest ...
    )
```

### 7. API Response Changes

Update the API views to include `affected_customers` in responses:

```python
# In views/customer_defect_views.py

def serialize_defect(defect: CustomerDefectDetails) -> Dict[str, Any]:
    """Serialize defect for API response."""
    return {
        'key': defect.key,
        'summary': defect.summary,
        'category': defect.category,
        'priority': defect.priority,
        'status': defect.status,
        'proposed_owner': defect.proposed_owner,
        'new_proposed_owner': defect.new_proposed_owner,
        'url': defect.url,
        # NEW: Include affected customers text
        'affected_customers': defect.affected_customers_text,
        # Or full custom fields if needed
        'custom_fields': defect.custom_fields,
    }
```

### 8. Frontend Changes

#### 8.1 Update Table Structure (`static/jira/js/customer-defects/main.js`)

Add the new column to the table header and rows:

```javascript
/**
 * Create completed defect row HTML - Updated with Affected Customers column
 */
createCompletedDefectRow(defect, category) {
    const issueKey = defect.key || defect.issue_key;
    const summary = defect.summary || 'No summary';
    const defectCategory = defect.category || 'N/A';
    const priority = defect.priority || 'Medium';
    const status = defect.status || 'Unknown';
    const owner = defect.new_proposed_owner || defect.proposed_owner || 'Unassigned';
    
    // NEW: Extract affected customers
    const affectedCustomers = defect.affected_customers || 
                              defect.custom_fields?.affected_customers?.text || 
                              '';
    
    const showCheckbox = category === 'requires_rca';
    const showCategory = category === 'all';
    
    return `
        <tr class="completed-defect-row" data-issue-key="${issueKey}" data-job-id="${this.currentJobId}">
            ${showCheckbox ? `
            <td class="col-checkbox">
                <input type="checkbox" class="form-check-input completed-rca-select-checkbox" 
                       value="${issueKey}">
            </td>` : ''}
            <td class="col-issue-key">
                <a href="${defect.url || '#'}" target="_blank" class="issue-key">${issueKey}</a>
            </td>
            <td class="col-summary">
                <div class="summary-cell" title="${this.escapeHtml(summary)}">
                    ${this.escapeHtml(summary)}
                </div>
            </td>
            <!-- NEW: Affected Customers Column -->
            <td class="col-affected-customers">
                <div class="affected-customers-cell" title="${this.escapeHtml(affectedCustomers)}">
                    ${this.formatAffectedCustomers(affectedCustomers)}
                </div>
            </td>
            ${showCategory ? `<td class="col-category"><span class="category-badge category-${defectCategory}">${this.formatCategoryLabel(defectCategory)}</span></td>` : ''}
            <td class="col-priority"><span class="badge bg-${this.getPriorityClass(priority)}">${priority}</span></td>
            <td class="col-status"><span class="badge bg-secondary">${status}</span></td>
            <td class="col-owner">${this.createOwnerDisplay(owner)}</td>
            <td class="col-actions">
                <!-- ... existing actions ... -->
            </td>
        </tr>
    `;
}

/**
 * Format affected customers for display
 * @param {string} text - Raw affected customers text
 * @returns {string} Formatted HTML
 */
formatAffectedCustomers(text) {
    if (!text) {
        return '<span class="text-muted">—</span>';
    }
    
    // Truncate long text with ellipsis
    const maxLength = 50;
    if (text.length > maxLength) {
        return `<span class="text-truncate d-inline-block" style="max-width: 200px;">${this.escapeHtml(text.substring(0, maxLength))}...</span>`;
    }
    
    return this.escapeHtml(text);
}
```

#### 8.2 Update Table Headers (Django Template)

Update the HTML template with the new column header:

```html
<!-- In templates/jira/customer_defects.html or equivalent -->

<table id="completedDefectsTable-all" class="table table-hover">
    <thead>
        <tr>
            <th class="col-issue-key">Issue Key</th>
            <th class="col-summary">Summary</th>
            <!-- NEW: Affected Customers Column -->
            <th class="col-affected-customers">Affected Customers</th>
            <th class="col-category">Category</th>
            <th class="col-priority">Priority</th>
            <th class="col-status">Status</th>
            <th class="col-owner">Proposed Owner</th>
            <th class="col-actions">Actions</th>
        </tr>
    </thead>
    <tbody>
        <!-- Dynamic content -->
    </tbody>
</table>
```

#### 8.3 Add CSS Styles (`static/jira/css/customer-defects.css`)

The Affected Customers column uses the same overflow behavior as the Summary column:
- Text is truncated with ellipsis when it overflows
- Full text is displayed on hover via native browser `title` attribute tooltip
- This provides consistent UX across both columns

```css
/* Affected Customers Column Styles */
.col-affected-customers {
    width: 150px !important;
    min-width: 120px !important;
    max-width: 200px !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    white-space: nowrap !important;
}

/* Affected Customers Cell - same behavior as summary-cell */
.affected-customers-cell {
    display: block;
    max-width: 100%;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    white-space: nowrap !important;
    cursor: default;
}

.affected-customers-cell:hover {
    color: var(--defect-primary);
}

/* Badge for customer count if applicable */
.customer-count-badge {
    background-color: #17a2b8;
    color: white;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.75rem;
}
```

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              Data Flow                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────┐      ┌──────────────────┐      ┌─────────────────────┐     │
│  │ Jira API    │──────│ JiraService      │──────│ JiraIssue Model     │     │
│  │             │      │ (options=Jira    │      │ (custom_fields:     │     │
│  │ customfield │      │  FetchOptions)   │      │  JiraCustomFields)  │     │
│  │ _10049      │      │                  │      │                     │     │
│  └─────────────┘      └──────────────────┘      └─────────────────────┘     │
│                                                           │                  │
│                                                           ▼                  │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ CustomerDefectSearchService                                          │    │
│  │ - search_*_defects_async(options=JiraFetchOptions.for_customer_...)  │    │
│  │ - Returns List[JiraIssue] with custom_fields populated               │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                       │
│                                      ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ CustomerDefectProcessingService                                      │    │
│  │ - Converts JiraIssue to CustomerDefectDetails                        │    │
│  │ - Saves custom_fields to database as JSON                            │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                       │
│                                      ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ PostgreSQL Database                                                  │    │
│  │ qm_app_customer_defect_details                                       │    │
│  │ - custom_fields: JSONB {affected_customers: {text: "...", raw_adf}}  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                       │
│                                      ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ API Response (Views)                                                 │    │
│  │ - Includes affected_customers in JSON response                       │    │
│  │ - Uses affected_customers_text property                              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                       │
│                                      ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ Frontend (main.js)                                                   │    │
│  │ - Renders "Affected Customers" column                                │    │
│  │ - Truncates long text with tooltip                                   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Implementation Checklist

### Phase 1: Backend Model & Service Changes
- [ ] Add `JiraFetchOptions` dataclass to `jira_search_model.py`
  - [ ] Include `comments`, `latest_status`, `custom_fields` attributes
  - [ ] Implement factory methods: `default()`, `for_customer_defects()`, `for_rca_workflow()`, `for_full_details()`
  - [ ] Implement fluent builder methods: `with_comments()`, `with_latest_status()`, `with_custom_field()`
  - [ ] Implement `to_cache_key_suffix()` for cache key generation
- [ ] Add `JiraADFField` dataclass to `jira_issue_model.py`
- [ ] Add `JiraCustomFields` dataclass to `jira_issue_model.py`
- [ ] Update `JiraIssue` dataclass with `custom_fields` field
- [ ] Update `from_dict()` and `to_dict()` methods in `JiraIssue`
- [ ] Export new models in `models/__init__.py`

### Phase 2: JiraService Changes
- [ ] Add `_extract_custom_fields(fields, options: JiraFetchOptions)` method to `JiraService`
  - [ ] Iterate over `options.custom_fields` list
  - [ ] Read field configuration from `jira_custom_field.yaml`
  - [ ] Handle both ADF and non-ADF field types
- [ ] Update `get_data()` to accept `options: Optional[JiraFetchOptions] = None`
- [ ] Update `get_issue_data()` to accept `options: Optional[JiraFetchOptions] = None`
- [ ] Update `get_issue_data_async()` to accept `options: Optional[JiraFetchOptions] = None`
- [ ] Update `batch_get_data_async()` to accept `options: Optional[JiraFetchOptions] = None`
- [ ] Update `_raw_issue_to_jira_issue()` with `custom_fields` parameter

### Phase 3: Database Changes
- [ ] Add `custom_fields` JSONField to `CustomerDefectDetails`
- [ ] Add `affected_customers_text` property
- [ ] Create and apply database migration

### Phase 4: Search & Processing Service Changes
- [ ] Update `CustomerDefectSearchService` methods to use `JiraFetchOptions`
  - [ ] Add `DEFAULT_OPTIONS = JiraFetchOptions.for_customer_defects()`
  - [ ] Update method signatures to accept `options: Optional[JiraFetchOptions] = None`
- [ ] Update `CustomerDefectProcessingService` to save custom_fields
- [ ] Verify data is correctly persisted to database

### Phase 5: API Changes
- [ ] Update API serializers to include `affected_customers`
- [ ] Verify API response format

### Phase 6: Frontend Changes
- [ ] Update table header HTML template
- [ ] Update `createCompletedDefectRow()` method
- [ ] Add `formatAffectedCustomers()` helper method
- [ ] Add CSS styles for new column
- [ ] Test responsive behavior

### Phase 7: Testing & Validation
- [ ] Unit tests for `JiraFetchOptions` (factory methods, builder methods, cache key generation)
- [ ] Unit tests for `JiraADFField` and `JiraCustomFields`
- [ ] Integration tests for `_extract_custom_fields()` method
- [ ] Integration tests for service methods with different `JiraFetchOptions`
- [ ] API endpoint tests
- [ ] Frontend visual testing
- [ ] End-to-end test with real Jira data

## Migration Notes

1. **Backward Compatibility**: 
   - `JiraFetchOptions.default()` returns an options object with all fetch flags disabled
   - Methods accept `Optional[JiraFetchOptions] = None` and default to `JiraFetchOptions.default()`

2. **Extensibility**:
   - New custom fields can be added to `jira_custom_field.yaml` without code changes
   - Access new fields via `custom_fields.additional_fields['field_name']`
   - Named properties can be added to `JiraCustomFields` for frequently used fields
   - New presets can be added as factory methods on `JiraFetchOptions`

3. **Database Migration**: 
   - The new `custom_fields` JSONField has `default=dict`, making it safe for existing rows

4. **API Compatibility**: 
   - The new `affected_customers` field is additive; existing API consumers won't break

5. **Frontend Graceful Degradation**: 
   - If `affected_customers` is missing, shows "—" placeholder

## Configuration Reference

| Config Key | Description | Value |
|------------|-------------|-------|
| `affected_customers.field_id` | Jira custom field ID | `customfield_10049` |
| `affected_customers.display_name` | Field display name | `affected customers[paragraph]` |
| `affected_customers.field_type` | Field type | `paragraph` |
| `affected_customers.uses_adf` | Uses ADF format | `true` |

## References

- [JIRA_INCLUDE_LATEST_STATUS_DESIGN.md](./JIRA_INCLUDE_LATEST_STATUS_DESIGN.md) - Pattern for ADF field extraction
- [Atlassian Document Format](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/) - ADF structure reference
- [config/jira_custom_field.yaml](../../../config/jira_custom_field.yaml) - Custom field configuration

