"""
Universal ADF (Atlassian Document Format) Parser Utilities.

Provides standalone functions for parsing and extracting content from ADF structures.
Can be used by both service classes and model instances.

This module consolidates and unifies all ADF extraction methods across the Jira service
codebase, providing a single source of truth for ADF operations.

Usage:
    # Module-level functions (preferred)
    from qm_app.services.jira_service.utils.adf_parser import (
        parse_adf_description,
        extract_text_flat,
        safe_get_field,
    )

    # Parse description field
    description = parse_adf_description(issue.fields.description)

    # Get plain text from ADF
    text = extract_text_flat(adf_data)

    # Class-based parser (for instance methods)
    parser = ADFParser()
    result = parser.parse_description(description_field)
"""

from typing import Any, List, Optional, Dict
from dataclasses import dataclass
import copy

from qm_app.services.jira_service.models.jira_data_model import (
    JiraDescription,
    JiraContent,
    JiraInnerContent,
)
from qm_app.utils.logger import app_logger as logger


@dataclass
class ADFParseOptions:
    """
    Options for ADF parsing behavior.

    Attributes:
        preserve_structure: Whether to preserve the ADF block structure
        include_raw_adf: Whether to include raw ADF data in output
        flatten_to_text: Whether to flatten all content to plain text
        recursive: Whether to handle nested/recursive content
    """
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

    Examples:
        >>> data = {'name': 'test', 'value': 123}
        >>> safe_get_field(data, 'name')
        'test'
        >>> safe_get_field(data, 'missing', 'default')
        'default'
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
            except (KeyError, TypeError, IndexError):
                pass

        return default
    except Exception as e:
        logger.debug(f"Could not get field '{field_name}': {e}")
        return default


def extract_text_from_adf(
    content: Any,
    options: Optional[ADFParseOptions] = None
) -> List[JiraContent]:
    """
    Extract structured content from ADF content blocks.

    Converts Atlassian Document Format content into structured JiraContent objects,
    preserving block types and handling nested content recursively.

    Args:
        content: ADF content list (list of blocks)
        options: Parsing options (uses defaults if None)

    Returns:
        List of JiraContent objects with nested JiraInnerContent

    Examples:
        >>> content = [{
        ...     'type': 'paragraph',
        ...     'content': [{'type': 'text', 'text': 'Hello world'}]
        ... }]
        >>> result = extract_text_from_adf(content)
        >>> result[0].content[0].text
        'Hello world'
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

    Examples:
        >>> adf = {
        ...     'type': 'doc',
        ...     'version': 1,
        ...     'content': [{
        ...         'type': 'paragraph',
        ...         'content': [{'type': 'text', 'text': 'Hello world'}]
        ...     }]
        ... }
        >>> extract_text_flat(adf)
        'Hello world'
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
                            # Handle nested content recursively
                            inner_content = safe_get_field(inner, 'content')
                            if inner_content and isinstance(inner_content, list):
                                nested_text = extract_text_flat(
                                    {'type': 'doc', 'content': inner_content}
                                )
                                if nested_text:
                                    text_result += nested_text + "\n"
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

    Examples:
        >>> description = {
        ...     'type': 'doc',
        ...     'version': 1,
        ...     'content': [{
        ...         'type': 'paragraph',
        ...         'content': [{'type': 'text', 'text': 'Description text'}]
        ...     }]
        ... }
        >>> result = parse_adf_description(description)
        >>> result.type
        'doc'
        >>> result.version
        1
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

    Examples:
        >>> class MockHolder:
        ...     type = 'doc'
        ...     version = 1
        >>> result = property_holder_to_dict(MockHolder())
        >>> result['type']
        'doc'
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

    Usage:
        parser = ADFParser()
        description = parser.parse_description(raw_description)
        text = parser.extract_text_flat(adf_data)
    """

    def __init__(self, options: Optional[ADFParseOptions] = None):
        """
        Initialize parser with default options.

        Args:
            options: Parsing options (uses defaults if None)
        """
        self.options = options or ADFParseOptions()

    def safe_get_field(
        self,
        obj: Any,
        field_name: str,
        default: Any = None
    ) -> Any:
        """
        Instance method wrapper for safe_get_field.

        Args:
            obj: Object to extract field from
            field_name: Name of the field to extract
            default: Default value if field not found

        Returns:
            Field value or default
        """
        return safe_get_field(obj, field_name, default)

    def extract_text_from_adf(self, content: Any) -> List[JiraContent]:
        """
        Instance method wrapper for extract_text_from_adf.

        Args:
            content: ADF content list

        Returns:
            List of JiraContent objects
        """
        return extract_text_from_adf(content, self.options)

    def extract_text_flat(self, data: Any) -> str:
        """
        Instance method wrapper for extract_text_flat.

        Args:
            data: ADF document or content

        Returns:
            Plain text string
        """
        return extract_text_flat(data)

    def parse_description(self, description_field: Any) -> JiraDescription:
        """
        Instance method wrapper for parse_adf_description.

        Args:
            description_field: Raw description from Jira API

        Returns:
            JiraDescription object
        """
        return parse_adf_description(description_field)

    def to_dict(self, obj: Any) -> Any:
        """
        Instance method wrapper for property_holder_to_dict.

        Args:
            obj: PropertyHolder or any object to convert

        Returns:
            Dictionary representation
        """
        return property_holder_to_dict(obj)


