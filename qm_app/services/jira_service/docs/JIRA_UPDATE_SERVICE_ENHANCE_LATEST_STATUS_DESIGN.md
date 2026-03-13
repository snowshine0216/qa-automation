# Jira Update Service Enhancement - Latest Status with ADF Support

## Overview

This document describes the enhancement to `JiraUpdateService` to support updating the "Latest Status[Paragraph]" field using Atlassian Document Format (ADF), preserving existing content and formatting when appending new content.

## Problem Statement

Currently, the `JiraUpdateService.update_issue_field_async()` method:
1. Takes a raw string `field_value`
2. Creates a **new** ADF document from scratch via `transform_to_atlassian_document()`
3. **Replaces** all existing content in the field

This approach has critical limitations:
- **Loses existing formatting**: Bold, colors, links, lists, etc. are discarded
- **Loses existing content**: All previous content is replaced
- **No append support**: Cannot add to existing content without replacing it

### Current Flow (Problematic)

```
RCAAutomationService.update_jira_issue_latest_status_async()
    → JiraUpdateService.update_issue_field_async(issue_key, field_name, "new text")
        → transform_to_atlassian_document("new text")  # Creates new ADF
        → issue.update(fields={field_name: new_adf})   # Replaces everything
```

## Requirements

1. **Preserve existing ADF structure**: When updating, optionally fetch and preserve existing content
2. **Support append mode**: Add new content to existing ADF without replacing
3. **Support raw ADF input**: Accept pre-constructed ADF for direct updates
4. **Maintain backward compatibility**: Existing callers should work unchanged
5. **Integration with JiraLatestStatus model**: Use the model from JIRA_INCLUDE_LATEST_STATUS_DESIGN.md

## Background: ADF Structure

Reference the [JIRA_INCLUDE_LATEST_STATUS_DESIGN.md](./JIRA_INCLUDE_LATEST_STATUS_DESIGN.md) for complete ADF documentation.

Key structure:
```json
{
    "type": "doc",
    "version": 1,
    "content": [
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "Existing content", "marks": [{"type": "strong"}]}
            ]
        }
    ]
}
```

## Implementation Design

### 1. New Methods in JiraUpdateService

#### 1.1 `update_issue_field_with_adf_async()` - Direct ADF Update

```python
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def update_issue_field_with_adf_async(
    self,
    issue_key: str,
    field_name: str,
    adf_content: Dict[str, Any]
) -> bool:
    """
    Update a Jira field with raw ADF content.
    
    Use this when you have pre-constructed ADF and want direct control
    over the document structure.
    
    Args:
        issue_key: Jira issue key (e.g., 'BCVE-5106')
        field_name: Field name or custom field ID
        adf_content: Complete ADF document structure
    
    Returns:
        True if update successful, False otherwise
    
    Example:
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": "Hello"}]}
            ]
        }
        success = await service.update_issue_field_with_adf_async(
            "BCVE-5106", "customfield_10050", adf
        )
    """
    try:
        self.logger.info(f"Updating field '{field_name}' for issue {issue_key} with ADF")
        
        jira_client = self.get_jira_service()
        issue = jira_client.issue(issue_key)
        update_async = sync_to_async(issue.update)
        
        await update_async(fields={field_name: adf_content})
        
        self.logger.info(f"Successfully updated {field_name} for {issue_key} with ADF")
        return True
        
    except Exception as e:
        self.logger.error(
            f"Failed to update {field_name} for {issue_key} with ADF: {str(e)}",
            exc_info=True
        )
        return False
```

#### 1.2 `update_latest_status_append_async()` - Append to Latest Status Field

**Note**: This method is specifically designed for the "Latest Status[Paragraph]" field.
It reuses the existing `JiraService.get_issue_data_async()` with `fetch_latest_status=True`
to avoid duplicating code from `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`.

