"""
Unit tests for Figma Service Tools.

Design Reference: docs/FIGMA_TOOLS_TDD_PLAN.md

Test Coverage:
- fetch_figma_design_metadata_tool: Happy path, negative path, edge cases
- fetch_figma_node_image_tool: Happy path, negative path, edge cases
- fetch_figma_node_images_tool: Happy path, negative path, edge cases, batch operations
- Model serialization tests
"""

import json
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.figma_service.tools import (
    fetch_figma_design_metadata_tool,
    fetch_figma_node_image_tool,
    fetch_figma_node_images_tool,
    FigmaDesignMetadataResult,
    FigmaNodeSummary,
    FigmaImageSummary,
    FigmaNodeImageResult,
    FigmaBatchImageResult,
)
from qm_app.services.figma_service.tools.fetch_design_metadata_tool import (
    _flatten_nodes,
    _node_to_summary,
    _transform_nodes_to_summaries,
    _build_metadata_result,
    _build_error_result,
)
from qm_app.services.figma_service.tools.fetch_node_image_tool import (
    _image_to_result,
    _build_not_found_result,
    _build_batch_result,
)
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaDesignResult,
    FigmaNode,
    FigmaImage,
)


# =============================================================================
# Test Helper
# =============================================================================


async def invoke_tool(tool, **kwargs):
    """Helper to invoke a FunctionTool with proper JSON input."""
    return await tool.on_invoke_tool(ctx=None, input=json.dumps(kwargs))


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def sample_figma_node():
    """Create a sample FigmaNode for testing."""
    return FigmaNode(
        id="1:2",
        name="Frame 1",
        type="FRAME",
        visible=True,
        children=[
            FigmaNode(id="1:3", name="Button", type="COMPONENT", visible=True, children=[]),
            FigmaNode(id="1:4", name="Text", type="TEXT", visible=True, children=[]),
        ],
    )


@pytest.fixture
def sample_nested_nodes():
    """Create a sample nested node structure for testing."""
    return [
        FigmaNode(
            id="0:1",
            name="Page 1",
            type="CANVAS",
            visible=True,
            children=[
                FigmaNode(
                    id="1:2",
                    name="Frame 1",
                    type="FRAME",
                    visible=True,
                    children=[
                        FigmaNode(
                            id="1:3", name="Button", type="COMPONENT", visible=True, children=[]
                        ),
                    ],
                ),
            ],
        ),
    ]


@pytest.fixture
def sample_design_result(sample_nested_nodes):
    """Create a sample FigmaDesignResult for testing."""
    return FigmaDesignResult(
        file_key="abc123XYZ789012345678",
        file_name="Test Design",
        last_modified=datetime(2026, 1, 24, 12, 0, 0),
        version="123456789",
        thumbnail_url="https://figma.com/thumbnail.png",
        nodes=sample_nested_nodes,
        total_nodes=3,
        renderable_nodes=2,
        renderable_node_ids=["1:2", "1:3"],
        images=[],
        images_fetched_count=0,
        fetch_duration_seconds=0.5,
    )


@pytest.fixture
def sample_figma_image():
    """Create a sample FigmaImage for testing."""
    return FigmaImage(
        node_id="1:2",
        node_name="Frame 1",
        figma_export_url="https://figma.com/export/123",
        base64_data_uri="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        content_type="image/png",
        format="png",
        scale=2.0,
        size_bytes=1024,
    )


# =============================================================================
# Pure Function Tests
# =============================================================================


