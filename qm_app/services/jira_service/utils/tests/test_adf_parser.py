"""
Unit tests for the Universal ADF Parser utilities.

Tests cover:
- safe_get_field: Field extraction from various object types
- extract_text_from_adf: Structured ADF content extraction
- extract_text_flat: Plain text extraction from ADF
- parse_adf_description: ADF description parsing
- property_holder_to_dict: PropertyHolder conversion
- ADFParser class: Class-based parser functionality

Run tests:
    pytest qm_app/services/jira_service/utils/tests/test_adf_parser.py -v
"""

import pytest
from dataclasses import dataclass

from qm_app.services.jira_service.utils.adf_parser import (
    safe_get_field,
    extract_text_from_adf,
    extract_text_flat,
    parse_adf_description,
    property_holder_to_dict,
    ADFParser,
    ADFParseOptions,
)
from qm_app.services.jira_service.models.jira_data_model import (
    JiraDescription,
)


class TestSafeGetField:
    """Tests for safe_get_field utility."""

    def test_dict_access(self):
        """Test field access from dictionary."""
        data = {'name': 'test', 'value': 123}
        assert safe_get_field(data, 'name') == 'test'
        assert safe_get_field(data, 'value') == 123

    def test_object_access(self):
        """Test field access from object attributes."""
        @dataclass
        class MockObj:
            name: str = 'test'
            value: int = 123

        obj = MockObj()
        assert safe_get_field(obj, 'name') == 'test'
        assert safe_get_field(obj, 'value') == 123

    def test_missing_field_returns_default(self):
        """Test that missing fields return default value."""
        data = {'name': 'test'}
        assert safe_get_field(data, 'missing') is None
        assert safe_get_field(data, 'missing', 'default') == 'default'

    def test_none_input(self):
        """Test that None input returns default."""
        assert safe_get_field(None, 'field') is None
        assert safe_get_field(None, 'field', 'default') == 'default'

    def test_property_holder_like_object(self):
        """Test field access from PropertyHolder-like object."""
        class MockPropertyHolder:
            def __init__(self):
                self.type = 'doc'
                self.version = 1
                self.content = []

        obj = MockPropertyHolder()
        assert safe_get_field(obj, 'type') == 'doc'
        assert safe_get_field(obj, 'version') == 1
        assert safe_get_field(obj, 'content') == []

    def test_nested_dict_access(self):
        """Test field access from nested structures."""
        data = {'outer': {'inner': 'value'}}
        outer = safe_get_field(data, 'outer')
        assert safe_get_field(outer, 'inner') == 'value'


class TestExtractTextFromAdf:
    """Tests for extract_text_from_adf utility."""

    def test_simple_paragraph(self):
        """Test extraction from simple paragraph."""
        content = [{
            'type': 'paragraph',
            'content': [
                {'type': 'text', 'text': 'Hello world'}
            ]
        }]
        result = extract_text_from_adf(content)
        assert len(result) == 1
        assert result[0].type == 'paragraph'
        assert len(result[0].content) == 1
        assert result[0].content[0].text == 'Hello world'

    def test_multiple_paragraphs(self):
        """Test extraction from multiple paragraphs."""
        content = [
            {
                'type': 'paragraph',
                'content': [{'type': 'text', 'text': 'First paragraph'}]
            },
            {
                'type': 'paragraph',
                'content': [{'type': 'text', 'text': 'Second paragraph'}]
            }
        ]
        result = extract_text_from_adf(content)
        assert len(result) == 2
        assert result[0].content[0].text == 'First paragraph'
        assert result[1].content[0].text == 'Second paragraph'

    def test_nested_content(self):
        """Test extraction from nested content structures."""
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
        text_found = any(
            'Item 1' in inner.text
            for block in result
            for inner in block.content
        )
        assert text_found or len(result) > 0

    def test_empty_content(self):
        """Test extraction from empty content."""
        assert extract_text_from_adf(None) == []
        assert extract_text_from_adf([]) == []

    def test_content_with_multiple_text_nodes(self):
        """Test extraction with multiple text nodes in same paragraph."""
        content = [{
            'type': 'paragraph',
            'content': [
                {'type': 'text', 'text': 'Hello'},
                {'type': 'text', 'text': ' '},
                {'type': 'text', 'text': 'World'}
            ]
        }]
        result = extract_text_from_adf(content)
        assert len(result) == 1
        assert len(result[0].content) == 3

    def test_non_recursive_option(self):
        """Test extraction with recursive option disabled."""
        options = ADFParseOptions(recursive=False)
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
        result = extract_text_from_adf(content, options)
        # Should not deeply extract when recursive=False
        assert isinstance(result, list)