```python
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def update_latest_status_append_async(
    self,
    issue_key: str,
    new_content: str,
    add_separator: bool = True,
    add_timestamp: bool = False
) -> bool:
    """
    Append new content to the Latest Status field while preserving existing content.
    
    This method:
    1. Fetches the current Latest Status via get_issue_data_async(fetch_latest_status=True)
    2. Appends new content as additional paragraphs
    3. Updates the field with the merged ADF
    
    Uses existing JiraService functionality to avoid code duplication with
    JIRA_INCLUDE_LATEST_STATUS_DESIGN.md.
    
    Args:
        issue_key: Jira issue key
        new_content: Text content to append
        add_separator: Whether to add a horizontal rule between old and new content
        add_timestamp: Whether to add timestamp before new content
    
    Returns:
        True if update successful, False otherwise
    
    Example:
        success = await service.update_latest_status_append_async(
            issue_key="BCVE-5106",
            new_content="RCA: Root cause identified...",
            add_separator=True,
            add_timestamp=True
        )
    """
    try:
        self.logger.info(
            f"Appending to Latest Status field for issue {issue_key}"
        )
        
        # Get field ID from configuration
        field_name = self._get_latest_status_field_id()
        
        # Step 1: Fetch existing ADF content via JiraService
        # Uses get_issue_data_async(fetch_latest_status=True) - no code duplication
        existing_adf = await self._fetch_existing_latest_status_adf_async(issue_key)
        
        # Step 2: Build new content blocks
        new_content_blocks = self._build_content_blocks(
            text=new_content,
            add_separator=add_separator,
            add_timestamp=add_timestamp
        )
        
        # Step 3: Merge existing and new content
        merged_adf = self._merge_adf_content(existing_adf, new_content_blocks)
        
        # Step 4: Update with merged ADF
        return await self.update_issue_field_with_adf_async(
            issue_key=issue_key,
            field_name=field_name,
            adf_content=merged_adf
        )
        
    except Exception as e:
        self.logger.error(
            f"Failed to append to Latest Status for {issue_key}: {str(e)}",
            exc_info=True
        )
        return False


def _get_latest_status_field_id(self) -> str:
    """
    Get the Latest Status field ID from configuration.
    
    Returns:
        Custom field ID (e.g., 'customfield_10050')
    """
    from qm_app.services.configuration_service.configuration_service import get_config_service
    
    config_service = get_config_service()
    return config_service.get_value(
        'jira_custom_field',
        'latest_status.field_id',
        default='customfield_10050'
    )
```

#### 1.3 `update_latest_status_append_adf_async()` - Append Raw ADF Blocks

**Note**: This method is specifically designed for the "Latest Status[Paragraph]" field.
It reuses the existing `JiraService.get_issue_data_async()` with `fetch_latest_status=True`
to avoid duplicating code from `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`.

```python
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def update_latest_status_append_adf_async(
    self,
    issue_key: str,
    new_adf_blocks: List[Dict[str, Any]],
    add_separator: bool = True
) -> bool:
    """
    Append ADF content blocks to Latest Status field while preserving existing content.
    
    Use this when you have pre-constructed ADF blocks (paragraphs, lists, etc.)
    and want to append them to existing Latest Status content.
    
    Uses existing JiraService functionality to avoid code duplication with
    JIRA_INCLUDE_LATEST_STATUS_DESIGN.md.
    
    Args:
        issue_key: Jira issue key
        new_adf_blocks: List of ADF content blocks to append
        add_separator: Whether to add a horizontal rule between old and new content
    
    Returns:
        True if update successful, False otherwise
    
    Example:
        blocks = [
            {
                "type": "paragraph",
                "content": [
                    {"type": "text", "text": "Root Cause: ", "marks": [{"type": "strong"}]},
                    {"type": "text", "text": "Memory leak in connection pool"}
                ]
            }
        ]
        success = await service.update_latest_status_append_adf_async(
            issue_key="BCVE-5106",
            new_adf_blocks=blocks
        )
    """
    try:
        self.logger.info(
            f"Appending ADF blocks to Latest Status field for issue {issue_key}"
        )
        
        # Get field ID from configuration
        field_name = self._get_latest_status_field_id()
        
        # Step 1: Fetch existing ADF content via JiraService
        # Uses get_issue_data_async(fetch_latest_status=True) - no code duplication
        existing_adf = await self._fetch_existing_latest_status_adf_async(issue_key)
        
        # Step 2: Optionally add separator
        blocks_to_add = []
        if add_separator and existing_adf and existing_adf.get('content'):
            blocks_to_add.append({"type": "rule"})
        
        blocks_to_add.extend(new_adf_blocks)
        
        # Step 3: Merge existing and new content
        merged_adf = self._merge_adf_content(existing_adf, blocks_to_add)
        
        # Step 4: Update with merged ADF
        return await self.update_issue_field_with_adf_async(
            issue_key=issue_key,
            field_name=field_name,
            adf_content=merged_adf
        )
        
    except Exception as e:
        self.logger.error(
            f"Failed to append ADF blocks to {field_name} for {issue_key}: {str(e)}",
            exc_info=True
        )
        return False
```

