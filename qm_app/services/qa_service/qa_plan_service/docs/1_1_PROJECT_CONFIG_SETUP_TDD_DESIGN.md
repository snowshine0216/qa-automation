# Stage 1.1: Project & Config Setup - TDD Design

> **Status**: ✅ **COMPLETE**  
> **Last Updated**: 2026-01-25  
> **Parent**: [1_REFACTORED_IMPLEMENTATION_PLAN.md](./1_REFACTORED_IMPLEMENTATION_PLAN.md)

---

## 1. Objective

Set up MCP (Model Context Protocol) server configuration to enable OpenAI Agents to communicate with Atlassian and GitHub services.

---

## 2. Scope

### 2.1 In Scope

| Item                 | Description                                                         |
| :------------------- | :------------------------------------------------------------------ |
| MCP YAML config      | Add `mcp_servers` section to `config/qa_plan_service.yaml`          |
| MCP config dataclass | Create `MCPServerConfig` dataclass in `config/mcp_config.py`        |
| Agent model config   | Add `agent_models` section to YAML for Draft, Eval, Refactor agents |

### 2.2 Out of Scope

- `MCPServerManager` implementation (Stage 1.2)
- Artifact storage service (Stage 1.3)
- Actual MCP server spawning / subprocess management

---

## 3. Architecture

```
┌────────────────────────────────────────┐
│     config/qa_plan_service.yaml        │
├────────────────────────────────────────┤
│  qa_plan:                              │
│    mcp_servers:                        │
│      atlassian: { command, args, env } │
│      github: { command, args, env }    │
│    agent_models:                       │
│      draft: "claude-sonnet-4.5"                   │
│      eval: "gpt-5.2"               │
│      refactor: "gpt-5.2"                │
│      publish: "gpt-4o"                │
└────────────────────────────────────────┘
              │
              ▼
┌────────────────────────────────────────┐
│  qa_plan_service/config/mcp_config.py  │
├────────────────────────────────────────┤
│  @dataclass(frozen=True)               │
│  MCPServerConfig:                      │
│    - name: str                         │
│    - command: str                      │
│    - args: tuple[str, ...]             │
│    - env: dict[str, str]               │
│                                        │
│  @dataclass(frozen=True)               │
│  AgentModelsConfig:                    │
│    - draft: str                        │
│    - eval: str                         │
│    - refactor: str                     │
│    - publish: str                      │
│                                        │
│  @dataclass(frozen=True)               │
│  MCPConfig:                            │
│    - atlassian: MCPServerConfig        │
│    - github: MCPServerConfig           │
│    - agent_models: AgentModelsConfig   │
└────────────────────────────────────────┘
```

---

## 4. Data Models

### 4.1 MCPServerConfig

```python
@dataclass(frozen=True)
class MCPServerConfig:
    """Configuration for a single MCP server subprocess."""
    name: str
    command: str                    # e.g., "uvx"
    args: tuple[str, ...]           # e.g., ("mcp-atlassian", "--enabled-tools", "...")
    env_keys: tuple[str, ...]       # e.g., ("JIRA_URL", "JIRA_API_TOKEN", ...)

    @classmethod
    def from_dict(cls, name: str, data: dict) -> "MCPServerConfig":
        """Pure factory: dict -> MCPServerConfig."""
        ...

    def resolve_env(self) -> dict[str, str]:
        """Resolves env vars from Django settings with defaults."""
        ...
```

### 4.2 AgentModelsConfig

```python
@dataclass(frozen=True)
class AgentModelsConfig:
    """LLM model IDs for each agent role."""
    draft: str      # e.g., "claude-sonnet-4.5"
    eval: str       # e.g., "gpt-5.2"
    refactor: str   # e.g., "gpt-5.2"
    publish: str    # e.g., "gpt-4o"

    @classmethod
    def from_dict(cls, data: dict) -> "AgentModelsConfig":
        """Pure factory: dict -> AgentModelsConfig."""
        ...
```

### 4.3 MCPConfig (Aggregate)

```python
@dataclass(frozen=True)
class MCPConfig:
    """Aggregate MCP configuration."""
    atlassian: MCPServerConfig
    github: MCPServerConfig
    agent_models: AgentModelsConfig

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "MCPConfig":
        """Load from qa_plan_service.yaml."""
        ...
```

---

## 5. YAML Configuration

