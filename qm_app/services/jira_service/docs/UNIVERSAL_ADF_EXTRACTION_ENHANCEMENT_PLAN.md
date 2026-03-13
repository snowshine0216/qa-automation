# Universal ADF Extraction Enhancement Plan

## Overview

This document outlines the plan to consolidate and unify Atlassian Document Format (ADF) extraction methods across the Jira service codebase. Currently, there are multiple methods handling ADF content with different approaches and return types, leading to code duplication and potential inconsistencies.

## Current State Analysis

### Existing ADF Extraction Methods

#### 1. `JiraService._extract_description()` (jira_service.py:150-163)

```python
def _extract_description(self, description_field) -> JiraDescription:
    """Extract description text from Jira PropertyHolder or string field"""
    jira_description = JiraDescription()
    if not description_field:
        return jira_description

    try:
        jira_description.type = self._safe_get_field(description_field, 'type') or "doc"
        jira_description.version = self._safe_get_field(description_field, 'version') or 1
        jira_description.content = self._extract_text_from_adf(self._safe_get_field(description_field, 'content'))
        return jira_description
    except Exception as e:
        logger.debug(f"Could not extract description: {e}")
        return jira_description
```

**Purpose**: Extracts description field into a structured `JiraDescription` object.
**Returns**: `JiraDescription` with `type`, `version`, and `List[JiraContent]`
**Used by**: Issue parsing in `JiraService`

#### 2. `JiraService._extract_text_from_adf()` (jira_service.py:165-192)

```python
def _extract_text_from_adf(self, content) -> List[JiraContent]:
    """Extract plain text from Atlassian Document Format (ADF)"""
    # Handles nested content recursively
    # Returns structured JiraContent objects
```

**Purpose**: Converts ADF content blocks to structured `JiraContent` list.
**Returns**: `List[JiraContent]` - preserves structure with type and nested content
**Features**:
- Handles nested/recursive content
- Creates `JiraContent` and `JiraInnerContent` objects
- Preserves block types (paragraph, etc.)

#### 3. `JiraService._extract_text_from_struct()` (jira_service.py:233-256)

```python
def _extract_text_from_struct(self, data) -> str:
    """Extract plain text from Jira rich text structure (ADF) or string."""
    # Simple text extraction - returns plain string
```

**Purpose**: Simple text extraction for custom ADF fields (e.g., affected_customers).
**Returns**: `str` - plain text only, no structure preserved
**Features**:
- Handles string input directly
- Flattens all content to single string
- Used for custom fields via `JiraADFField.from_adf()`

#### 4. `JiraIssue.extract_description` Property (jira_issue_model.py:255-269)

```python
@property
def extract_description(self) -> JiraDescription:
    """Extract description text from Jira PropertyHolder or string field"""
    jira_description = JiraDescription()
    if not self.description:
        return jira_description

    try:
        jira_description.type = self._safe_get_field(self.description, 'type') or "doc"
        jira_description.version = self._safe_get_field(self.description, 'version') or 1
        jira_description.content = self._extract_text_from_adf(self._safe_get_field(self.description, 'content'))
        return jira_description
    except Exception as e:
        logger.debug(f"Could not extract description: {e}")
        return jira_description
```

**Purpose**: Intended to allow direct ADF conversion on `JiraIssue` model.
**STATUS**: ⚠️ **BROKEN** - Methods `_safe_get_field` and `_extract_text_from_adf` are NOT defined in `JiraIssue` class!

### Key Differences

| Method | Location | Returns | Preserves Structure | Handles Recursion |
|--------|----------|---------|---------------------|-------------------|
| `_extract_description` | JiraService | `JiraDescription` | ✅ Yes | Via `_extract_text_from_adf` |
| `_extract_text_from_adf` | JiraService | `List[JiraContent]` | ✅ Yes | ✅ Yes |
| `_extract_text_from_struct` | JiraService | `str` | ❌ No | ❌ No |
| `extract_description` | JiraIssue | `JiraDescription` | Intended | ⚠️ Broken |

### Problems Identified

1. **Code Duplication**: Same ADF extraction logic duplicated between `JiraService` and `JiraIssue`
2. **Broken Code**: `JiraIssue.extract_description` references undefined methods
3. **Inconsistent Return Types**: Some methods return structured objects, others return strings
4. **No Unified Interface**: Different methods for similar operations
5. **Limited Reusability**: ADF utilities tied to `JiraService` class methods

---

## Proposed Solution: Universal ADF Parser