class TestPureFunctions:
    """Tests for pure helper functions."""

    def test_flatten_nodes_single(self, sample_figma_node):
        """Test flattening a single node with children."""
        result = _flatten_nodes([sample_figma_node])
        assert len(result) == 3
        assert result[0].id == "1:2"
        assert result[1].id == "1:3"
        assert result[2].id == "1:4"

    def test_flatten_nodes_nested(self, sample_nested_nodes):
        """Test flattening deeply nested nodes."""
        result = _flatten_nodes(sample_nested_nodes)
        assert len(result) == 3
        ids = [n.id for n in result]
        assert "0:1" in ids
        assert "1:2" in ids
        assert "1:3" in ids

    def test_flatten_nodes_empty(self):
        """Test flattening empty list."""
        result = _flatten_nodes([])
        assert result == []

    def test_node_to_summary_renderable(self, sample_figma_node):
        """Test converting a renderable node to summary."""
        renderable_ids = {"1:2", "1:3"}
        result = _node_to_summary(sample_figma_node, renderable_ids)
        assert result.id == "1:2"
        assert result.name == "Frame 1"
        assert result.type == "FRAME"
        assert result.visible is True
        assert result.is_renderable is True

    def test_node_to_summary_not_renderable(self, sample_figma_node):
        """Test converting a non-renderable node to summary."""
        renderable_ids = {"other-id"}
        result = _node_to_summary(sample_figma_node, renderable_ids)
        assert result.is_renderable is False

    def test_transform_nodes_to_summaries(self, sample_nested_nodes):
        """Test transforming nested nodes to flat summaries."""
        renderable_ids = ["1:2", "1:3"]
        result = _transform_nodes_to_summaries(sample_nested_nodes, renderable_ids)
        assert len(result) == 3
        # Verify renderable flags
        renderable_summaries = [s for s in result if s.is_renderable]
        assert len(renderable_summaries) == 2

    def test_transform_nodes_performance_uses_set(self, sample_nested_nodes):
        """Test that transform uses set for O(1) lookups."""
        # Create large list to test performance characteristics
        renderable_ids = [f"node-{i}" for i in range(1000)]
        # This should complete quickly due to O(1) lookups
        result = _transform_nodes_to_summaries(sample_nested_nodes, renderable_ids)
        assert len(result) == 3

    def test_build_error_result(self):
        """Test building error result from exception."""
        error = ValueError("Test error message")
        result = _build_error_result(error)
        assert result.success is False
        assert "Test error message" in result.error_message
        assert result.file_key == ""

    def test_image_to_result(self, sample_figma_image):
        """Test converting FigmaImage to result."""
        result = _image_to_result(sample_figma_image)
        assert result.node_id == "1:2"
        assert result.node_name == "Frame 1"
        assert result.success is True
        assert result.base64_data_uri is not None
        assert result.size_bytes == 1024

    def test_build_not_found_result(self):
        """Test building not found result."""
        result = _build_not_found_result("missing-node")
        assert result.node_id == "missing-node"
        assert result.success is False
        assert "not be renderable" in result.error_message


# =============================================================================
# fetch_figma_design_metadata_tool Tests
# =============================================================================


class TestFetchFigmaDesignMetadataTool:
    """Tests for fetch_figma_design_metadata_tool."""

    @pytest.mark.asyncio
    async def test_fetch_metadata_with_url(self, sample_design_result):
        """Happy path: Fetch metadata from valid Figma URL."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            # Arrange
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(return_value=sample_design_result)
            mock_service_class.return_value = mock_service

            # Act
            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="https://figma.com/file/abc123/Design",
            )

            # Assert
            assert result.success is True
            assert result.file_key == "abc123XYZ789012345678"
            assert result.file_name == "Test Design"
            assert len(result.nodes) == 3
            assert len(result.renderable_node_ids) == 2
            mock_service.fetch_design_complete.assert_called_once_with(
                url_or_key="https://figma.com/file/abc123/Design",
                node_ids=None,
                lazy_mode=True,
                skip_cache=False,
            )

    @pytest.mark.asyncio
    async def test_fetch_metadata_with_file_key(self, sample_design_result):
        """Happy path: Fetch metadata using raw file key."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(return_value=sample_design_result)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="abc123XYZ789012345678",
            )

            assert result.success is True
            assert result.file_key == "abc123XYZ789012345678"

    @pytest.mark.asyncio
    async def test_fetch_metadata_with_node_ids(self, sample_design_result):
        """Happy path: Fetch specific nodes only."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(return_value=sample_design_result)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="abc123",
                node_ids=["1:2", "1:3"],
            )

            assert result.success is True
            mock_service.fetch_design_complete.assert_called_once_with(
                url_or_key="abc123",
                node_ids=["1:2", "1:3"],
                lazy_mode=True,
                skip_cache=False,
            )

    @pytest.mark.asyncio
    async def test_fetch_metadata_skip_cache(self, sample_design_result):
        """Happy path: skip_cache=True forces API call."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(return_value=sample_design_result)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="abc123",
                skip_cache=True,
            )

            assert result.success is True
            mock_service.fetch_design_complete.assert_called_once_with(
                url_or_key="abc123",
                node_ids=None,
                lazy_mode=True,
                skip_cache=True,
            )

    @pytest.mark.asyncio
    async def test_fetch_metadata_invalid_url(self):
        """Negative path: Invalid URL returns error result (no crash)."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(
                side_effect=ValueError("Invalid Figma URL format")
            )
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="invalid-url",
            )

            # Should return error result, not raise exception
            assert result.success is False
            assert "Invalid Figma URL format" in result.error_message

    @pytest.mark.asyncio
    async def test_fetch_metadata_api_error(self):
        """Negative path: API error returns error result."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(
                side_effect=Exception("API request failed: 500")
            )
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="abc123",
            )

            assert result.success is False
            assert "API request failed" in result.error_message

    @pytest.mark.asyncio
    async def test_fetch_metadata_empty_file(self):
        """Edge case: File with no renderable nodes."""
        empty_result = FigmaDesignResult(
            file_key="empty123",
            file_name="Empty Design",
            last_modified=datetime.now(),
            version="1",
            nodes=[],
            total_nodes=0,
            renderable_nodes=0,
            renderable_node_ids=[],
        )

        with patch(
            "qm_app.services.figma_service.tools.fetch_design_metadata_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_design_complete = AsyncMock(return_value=empty_result)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_design_metadata_tool,
                url_or_key="empty123",
            )

            assert result.success is True
            assert result.total_nodes == 0
            assert len(result.renderable_node_ids) == 0


