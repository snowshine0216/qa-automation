"""
Shared Models Package

This package contains shared data models used across multiple services.

Models:
- ActivitySummaryCostMetrics: Unified LLM cost tracking for activity summary services
- MCPServerParams: Pydantic model for MCP server subprocess parameters
- MCPServerConfig: Internal dataclass for MCP server factory configuration
- MCPServerType: Enum for supported MCP server types
- SaveArtifactInput: Pydantic model for save_artifact tool input
- SaveArtifactOutput: Pydantic model for save_artifact tool output
"""

from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics
from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerConfig,
    MCPServerType,
)
from qm_app.services.shared.models.artifact import (
    SaveArtifactInput,
    SaveArtifactOutput,
)

__all__ = [
    'ActivitySummaryCostMetrics',
    'MCPServerParams',
    'MCPServerConfig',
    'MCPServerType',
    'SaveArtifactInput',
    'SaveArtifactOutput',
]