### Design Goals

1. **Single Source of Truth**: One utility module for all ADF operations
2. **Flexible Output**: Support both structured (`JiraDescription`) and plain text (`str`) outputs
3. **Standalone Functions**: Not tied to any class, can be imported anywhere
4. **Model Integration**: Allow `JiraIssue` to use ADF utilities directly
5. **Type Safety**: Proper type hints and dataclass usage
6. **Backward Compatibility**: Existing methods can delegate to new utilities

### Architecture

```
qm_app/services/jira_service/
├── utils/
│   ├── __init__.py
│   └── adf_parser.py          # NEW: Universal ADF Parser
├── models/
│   ├── jira_data_model.py     # JiraDescription, JiraContent, etc.
│   └── jira_issue_model.py    # JiraIssue with fixed extract_description
└── jira_service.py            # Delegates to adf_parser utilities
```

---

## Implementation Plan

### Phase 1: Create Universal ADF Parser Module

**File**: `qm_app/services/jira_service/utils/adf_parser.py`

```python
"""
Universal ADF (Atlassian Document Format) Parser Utilities.

Provides standalone functions for parsing and extracting content from ADF structures.
Can be used by both service classes and model instances.
"""

from typing import Any, List, Optional, Dict, Union
from dataclasses import dataclass

from qm_app.services.jira_service.models.jira_data_model import (
    JiraDescription,
    JiraContent,
    JiraInnerContent,
)
from qm_app.utils.logger import app_logger as logger



@dataclass
class ADFParseOptions:
    """Options for ADF parsing behavior."""
    preserve_structure: bool = True
    include_raw_adf: bool = False
    flatten_to_text: bool = False
    recursive: bool = True


def safe_get_field(obj: Any, field_name: str, default: Any = None) -> Any:
    """
    Safely extract a field from various object types.
    
    Handles:
    - Dict: obj.get(field_name)
    - Object with attributes: getattr(obj, field_name)
    - PropertyHolder objects from Jira API
    
    Args:
        obj: Object to extract field from (dict, object, PropertyHolder)
        field_name: Name of the field to extract
        default: Default value if field not found
        
    Returns:
        Field value or default
    """
    if obj is None:
        return default
    
    try:
        # Try dict-style access first
        if isinstance(obj, dict):
            return obj.get(field_name, default)
        
        # Try attribute access (for PropertyHolder and regular objects)
        if hasattr(obj, field_name):
            return getattr(obj, field_name, default)
        
        # Try __getitem__ for dict-like objects
        if hasattr(obj, '__getitem__'):
            try:
                return obj[field_name]
            except (KeyError, TypeError):
                pass
                
        return default
    except Exception as e:
        logger.debug(f"Could not get field '{field_name}': {e}")
        return default


def extract_text_from_adf(content: Any, options: Optional[ADFParseOptions] = None) -> List[JiraContent]:
    """
    Extract structured content from ADF content blocks.
    
    Converts Atlassian Document Format content into structured JiraContent objects,
    preserving block types and handling nested content recursively.
    
    Args:
        content: ADF content list (list of blocks)
        options: Parsing options (uses defaults if None)
        
    Returns:
        List of JiraContent objects with nested JiraInnerContent
    """
    if options is None:
        options = ADFParseOptions()
    
    if not content or not isinstance(content, list):
        return []
    
    try:
        contents = []
        for block in content:
            jira_content = JiraContent()
            jira_content.type = safe_get_field(block, 'type') or "paragraph"
            block_content = safe_get_field(block, 'content')
            
            if not block_content:
                continue
                
            for inner_content in block_content:
                inner_type = safe_get_field(inner_content, 'type')
                inner_text = safe_get_field(inner_content, 'text')
                
                if inner_type and inner_text:
                    jira_content.content.append(
                        JiraInnerContent(type=inner_type, text=inner_text)
                    )
                elif options.recursive:
                    # Handle recursive/nested content
                    nested_content_field = safe_get_field(inner_content, 'content')
                    if nested_content_field:
                        nested_results = extract_text_from_adf(
                            [inner_content], options
                        )
                        for nested_item in nested_results:
                            jira_content.content.extend(nested_item.content)
            
            contents.append(jira_content)
        return contents
    except Exception as e:
        logger.debug(f"Could not extract text from ADF: {e}")
        return []


def extract_text_flat(data: Any) -> str:
    """
    Extract plain text from ADF structure (flattened).
    
    Returns all text content as a single string, useful for simple
    text display or search indexing.
    
    Args:
        data: ADF document or content (dict, PropertyHolder, or string)
        
    Returns:
        Plain text string with content separated by newlines
    """
    if not data:
        return ""
    
    if isinstance(data, str):
        return data
    
    text_result = ""
    try:
        obj_type = safe_get_field(data, 'type')
        
        if obj_type == 'doc':
            content = safe_get_field(data, 'content')
            if content and isinstance(content, list):
                for block in content:
                    block_content = safe_get_field(block, 'content')
                    if block_content and isinstance(block_content, list):
                        for inner in block_content:
                            text = safe_get_field(inner, 'text')
                            if text:
                                text_result += text + "\n"
        else:
            # Handle non-doc types (paragraph, text, etc.)
            content = safe_get_field(data, 'content')
            if content:
                text_result = extract_text_flat({'type': 'doc', 'content': [data]})
    except Exception as e:
        logger.debug(f"Error extracting flat text from ADF: {e}")
    
    return text_result.strip()


def parse_adf_description(description_field: Any) -> JiraDescription:
    """
    Parse an ADF description field into a JiraDescription object.
    
    This is the primary method for converting raw ADF description data
    into a structured JiraDescription with type, version, and content.
    
    Args:
        description_field: Raw description from Jira API (dict or PropertyHolder)
        
    Returns:
        JiraDescription object with structured content
    """
    jira_description = JiraDescription()
    
    if not description_field:
        return jira_description
    
    try:
        jira_description.type = safe_get_field(description_field, 'type') or "doc"
        jira_description.version = safe_get_field(description_field, 'version') or 1
        jira_description.content = extract_text_from_adf(
            safe_get_field(description_field, 'content')
        )
        return jira_description
    except Exception as e:
        logger.debug(f"Could not parse ADF description: {e}")
        return jira_description


def property_holder_to_dict(obj: Any) -> Any:
    """
    Convert Jira PropertyHolder object to dictionary recursively.
    
    Preserves the full ADF structure including marks, attrs, etc.
    for use when raw ADF needs to be retained for updates.
    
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
        return [property_holder_to_dict(item) for item in obj]
    
    if isinstance(obj, dict):
        return {k: property_holder_to_dict(v) for k, v in obj.items()}
    
    # PropertyHolder or similar object with __dict__
    if hasattr(obj, '__dict__'):
        result = {}
        for key, value in obj.__dict__.items():
            if not key.startswith('_'):  # Skip private attributes
                result[key] = property_holder_to_dict(value)
        return result
    
    # Fallback: try to convert to string
    return str(obj)


class ADFParser:
    """
    Class-based ADF parser for when instance methods are preferred.
    
    Provides the same functionality as the module-level functions
    but as instance methods for use in class contexts.
    """
    
    def __init__(self, options: Optional[ADFParseOptions] = None):
        """Initialize parser with default options."""
        self.options = options or ADFParseOptions()
    
    def safe_get_field(self, obj: Any, field_name: str, default: Any = None) -> Any:
        """Instance method wrapper for safe_get_field."""
        return safe_get_field(obj, field_name, default)
    
    def extract_text_from_adf(self, content: Any) -> List[JiraContent]:
        """Instance method wrapper for extract_text_from_adf."""
        return extract_text_from_adf(content, self.options)
    
    def extract_text_flat(self, data: Any) -> str:
        """Instance method wrapper for extract_text_flat."""
        return extract_text_flat(data)
    
    def parse_description(self, description_field: Any) -> JiraDescription:
        """Instance method wrapper for parse_adf_description."""
        return parse_adf_description(description_field)
    
    def to_dict(self, obj: Any) -> Any:
        """Instance method wrapper for property_holder_to_dict."""
        return property_holder_to_dict(obj)
```

