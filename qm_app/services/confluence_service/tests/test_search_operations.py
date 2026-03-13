"""
Integration tests for Confluence search operations

Run with: pytest qm_app/services/confluence_service/tests/test_search_operations.py
"""

import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.services.confluence_service import ConfluenceSearchService, ConfluencePage


class TestSearchOperations:
    """Integration tests for search operations."""

    @pytest.fixture
    def service(self):
        """Get service instance."""
        return ConfluenceSearchService()

    @pytest.fixture
    def test_space_key(self):
        """Test space key."""
        return "TEST"

    @pytest.fixture
    def mock_search_results(self):
        """Mock search results."""
        return {
            'results': [
                {
                    'id': '123456',
                    'type': 'page',
                    'status': 'current',
                    'title': 'Search Test 0',
                    'space': {'key': 'TEST', 'name': 'Test Space'},
                    'body': {
                        'storage': {'value': '<p>Content 0</p>'},
                        'view': {'value': '<p>Content 0</p>'}
                    },
                    'version': {'number': 1},
                    '_links': {
                        'webui': 'https://test.atlassian.net/wiki/spaces/TEST/pages/123456/Search+Test+0'
                    }
                },
                {
                    'id': '123457',
                    'type': 'page',
                    'status': 'current',
                    'title': 'Search Test 1',
                    'space': {'key': 'TEST', 'name': 'Test Space'},
                    'body': {
                        'storage': {'value': '<p>Content 1</p>'},
                        'view': {'value': '<p>Content 1</p>'}
                    },
                    'version': {'number': 1},
                    '_links': {
                        'webui': 'https://test.atlassian.net/wiki/spaces/TEST/pages/123457/Search+Test+1'
                    }
                }
            ],
            'size': 2,
            'limit': 25,
            'start': 0
        }

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_search_service.sync_to_async')
    async def test_search_pages(self, mock_sync_to_async, service, test_space_key, mock_search_results):
        """Test page search."""
        mock_cql = MagicMock(return_value=mock_search_results)
        mock_sync_to_async.return_value = AsyncMock(return_value=mock_search_results)

        cql = f"space = {test_space_key} and title ~ 'Search Test'"

        with patch.object(service._confluence, 'cql', mock_cql):
            results = await service.search_pages_async(cql, limit=10)

        assert len(results) >= 2
        assert all(isinstance(page, ConfluencePage) for page in results)
        assert any(page.title.startswith('Search Test') for page in results)

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_search_service.sync_to_async')
    async def test_get_child_pages(self, mock_sync_to_async, service, mock_search_results):
        """Test getting child pages."""
        parent_id = '123455'

        # Modify search results to include parent reference
        child_results = mock_search_results.copy()
        child_results['results'][0]['ancestors'] = [{'id': parent_id, 'title': 'Parent Page'}]
        child_results['results'][1]['ancestors'] = [{'id': parent_id, 'title': 'Parent Page'}]

        mock_cql = MagicMock(return_value=child_results)
        mock_sync_to_async.return_value = AsyncMock(return_value=child_results)

        with patch.object(service._confluence, 'cql', mock_cql):
            children = await service.get_child_pages_async(parent_id)

        assert len(children) >= 2
        assert all(isinstance(page, ConfluencePage) for page in children)

    @pytest.mark.asyncio
    async def test_search_with_expand(self, service, test_space_key, mock_search_results):
        """Test search with expand parameters."""
        mock_cql = MagicMock(return_value=mock_search_results)

        cql = f"space = {test_space_key}"
        expand = ['body.storage', 'version']

        with patch.object(service._confluence, 'cql', mock_cql):
            results = await service.search_pages_async(cql, limit=10, expand=expand, use_cache=False)

        assert len(results) >= 2
        # Verify cql was called with expand parameter
        mock_cql.assert_called_once()
        call_args = mock_cql.call_args
        # Check that expand parameter was passed (as comma-separated string)
        assert call_args.kwargs.get('expand') == 'body.storage,version'

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_search_service.sync_to_async')
    async def test_search_empty_results(self, mock_sync_to_async, service, test_space_key):
        """Test search with no results."""
        empty_results = {
            'results': [],
            'size': 0,
            'limit': 25,
            'start': 0
        }

        mock_cql = MagicMock(return_value=empty_results)
        mock_sync_to_async.return_value = AsyncMock(return_value=empty_results)

        cql = f"space = {test_space_key} and title ~ 'NonExistentPage'"

        with patch.object(service._confluence, 'cql', mock_cql):
            results = await service.search_pages_async(cql, limit=10)

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_error_handling(self, service, test_space_key):
        """Test search error handling."""
        mock_cql = MagicMock(side_effect=Exception("Search failed"))

        cql = f"space = {test_space_key}"

        # Clear cache first to ensure we're not getting cached results
        service.cache_service.cache_enabled = False

        with patch.object(service._confluence, 'cql', mock_cql):
            results = await service.search_pages_async(cql, limit=10, use_cache=False)

        # Should return empty list on error
        assert isinstance(results, list)
        assert len(results) == 0