# =============================================================================
# fetch_figma_node_image_tool Tests
# =============================================================================


class TestFetchFigmaNodeImageTool:
    """Tests for fetch_figma_node_image_tool."""

    @pytest.mark.asyncio
    async def test_fetch_image_success(self, sample_figma_image):
        """Happy path: Fetch image for valid renderable node."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(return_value=sample_figma_image)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_image_tool,
                file_key="abc123",
                node_id="1:2",
                version="123",
            )

            assert result.success is True
            assert result.node_id == "1:2"
            assert result.node_name == "Frame 1"
            assert result.base64_data_uri is not None
            assert result.size_bytes == 1024

    @pytest.mark.asyncio
    async def test_fetch_image_base64_format(self, sample_figma_image):
        """Happy path: Verify base64 data URI format."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(return_value=sample_figma_image)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_image_tool,
                file_key="abc123",
                node_id="1:2",
                version="123",
            )

            assert result.base64_data_uri.startswith("data:image/png;base64,")

    @pytest.mark.asyncio
    async def test_fetch_image_invalid_node_id(self):
        """Negative path: Non-existent node returns error."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(return_value=None)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_image_tool,
                file_key="abc123",
                node_id="invalid",
                version="123",
            )

            assert result.success is False
            assert "invalid" in result.node_id
            assert "not be renderable" in result.error_message

    @pytest.mark.asyncio
    async def test_fetch_image_api_error(self):
        """Negative path: API error returns error result."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(
                side_effect=Exception("Network timeout")
            )
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_image_tool,
                file_key="abc123",
                node_id="1:2",
                version="123",
            )

            assert result.success is False
            assert "Network timeout" in result.error_message


# =============================================================================
# fetch_figma_node_images_tool (Batch) Tests
# =============================================================================