# Module-level constants for common ADF block types
ADF_BLOCK_TYPES = {
    'paragraph': 'paragraph',
    'heading': 'heading',
    'bullet_list': 'bulletList',
    'ordered_list': 'orderedList',
    'list_item': 'listItem',
    'code_block': 'codeBlock',
    'blockquote': 'blockquote',
    'table': 'table',
    'media_single': 'mediaSingle',
}

ADF_INLINE_TYPES = {
    'text': 'text',
    'hard_break': 'hardBreak',
    'mention': 'mention',
    'emoji': 'emoji',
    'inline_card': 'inlineCard',
}


def extract_media_nodes(adf_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Recursively collect all nodes with type='media' or 'mediaInline' from the ADF tree.
    Returns direct references (not copies). Returns [] for None/non-dict input.
    """
    nodes: List[Dict[str, Any]] = []
    if not adf_data or not isinstance(adf_data, dict):
        return nodes

    node_type = adf_data.get('type')
    if node_type in ('media', 'mediaInline'):
        nodes.append(adf_data)

    for child in adf_data.get('content', []):
        nodes.extend(extract_media_nodes(child))
    return nodes


def rebuild_adf_with_media_mapping(
    adf_data: Dict[str, Any], mapping: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Recursively rebuilds the ADF description:
    1. If `mapping` is empty (Create phase), strips ALL media/mediaInline nodes and
       empty mediaSingle/mediaGroup containers.
    2. If `mapping` has values (Update phase), replaces the 'id' for mapped media nodes,
       and strips ANY unmapped media nodes to avoid HTTP 400 errors from Jira.

    All textual content is preserved. Original adf_data is never mutated.
    """
    mapping = mapping or {}

    if not adf_data or not isinstance(adf_data, dict):
        return {"type": "doc", "version": 1, "content": []}

    def _rebuild(node: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        node_type = node.get('type')

        # Base case: media or mediaInline
        if node_type in ('media', 'mediaInline'):
            old_id = node.get('attrs', {}).get('id')
            if old_id and old_id in mapping:
                result_node = copy.deepcopy(node)
                result_node['attrs']['id'] = mapping[old_id]
                return result_node
            # Strip unmapped
            return None

        # Recursive case: process children
        result_node = {k: v for k, v in node.items() if k != 'content'}
        children = node.get('content', [])

        if children:
            valid_children = []
            for child in children:
                processed = _rebuild(child)
                if processed is not None:
                    valid_children.append(processed)

            # For media containers, they only survive if they hold valid children
            if node_type in ('mediaSingle', 'mediaGroup'):
                if valid_children:
                    result_node['content'] = valid_children
                    return result_node
                return None

            if valid_children:
                result_node['content'] = valid_children

        return result_node

    result = _rebuild(adf_data)
    # Ensure a valid top-level doc is returned
    if not result or result.get('type') != 'doc':
        return {"type": "doc", "version": 1, "content": []}

    return result