### Phase 2: Update JiraIssue Model

**File**: `qm_app/services/jira_service/models/jira_issue_model.py`

```python
# Add import at top of file
from qm_app.services.jira_service.utils.adf_parser import (
    parse_adf_description,
    extract_text_flat,
)

@dataclass
class JiraIssue:
    # ... existing fields ...
    
    @property
    def extract_description(self) -> JiraDescription:
        """
        Extract description text from Jira PropertyHolder or string field.
        
        Uses the universal ADF parser utilities for consistent parsing.
        
        Returns:
            JiraDescription object with structured content
        """
        return parse_adf_description(self.description)
    
    @property
    def description_text(self) -> str:
        """
        Get plain text description (flattened).
        
        Convenience property for getting description as plain text
        without ADF structure.
        
        Returns:
            Plain text string of description content
        """
        return extract_text_flat(self.description)
```

### Phase 3: Refactor JiraService to Use Universal Parser

**File**: `qm_app/services/jira_service/jira_service.py`

```python
# Add imports
from qm_app.services.jira_service.utils.adf_parser import (
    safe_get_field,
    extract_text_from_adf,
    extract_text_flat,
    parse_adf_description,
    property_holder_to_dict,
)

class JiraService:
    """Jira service with refactored ADF handling."""
    
    # Replace instance methods with delegations to module functions
    
    def _safe_get_field(self, fields, field_name: str) -> Any:
        """Delegate to universal safe_get_field utility."""
        return safe_get_field(fields, field_name)
    
    def _extract_description(self, description_field) -> JiraDescription:
        """Delegate to universal parse_adf_description utility."""
        return parse_adf_description(description_field)
    
    def _extract_text_from_adf(self, content) -> List[JiraContent]:
        """Delegate to universal extract_text_from_adf utility."""
        return extract_text_from_adf(content)
    
    def _extract_text_from_struct(self, data) -> str:
        """Delegate to universal extract_text_flat utility."""
        return extract_text_flat(data)
    
    def _property_holder_to_dict(self, obj) -> Any:
        """Delegate to universal property_holder_to_dict utility."""
        return property_holder_to_dict(obj)
```

