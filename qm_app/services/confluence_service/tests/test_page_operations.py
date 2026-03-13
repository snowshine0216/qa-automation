"""
Integration tests for Confluence page operations

Run with: pytest qm_app/services/confluence_service/tests/test_page_operations.py
Note: These tests require a valid Confluence connection and may create/delete test pages.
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

from qm_app.services.confluence_service import ConfluenceService


class TestPageOperations:
    """Integration tests for page operations."""

    @pytest.fixture
    def service(self):
        """Get service instance."""
        return ConfluenceService()

    @pytest.fixture
    def test_space_key(self):
        """Test space key."""
        return "TEST"

    @pytest.fixture
    def mock_page_data(self):
        """Mock page data for testing."""
        return {
            'id': '123456',
            'type': 'page',
            'status': 'current',
            'title': 'Test Page',
            'space': {'key': 'TEST', 'name': 'Test Space'},
            'body': {
                'storage': {'value': '<p>Test content</p>'},
                'view': {'value': '<p>Test content</p>'}
            },
            'version': {'number': 1},
            '_links': {
                'webui': 'https://test.atlassian.net/wiki/spaces/TEST/pages/123456/Test+Page',
                'editui': 'https://test.atlassian.net/wiki/pages/editpage.action?pageId=123456',
                'tinyui': 'https://test.atlassian.net/wiki/x/123456'
            }
        }

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_service.sync_to_async')
    async def test_create_and_delete_page(self, mock_sync_to_async, service, test_space_key, mock_page_data):
        """Test page creation and deletion."""
        # Mock sync_to_async to return an async function that returns the page data
        async def async_create_page():
            return mock_page_data

        async def async_delete_page():
            return True

        mock_sync_to_async.side_effect = lambda func, **kwargs: AsyncMock(return_value=func())

        # Create page
        with patch.object(service._confluence, 'create_page', MagicMock(return_value=mock_page_data)):
            page = await service.create_page_async(
                space_key=test_space_key,
                title="Test Page",
                body="<p>Test content</p>"
            )

        assert page is not None
        assert page.title == "Test Page"
        assert page.space_key == test_space_key

        # Delete page
        with patch.object(service._confluence, 'remove_page', MagicMock(return_value=True)):
            deleted = await service.delete_page_async(page.id)

        assert deleted is True

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_service.sync_to_async')
    async def test_update_page(self, mock_sync_to_async, service, test_space_key, mock_page_data):
        """Test page update."""
        # Mock initial page data
        initial_page_data = mock_page_data.copy()
        initial_page_data['version'] = {'number': 1}

        # Mock updated page data
        updated_page_data = mock_page_data.copy()
        updated_page_data['version'] = {'number': 2}
        updated_page_data['body'] = {
            'storage': {'value': '<p>Updated content</p>'},
            'view': {'value': '<p>Updated content</p>'}
        }

        # Mock sync_to_async to return an async function that calls the original function
        mock_sync_to_async.side_effect = lambda func, **kwargs: AsyncMock(return_value=func())

        # Create page
        with patch.object(service._confluence, 'create_page', MagicMock(return_value=initial_page_data)):
            page = await service.create_page_async(
                space_key=test_space_key,
                title="Test Update Page",
                body="<p>Original content</p>"
            )

        # Update page - mock get_page_by_id to return initial data, update_page to return updated data
        with patch.object(service._confluence, 'get_page_by_id', MagicMock(return_value=initial_page_data)), \
                patch.object(service._confluence, 'update_page', MagicMock(return_value=updated_page_data)):
            updated_page = await service.update_page_async(
                page_id=page.id,
                body="<p>Updated content</p>"
            )

        assert updated_page is not None
        assert updated_page.version_number == 2
        assert page.version_number == 1
        assert updated_page.version_number > page.version_number

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_service.sync_to_async')
    async def test_get_page_by_id(self, mock_sync_to_async, service, mock_page_data):
        """Test getting page by ID."""
        mock_get_page = MagicMock(return_value=mock_page_data)
        mock_sync_to_async.side_effect = lambda func, **kwargs: AsyncMock(return_value=func())

        with patch.object(service._confluence, 'get_page_by_id', mock_get_page):
            page = await service.get_page_by_id_async('123456')

        assert page is not None
        assert page.id == '123456'
        assert page.title == 'Test Page'

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_service.sync_to_async')
    async def test_get_page_by_title(self, mock_sync_to_async, service, test_space_key, mock_page_data):
        """Test getting page by title."""
        mock_get_page = MagicMock(return_value=mock_page_data)
        mock_sync_to_async.side_effect = lambda func, **kwargs: AsyncMock(return_value=func())

        with patch.object(service._confluence, 'get_page_by_title', mock_get_page):
            page = await service.get_page_by_title_async(
                space_key=test_space_key,
                title="Test Page"
            )

        assert page is not None
        assert page.title == 'Test Page'
        assert page.space_key == test_space_key

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_service.sync_to_async')
    async def test_get_page_by_url(self, mock_sync_to_async, service, mock_page_data):
        """Test getting page by URL."""
        url = 'https://test.atlassian.net/wiki/spaces/TEST/pages/123456/Test+Page'

        mock_get_page = MagicMock(return_value=mock_page_data)
        mock_sync_to_async.side_effect = lambda func, **kwargs: AsyncMock(return_value=func())

        with patch.object(service._confluence, 'get_page_by_id', mock_get_page):
            page = await service.get_page_by_url_async(url)

        assert page is not None
        assert page.id == '123456'

    @pytest.mark.asyncio
    async def test_get_page_by_url_invalid(self, service):
        """Test getting page by invalid URL."""
        invalid_url = 'https://invalid-url.com/page'

        with pytest.raises(ValueError, match="Invalid Confluence URL"):
            await service.get_page_by_url_async(invalid_url)

    @pytest.mark.asyncio
    @patch('qm_app.services.confluence_service.confluence_base_service.sync_to_async')
    async def test_extract_images_from_page(self, mock_sync_to_async, service, mock_page_data):
        """Test extracting images from page using attachments API."""
        # Mock attachment response
        mock_attachments_response = {
            "results": [
                {
                    "id": "att123",
                    "title": "test.png",
                    "metadata": {"mediaType": "image/png"},
                    "_links": {"download": "/wiki/download/attachments/123456/test.png"}
                },
                {
                    "id": "att456",
                    "title": "screenshot.jpg",
                    "metadata": {"mediaType": "image/jpeg"},
                    "_links": {"download": "/wiki/download/attachments/123456/screenshot.jpg"}
                }
            ]
        }

        mock_get_attachments = MagicMock(return_value=mock_attachments_response)
        mock_sync_to_async.side_effect = lambda func, **kwargs: AsyncMock(return_value=func())

        with patch.object(service._confluence, 'get_attachments_from_content', mock_get_attachments):
            images = await service.extract_images_from_page_async('123456')

        assert isinstance(images, list)
        assert len(images) == 2
        assert images[0].filename == "test.png"
        assert images[0].content_type == "image/png"
        assert "test.png" in images[0].source_url
        assert images[1].filename == "screenshot.jpg"
