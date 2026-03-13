import pytest
import base64
from unittest.mock import AsyncMock, Mock, patch

import sys
from pathlib import Path


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[4]))
from qm_app.services.image_convert_service.image_encoding_service import ImageEncodingService
from qm_app.services.image_convert_service.image_download_service import ImageDownloadService
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService


class TestImageEncodingService:
    def test_encode_to_base64(self):
        data = b"hello world"
        encoded = ImageEncodingService.encode_to_base64(data)
        assert encoded == base64.b64encode(data).decode('ascii')

    def test_create_data_uri(self):
        data = b"hello world"
        mime_type = "image/png"
        data_uri = ImageEncodingService.create_data_uri(data, mime_type)
        expected_b64 = base64.b64encode(data).decode('ascii')
        assert data_uri == f"data:{mime_type};base64,{expected_b64}"

    def test_decode_from_base64_simple(self):
        data = b"hello world"
        encoded = base64.b64encode(data).decode('ascii')
        decoded = ImageEncodingService.decode_from_base64(encoded)
        assert decoded == data

    def test_decode_from_base64_data_uri(self):
        data = b"hello world"
        encoded = base64.b64encode(data).decode('ascii')
        data_uri = f"data:image/png;base64,{encoded}"
        decoded = ImageEncodingService.decode_from_base64(data_uri)
        assert decoded == data


@pytest.mark.asyncio
class TestImageDownloadService:
    async def test_check_accessibility_success(self):
        service = ImageDownloadService()
        with patch("httpx.AsyncClient.head", new_callable=AsyncMock) as mock_head:
            mock_head.return_value.status_code = 200
            result = await service.check_accessibility("http://example.com/image.png")
            assert result is True

    async def test_check_accessibility_failure(self):
        service = ImageDownloadService()
        with patch("httpx.AsyncClient.head", new_callable=AsyncMock) as mock_head:
            mock_head.return_value.status_code = 404
            result = await service.check_accessibility("http://example.com/image.png")
            assert result is False

    async def test_download_image_success(self):
        """Test successful image download with retry decorator."""
        service = ImageDownloadService()
        content = b"image data"

        # Mock httpx.AsyncClient - the retry decorator will work transparently
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.content = content
            mock_response.raise_for_status = Mock()  # No exception = success
            mock_client.get.return_value = mock_response

            result = await service.download_image("http://example.com/image.png")
            assert result == content

    async def test_download_image_returns_none_on_empty_url(self):
        """Test that empty URL returns None."""
        service = ImageDownloadService()
        result = await service.download_image("")
        assert result is None

    async def test_download_image_size_limit_exceeded(self):
        """Test that oversized images return None."""
        service = ImageDownloadService(max_image_size=100)  # 100 bytes limit
        large_content = b"x" * 200  # 200 bytes

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.content = large_content
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response

            result = await service.download_image("http://example.com/large.png")
            assert result is None

    def test_detect_mime_type_from_url(self):
        service = ImageDownloadService()
        assert service.detect_mime_type("http://example.com/image.jpg", b"") == "image/jpeg"
        assert service.detect_mime_type("http://example.com/image.png", b"") == "image/png"

    def test_detect_mime_type_from_content(self):
        service = ImageDownloadService()
        assert service.detect_mime_type("http://example.com/image", b"\x89PNG") == "image/png"
        assert service.detect_mime_type("http://example.com/image", b"\xFF\xD8\xFF") == "image/jpeg"


@pytest.mark.asyncio
class TestImageConvertService:
    async def test_convert_image_url_success(self):
        download_service = Mock(spec=ImageDownloadService)
        download_service.check_accessibility = AsyncMock(return_value=True)
        download_service.download_image = AsyncMock(return_value=b"image data")
        download_service.detect_mime_type = Mock(return_value="image/png")

        service = ImageConvertService(download_service=download_service)

        result = await service.convert_image_url_v1("http://example.com/image.png")
        assert result.startswith("data:image/png;base64,")

    async def test_convert_image_url_not_accessible(self):
        download_service = Mock(spec=ImageDownloadService)
        download_service.check_accessibility = AsyncMock(return_value=False)

        service = ImageConvertService(download_service=download_service)

        result = await service.convert_image_url_v1("http://example.com/image.png")
        assert result is None

    async def test_convert_image_url_download_failed(self):
        download_service = Mock(spec=ImageDownloadService)
        download_service.check_accessibility = AsyncMock(return_value=True)
        download_service.download_image = AsyncMock(return_value=None)

        service = ImageConvertService(download_service=download_service)

        result = await service.convert_image_url_v1("http://example.com/image.png")
        assert result is None

    async def test_convert_batch_images(self):
        download_service = Mock(spec=ImageDownloadService)
        download_service.check_accessibility = AsyncMock(return_value=True)
        download_service.download_image = AsyncMock(return_value=b"image data")
        download_service.detect_mime_type = Mock(return_value="image/png")

        service = ImageConvertService(download_service=download_service)

        urls = ["http://example.com/1.png", "http://example.com/2.png"]
        results = await service.convert_batch_images_v1(urls)

        assert len(results) == 2
        assert all(r.startswith("data:image/png;base64,") for r in results)