### Phase 4: Update Custom Field Processing

The custom field processing in `_extract_custom_fields()` (lines 400-425) should use the same utilities:

```python
def _extract_custom_fields(self, fields, options) -> Optional[JiraCustomFields]:
    # ... existing code ...
    
    if field_value:
        if uses_adf:
            # Handle ADF field using universal parser
            raw_adf = None
            if options.include_raw_adf:
                raw_adf = property_holder_to_dict(field_value)
            
            # Use extract_text_flat for plain text extraction
            extracted_text = extract_text_flat(field_value)
            
            adf_field = JiraADFField.from_adf(
                raw_adf,
                extracted_text,
                field_id
            )
            # ... rest of the code ...
```

---

## Migration Steps

### Step 1: Create the ADF Parser Module

1. Create `qm_app/services/jira_service/utils/__init__.py`
2. Create `qm_app/services/jira_service/utils/adf_parser.py` with all utilities
3. Add unit tests in `qm_app/services/jira_service/utils/tests/test_adf_parser.py`

### Step 2: Update JiraIssue Model

1. Add imports for ADF parser utilities
2. Fix `extract_description` property to use `parse_adf_description`
3. Add new `description_text` property for convenience
4. Run existing tests to ensure no regression

### Step 3: Refactor JiraService

1. Add imports for ADF parser utilities
2. Update methods to delegate to module functions
3. Remove duplicate implementation code
4. Run all Jira service tests

### Step 4: Update Documentation

1. Update README.md with new utilities documentation
2. Add docstrings to all new functions
3. Update this design document with any changes

---

## Testing Strategy

### Unit Tests for ADF Parser

