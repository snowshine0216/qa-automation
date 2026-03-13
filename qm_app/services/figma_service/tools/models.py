"""
Figma Tools - Pydantic Output Models.

Models for tool input/output that interface with the OpenAI Agent SDK.
These models provide structured responses with error handling support.

Design Reference: docs/FIGMA_TOOLS_TDD_PLAN.md
"""

from typing import List, Optional

from pydantic import BaseModel, Field


class FigmaNodeSummary(BaseModel):
    """
    Simplified node representation for tool output.

    Excludes nested children to keep response size manageable.
    """

    id: str  # Node ID (e.g., "1-234")
    name: str  # Node name
    type: str  # FRAME, COMPONENT, GROUP, etc.
    visible: bool = True  # Whether node is visible
    is_renderable: bool = False  # Whether node can be exported as image


class FigmaImageSummary(BaseModel):
    """
    Summary of a fetched Figma image for tool output.
    """

    node_id: str
    node_name: str
    base64_data_uri: Optional[str] = None  # Base64 data URI for LLM vision
    content_type: str = "image/png"
    size_bytes: int = 0


class FigmaDesignMetadataResult(BaseModel):
    """
    Result from fetch_figma_design_metadata_tool.

    Contains design metadata and list of renderable node IDs
    for subsequent image fetching.
    """

    # Identification
    file_key: str
    file_name: str
    version: str
    last_modified: str  # ISO format datetime string
    thumbnail_url: Optional[str] = None

    # Structure
    nodes: List[FigmaNodeSummary] = Field(default_factory=list)
    total_nodes: int = 0
    renderable_nodes: int = 0
    renderable_node_ids: List[str] = Field(default_factory=list)

    # Pre-fetched images (for small files where lazy=True still eager-fetches)
    images_fetched_count: int = 0
    images: List[FigmaImageSummary] = Field(default_factory=list)

    # Execution metadata
    fetch_duration_seconds: float = 0.0
    from_cache: bool = False

    # Error handling (never crash agent loop)
    success: bool = True
    error_message: Optional[str] = None

    model_config = {"extra": "ignore"}


class FigmaNodeImageResult(BaseModel):
    """
    Result from fetch_figma_node_image_tool (single node).

    Contains the base64 data URI for a single node's image.
    """

    node_id: str
    node_name: str = ""
    base64_data_uri: Optional[str] = None  # Base64 data URI for LLM vision
    content_type: str = "image/png"
    format: str = "png"
    scale: float = 2.0
    size_bytes: int = 0

    # Error handling
    success: bool = True
    error_message: Optional[str] = None


class FigmaBatchImageResult(BaseModel):
    """
    Result from fetch_figma_node_images_tool (batch operation).

    Contains results for multiple node images in a single response.
    This resolves the N+1 API call pattern by fetching multiple images
    in one tool invocation.
    """

    file_key: str
    version: str

    # Individual results for each requested node
    results: List[FigmaNodeImageResult] = Field(default_factory=list)

    # Aggregate stats
    total_requested: int = 0
    total_successful: int = 0
    total_failed: int = 0
    total_size_bytes: int = 0

    # Overall execution
    success: bool = True  # True if at least one image succeeded
    error_message: Optional[str] = None  # Populated only for complete failures
    partial_failure: bool = False  # True if some but not all images failed