### 2. Helper Methods

#### 2.1 `_fetch_existing_latest_status_adf_async()` - Fetch Existing ADF via JiraService

**Note**: This method reuses the existing `get_issue_data_async()` from `JiraService` with
`fetch_latest_status=True` parameter, avoiding code duplication with `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`.

The `JiraService` already provides:
- `_extract_latest_status()` - Extracts latest status field preserving raw ADF
- `_property_holder_to_dict()` - Converts PropertyHolder to dict recursively

```python
async def _fetch_existing_latest_status_adf_async(
    self,
    issue_key: str
) -> Optional[Dict[str, Any]]:
    """
    Fetch the current ADF content of the Latest Status field.
    
    Uses the existing JiraService.get_issue_data_async() with fetch_latest_status=True
    to leverage the already implemented ADF extraction logic.
    
    This approach:
    - Reuses existing code from JIRA_INCLUDE_LATEST_STATUS_DESIGN.md
    - Uses _extract_latest_status() and _property_holder_to_dict() from JiraService
    - Maintains single source of truth for ADF extraction
    
    Args:
        issue_key: Jira issue key
    
    Returns:
        ADF dictionary or None if field is empty
    
    Example:
        existing_adf = await self._fetch_existing_latest_status_adf_async("BCVE-5106")
        if existing_adf:
            # Merge with new content
            pass
    """
    try:
        jira_service = self.get_jira_service()
        
        # Use existing get_issue_data_async with fetch_latest_status=True
        issue = await jira_service.get_issue_data_async(
            issue_key,
            fetch_comments=False,
            fetch_latest_status=True
        )
        
        if not issue:
            self.logger.debug(f"Could not fetch issue {issue_key}")
            return None
        
        # Check if latest_status exists and has content
        if issue.latest_status and issue.latest_status.has_content():
            return issue.latest_status.raw_adf
        
        return None
        
    except Exception as e:
        self.logger.debug(f"Could not fetch Latest Status ADF for {issue_key}: {e}")
        return None
```

#### 2.2 Alternative: Generic Custom Field Fetcher (Future Extension)

For fetching other custom fields (not just Latest Status), a generic approach can be added
to `JiraService` following the same pattern as `fetch_latest_status`:

```python
# In jira_service.py - extend get_issue_data_async signature
async def get_issue_data_async(
    self, 
    issue_key: str, 
    fetch_comments: bool = False,
    fetch_latest_status: bool = False,
    fetch_custom_fields: Optional[List[str]] = None  # Future: generic custom field fetch
) -> Optional[JiraIssue]:
    """
    Async version of get_issue_data with optional field fetching.
    
    Args:
        issue_key: The issue key to fetch
        fetch_comments: Whether to fetch comments
        fetch_latest_status: Whether to fetch Latest Status field
        fetch_custom_fields: Optional list of custom field IDs to fetch (future)
    
    Returns:
        JiraIssue object or None if not found
    """
    return await sync_to_async(self.get_issue_data)(
        issue_key, fetch_comments, fetch_latest_status
    )
```

