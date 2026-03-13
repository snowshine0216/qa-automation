"""
Unit tests for Confluence utility functions

Run with: pytest qm_app/services/confluence_service/tests/test_utils.py
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.services.confluence_service.utils.url_parser import (
    extract_page_id_from_url,
    extract_space_key_from_url,
    parse_confluence_url,
    validate_confluence_url,
)
from qm_app.services.confluence_service.utils.cql_builder import (
    CQLBuilder,
    build_cql_query,
)


class TestURLParser:
    """Tests for URL parser utilities."""

    def test_extract_page_id_from_url(self):
        """Test extracting page ID from URL."""
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        page_id = extract_page_id_from_url(url)
        assert page_id == '5347214603'

    def test_extract_page_id_from_legacy_url(self):
        """Test extracting page ID from legacy URL."""
        url = 'https://test.atlassian.net/wiki/pages/viewpage.action?pageId=123456'
        page_id = extract_page_id_from_url(url)
        assert page_id == '123456'

    def test_extract_page_id_invalid_url(self):
        """Test extracting page ID from invalid URL."""
        url = 'https://invalid-url.com/page'
        page_id = extract_page_id_from_url(url)
        assert page_id is None

    def test_extract_space_key_from_url(self):
        """Test extracting space key from URL."""
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156'
        space_key = extract_space_key_from_url(url)
        assert space_key == 'CQT'

    def test_extract_space_key_legacy_url(self):
        """Test extracting space key from legacy URL."""
        url = 'https://test.atlassian.net/wiki/pages/viewpage.action?spaceKey=TEST&pageId=123456'
        space_key = extract_space_key_from_url(url)
        assert space_key == 'TEST'

    def test_parse_confluence_url(self):
        """Test parsing Confluence URL."""
        url = 'https://microstrategy.atlassian.net/wiki/spaces/CQT/pages/5347214603/BCIN-156+Create+Reports'
        parsed = parse_confluence_url(url)

        assert parsed['page_id'] == '5347214603'
        assert parsed['space_key'] == 'CQT'
        assert parsed['page_title'] == 'BCIN-156 Create Reports'
        assert parsed['base_url'] == 'https://microstrategy.atlassian.net'
        assert parsed['full_url'] == url

    def test_validate_confluence_url(self):
        """Test validating Confluence URLs."""
        valid_url = 'https://test.atlassian.net/wiki/spaces/TEST/pages/123456/Page+Title'
        assert validate_confluence_url(valid_url) is True

        invalid_url = 'https://invalid-url.com/page'
        assert validate_confluence_url(invalid_url) is False

        legacy_url = 'https://test.atlassian.net/wiki/pages/viewpage.action?pageId=123456'
        assert validate_confluence_url(legacy_url) is True


class TestCQLBuilder:
    """Tests for CQL builder utilities."""

    def test_cql_builder_basic(self):
        """Test basic CQL query building."""
        builder = CQLBuilder()
        builder.space('TEAM').title_contains('QA Plan')

        query = builder.build()
        assert 'space = TEAM' in query
        assert "title ~ 'QA Plan'" in query

    def test_cql_builder_complex(self):
        """Test complex CQL query building."""
        builder = CQLBuilder()
        builder.space('TEAM') \
            .title_contains('QA') \
            .type_is('page') \
            .created_after('2024-01-01') \
            .order_by_created(ascending=False)

        query = builder.build()
        assert 'space = TEAM' in query
        assert "title ~ 'QA'" in query
        assert 'type = page' in query
        assert "created >= '2024-01-01'" in query
        assert 'order by created desc' in query

    def test_build_cql_query_function(self):
        """Test build_cql_query helper function."""
        query = build_cql_query(
            space='TEAM',
            title_contains='QA Plan',
            order_by='created',
            ascending=False
        )

        assert 'space = TEAM' in query
        assert "title ~ 'QA Plan'" in query
        assert 'order by created desc' in query

    def test_cql_builder_parent(self):
        """Test CQL builder with parent condition."""
        builder = CQLBuilder()
        builder.parent_is('123456')

        query = builder.build()
        assert 'parent = 123456' in query

    def test_cql_builder_label(self):
        """Test CQL builder with label condition."""
        builder = CQLBuilder()
        builder.label_is('qa-automation')

        query = builder.build()
        assert 'label = qa-automation' in query
