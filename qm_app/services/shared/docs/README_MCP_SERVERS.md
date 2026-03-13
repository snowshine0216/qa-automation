# MCP Server Factories

Pre-configured MCP (Model Context Protocol) server factories for use across QAnalyst services.

## Overview

This module provides centralized MCP server configuration, reading credentials from Django settings and offering easy-to-use factory functions for creating MCP server instances.

### Supported MCP Servers

| Server | Factory Function | Description |
|--------|------------------|-------------|
| GitHub | `create_github_mcp()` | Access GitHub repositories, PRs, commits |
| Atlassian | `create_atlassian_mcp()` | Access JIRA issues and Confluence pages |

## Quick Start

### Basic Usage

```python
import asyncio
from qm_app.services.shared import (
    create_github_mcp,
    create_atlassian_mcp,
    StdioRedirectContext,
    ensure_openai_client_initialized,
    SimpleModelFactory
)
from agents import Agent, Runner

async def main():
    # using LiteLLM
    
    # Create GitHub MCP server
    github_server = create_github_mcp()

    bundle = SimpleModelFactory.create_model_bundle()
    
    async with github_server as mcp_github:
        agent = Agent(
            name="GitHub Assistant",
            instructions="Help with GitHub PR analysis.",
            mcp_servers=[mcp_github],
            model=bundle.default_model
        )
        
        # Use StdioRedirectContext to prevent stdio interference
        with StdioRedirectContext():
            result = await Runner.run(
                agent,
                "List the changes in PR https://github.com/org/repo/pull/123"
            )
            print(result.final_output)

asyncio.run(main())
```

### Multi-Server Usage

```python
async def main():
    ensure_openai_client_initialized()
    
    # Create both MCP servers
    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()
    
    async with github_server as mcp_github, atlassian_server as mcp_atlassian:
        agent = Agent(
            name="DevOps Assistant",
            instructions="Help with GitHub PRs and JIRA tickets.",
            mcp_servers=[mcp_github, mcp_atlassian],
            model="gpt-4o"
        )
        
        with StdioRedirectContext():
            result = await Runner.run(
                agent,
                "Find JIRA tickets linked to PR #123"
            )
            print(result.final_output)
```

### Using Generic Factory

```python
from qm_app.services.shared import get_mcp_server, MCPServerType

# Create server by type
github_server = get_mcp_server(MCPServerType.GITHUB)
atlassian_server = get_mcp_server(MCPServerType.ATLASSIAN, timeout_seconds=120.0)
```

## API Reference

### Factory Functions

#### `create_github_mcp(timeout_seconds: float = 60.0) -> MCPServerStdio`

Create a configured GitHub MCP server instance.

**Arguments:**
- `timeout_seconds`: Client session timeout (default: 60.0)

**Returns:** `MCPServerStdio` instance ready for async context manager use

**Raises:** `ValueError` if `GITHUB_TOKEN` is not configured

#### `create_atlassian_mcp(timeout_seconds: float = 60.0) -> MCPServerStdio`

Create a configured Atlassian MCP server instance.

**Arguments:**
- `timeout_seconds`: Client session timeout (default: 60.0)

**Returns:** `MCPServerStdio` instance ready for async context manager use

**Raises:** `ValueError` if required Atlassian credentials are not configured

#### `get_mcp_server(server_type: MCPServerType, timeout_seconds: float = 60.0) -> MCPServerStdio`

Get an MCP server instance by type.

**Arguments:**
- `server_type`: `MCPServerType.GITHUB` or `MCPServerType.ATLASSIAN`
- `timeout_seconds`: Client session timeout (default: 60.0)

**Returns:** `MCPServerStdio` instance ready for async context manager use

### Context Managers

#### `StdioRedirectContext()`

Context manager to redirect stdout to stderr during MCP server interactions.

```python
with StdioRedirectContext():
    result = await Runner.run(agent, "Query")
    print(result.final_output)  # Goes to stderr, not stdout
```

### Models

#### `MCPServerType`

Enum for supported MCP server types.

```python
class MCPServerType(str, Enum):
    GITHUB = "github"
    ATLASSIAN = "atlassian"
```

#### `MCPServerParams`

