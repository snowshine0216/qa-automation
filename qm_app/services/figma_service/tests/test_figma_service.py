"""
Unit tests for FigmaService.

Test Cases:
- FS-01: Happy - fetch_design_complete with URL
- FS-02: Happy - fetch_design_complete with file key
- FS-03: Happy - fetch_design_complete with node_ids
- FS-04: Happy - Export images returns FigmaImage list
- FS-05: Happy - Images converted to base64_data_uri
- FS-06: Negative - Auth error (401) raises FigmaAuthError
- FS-07: Negative - Not found (404) raises FigmaNotFoundError
- FS-08: Negative - Rate limit (429) triggers retry
- FS-09: Negative - Circuit breaker opens after failures
- FS-10: Edge - Empty file (no nodes)
- FS-11: Edge - Deep node tree respects max_depth
- FS-12: Edge - No renderable nodes skips image export
- FS-13: Negative - Download failure keeps original image (no base64)
- FS-14: Happy - Content type correctly detected
- FS-15: Edge - Total image size within limit (no truncation)
- FS-16: Edge - Total image size exceeds limit (processing stops)
- FS-17: Edge - Result includes size limit metadata when reached
- FS-18: Edge - images_skipped_due_to_size_limit count is accurate
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from qm_app.services.figma_service.figma_service import FigmaService, RENDERABLE_TYPES
from qm_app.services.figma_service.exceptions import (
    FigmaAuthError,
    FigmaNotFoundError,
)
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaImage,
    FigmaNode,
)


@pytest.fixture
def mock_config():
    """Create mock FigmaConfig."""
    config = MagicMock()
    config.base_url = "https://api.figma.com"
    config.access_token = "test-token"
    config.timeout_seconds = 30
    config.max_depth = 3
    config.image_format = "png"
    config.image_scale = 2.0
    config.max_concurrent_downloads = 5
    config.max_total_image_size_mb = 50.0  # Default 50MB limit
    return config


@pytest.fixture
def mock_retry_config():
    """Create mock FigmaRetryConfig."""
    config = MagicMock()
    config.max_attempts = 3
    config.min_wait = 0.1
    config.max_wait = 1.0
    config.jitter = 0.1
    return config


@pytest.fixture
def mock_lazy_config():
    """Create mock FigmaLazyFetchingConfig."""
    config = MagicMock()
    config.enabled = False  # Disable lazy mode in tests for backward compatibility
    config.auto_fetch_thumbnail = True
    config.max_eager_images = 5
    return config


@pytest.fixture
def mock_adaptive_batch_config():
    """Create mock FigmaAdaptiveBatchingConfig."""
    config = MagicMock()
    config.enabled = True
    config.initial_batch_size = 15
    config.min_batch_size = 3
    config.max_batch_size = 25
    config.decrease_factor = 0.5
    config.increase_factor = 1.1
    config.success_streak_threshold = 5
    return config


@pytest.fixture
def mock_throttle_config():
    """Create mock FigmaThrottlingConfig."""
    config = MagicMock()
    config.enabled = True
    config.initial_delay_seconds = 1.0
    config.max_delay_seconds = 10.0
    config.delay_increase_factor = 2.0
    config.delay_decrease_factor = 0.9
    config.safety_factor = 1.2
    return config


@pytest.fixture
def mock_cache_config():
    """Create mock FigmaImageCacheConfig."""
    config = MagicMock()
    config.enabled = False  # Disable cache in tests for simplicity
    config.cache_key_prefix = "figma_img"
    config.ttl_seconds = 604800
    config.version_aware = True
    config.check_minio_on_miss = True
    return config


@pytest.fixture
def figma_service(
    mock_config,
    mock_retry_config,
    mock_lazy_config,
    mock_adaptive_batch_config,
    mock_throttle_config,
    mock_cache_config,
):
    """Create FigmaService with mocked config."""
    # Reset singleton
    FigmaService._instance = None

    with patch.object(FigmaService, "_load_config", return_value=mock_config):
        with patch.object(
            FigmaService, "_load_retry_config", return_value=mock_retry_config
        ):
            with patch.object(FigmaService, "_load_rate_limit_config"):
                service = FigmaService.__new__(FigmaService)
                service.config = mock_config
                service.retry_config = mock_retry_config
                service._rate_limiter = MagicMock()
                service._rate_limiter.acquire = AsyncMock(return_value=0)
                service._client = MagicMock()
                service._initialized = True

                # Add rate limit optimization attributes
                service._lazy_config = mock_lazy_config
                service._adaptive_batch_config = mock_adaptive_batch_config
                service._throttle_config = mock_throttle_config
                service._cache_config = mock_cache_config
                service._image_cache = None
                service._rate_limit_initialized = True

                # Create a mock batch controller
                from qm_app.services.figma_service.adaptive_batch_controller import (
                    AdaptiveBatchController,
                )
                service._batch_controller = AdaptiveBatchController(
                    batch_config=mock_adaptive_batch_config,
                    throttle_config=mock_throttle_config,
                )

                return service


class TestFigmaServiceFetchDesign:
    """Tests for FigmaService.fetch_design_complete."""

    # FS-01: Happy - fetch with URL
    @pytest.mark.asyncio
    async def test_fetch_design_with_url(self, figma_service):
        mock_response = {
            "name": "Test Design",
            "lastModified": "2024-01-01T00:00:00Z",
            "version": "123",
            "document": {"id": "0:0", "name": "Document", "type": "DOCUMENT"},
        }

        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_response

            result = await figma_service.fetch_design_complete(
                "https://figma.com/file/abc123XYZ789012345678/Test",
            )

            assert result.file_name == "Test Design"
            assert result.file_key == "abc123XYZ789012345678"

    # FS-02: Happy - fetch with file key
    @pytest.mark.asyncio
    async def test_fetch_design_with_file_key(self, figma_service):
        mock_response = {
            "name": "Test Design",
            "lastModified": "2024-01-01T00:00:00Z",
            "version": "123",
            "document": {"id": "0:0", "name": "Document", "type": "DOCUMENT"},
        }

        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_response

            result = await figma_service.fetch_design_complete(
                "abc123XYZ789012345678",
            )

            assert result.file_key == "abc123XYZ789012345678"

    # FS-03: Happy - fetch with node_ids
    @pytest.mark.asyncio
    async def test_fetch_design_with_node_ids(self, figma_service):
        mock_response = {
            "name": "Test Design",
            "lastModified": "2024-01-01T00:00:00Z",
            "version": "123",
            "nodes": {
                "1:1": {
                    "document": {"id": "1:1", "name": "Frame 1", "type": "FRAME"}
                }
            },
        }

        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_response

            result = await figma_service.fetch_design_complete(
                "abc123XYZ789012345678",
                node_ids=["1:1"],
            )

            assert len(result.nodes) == 1
            assert result.nodes[0].id == "1:1"

    # FS-05: Happy - Images converted to base64_data_uri
    @pytest.mark.asyncio
    async def test_images_converted_to_base64(self, figma_service):
        """Verify images are converted to base64 data URIs using ImageStorageService."""
        mock_image = FigmaImage(
            node_id="1-1",
            node_name="Frame 1",
            figma_export_url="https://s3.figma.com/test.png",
        )

        # Mock get_figma_image_storage factory and its download_service property
        mock_bytes = b"fake-png-bytes"
        with patch(
            "qm_app.services.storage.image_storage_service.get_figma_image_storage"
        ) as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=mock_bytes)
            mock_download.detect_mime_type.return_value = "image/png"
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            with patch(
                "qm_app.services.storage.image_storage_service.generate_base64_data_uri"
            ) as mock_base64:
                mock_base64.return_value = "data:image/png;base64,ZmFrZS1wbmctYnl0ZXM="

                result, size_info = await figma_service._convert_images_to_base64(
                    [mock_image]
                )

                assert len(result) == 1
                assert (
                    result[0].base64_data_uri
                    == "data:image/png;base64,ZmFrZS1wbmctYnl0ZXM="
                )
                assert result[0].content_type == "image/png"
                assert result[0].size_bytes == len(mock_bytes)
                assert size_info["limit_reached"] is False
                assert size_info["total_size_bytes"] == len(mock_bytes)

    # FS-06: Negative - Auth error
    @pytest.mark.asyncio
    async def test_auth_error_raises_exception(self, figma_service):
        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.side_effect = FigmaAuthError("Unauthorized")

            with pytest.raises(FigmaAuthError):
                await figma_service.fetch_design_complete("abc123XYZ789012345678")

    # FS-07: Negative - Not found error
    @pytest.mark.asyncio
    async def test_not_found_error_raises_exception(self, figma_service):
        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.side_effect = FigmaNotFoundError("Not found")

            with pytest.raises(FigmaNotFoundError):
                await figma_service.fetch_design_complete("abc123XYZ789012345678")

    # FS-10: Edge - Empty file (no nodes)
    @pytest.mark.asyncio
    async def test_empty_file(self, figma_service):
        mock_response = {
            "name": "Empty Design",
            "lastModified": "2024-01-01T00:00:00Z",
            "version": "123",
            "document": {},
        }

        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_response

            result = await figma_service.fetch_design_complete(
                "abc123XYZ789012345678",
            )

            assert result.nodes == []
            assert result.total_nodes == 0

    # FS-12: Edge - No renderable nodes skips image export
    @pytest.mark.asyncio
    async def test_no_renderable_nodes_skips_export(self, figma_service):
        mock_response = {
            "name": "Text Only Design",
            "lastModified": "2024-01-01T00:00:00Z",
            "version": "123",
            "document": {
                "id": "0:0",
                "name": "Document",
                "type": "DOCUMENT",
                "children": [{"id": "1:1", "name": "Text", "type": "TEXT"}],
            },
        }

        with patch.object(
            figma_service, "_get", new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_response

            result = await figma_service.fetch_design_complete(
                "abc123XYZ789012345678",
                lazy_mode=False,  # Eager mode to test image export behavior
            )

            # No images should be exported since TEXT is not renderable
            assert result.images == []

    # FS-13: Negative - Download failure keeps original image
    @pytest.mark.asyncio
    async def test_download_failure_keeps_original(self, figma_service):
        """Verify failed downloads return original image without base64."""
        mock_image = FigmaImage(
            node_id="1-1",
            node_name="Frame 1",
            figma_export_url="https://s3.figma.com/test.png",
        )

        with patch(
            "qm_app.services.storage.image_storage_service.get_figma_image_storage"
        ) as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=None)  # Download fails
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            result, size_info = await figma_service._convert_images_to_base64(
                [mock_image]
            )

            assert len(result) == 1
            assert result[0].base64_data_uri is None  # Original unchanged


class TestFigmaServiceSizeLimit:
    """Tests for image size limit enforcement."""

    # FS-15: Edge - Total image size within limit (no truncation)
    @pytest.mark.asyncio
    async def test_images_within_size_limit(self, figma_service):
        """Verify all images processed when total size is within limit."""
        mock_images = [
            FigmaImage(
                node_id="1-1",
                node_name="Frame 1",
                figma_export_url="https://s3.figma.com/1.png",
            ),
            FigmaImage(
                node_id="1-2",
                node_name="Frame 2",
                figma_export_url="https://s3.figma.com/2.png",
            ),
        ]

        # Each image is 1MB, limit is 50MB (default)
        mock_bytes = b"x" * (1 * 1024 * 1024)  # 1MB

        with patch(
            "qm_app.services.storage.image_storage_service.get_figma_image_storage"
        ) as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=mock_bytes)
            mock_download.detect_mime_type.return_value = "image/png"
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            with patch(
                "qm_app.services.storage.image_storage_service.generate_base64_data_uri"
            ) as mock_base64:
                mock_base64.return_value = "data:image/png;base64,..."

                result, size_info = await figma_service._convert_images_to_base64(
                    mock_images
                )

                assert len(result) == 2
                assert all(img.base64_data_uri is not None for img in result)
                assert size_info["limit_reached"] is False
                assert size_info["images_skipped"] == 0
                assert size_info["total_size_bytes"] == 2 * 1024 * 1024  # 2MB total

    # FS-16: Edge - Total image size exceeds limit (processing stops)
    @pytest.mark.asyncio
    async def test_images_exceed_size_limit(self, figma_service):
        """Verify processing stops when total size exceeds limit."""
        # Set a low limit for testing (5MB)
        figma_service.config = MagicMock()
        figma_service.config.max_total_image_size_mb = 5.0
        figma_service.config.max_concurrent_downloads = 1  # Sequential for predictable order

        mock_images = [
            FigmaImage(
                node_id="1-1",
                node_name="Frame 1",
                figma_export_url="https://s3.figma.com/1.png",
            ),
            FigmaImage(
                node_id="1-2",
                node_name="Frame 2",
                figma_export_url="https://s3.figma.com/2.png",
            ),
            FigmaImage(
                node_id="1-3",
                node_name="Frame 3",
                figma_export_url="https://s3.figma.com/3.png",
            ),
        ]

        # Each image is 3MB, limit is 5MB - only first 1 should fit
        mock_bytes = b"x" * (3 * 1024 * 1024)  # 3MB

        with patch(
            "qm_app.services.storage.image_storage_service.get_figma_image_storage"
        ) as mock_factory:
            mock_storage = MagicMock()
            mock_download = MagicMock()
            mock_download.download_image = AsyncMock(return_value=mock_bytes)
            mock_download.detect_mime_type.return_value = "image/png"
            mock_storage.download_service = mock_download
            mock_factory.return_value = mock_storage

            with patch(
                "qm_app.services.storage.image_storage_service.generate_base64_data_uri"
            ) as mock_base64:
                mock_base64.return_value = "data:image/png;base64,..."

                result, size_info = await figma_service._convert_images_to_base64(
                    mock_images
                )

                assert size_info["limit_reached"] is True
                assert size_info["images_skipped"] >= 1  # At least 1 image skipped
                # First image processed, subsequent images skipped
                processed_count = sum(
                    1 for img in result if img.base64_data_uri is not None
                )
                assert processed_count == 1  # Only first 3MB image fits in 5MB limit


class TestFigmaServiceNodeParsing:
    """Tests for node parsing functionality."""

    def test_extract_renderable_node_ids(self, figma_service):
        """Verify renderable node extraction."""
        nodes = [
            FigmaNode(id="1", name="Frame", type="FRAME", visible=True),
            FigmaNode(id="2", name="Text", type="TEXT", visible=True),
            FigmaNode(id="3", name="Component", type="COMPONENT", visible=True),
            FigmaNode(id="4", name="Hidden", type="FRAME", visible=False),
        ]

        renderable = figma_service._extract_renderable_node_ids(nodes)

        # Should include FRAME and COMPONENT, but not TEXT or hidden FRAME
        assert "1" in renderable
        assert "2" not in renderable  # TEXT is not renderable
        assert "3" in renderable
        assert "4" not in renderable  # Hidden

    def test_flatten_nodes(self, figma_service):
        """Verify node tree flattening."""
        child = FigmaNode(id="2", name="Child", type="FRAME")
        parent = FigmaNode(id="1", name="Parent", type="FRAME", children=[child])

        flattened = figma_service._flatten_nodes([parent])

        assert len(flattened) == 2
        assert flattened[0].id == "1"
        assert flattened[1].id == "2"

    def test_count_nodes(self, figma_service):
        """Verify node counting."""
        child = FigmaNode(id="2", name="Child", type="FRAME")
        parent = FigmaNode(id="1", name="Parent", type="FRAME", children=[child])

        count = figma_service._count_nodes([parent])

        assert count == 2


class TestFigmaServiceRenderableTypes:
    """Tests for renderable type constants."""

    def test_renderable_types_includes_frame(self):
        assert "FRAME" in RENDERABLE_TYPES

    def test_renderable_types_includes_component(self):
        assert "COMPONENT" in RENDERABLE_TYPES

    def test_renderable_types_includes_component_set(self):
        assert "COMPONENT_SET" in RENDERABLE_TYPES

    def test_renderable_types_includes_group(self):
        assert "GROUP" in RENDERABLE_TYPES

    def test_renderable_types_includes_instance(self):
        assert "INSTANCE" in RENDERABLE_TYPES

    def test_renderable_types_includes_vector(self):
        assert "VECTOR" in RENDERABLE_TYPES

    def test_renderable_types_excludes_text(self):
        assert "TEXT" not in RENDERABLE_TYPES