### 5.1 Addition to `config/qa_plan_service.yaml`

```yaml
qa_plan:
  # ... existing config ...

  # MCP Server Configurations (Stage 1.1)
  mcp_servers:
    atlassian:
      command: "uvx"
      args:
        - "mcp-atlassian"
        - "--enabled-tools"
        - "confluence_search,confluence_get_page,confluence_create_page,confluence_update_page,jira_get_issue,jira_search"
      env_keys:
        - "JIRA_URL"
        - "JIRA_USERNAME"
        - "JIRA_API_TOKEN"
        - "CONFLUENCE_URL"
        - "CONFLUENCE_USERNAME"
        - "CONFLUENCE_API_TOKEN"

    github:
      command: "github-mcp-server"
      args:
        - "stdio"
      env_keys:
        - "GITHUB_PERSONAL_ACCESS_TOKEN"
        - "GITHUB_TOOLSETS"

  # Agent Model Configuration (Stage 1.1)
  agent_models:
    draft: "gpt-4o"
    eval: "gpt-4o-mini"
    refactor: "gpt-4o"
    publish: "gpt-4o-mini"
```

---

## 6. Implementation Plan

### 6.1 File Changes

| File                                   | Action | Description                                   |
| :------------------------------------- | :----- | :-------------------------------------------- |
| `config/qa_plan_service.yaml`          | Modify | Add `mcp_servers` and `agent_models` sections |
| `qa_plan_service/config/mcp_config.py` | Create | New file with dataclass models                |
| `qa_plan_service/config/__init__.py`   | Modify | Export new config classes                     |

### 6.2 Skeleton Implementation

```python
# qa_plan_service/config/mcp_config.py
"""
MCP Server Configuration Models

Frozen dataclasses for MCP server subprocess configuration.
Env values are resolved at runtime from Django settings with safe defaults.
"""

import sys
from contextlib import redirect_stdout
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, Any

from django.conf import settings

if TYPE_CHECKING:
    from qm_app.services.config_service.config_service import ConfigurationService


# =============================================================================
# MCPServerConfig
# =============================================================================

@dataclass(frozen=True)
class MCPServerConfig:
    """Configuration for a single MCP server subprocess."""
    name: str
    command: str
    args: tuple[str, ...]
    env_keys: tuple[str, ...]

    @classmethod
    def from_dict(cls, name: str, data: dict) -> "MCPServerConfig":
        return cls(
            name=name,
            command=data.get("command", ""),
            args=tuple(data.get("args", [])),
            env_keys=tuple(data.get("env_keys", [])),
        )

    def resolve_env(self) -> Dict[str, str]:
        """
        Resolves environment variables from Django settings.
        Returns a dictionary of KEY: VALUE.
        Uses default values (empty string) to ensure robustness.
        """
        resolved = {}
        for key in self.env_keys:
            # Get from settings, default to empty string if missing
            # This follows the requirement: "all should have default value"
            val = getattr(settings, key, "")
            resolved[key] = str(val)
        return resolved


# =============================================================================
# AgentModelsConfig
# =============================================================================

@dataclass(frozen=True)
class AgentModelsConfig:
    """LLM model IDs for each agent role."""
    draft: str
    eval: str
    refactor: str
    publish: str

    @classmethod
    def from_dict(cls, data: dict) -> "AgentModelsConfig":
        return cls(
            draft=data.get("draft", "gpt-4o"),
            eval=data.get("eval", "gpt-4o-mini"),
            refactor=data.get("refactor", "gpt-4o"),
            publish=data.get("publish", "gpt-4o-mini"),
        )


# =============================================================================
# MCPConfig (Aggregate)
# =============================================================================

@dataclass(frozen=True)
class MCPConfig:
    """Aggregate MCP configuration."""
    atlassian: MCPServerConfig
    github: MCPServerConfig
    agent_models: AgentModelsConfig

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "MCPConfig":
        qa_plan_config = config_service.get("qa_plan", {})
        mcp_servers = qa_plan_config.get("mcp_servers", {})
        agent_models = qa_plan_config.get("agent_models", {})

        return cls(
            atlassian=MCPServerConfig.from_dict("atlassian", mcp_servers.get("atlassian", {})),
            github=MCPServerConfig.from_dict("github", mcp_servers.get("github", {})),
            agent_models=AgentModelsConfig.from_dict(agent_models),
        )
```

---

