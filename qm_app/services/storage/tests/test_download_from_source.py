"""
Tests for download_from_source function with size check and skip_reason.

Test IDs:
- DFS-001: Download valid HTTP URL
- DFS-002: Download with credentials
- DFS-003: Download empty URL
- DFS-004: Download invalid URL / network failure
- DFS-005: Download oversized image (pre-check)
- DFS-006: Network timeout
- DFS-007: 404 response
- DFS-008: HEAD request fails, proceeds with download
- DFS-009: No size check when disabled

Run with:
    pytest qm_app/services/storage/tests/test_download_from_source.py -v
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock

from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig


class TestDownloadFromSource:
    """Tests for download_from_source function with size check and skip_reason."""

    @pytest.fixture
    def service(self):
        """Create service with size enforcement enabled."""
        config = ImageStorageConfig(
            enabled=True,
            enforce_size_on_download=True,
            max_image_size_bytes=5 * 1024 * 1024,  # 5MB
        )
        svc = ImageStorageService(config)
        # Mock download service to avoid real HTTP calls
        svc._download_service = MagicMock()
        svc._download_service.auth = None
        return svc

    @pytest.fixture
    def service_no_size_check(self):
        """Create service with size enforcement disabled."""
        config = ImageStorageConfig(
            enabled=True,
            enforce_size_on_download=False,
        )
        svc = ImageStorageService(config)
        svc._download_service = MagicMock()
        svc._download_service.auth = None
        return svc

    @pytest.mark.asyncio
    async def test_download_valid_url_returns_bytes_and_none_reason(self, service):
        """DFS-001: Valid URL returns (bytes, None)."""
        with patch.object(
            service, '_get_source_content_length',
            return_value=1024  # Small file
        ):
            service._download_service.download_image = AsyncMock(return_value=b'image_bytes')

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/image.png"
            )

        assert image_bytes == b'image_bytes'
        assert skip_reason is None

    @pytest.mark.asyncio
    async def test_download_with_credentials(self, service):
        """DFS-002: Credentials are passed to download service."""
        creds = {"username": "user", "password": "pass"}

        with patch.object(service, 'set_credentials') as mock_set_creds:
            with patch.object(service, '_get_source_content_length', return_value=1024):
                service._download_service.download_image = AsyncMock(return_value=b'image_bytes')

                image_bytes, skip_reason = await service.download_from_source(
                    "https://example.com/image.png",
                    credentials=creds
                )

        mock_set_creds.assert_called_once_with(creds)
        assert image_bytes == b'image_bytes'
        assert skip_reason is None

    @pytest.mark.asyncio
    async def test_download_empty_url_returns_none_with_reason(self, service):
        """DFS-003: Empty URL returns (None, 'download_failed')."""
        image_bytes, skip_reason = await service.download_from_source("")

        assert image_bytes is None
        assert skip_reason == "download_failed"

    @pytest.mark.asyncio
    async def test_download_failure_returns_none_with_reason(self, service):
        """DFS-004: Network failure returns (None, 'download_failed')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            service._download_service.download_image = AsyncMock(
                side_effect=Exception("Network error")
            )

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/image.png"
            )

        assert image_bytes is None
        assert skip_reason == "download_failed"

    @pytest.mark.asyncio
    async def test_oversized_image_pre_check_returns_size_exceeds_limit(self, service):
        """DFS-005: Oversized image returns (None, 'size_exceeds_limit') without downloading."""
        with patch.object(
            service, '_get_source_content_length',
            return_value=10 * 1024 * 1024  # 10MB > 5MB limit
        ):
            service._download_service.download_image = AsyncMock()

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/large.png"
            )

        assert image_bytes is None
        assert skip_reason == "size_exceeds_limit"
        service._download_service.download_image.assert_not_called()  # Should NOT download

    @pytest.mark.asyncio
    async def test_network_timeout_returns_timeout_reason(self, service):
        """DFS-006: Timeout returns (None, 'network_timeout')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            service._download_service.download_image = AsyncMock(
                side_effect=TimeoutError("Request timed out")
            )

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/image.png"
            )

        assert image_bytes is None
        assert skip_reason == "network_timeout"

    @pytest.mark.asyncio
    async def test_404_response_returns_source_not_found(self, service):
        """DFS-007: 404 response returns (None, 'source_not_found')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            service._download_service.download_image = AsyncMock(
                side_effect=Exception("404 Not Found")
            )

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/missing.png"
            )

        assert image_bytes is None
        assert skip_reason == "source_not_found"

    @pytest.mark.asyncio
    async def test_head_request_fails_proceeds_with_download(self, service):
        """DFS-008: HEAD request failure falls back to streaming download."""
        with patch.object(
            service, '_get_source_content_length',
            return_value=None  # HEAD failed
        ):
            service._download_service.download_image = AsyncMock(return_value=b'image_bytes')

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/image.png"
            )

        assert image_bytes == b'image_bytes'
        assert skip_reason is None
        service._download_service.download_image.assert_called_once()  # Should proceed with download

    @pytest.mark.asyncio
    async def test_no_size_check_skips_head_request(self, service_no_size_check):
        """DFS-009: When enforce_size_on_download=False, skips HEAD request."""
        with patch.object(
            service_no_size_check, '_get_source_content_length'
        ) as mock_head:
            service_no_size_check._download_service.download_image = AsyncMock(
                return_value=b'image_bytes'
            )

            image_bytes, skip_reason = await service_no_size_check.download_from_source(
                "https://example.com/image.png"
            )

        assert image_bytes == b'image_bytes'
        assert skip_reason is None
        mock_head.assert_not_called()  # Should NOT call HEAD

    @pytest.mark.asyncio
    async def test_download_returns_none_when_download_service_returns_none(self, service):
        """When download_service returns None, returns (None, 'download_failed')."""
        with patch.object(service, '_get_source_content_length', return_value=1024):
            service._download_service.download_image = AsyncMock(return_value=None)

            image_bytes, skip_reason = await service.download_from_source(
                "https://example.com/image.png"
            )

        assert image_bytes is None
        assert skip_reason == "download_failed"


class TestGetSourceContentLength:
    """Tests for _get_source_content_length helper."""

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(enabled=True)
        svc = ImageStorageService(config)
        svc._download_service = None
        return svc

    @pytest.mark.asyncio
    async def test_returns_content_length(self, service):
        """HEAD request returns Content-Length."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {'content-length': '12345'}

        with patch('httpx.AsyncClient') as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.head = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await service._get_source_content_length("https://example.com/image.png")

        assert result == 12345

    @pytest.mark.asyncio
    async def test_no_content_length_returns_none(self, service):
        """HEAD request without Content-Length returns None."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {}  # No Content-Length

        with patch('httpx.AsyncClient') as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.head = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await service._get_source_content_length("https://example.com/image.png")

        assert result is None

    @pytest.mark.asyncio
    async def test_head_request_error_returns_none(self, service):
        """HEAD request failure returns None (graceful degradation)."""
        with patch('httpx.AsyncClient') as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.head = AsyncMock(side_effect=Exception("Network error"))
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await service._get_source_content_length("https://example.com/image.png")

        assert result is None

    @pytest.mark.asyncio
    async def test_non_200_status_returns_none(self, service):
        """Non-200 status code returns None."""
        mock_response = MagicMock()
        mock_response.status_code = 403  # Forbidden
        mock_response.headers = {'content-length': '12345'}

        with patch('httpx.AsyncClient') as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.head = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await service._get_source_content_length("https://example.com/image.png")

        assert result is None
