"""
Shared Services Package

This package contains shared components used across multiple services
(e.g., GitHub and Jira activity summary services).

Components:
- ActivitySummaryCostMetrics: Unified LLM cost tracking model
- TextContentChunker: Generic token-aware content chunking
- OpenAI Client Setup: Centralized OpenAI client configuration
- Agent Model Config: Centralized agent model configuration from YAML
- SimpleModelFactory: Factory for creating LitellmModel instances
- MCP Server Factories: Pre-configured MCP server instances (GitHub, Atlassian)
- Artifact Tools: Tools for saving and managing artifacts
"""

from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics
from qm_app.services.shared.text_chunker import (
    TextContentChunker,
    ChunkingConfig,
    ContentSection,
    ChunkableContent,
    OversizedContentStrategy,
    get_text_content_chunker,
)
from qm_app.services.shared.openai_client_setup import (
    ensure_openai_client_initialized,
    reset_client_for_testing,
)
from qm_app.services.shared.models.agent_model_config import (
    AgentConfigProfile,
    AgentModelBundle,
    load_agent_config,
)
from qm_app.services.shared.simple_model_factory import (
    SimpleModelFactory,
)
from qm_app.services.shared.mcp_servers import (
    create_github_mcp,
    create_atlassian_mcp,
    get_mcp_server,
    StdioRedirectContext,
)
from qm_app.services.shared.models.mcp_server_models import (
    MCPServerParams,
    MCPServerConfig,
    MCPServerType,
)
from qm_app.services.shared.models.artifact import (
    SaveArtifactInput,
    SaveArtifactOutput,
)
from qm_app.services.shared.tools.artifact_tools import (
    create_save_artifact_tool,
)

__all__ = [
    'ActivitySummaryCostMetrics',
    'TextContentChunker',
    'ChunkingConfig',
    'ContentSection',
    'ChunkableContent',
    'OversizedContentStrategy',
    'get_text_content_chunker',
    'ensure_openai_client_initialized',
    'reset_client_for_testing',
    # Agent Model Config
    'AgentConfigProfile',
    'AgentModelBundle',
    'load_agent_config',
    'SimpleModelFactory',
    # MCP Server exports
    'create_github_mcp',
    'create_atlassian_mcp',
    'get_mcp_server',
    'StdioRedirectContext',
    'MCPServerParams',
    'MCPServerConfig',
    'MCPServerType',
    # Artifact exports
    'SaveArtifactInput',
    'SaveArtifactOutput',
    'create_save_artifact_tool',
]