class TestFetchFigmaNodeImagesTool:
    """Tests for fetch_figma_node_images_tool (batch)."""

    @pytest.mark.asyncio
    async def test_batch_fetch_multiple_images(self, sample_figma_image):
        """Happy path: Fetch 5 images concurrently."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            # Return different images for each node
            mock_service.fetch_single_node_image = AsyncMock(
                side_effect=[
                    sample_figma_image.model_copy(update={"node_id": f"1:{i}"})
                    for i in range(5)
                ]
            )
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:0", "1:1", "1:2", "1:3", "1:4"],
                version="123",
            )

            assert result.success is True
            assert result.total_requested == 5
            assert result.total_successful == 5
            assert result.total_failed == 0
            assert len(result.results) == 5
            assert result.partial_failure is False

    @pytest.mark.asyncio
    async def test_batch_all_success(self, sample_figma_image):
        """Happy path: All images succeed, success=True."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(return_value=sample_figma_image)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1", "1:2"],
                version="123",
            )

            assert result.success is True
            assert result.partial_failure is False
            assert result.error_message is None

    @pytest.mark.asyncio
    async def test_batch_partial_success(self, sample_figma_image):
        """Happy path: Some images fail, partial_failure=True."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            # First succeeds, second fails, third succeeds
            mock_service.fetch_single_node_image = AsyncMock(
                side_effect=[sample_figma_image, None, sample_figma_image]
            )
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1", "1:2", "1:3"],
                version="123",
            )

            assert result.success is True  # At least one succeeded
            assert result.partial_failure is True  # Some failed
            assert result.total_successful == 2
            assert result.total_failed == 1

    @pytest.mark.asyncio
    async def test_batch_aggregate_size(self, sample_figma_image):
        """Happy path: total_size_bytes correctly calculated."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            # Each image is 1024 bytes
            mock_service.fetch_single_node_image = AsyncMock(return_value=sample_figma_image)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1", "1:2", "1:3"],
                version="123",
            )

            assert result.total_size_bytes == 3 * 1024

    @pytest.mark.asyncio
    async def test_batch_all_failures(self):
        """Negative path: All images fail, success=False."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(return_value=None)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1", "1:2"],
                version="123",
            )

            assert result.success is False
            assert result.total_failed == 2
            assert result.total_successful == 0
            assert result.error_message == "All image fetches failed"

    @pytest.mark.asyncio
    async def test_batch_service_exception(self):
        """Negative path: Service exception returns batch error."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            # Service instantiation fails
            mock_service_class.side_effect = Exception("Service initialization failed")

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1", "1:2"],
                version="123",
            )

            assert result.success is False
            assert "Batch image fetch failed" in result.error_message

    @pytest.mark.asyncio
    async def test_batch_empty_list(self):
        """Edge case: Empty node_ids returns empty results."""
        result = await invoke_tool(
            fetch_figma_node_images_tool,
            file_key="abc123",
            node_ids=[],
            version="123",
        )

        assert result.success is True
        assert result.total_requested == 0
        assert len(result.results) == 0

    @pytest.mark.asyncio
    async def test_batch_single_node(self, sample_figma_image):
        """Edge case: Single node works (fallback for single)."""
        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()
            mock_service.fetch_single_node_image = AsyncMock(return_value=sample_figma_image)
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1"],
                version="123",
            )

            assert result.success is True
            assert result.total_requested == 1
            assert result.total_successful == 1

    @pytest.mark.asyncio
    async def test_batch_concurrent_execution(self, sample_figma_image):
        """Performance: Verify concurrent (not sequential) fetch."""
        import asyncio

        with patch(
            "qm_app.services.figma_service.tools.fetch_node_image_tool.FigmaService"
        ) as mock_service_class:
            mock_service = MagicMock()

            # Track call times to verify concurrency
            call_times = []

            async def track_call(*args, **kwargs):
                call_times.append(asyncio.get_event_loop().time())
                await asyncio.sleep(0.01)  # Small delay
                return sample_figma_image

            mock_service.fetch_single_node_image = track_call
            mock_service_class.return_value = mock_service

            result = await invoke_tool(
                fetch_figma_node_images_tool,
                file_key="abc123",
                node_ids=["1:1", "1:2", "1:3", "1:4", "1:5"],
                version="123",
            )

            assert result.success is True
            assert result.total_requested == 5

            # If concurrent, all calls should happen within a very short window
            # If sequential, each call would add 0.01s delay
            if len(call_times) >= 2:
                time_spread = max(call_times) - min(call_times)
                # Concurrent: all calls start almost simultaneously
                # Sequential: would be at least 0.04s apart
                assert time_spread < 0.02, "Calls should be concurrent, not sequential"


# =============================================================================
# Model Tests
# =============================================================================


