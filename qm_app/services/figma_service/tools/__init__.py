"""
Figma Service Tools - Tool wrappers for OpenAI Agent SDK.

These functions are designed to be converted to tools using:
- @function_tool decorator (OpenAI Agents SDK)
- or manual tool definition

Each tool has:
- Clear docstring describing purpose and parameters
- Simple parameter interface (JSON-serializable)
- Returns Pydantic model (auto-serializable)

Available Tools:
- fetch_figma_design_metadata_tool: Get design structure and node info
- fetch_figma_node_image_tool: Fetch a single node's image
- fetch_figma_node_images_tool: Fetch multiple images (recommended for batches)

Usage with OpenAI Agent SDK:
    from agents import Agent
    from qm_app.services.figma_service.tools import (
        fetch_figma_design_metadata_tool,
        fetch_figma_node_image_tool,
        fetch_figma_node_images_tool,
    )

    # Ensure OpenAI client is initialized
    from qm_app.services.shared.openai_client_setup import (
        ensure_openai_client_initialized,
    )
    ensure_openai_client_initialized()

    # Create agent with tools
    agent = Agent(
        name="Design Analyzer",
        instructions="Analyze Figma designs",
        tools=[
            fetch_figma_design_metadata_tool,
            fetch_figma_node_image_tool,
            fetch_figma_node_images_tool,  # Recommended for batch operations
        ],
    )
"""

from qm_app.services.figma_service.tools.fetch_design_metadata_tool import (
    fetch_figma_design_metadata_tool,
)
from qm_app.services.figma_service.tools.fetch_node_image_tool import (
    fetch_figma_node_image_tool,
    fetch_figma_node_images_tool,
)
from qm_app.services.figma_service.tools.models import (
    FigmaDesignMetadataResult,
    FigmaNodeSummary,
    FigmaImageSummary,
    FigmaNodeImageResult,
    FigmaBatchImageResult,
)

__all__ = [
    # Tools
    "fetch_figma_design_metadata_tool",
    "fetch_figma_node_image_tool",
    "fetch_figma_node_images_tool",
    # Models
    "FigmaDesignMetadataResult",
    "FigmaNodeSummary",
    "FigmaImageSummary",
    "FigmaNodeImageResult",
    "FigmaBatchImageResult",
]