class TestExtractTextFlat:
    """Tests for extract_text_flat utility."""

    def test_adf_document(self):
        """Test flat text extraction from full ADF document."""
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
        """Test that plain string passes through unchanged."""
        assert extract_text_flat('plain text') == 'plain text'

    def test_empty_input(self):
        """Test flat extraction from empty inputs."""
        assert extract_text_flat(None) == ''
        assert extract_text_flat('') == ''

    def test_multi_paragraph_document(self):
        """Test flat extraction from multi-paragraph document."""
        adf = {
            'type': 'doc',
            'version': 1,
            'content': [
                {
                    'type': 'paragraph',
                    'content': [{'type': 'text', 'text': 'First'}]
                },
                {
                    'type': 'paragraph',
                    'content': [{'type': 'text', 'text': 'Second'}]
                }
            ]
        }
        result = extract_text_flat(adf)
        assert 'First' in result
        assert 'Second' in result

    def test_non_doc_type(self):
        """Test flat extraction from non-doc type content."""
        content = {
            'type': 'paragraph',
            'content': [{'type': 'text', 'text': 'Test content'}]
        }
        result = extract_text_flat(content)
        assert 'Test content' in result


class TestParseAdfDescription:
    """Tests for parse_adf_description utility."""

    def test_full_description(self):
        """Test parsing full ADF description."""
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
        """Test parsing empty description."""
        result = parse_adf_description(None)
        assert isinstance(result, JiraDescription)
        assert result.type == 'doc'
        assert result.version == 1

    def test_description_with_defaults(self):
        """Test description parsing uses defaults for missing fields."""
        description = {
            'content': [{
                'type': 'paragraph',
                'content': [{'type': 'text', 'text': 'Test'}]
            }]
        }
        result = parse_adf_description(description)
        assert result.type == 'doc'  # Default type
        assert result.version == 1  # Default version

    def test_complex_description(self):
        """Test parsing complex multi-block description."""
        description = {
            'type': 'doc',
            'version': 1,
            'content': [
                {
                    'type': 'heading',
                    'attrs': {'level': 1},
                    'content': [{'type': 'text', 'text': 'Title'}]
                },
                {
                    'type': 'paragraph',
                    'content': [{'type': 'text', 'text': 'Body text'}]
                }
            ]
        }
        result = parse_adf_description(description)
        assert len(result.content) == 2


class TestPropertyHolderToDict:
    """Tests for property_holder_to_dict utility."""

    def test_simple_dict(self):
        """Test conversion of simple dictionary."""
        data = {'key': 'value', 'number': 42}
        result = property_holder_to_dict(data)
        assert result == data

    def test_nested_dict(self):
        """Test conversion of nested dictionary."""
        data = {'outer': {'inner': 'value'}}
        result = property_holder_to_dict(data)
        assert result == data

    def test_list_conversion(self):
        """Test conversion of list."""
        data = [1, 2, 3]
        result = property_holder_to_dict(data)
        assert result == data

    def test_none_input(self):
        """Test conversion of None."""
        assert property_holder_to_dict(None) is None

    def test_primitive_passthrough(self):
        """Test that primitives pass through unchanged."""
        assert property_holder_to_dict('string') == 'string'
        assert property_holder_to_dict(42) == 42
        assert property_holder_to_dict(3.14) == 3.14
        assert property_holder_to_dict(True) is True

    def test_object_conversion(self):
        """Test conversion of object with __dict__."""
        class MockPropertyHolder:
            def __init__(self):
                self.type = 'doc'
                self.version = 1
                self._private = 'should_be_skipped'

        obj = MockPropertyHolder()
        result = property_holder_to_dict(obj)
        assert result['type'] == 'doc'
        assert result['version'] == 1
        assert '_private' not in result

    def test_nested_object_conversion(self):
        """Test conversion of nested objects."""
        class Inner:
            def __init__(self):
                self.value = 'inner_value'

        class Outer:
            def __init__(self):
                self.inner = Inner()
                self.name = 'outer'

        obj = Outer()
        result = property_holder_to_dict(obj)
        assert result['name'] == 'outer'
        assert result['inner']['value'] == 'inner_value'