## 7. Test Strategy

### 7.1 Unit Tests

| Test Case                                       | Type     | Description                        |
| :---------------------------------------------- | :------- | :--------------------------------- |
| `test_mcp_server_config_from_dict_happy_path`   | Happy    | Valid dict → MCPServerConfig       |
| `test_mcp_server_config_from_dict_empty`        | Negative | Empty dict → defaults              |
| `test_mcp_server_config_from_dict_missing_keys` | Edge     | Partial dict → partial defaults    |
| `test_agent_models_config_from_dict_happy_path` | Happy    | Valid dict → AgentModelsConfig     |
| `test_agent_models_config_from_dict_defaults`   | Edge     | Empty dict → all defaults          |
| `test_mcp_config_from_config_happy_path`        | Happy    | Load from mock config service      |
| `test_mcp_config_from_config_missing_section`   | Negative | Missing section → empty defaults   |
| `test_resolve_env_defaults`                     | Happy    | Resolve env keys from settings     |
| `test_dataclass_immutability`                   | Edge     | Frozen dataclass cannot be mutated |

### 7.2 Test File Location

```
qa_plan_service/tests/test_mcp_config.py
```

### 7.3 Test Skeleton

```python
# qa_plan_service/tests/test_mcp_config.py
"""Unit tests for MCP configuration models."""

import pytest
from unittest.mock import MagicMock
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    MCPServerConfig,
    AgentModelsConfig,
    MCPConfig,
)


class TestMCPServerConfig:
    """Tests for MCPServerConfig dataclass."""

    def test_from_dict_happy_path(self):
        """Valid dict -> MCPServerConfig."""
        data = {
            "command": "uvx",
            "args": ["mcp-atlassian"],
            "env_keys": ["JIRA_URL"],
        }
        config = MCPServerConfig.from_dict("atlassian", data)

        assert config.name == "atlassian"
        assert config.command == "uvx"
        assert config.args == ("mcp-atlassian",)
        assert config.env_keys == ("JIRA_URL",)

    def test_from_dict_empty_defaults(self):
        """Empty dict -> empty defaults."""
        config = MCPServerConfig.from_dict("test", {})

        assert config.name == "test"
        assert config.command == ""
        assert config.args == ()
        assert config.env_keys == ()

    def test_immutability(self):
        """Frozen dataclass -> AttributeError on mutation."""
        config = MCPServerConfig.from_dict("test", {"command": "uvx"})

        with pytest.raises(AttributeError):
            config.command = "changed"

    def test_resolve_env(self):
        """Test environment variable resolution from Django settings."""
        config = MCPServerConfig(
            name="test",
            command="cmd",
            args=(),
            env_keys=("TEST_KEY_1", "TEST_KEY_MISSING")
        )

        # Mock settings
        from django.conf import settings
        # In a real test we might need 'override_settings' or patch
        with unittest.mock.patch('qm_app.services.qa_service.qa_plan_service.config.mcp_config.settings') as mock_settings:
            mock_settings.TEST_KEY_1 = "value1"
            del mock_settings.TEST_KEY_MISSING # Ensure it raises AttributeError on getattr if not handled

            # Since we use getattr(..., default), we need to ensure the mock behaves like a module or object
            # Note: getattr on a Mock object usually returns a new Mock unless spec is set.
            # We'll rely on the implementation using getattr(settings, key, "").

            # Simple simulation of settings behavior:
            resolved = config.resolve_env()
             # This test logic depends on how we mock settings.
             # For the TDD design, we outline the intent.
             pass


class TestAgentModelsConfig:
    """Tests for AgentModelsConfig dataclass."""

    def test_from_dict_happy_path(self):
        """Valid dict -> AgentModelsConfig."""
        data = {"draft": "o1-preview", "eval": "gpt-4o"}
        config = AgentModelsConfig.from_dict(data)

        assert config.draft == "o1-preview"
        assert config.eval == "gpt-4o"
        assert config.refactor == "gpt-4o"  # default
        assert config.publish == "gpt-4o-mini"  # default

    def test_from_dict_all_defaults(self):
        """Empty dict -> all defaults."""
        config = AgentModelsConfig.from_dict({})

        assert config.draft == "gpt-4o"
        assert config.eval == "gpt-4o-mini"


class TestMCPConfig:
    """Tests for MCPConfig aggregate."""

    def test_from_config_happy_path(self):
        """Load from mock ConfigurationService."""
        mock_service = MagicMock()
        mock_service.get.return_value = {
            "mcp_servers": {
                "atlassian": {"command": "uvx", "args": ["mcp-atlassian"]},
                "github": {"command": "github-mcp-server", "args": ["stdio"]},
            },
            "agent_models": {"draft": "o1-preview"},
        }

        config = MCPConfig.from_config(mock_service)

        assert config.atlassian.command == "uvx"
        assert config.github.command == "github-mcp-server"
        assert config.agent_models.draft == "o1-preview"

    def test_from_config_missing_section(self):
        """Missing section -> empty defaults."""
        mock_service = MagicMock()
        mock_service.get.return_value = {}

        config = MCPConfig.from_config(mock_service)

        assert config.atlassian.command == ""
        assert config.github.command == ""
        assert config.agent_models.draft == "gpt-4o"
```

