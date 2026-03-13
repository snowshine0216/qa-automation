"""
Figma Service - Response Models

Pydantic models for Figma API responses and parsed data.
These models touch the API and LLM, so we use Pydantic per code style guide.

Extended with lazy loading support for on-demand image fetching.
"""

from datetime import datetime
from typing import Optional, List, TYPE_CHECKING

from pydantic import BaseModel, Field, PrivateAttr

from qm_app.utils.logger import app_logger as logger

if TYPE_CHECKING:
    from qm_app.services.figma_service.figma_service import FigmaService


class FigmaNode(BaseModel):
    """Represents a Figma node (frame, component, etc.)."""

    id: str
    name: str
    type: str  # FRAME, COMPONENT, TEXT, GROUP, etc.
    children: list["FigmaNode"] = Field(default_factory=list)
    visible: bool = True


class FigmaImage(BaseModel):
    """Represents an exported Figma image with base64 data URI for LLM processing."""

    node_id: str
    node_name: str
    figma_export_url: str  # Original Figma export URL
    base64_data_uri: Optional[str] = None  # Base64 data URI for LLM vision models
    content_type: str = "image/png"  # MIME type
    format: str = "png"
    scale: float = 2.0
    size_bytes: int = 0  # Size of downloaded image in bytes


class FigmaDesignResult(BaseModel):
    """
    Complete result from fetching a Figma design.

    Supports lazy image loading via get_node_image() method.

    Usage:
        # Lazy mode (default)
        result = await service.fetch_design_complete(url)

        # Later, when LLM needs a specific image:
        image = await result.get_node_image("1-234")
        if image and image.base64_data_uri:
            llm_input = {"image": image.base64_data_uri}

        # Or fetch all images at once:
        all_images = await result.get_all_images()
    """

    file_key: str
    file_name: str
    last_modified: datetime
    version: str
    thumbnail_url: Optional[str] = None
    nodes: list[FigmaNode] = Field(default_factory=list)
    images: list[FigmaImage] = Field(default_factory=list)

    # Metadata
    total_nodes: int = 0
    renderable_nodes: int = 0
    fetch_duration_seconds: float = 0.0

    # Image size tracking
    total_image_size_bytes: int = 0  # Total size of all downloaded images
    max_total_image_size_reached: bool = False  # True if processing stopped due to size limit
    images_skipped_due_to_size_limit: int = 0  # Number of images not processed due to limit

    # Lazy loading support
    lazy_images_enabled: bool = False
    renderable_node_ids: list[str] = Field(default_factory=list)
    images_fetched_count: int = 0

    # Private attributes (not serialized)
    _service: Optional["FigmaService"] = PrivateAttr(default=None)
    _from_cache: bool = PrivateAttr(default=False)

    @property
    def from_cache(self) -> bool:
        """Check if this result was loaded from cache."""
        return self._from_cache

    def set_service(self, service: "FigmaService") -> None:
        """Set service reference for lazy image fetching."""
        self._service = service

    async def get_node_image(
        self,
        node_id: str,
        force_refresh: bool = False,
    ) -> Optional[FigmaImage]:
        """
        Get image for a specific node (lazy fetch if needed).

        This method implements on-demand fetching:
        1. Check if image already in self.images
        2. If not found and service available, fetch from Figma API
        3. Cache the result for subsequent calls

        Args:
            node_id: The node ID to fetch image for
            force_refresh: If True, bypass cache and re-fetch

        Returns:
            FigmaImage with base64_data_uri, or None if fetch failed

        Example:
            result = await service.fetch_design_complete(url)

            # Later, when LLM needs a specific image:
            image = await result.get_node_image("1-234")
            if image and image.base64_data_uri:
                llm_input = {"image": image.base64_data_uri}
        """
        # Check if already fetched
        if not force_refresh:
            for img in self.images:
                if img.node_id == node_id:
                    return img

        # Check if service is available for lazy fetch
        if self._service is None:
            logger.warning(f"Cannot lazy-fetch image {node_id}: no service reference")
            return None

        # Check if node is renderable
        if node_id not in self.renderable_node_ids:
            logger.warning(f"Node {node_id} is not renderable (not in renderable_node_ids)")
            return None

        # Lazy fetch the image
        logger.info(f"Lazy-fetching image for node {node_id}")
        image = await self._service.fetch_single_node_image(
            file_key=self.file_key,
            node_id=node_id,
            version=self.version,
        )

        if image:
            self.images.append(image)
            self.images_fetched_count += 1
            if image.size_bytes:
                self.total_image_size_bytes += image.size_bytes

        return image

    async def get_all_images(
        self,
        max_images: Optional[int] = None,
    ) -> List[FigmaImage]:
        """
        Get all renderable images (fetching any not yet loaded).

        Args:
            max_images: Maximum number of images to fetch (None = all)

        Returns:
            List of all FigmaImage objects with base64_data_uri
        """
        if not self.lazy_images_enabled:
            return self.images

        # Determine which nodes need fetching
        fetched_ids = {img.node_id for img in self.images}
        to_fetch = [nid for nid in self.renderable_node_ids if nid not in fetched_ids]

        if max_images:
            to_fetch = to_fetch[: max_images - len(self.images)]

        # Fetch missing images
        for node_id in to_fetch:
            await self.get_node_image(node_id)

        return self.images


class ParsedFigmaUrl(BaseModel):
    """Result of parsing a Figma URL."""

    file_key: str
    node_ids: list[str] = Field(default_factory=list)
    is_prototype: bool = False
    branch_key: Optional[str] = None