**Current Implementation**: Uses `fetch_latest_status=True` flag.
**Future Extension**: Can add `fetch_custom_fields` parameter for generic custom field support.

#### 2.2 `_build_content_blocks()` - Build ADF Blocks from Text

```python
def _build_content_blocks(
    self,
    text: str,
    add_separator: bool = True,
    add_timestamp: bool = False
) -> List[Dict[str, Any]]:
    """
    Build ADF content blocks from plain text.
    
    Args:
        text: Plain text content
        add_separator: Whether to add a horizontal rule
        add_timestamp: Whether to add timestamp header
    
    Returns:
        List of ADF content blocks
    """
    from datetime import datetime
    
    blocks = []
    
    # Add horizontal rule separator
    if add_separator:
        blocks.append({"type": "rule"})
    
    # Add timestamp if requested
    if add_timestamp:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        blocks.append({
            "type": "paragraph",
            "content": [
                {
                    "type": "text",
                    "text": f"[Update: {timestamp}]",
                    "marks": [{"type": "em"}]  # Italic
                }
            ]
        })
    
    # Add main content paragraph
    blocks.append({
        "type": "paragraph",
        "content": [
            {"type": "text", "text": text}
        ]
    })
    
    return blocks
```

#### 2.3 `_merge_adf_content()` - Merge ADF Documents

```python
def _merge_adf_content(
    self,
    existing_adf: Optional[Dict[str, Any]],
    new_blocks: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Merge new content blocks into existing ADF document.
    
    Args:
        existing_adf: Existing ADF document (or None)
        new_blocks: New content blocks to append
    
    Returns:
        Merged ADF document
    """
    # If no existing content, create new document
    if not existing_adf or not existing_adf.get('content'):
        return {
            "type": "doc",
            "version": 1,
            "content": new_blocks
        }
    
    # Clone existing ADF to avoid mutation
    merged = {
        "type": existing_adf.get('type', 'doc'),
        "version": existing_adf.get('version', 1),
        "content": list(existing_adf.get('content', []))
    }
    
    # Append new blocks
    merged['content'].extend(new_blocks)
    
    return merged
```

### 3. Enhanced Existing Method - `update_issue_field_async()`

Update the existing method to support both replace and append modes.

**Note**: Append mode currently only supports the Latest Status field, as it requires
the existing `get_issue_data_async(fetch_latest_status=True)` functionality from
`JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`. For other custom fields, extend the JiraService
with similar `fetch_<field_name>=True` parameters.