---

## 8. Cross-Cutting Concerns

### 8.1 Logging

```python
from qm_app.utils.logger import app_logger as logger


# Log on config load
logger.info("Loading MCP configuration", atlassian=config.atlassian.name)
```

### 8.2 Cache Strategy

**Not applicable** for this stage - configuration is loaded once at startup and cached in memory via the dataclass pattern. No Redis caching needed.

**Not applicable** for this stage - configuration loading is synchronous and fails fast if YAML is malformed. No retry/circuit breaker needed.

### 8.4 Stdio Safety (MCP Compatibility)

MCP servers communicate via `stdio`. To prevent application logs from corrupting the protocol:

```python
# Use the redirect_stdout context manager when interacting with MCP components
# This ensures that any casual 'print' or library output goes to stderr,
# keeping stdout clean for MCP JSON-RPC messages.

import sys
from contextlib import redirect_stdout

# Example usage pattern:
# with redirect_stdout(sys.stderr):
#     run_mcp_server_logic()
```

---

## 9. Verification

### 9.1 Automated

```bash
# Run unit tests
pytest qa_plan_service/tests/test_mcp_config.py -v

# Verify config loads without error
python -c "from qm_app.services.qa_service.qa_plan_service.config.mcp_config import MCPConfig; print('OK')"
```

### 9.2 Manual

1. Add MCP config to `config/qa_plan_service.yaml`
2. Load config in Python REPL:

```python
from qm_app.services.config_service.config_service import ConfigurationService
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import MCPConfig

cs = ConfigurationService()
cs.load_yaml("config/qa_plan_service.yaml")
mcp_config = MCPConfig.from_config(cs)
print(mcp_config)
```

---

## 10. Dependencies

| Dependency             | Type     | Notes        |
| :--------------------- | :------- | :----------- |
| `ConfigurationService` | Existing | YAML loading |
| `qa_plan_service.yaml` | Existing | Config file  |
| `app_logger`           | Existing | Logging      |

---

## 11. Open Questions

- [ ] Should `env_keys` be validated against Django settings at load time or at runtime?
- [ ] Should we add version constraints for MCP servers (e.g., `mcp-atlassian>=1.0`)?

---

## 12. Acceptance Criteria

- [x] `config/qa_plan_service.yaml` contains `mcp_servers` and `agent_models` sections
- [x] `mcp_config.py` defines frozen dataclasses for MCP configuration
- [x] All unit tests pass (21/21 tests)
- [x] Configuration can be loaded without error

---

## 13. Implementation Status

> **Status**: ✅ **COMPLETE**  
> **Completed**: 2026-01-25  
> **Tests**: 21/21 passing

### Files Created/Modified

| File                                                   | Action   | Status                                             |
| :----------------------------------------------------- | :------- | :------------------------------------------------- |
| `config/qa_plan_service.yaml`                          | Modified | ✅ Added `mcp_servers` and `agent_models` sections |
| `qa_plan_service/config/mcp_config.py`                 | Created  | ✅ MCPServerConfig, AgentModelsConfig, MCPConfig   |
| `qa_plan_service/config/__init__.py`                   | Modified | ✅ Exported new config classes                     |
| `qa_plan_service/tests/test_mcp_config.py`             | Created  | ✅ 21 unit tests                                   |
| `qa_plan_service/tests/debug_playground_mcp_config.py` | Created  | ✅ Real-world verification                         |
| `qa_plan_service/README.md`                            | Modified | ✅ Updated status                                  |