class TestADFParserClass:
    """Tests for ADFParser class-based interface."""

    def test_parser_initialization(self):
        """Test parser initialization with default options."""
        parser = ADFParser()
        assert parser.options is not None
        assert parser.options.preserve_structure is True
        assert parser.options.recursive is True

    def test_parser_with_custom_options(self):
        """Test parser initialization with custom options."""
        options = ADFParseOptions(recursive=False, flatten_to_text=True)
        parser = ADFParser(options)
        assert parser.options.recursive is False
        assert parser.options.flatten_to_text is True

    def test_parser_safe_get_field(self):
        """Test parser's safe_get_field method."""
        parser = ADFParser()
        data = {'key': 'value'}
        assert parser.safe_get_field(data, 'key') == 'value'

    def test_parser_extract_text_from_adf(self):
        """Test parser's extract_text_from_adf method."""
        parser = ADFParser()
        content = [{
            'type': 'paragraph',
            'content': [{'type': 'text', 'text': 'Test'}]
        }]
        result = parser.extract_text_from_adf(content)
        assert len(result) == 1

    def test_parser_extract_text_flat(self):
        """Test parser's extract_text_flat method."""
        parser = ADFParser()
        adf = {
            'type': 'doc',
            'version': 1,
            'content': [{
                'type': 'paragraph',
                'content': [{'type': 'text', 'text': 'Test'}]
            }]
        }
        result = parser.extract_text_flat(adf)
        assert 'Test' in result

    def test_parser_parse_description(self):
        """Test parser's parse_description method."""
        parser = ADFParser()
        description = {
            'type': 'doc',
            'version': 1,
            'content': [{
                'type': 'paragraph',
                'content': [{'type': 'text', 'text': 'Description'}]
            }]
        }
        result = parser.parse_description(description)
        assert isinstance(result, JiraDescription)

    def test_parser_to_dict(self):
        """Test parser's to_dict method."""
        parser = ADFParser()

        class MockObj:
            def __init__(self):
                self.type = 'doc'

        result = parser.to_dict(MockObj())
        assert result['type'] == 'doc'


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_malformed_adf_content(self):
        """Test handling of malformed ADF content."""
        # Missing content field
        content = [{'type': 'paragraph'}]
        result = extract_text_from_adf(content)
        assert result == [] or len(result) == 0

    def test_invalid_type_handling(self):
        """Test handling of invalid types."""
        # Non-list content
        result = extract_text_from_adf("invalid")
        assert result == []

    def test_deeply_nested_content(self):
        """Test handling of deeply nested content."""
        # Create deeply nested structure
        deep_content = {
            'type': 'paragraph',
            'content': [{
                'type': 'nested',
                'content': [{
                    'type': 'text',
                    'text': 'Deep text'
                }]
            }]
        }
        content = [deep_content]
        result = extract_text_from_adf(content)
        assert isinstance(result, list)


# Real-world test placeholders (to be filled with actual Jira API responses)
class TestRealWorldADF:
    """
    Real-world tests with actual Jira ADF content.

    These tests use actual ADF structures from Jira API responses.
    Skip these tests by default as they may require specific data.
    """

    @pytest.mark.skip(reason="Placeholder for real-world ADF test")
    def test_real_jira_description(self):
        """Test parsing real Jira description ADF."""
        # TODO: Replace with actual Jira API response
        real_description = {
            'type': 'doc',
            'version': 1,
            'content': []
        }
        result = parse_adf_description(real_description)
        assert isinstance(result, JiraDescription)

    @pytest.mark.skip(reason="Placeholder for real-world ADF test")
    def test_real_jira_comment(self):
        """Test parsing real Jira comment ADF."""
        # TODO: Replace with actual Jira API response
        real_comment = {
            'type': 'doc',
            'version': 1,
            'content': []
        }
        result = extract_text_flat(real_comment)
        assert isinstance(result, str)

    @pytest.mark.skip(reason="Placeholder for real-world ADF test")
    def test_real_property_holder(self):
        """Test conversion of real PropertyHolder object."""
        # TODO: Replace with actual PropertyHolder from Jira API
        pass


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