```python
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def update_issue_field_async(
    self,
    issue_key: str,
    field_name: str,
    field_value: str,
    append_mode: bool = False,
    preserve_formatting: bool = False,
    add_separator: bool = True,
    add_timestamp: bool = False
) -> bool:
    """
    Update a specific field in a Jira issue.
    
    Enhanced to support both replace and append modes with ADF formatting.
    
    Note: Append mode currently only supports the Latest Status field.
    For other fields, append_mode=True will raise a warning and fall back to replace.
    
    Args:
        issue_key: Jira issue key (e.g., 'BCVE-5106')
        field_name: Field name or custom field ID (e.g., 'customfield_10050')
        field_value: Value to set in the field
        append_mode: If True, append to existing content; if False, replace
                    (Note: Only supported for Latest Status field)
        preserve_formatting: If True and append_mode=False, preserve existing
                           content structure (adds new content at end)
        add_separator: Add horizontal rule between old and new content (for append)
        add_timestamp: Add timestamp before new content (for append)
    
    Returns:
        True if update successful, False otherwise
    
    Example (Replace mode - default, backward compatible):
        success = await service.update_issue_field_async(
            issue_key="BCVE-5106",
            field_name="customfield_10050",
            field_value="Root cause identified..."
        )
    
    Example (Append mode - Latest Status field only):
        success = await service.update_issue_field_async(
            issue_key="BCVE-5106",
            field_name="customfield_10050",  # Must be Latest Status field ID
            field_value="Additional RCA notes...",
            append_mode=True,
            add_separator=True,
            add_timestamp=True
        )
    """
    try:
        self.logger.info(
            f"Updating field '{field_name}' for issue {issue_key} "
            f"(append_mode={append_mode})"
        )
        
        # Handle append mode - check if field is Latest Status
        latest_status_field_id = self._get_latest_status_field_id()
        
        if append_mode or preserve_formatting:
            # Check if the field is Latest Status (append supported)
            if field_name == latest_status_field_id:
                # Use the Latest Status specific append method
                # which leverages get_issue_data_async(fetch_latest_status=True)
                return await self.update_latest_status_append_async(
                    issue_key=issue_key,
                    new_content=field_value,
                    add_separator=add_separator,
                    add_timestamp=add_timestamp
                )
            else:
                # Append mode not supported for this field yet
                self.logger.warning(
                    f"Append mode only supported for Latest Status field "
                    f"({latest_status_field_id}). Field '{field_name}' will be replaced."
                )
                # Fall through to replace mode
        
        # Default: Replace mode (original behavior)
        jira_client = self.get_jira_service()
        issue = jira_client.issue(issue_key)
        update_async = sync_to_async(issue.update)
        
        # Transform to ADF format
        adf_value = self.transform_to_atlassian_document(field_value)
        await update_async(fields={field_name: adf_value})
        
        self.logger.info(f"Successfully updated {field_name} for {issue_key}")
        return True
        
    except Exception as e:
        self.logger.error(
            f"Failed to update {field_name} for {issue_key}: {str(e)}",
            exc_info=True
        )
        return False
```

### 4. Batch Methods with Append Support

#### 4.1 `update_latest_status_batch_append_async()`

**Note**: This method is specifically designed for the "Latest Status[Paragraph]" field.
It uses `update_latest_status_append_async()` which leverages `get_issue_data_async(fetch_latest_status=True)`.

```python
async def update_latest_status_batch_append_async(
    self,
    updates: List[Tuple[str, str]],
    add_separator: bool = True,
    add_timestamp: bool = False
) -> Dict[str, bool]:
    """
    Append content to Latest Status field for multiple Jira issues in batch.
    
    Preserves existing content for each issue and appends new content.
    Uses existing JiraService functionality via update_latest_status_append_async().
    
    Args:
        updates: List of tuples (issue_key, new_content)
        add_separator: Add horizontal rule between old and new content
        add_timestamp: Add timestamp before new content
    
    Returns:
        Dictionary mapping issue_key to success status (True/False)
    
    Example:
        updates = [
            ("BCVE-5106", "RCA: Memory leak identified"),
            ("BCVE-5107", "RCA: Configuration error"),
        ]
        results = await service.update_latest_status_batch_append_async(
            updates=updates
        )
    """
    try:
        self.logger.info(
            f"Starting batch append to Latest Status for {len(updates)} issues"
        )
        
        async def update_single(issue_key: str, field_value: str) -> Tuple[str, bool]:
            # Uses update_latest_status_append_async which leverages
            # get_issue_data_async(fetch_latest_status=True)
            success = await self.update_latest_status_append_async(
                issue_key=issue_key,
                new_content=field_value,
                add_separator=add_separator,
                add_timestamp=add_timestamp
            )
            return (issue_key, success)
        
        tasks = [
            update_single(issue_key, field_value) 
            for issue_key, field_value in updates
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        result_dict = {}
        for idx, result in enumerate(results):
            issue_key = updates[idx][0]
            
            if isinstance(result, Exception):
                self.logger.error(f"Exception updating {issue_key}: {str(result)}")
                result_dict[issue_key] = False
            else:
                result_dict[result[0]] = result[1]
        
        successful = sum(1 for success in result_dict.values() if success)
        failed = len(result_dict) - successful
        
        self.logger.info(
            f"Batch append to Latest Status completed: "
            f"{successful} successful, {failed} failed"
        )
        
        return result_dict
        
    except Exception as e:
        self.logger.error(
            f"Batch append to Latest Status failed: {str(e)}",
            exc_info=True
        )
        return {issue_key: False for issue_key, _ in updates}
```