```python
# qm_app/services/jira_service/utils/tests/test_adf_parser.py

import pytest
from qm_app.services.jira_service.utils.adf_parser import (
    safe_get_field,
    extract_text_from_adf,
    extract_text_flat,
    parse_adf_description,
    property_holder_to_dict,
)
from qm_app.services.jira_service.models.jira_data_model import JiraDescription


class TestSafeGetField:
    """Tests for safe_get_field utility."""
    
    def test_dict_access(self):
        data = {'name': 'test', 'value': 123}
        assert safe_get_field(data, 'name') == 'test'
        assert safe_get_field(data, 'value') == 123
    
    def test_object_access(self):
        class MockObj:
            name = 'test'
            value = 123
        
        obj = MockObj()
        assert safe_get_field(obj, 'name') == 'test'
        assert safe_get_field(obj, 'value') == 123
    
    def test_missing_field_returns_default(self):
        data = {'name': 'test'}
        assert safe_get_field(data, 'missing') is None
        assert safe_get_field(data, 'missing', 'default') == 'default'
    
    def test_none_input(self):
        assert safe_get_field(None, 'field') is None


class TestExtractTextFromAdf:
    """Tests for extract_text_from_adf utility."""
    
    def test_simple_paragraph(self):
        content = [{
            'type': 'paragraph',
            'content': [
                {'type': 'text', 'text': 'Hello world'}
            ]
        }]
        result = extract_text_from_adf(content)
        assert len(result) == 1
        assert result[0].type == 'paragraph'
        assert result[0].content[0].text == 'Hello world'
    
    def test_nested_content(self):
        content = [{
            'type': 'bulletList',
            'content': [{
                'type': 'listItem',
                'content': [{
                    'type': 'paragraph',
                    'content': [{'type': 'text', 'text': 'Item 1'}]
                }]
            }]
        }]
        result = extract_text_from_adf(content)
        # Should extract nested text
        assert any('Item 1' in str(c.content) for c in result)
    
    def test_empty_content(self):
        assert extract_text_from_adf(None) == []
        assert extract_text_from_adf([]) == []


class TestExtractTextFlat:
    """Tests for extract_text_flat utility."""
    
    def test_adf_document(self):
        adf = {
            'type': 'doc',
            'version': 1,
            'content': [{
                'type': 'paragraph',
                'content': [
                    {'type': 'text', 'text': 'Hello'},
                    {'type': 'text', 'text': ' world'}
                ]
            }]
        }
        result = extract_text_flat(adf)
        assert 'Hello' in result
        assert 'world' in result
    
    def test_string_passthrough(self):
        assert extract_text_flat('plain text') == 'plain text'
    
    def test_empty_input(self):
        assert extract_text_flat(None) == ''
        assert extract_text_flat('') == ''


class TestParseAdfDescription:
    """Tests for parse_adf_description utility."""
    
    def test_full_description(self):
        description = {
            'type': 'doc',
            'version': 1,
            'content': [{
                'type': 'paragraph',
                'content': [{'type': 'text', 'text': 'Description text'}]
            }]
        }
        result = parse_adf_description(description)
        assert isinstance(result, JiraDescription)
        assert result.type == 'doc'
        assert result.version == 1
        assert len(result.content) > 0
    
    def test_empty_description(self):
        result = parse_adf_description(None)
        assert isinstance(result, JiraDescription)
        assert result.type == 'doc'
```

---

## Benefits

1. **Code Reusability**: Single implementation used everywhere
2. **Consistency**: Same parsing behavior across all use cases
3. **Maintainability**: One place to fix bugs or add features
4. **Testability**: Standalone functions are easy to unit test
5. **Type Safety**: Proper type hints throughout
6. **Model Independence**: `JiraIssue` can convert descriptions without `JiraService`
7. **Backward Compatibility**: Existing methods continue to work via delegation

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Breaking existing functionality | High | Comprehensive unit tests before refactoring |
| Import cycles | Medium | Utilities module has no dependencies on service classes |
| Performance regression | Low | Functions are equivalent to existing code |
| PropertyHolder edge cases | Medium | Extensive testing with real Jira API responses |

---

## Timeline Estimate

| Phase | Effort | Dependencies |
|-------|--------|--------------|
| Phase 1: Create ADF Parser | 2-3 hours | None |
| Phase 2: Update JiraIssue | 1 hour | Phase 1 |
| Phase 3: Refactor JiraService | 2 hours | Phase 1, 2 |
| Phase 4: Update Custom Fields | 1 hour | Phase 1, 3 |
| Testing & Validation | 2-3 hours | All phases |
| **Total** | **8-10 hours** | |

---

## Appendix: ADF Structure Reference

### Standard ADF Document Structure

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
          "text": "Plain text content"
        },
        {
          "type": "text",
          "text": "Bold text",
          "marks": [{"type": "strong"}]
        }
      ]
    },
    {
      "type": "bulletList",
      "content": [
        {
          "type": "listItem",
          "content": [
            {
              "type": "paragraph",
              "content": [{"type": "text", "text": "List item"}]
            }
          ]
        }
      ]
    }
  ]
}
```

### Common ADF Block Types

- `paragraph`: Standard text paragraph
- `heading`: H1-H6 headings (with `attrs.level`)
- `bulletList`: Unordered list
- `orderedList`: Numbered list
- `listItem`: List item container
- `codeBlock`: Code block (with `attrs.language`)
- `blockquote`: Quote block
- `table`: Table with rows and cells
- `mediaSingle`: Media (images, attachments)

### Common ADF Inline Types

- `text`: Plain text (may have `marks`)
- `hardBreak`: Line break
- `mention`: User mention (with `attrs.id`)
- `emoji`: Emoji (with `attrs.shortName`)
- `inlineCard`: Smart link