class TestFigmaToolModels:
    """Tests for Pydantic models."""

    def test_node_summary_serialization(self):
        """NodeSummary serializes to JSON correctly."""
        summary = FigmaNodeSummary(
            id="1:2",
            name="Frame",
            type="FRAME",
            visible=True,
            is_renderable=True,
        )
        json_str = summary.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["id"] == "1:2"
        assert parsed["is_renderable"] is True

    def test_metadata_result_serialization(self):
        """Result serializes to JSON correctly."""
        result = FigmaDesignMetadataResult(
            file_key="abc123",
            file_name="Test",
            version="1",
            last_modified="2026-01-24T00:00:00",
            success=True,
        )
        json_str = result.model_dump_json()
        assert "abc123" in json_str
        assert "success" in json_str
        parsed = json.loads(json_str)
        assert parsed["success"] is True

    def test_image_result_serialization(self):
        """Image result serializes to JSON correctly."""
        result = FigmaNodeImageResult(
            node_id="1:2",
            node_name="Frame",
            base64_data_uri="data:image/png;base64,abc",
            success=True,
        )
        json_str = result.model_dump_json()
        assert "1:2" in json_str
        parsed = json.loads(json_str)
        assert parsed["node_id"] == "1:2"

    def test_batch_result_serialization(self):
        """Batch result serializes to JSON correctly."""
        result = FigmaBatchImageResult(
            file_key="abc123",
            version="1",
            results=[
                FigmaNodeImageResult(node_id="1:1", success=True),
                FigmaNodeImageResult(node_id="1:2", success=False, error_message="Failed"),
            ],
            total_requested=2,
            total_successful=1,
            total_failed=1,
            success=True,
            partial_failure=True,
        )
        json_str = result.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["partial_failure"] is True
        assert len(parsed["results"]) == 2

    def test_result_with_empty_fields(self):
        """Empty fields handled correctly."""
        result = FigmaDesignMetadataResult(
            file_key="",
            file_name="",
            version="",
            last_modified="",
            success=False,
            error_message="Test error",
        )
        assert result.nodes == []
        assert result.renderable_node_ids == []
        json_str = result.model_dump_json()
        assert "Test error" in json_str

    def test_image_summary_serialization(self):
        """ImageSummary serializes to JSON correctly."""
        summary = FigmaImageSummary(
            node_id="1:2",
            node_name="Frame",
            base64_data_uri="data:image/png;base64,abc",
            content_type="image/png",
            size_bytes=1024,
        )
        json_str = summary.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["size_bytes"] == 1024


# =============================================================================
# Build Result Function Tests
# =============================================================================


class TestBuildResultFunctions:
    """Tests for result builder functions."""

    def test_build_metadata_result(self, sample_design_result):
        """Test building metadata result from design result."""
        result = _build_metadata_result(sample_design_result)

        assert result.success is True
        assert result.file_key == "abc123XYZ789012345678"
        assert result.file_name == "Test Design"
        assert len(result.nodes) == 3
        assert result.total_nodes == 3
        assert result.renderable_nodes == 2
        assert "2026-01-24" in result.last_modified

    def test_build_batch_result_all_success(self, sample_figma_image):
        """Test building batch result with all successes."""
        results = [
            _image_to_result(sample_figma_image.model_copy(update={"node_id": f"1:{i}"}))
            for i in range(3)
        ]
        batch = _build_batch_result("abc123", "1", results)

        assert batch.success is True
        assert batch.partial_failure is False
        assert batch.total_requested == 3
        assert batch.total_successful == 3
        assert batch.total_failed == 0

    def test_build_batch_result_partial_failure(self, sample_figma_image):
        """Test building batch result with partial failures."""
        results = [
            _image_to_result(sample_figma_image),
            _build_not_found_result("1:2"),
        ]
        batch = _build_batch_result("abc123", "1", results)

        assert batch.success is True
        assert batch.partial_failure is True
        assert batch.total_successful == 1
        assert batch.total_failed == 1

    def test_build_batch_result_all_failures(self):
        """Test building batch result with all failures."""
        results = [
            _build_not_found_result("1:1"),
            _build_not_found_result("1:2"),
        ]
        batch = _build_batch_result("abc123", "1", results)

        assert batch.success is False
        assert batch.partial_failure is False
        assert batch.error_message == "All image fetches failed"