### 5. ADF Builder Utility Class

For complex ADF construction, add a utility class:

```python
class ADFBuilder:
    """
    Utility class for building Atlassian Document Format (ADF) content.
    
    Provides a fluent interface for constructing ADF documents with
    proper formatting, styles, and structure.
    """
    
    def __init__(self):
        """Initialize an empty ADF document."""
        self.content: List[Dict[str, Any]] = []
    
    def add_paragraph(
        self,
        text: str,
        bold: bool = False,
        italic: bool = False,
        color: Optional[str] = None,
        link: Optional[str] = None
    ) -> 'ADFBuilder':
        """
        Add a paragraph with optional styling.
        
        Args:
            text: Paragraph text
            bold: Apply bold formatting
            italic: Apply italic formatting
            color: Text color (e.g., "#ff0000")
            link: URL for hyperlink
        
        Returns:
            Self for method chaining
        """
        marks = []
        if bold:
            marks.append({"type": "strong"})
        if italic:
            marks.append({"type": "em"})
        if color:
            marks.append({"type": "textColor", "attrs": {"color": color}})
        if link:
            marks.append({"type": "link", "attrs": {"href": link}})
        
        text_node = {"type": "text", "text": text}
        if marks:
            text_node["marks"] = marks
        
        self.content.append({
            "type": "paragraph",
            "content": [text_node]
        })
        
        return self
    
    def add_heading(
        self,
        text: str,
        level: int = 3
    ) -> 'ADFBuilder':
        """
        Add a heading.
        
        Args:
            text: Heading text
            level: Heading level (1-6)
        
        Returns:
            Self for method chaining
        """
        self.content.append({
            "type": "heading",
            "attrs": {"level": min(max(level, 1), 6)},
            "content": [{"type": "text", "text": text}]
        })
        
        return self
    
    def add_rule(self) -> 'ADFBuilder':
        """Add a horizontal rule."""
        self.content.append({"type": "rule"})
        return self
    
    def add_bullet_list(self, items: List[str]) -> 'ADFBuilder':
        """
        Add a bullet list.
        
        Args:
            items: List of bullet point texts
        
        Returns:
            Self for method chaining
        """
        list_items = []
        for item in items:
            list_items.append({
                "type": "listItem",
                "content": [{
                    "type": "paragraph",
                    "content": [{"type": "text", "text": item}]
                }]
            })
        
        self.content.append({
            "type": "bulletList",
            "content": list_items
        })
        
        return self
    
    def add_code_block(
        self,
        code: str,
        language: Optional[str] = None
    ) -> 'ADFBuilder':
        """
        Add a code block.
        
        Args:
            code: Code content
            language: Programming language for syntax highlighting
        
        Returns:
            Self for method chaining
        """
        code_block = {
            "type": "codeBlock",
            "content": [{"type": "text", "text": code}]
        }
        if language:
            code_block["attrs"] = {"language": language}
        
        self.content.append(code_block)
        
        return self
    
    def add_timestamp(self) -> 'ADFBuilder':
        """Add current timestamp in italic."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return self.add_paragraph(f"[Update: {timestamp}]", italic=True)
    
    def build(self) -> Dict[str, Any]:
        """
        Build the final ADF document.
        
        Returns:
            Complete ADF document dictionary
        """
        return {
            "type": "doc",
            "version": 1,
            "content": self.content
        }
    
    def get_blocks(self) -> List[Dict[str, Any]]:
        """
        Get just the content blocks (for appending to existing ADF).
        
        Returns:
            List of content blocks
        """
        return self.content
```