Pydantic model for MCP server subprocess parameters.

```python
class MCPServerParams(BaseModel):
    command: str
    args: List[str] = []
    env: Dict[str, str] = {}
    
    def to_mcp_params_dict(self) -> Dict: ...
```

## Configuration

### Required Environment Variables

Add these to your `.env` file:

```bash
# GitHub (required for GitHub MCP)
GITHUB_PERSONAL_ACCESS_TOKEN=ghp_your_token_here

# Atlassian (required for Atlassian MCP)
JIRA_SERVER=https://your-company.atlassian.net
JIRA_EMAIL=user@your-company.com
JIRA_API_TOKEN=your_atlassian_api_token

# Confluence (optional, defaults to JIRA values if not set)
CONFLUENCE_SERVER=https://your-company.atlassian.net/wiki
```

### Django Settings

The following settings are automatically read from Django settings (configured via `.env`):

| Setting | Description |
|---------|-------------|
| `GITHUB_TOKEN` | GitHub Personal Access Token |
| `JIRA_SERVER` | JIRA base URL |
| `JIRA_EMAIL` | JIRA user email |
| `JIRA_API_TOKEN` | JIRA API token |
| `CONFLUENCE_SERVER` | Confluence base URL |
| `CONFLUENCE_EMAIL` | Confluence user email (defaults to JIRA_EMAIL) |
| `CONFLUENCE_API_TOKEN` | Confluence API token (defaults to JIRA_API_TOKEN) |

## Testing

### Run Unit Tests

```bash
cd /path/to/qanalyst
source .venv/bin/activate
pytest qm_app/services/shared/tests/test_mcp_servers.py -v
```

### Run with Coverage

```bash
pytest qm_app/services/shared/tests/test_mcp_servers.py \
    --cov=qm_app.services.shared.mcp_servers \
    --cov-report=term-missing
```

### Real-World Verification

```bash
# Requires valid credentials in .env
python qm_app/services/shared/tests/debug_playground_mcp_factory.py
```

## Architecture

```
qm_app/services/shared/
├── __init__.py                    # Exports MCP components
├── mcp_servers.py                 # Factory functions
├── models/
│   ├── __init__.py               # Exports MCP models
│   └── mcp_server_models.py      # Pydantic/dataclass models
├── tests/
│   ├── test_mcp_servers.py       # Unit tests
│   └── debug_playground_mcp_factory.py  # Real-world tests
└── docs/
    ├── MCP_SERVER_SETUP_TDD_DESIGN.md   # Design document
    └── README_MCP_SERVERS.md            # This file
```

## Why StdioRedirectContext?

MCP servers communicate via stdio (stdin/stdout). Any print statements or logging to stdout during MCP server interactions can interfere with this communication, causing:

- Corrupted JSON messages
- Connection timeouts
- Unexpected behavior

`StdioRedirectContext` temporarily redirects stdout to stderr, preventing interference while still allowing output to be visible.

## Troubleshooting

### "GITHUB_TOKEN is not configured"

Ensure your `.env` file contains:
```bash
GITHUB_PERSONAL_ACCESS_TOKEN=ghp_your_token_here
```

### "Missing Atlassian credentials"

Ensure your `.env` file contains all required Atlassian settings:
```bash
JIRA_SERVER=https://your-company.atlassian.net
JIRA_EMAIL=user@your-company.com
JIRA_API_TOKEN=your_token
CONFLUENCE_SERVER=https://your-company.atlassian.net/wiki
```

### MCP Server Connection Timeout

Increase the timeout:
```python
github_server = create_github_mcp(timeout_seconds=120.0)
```

### "github-mcp-server not found"

Install the GitHub MCP server:
```bash
npm install -g @modelcontextprotocol/server-github
```

### "uvx not found"

Install uv (for Atlassian MCP):
```bash
pip install uv
# or
brew install uv
```

## References

- [OpenAI Agents SDK - MCP Documentation](https://github.com/openai/openai-agents-python/blob/main/docs/mcp.md)
- [GitHub MCP Server](https://github.com/github/github-mcp-server)
- [Atlassian MCP Server](https://github.com/sooperset/mcp-atlassian)