## Usage Examples

### Example 1: Append RCA Content to Existing Latest Status

```python
from qm_app.services.jira_service.jira_update_service import JiraUpdateService

update_service = JiraUpdateService()

# Append RCA content while preserving existing content
# Uses get_issue_data_async(fetch_latest_status=True) internally
success = await update_service.update_latest_status_append_async(
    issue_key="BCVE-5106",
    new_content="Root Cause: Memory leak in connection pool due to improper cleanup.",
    add_separator=True,
    add_timestamp=True
)
```

### Example 2: Append with Rich Formatting

```python
from qm_app.services.jira_service.jira_update_service import JiraUpdateService, ADFBuilder

update_service = JiraUpdateService()

# Build rich ADF content
adf_builder = ADFBuilder()
adf_blocks = (
    adf_builder
    .add_rule()
    .add_timestamp()
    .add_heading("Root Cause Analysis", level=3)
    .add_paragraph("Root Cause: ", bold=True)
    .add_paragraph("Memory leak in connection pool")
    .add_heading("Resolution", level=3)
    .add_bullet_list([
        "Implemented connection timeout",
        "Added cleanup on error",
        "Updated monitoring alerts"
    ])
    .get_blocks()
)

# Append formatted content to Latest Status
# Uses get_issue_data_async(fetch_latest_status=True) internally
success = await update_service.update_latest_status_append_adf_async(
    issue_key="BCVE-5106",
    new_adf_blocks=adf_blocks,
    add_separator=False  # Already added via builder
)
```

### Example 3: Integration with RCAAutomationService

Update `RCAAutomationService` to preserve existing content:

```python
# In rca_automation_service.py

async def update_jira_issue_latest_status_async(
    self,
    issue_key: str,
    field_value: str,
    append_mode: bool = True  # Default to append to preserve existing
) -> bool:
    """
    Update Jira issue with RCA content in the "latest status" field.
    
    Args:
        issue_key: Jira issue key
        field_value: RCA content to add
        append_mode: If True, append to existing; if False, replace
    
    Returns:
        True if update successful, False otherwise
    """
    try:
        self.logger.info(f"Updating Jira issue {issue_key} with RCA content")
        
        if append_mode:
            # Uses get_issue_data_async(fetch_latest_status=True) internally
            return await self.jira_update_service.update_latest_status_append_async(
                issue_key=issue_key,
                new_content=field_value,
                add_separator=True,
                add_timestamp=True
            )
        else:
            return await self.jira_update_service.update_issue_field_async(
                issue_key=issue_key,
                field_name=self.LATEST_STATUS_FIELD_ID,
                field_value=field_value
            )
            
    except Exception as e:
        self.logger.error(
            f"Failed to update Jira issue {issue_key}: {str(e)}",
            exc_info=True
        )
        return False


async def update_jira_issues_latest_status_batch_async(
    self,
    updates: List[Tuple[str, str]],
    append_mode: bool = True
) -> Dict[str, bool]:
    """
    Update multiple Jira issues with RCA content in batch.
    
    Args:
        updates: List of tuples (issue_key, rca_content)
        append_mode: If True, append to existing; if False, replace
    
    Returns:
        Dictionary mapping issue_key to success status
    """
    try:
        self.logger.info(
            f"Starting batch update for {len(updates)} issues (append={append_mode})"
        )
        
        if append_mode:
            # Uses get_issue_data_async(fetch_latest_status=True) internally
            return await self.jira_update_service.update_latest_status_batch_append_async(
                updates=updates,
                add_separator=True,
                add_timestamp=True
            )
        else:
            return await self.jira_update_service.update_issue_field_batch_async(
                updates=updates,
                field_name=self.LATEST_STATUS_FIELD_ID
            )
            
    except Exception as e:
        self.logger.error(
            f"Batch update failed: {str(e)}",
            exc_info=True
        )
        return {issue_key: False for issue_key, _ in updates}
```

### Example 4: Full RCA Workflow with Preserved Content

```python
async def main():
    rca_service = RCAAutomationService()
    
    # Generate RCA for issues
    batch_results = await rca_service.generate_rca_for_issues_async(
        issue_keys=["BCDA-5654", "BCDA-5655"],
        progress_callback=lambda p, t, k: print(f"Processed {p}/{t}: {k}")
    )
    
    # Update Jira with RCA content - PRESERVING existing content
    updates = [
        (result.issue_key, result.rca_content) 
        for result in batch_results.results 
        if result.success
    ]
    
    await rca_service.update_jira_issues_latest_status_batch_async(
        updates=updates,
        append_mode=True  # Preserves existing content
    )


if __name__ == "__main__":
    asyncio.run(main())
```

## Method Summary

### New Methods

| Method | Purpose | Use Case |
|--------|---------|----------|
| `update_issue_field_with_adf_async()` | Direct ADF update | Full control over ADF structure |
| `update_latest_status_append_async()` | Append text to Latest Status | Add content preserving existing |
| `update_latest_status_append_adf_async()` | Append ADF blocks to Latest Status | Add rich content preserving existing |
| `update_latest_status_batch_append_async()` | Batch append to Latest Status | Multi-issue append operations |
| `_fetch_existing_latest_status_adf_async()` | Fetch existing ADF via JiraService | Reuses `get_issue_data_async(fetch_latest_status=True)` |
| `_get_latest_status_field_id()` | Get field ID from config | Configuration helper |
| `_build_content_blocks()` | Build ADF from text | Text to ADF conversion |
| `_merge_adf_content()` | Merge ADF documents | Combine old and new content |
| `ADFBuilder` | Fluent ADF construction | Complex formatted content |

### Reused from JiraService (No Duplication)

| Method (in JiraService) | Purpose | Defined In |
|-------------------------|---------|------------|
| `get_issue_data_async(fetch_latest_status=True)` | Fetch issue with Latest Status | JIRA_INCLUDE_LATEST_STATUS_DESIGN.md |
| `_extract_latest_status()` | Extract Latest Status from fields | JIRA_INCLUDE_LATEST_STATUS_DESIGN.md |
| `_property_holder_to_dict()` | Convert PropertyHolder to dict | JIRA_INCLUDE_LATEST_STATUS_DESIGN.md |

### Enhanced Methods

| Method | New Parameters | Purpose |
|--------|----------------|---------|
| `update_issue_field_async()` | `append_mode`, `preserve_formatting`, `add_separator`, `add_timestamp` | Backward compatible with new modes |

## Testing Considerations

1. **Unit Tests**:
   - Test `_merge_adf_content()` with various ADF structures
   - Test `ADFBuilder` methods produce valid ADF

2. **Integration Tests**:
   - Test round-trip: fetch → modify → update → verify
   - Test append preserves existing formatting (bold, colors, links)
   - Test batch operations with mixed success/failure
   - Verify `get_issue_data_async(fetch_latest_status=True)` integration works

3. **Edge Cases**:
   - Empty existing field
   - Field with complex content (tables, code blocks)
   - Very large existing content
   - Invalid ADF structure handling

## Migration Notes

- **Backward Compatible**: Default `append_mode=False` preserves original behavior
- **No Database Changes**: Model-only changes
- **Configuration**: Uses existing `config/jira_custom_field.yaml` for field IDs
- **Dependencies**: Uses existing `JiraLatestStatus` model from JIRA_INCLUDE_LATEST_STATUS_DESIGN.md

## References

- [JIRA_INCLUDE_LATEST_STATUS_DESIGN.md](./JIRA_INCLUDE_LATEST_STATUS_DESIGN.md) - Latest Status fetch design
- [Atlassian Document Format Structure](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/)
- [Jira Python Library API](https://jira.readthedocs.io/api.html#)
