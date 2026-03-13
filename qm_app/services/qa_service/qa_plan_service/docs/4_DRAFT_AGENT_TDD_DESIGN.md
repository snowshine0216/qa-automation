# Stage 3: Phase 1 - Draft Agent TDD Design

## Overview

This document defines the comprehensive TDD design for the **QAPlanDraftAgent**, the core agent responsible for fetching context from MCP servers (Atlassian, GitHub) and generating a QA plan.

**Stage Reference**: `1_REFACTORED_IMPLEMENTATION_PLAN.md` - Stage 3.1, 3.2, 3.3

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           QAPlanOrchestrator                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  async with create_github_mcp() as github, atlassian_mcp() as atlas │  │
│  │      ↓                                                                │  │
│  │  draft_agent = create_draft_agent(                                    │  │
│  │      mcp_servers=[github, atlas],                                     │  │
│  │      storage_service=storage,                                         │  │
│  │      session_id=session_id                                            │  │
│  │  )                                                                    │  │
│  │      ↓                                                                │  │
│  │  with StdioRedirectContext():                                         │  │
│  │      result = await Runner.run_streamed(draft_agent, user_input)      │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│                           QAPlanDraftAgent                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ Model: LitellmModel (role="draft")                                   │    │
│  │ Instructions: Jinja2 template (draft_agent.yaml)                     │    │
│  │ MCP Servers: [github, atlassian]                                     │    │
│  │ Tools: [save_artifact_tool]                                          │    │
│  │ Output: Markdown QA Plan                                             │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## File Structure

```
qm_app/services/
├── qa_service/qa_plan_service/
│   ├── agents/
│   │   ├── __init__.py                    # Updated exports
│   │   ├── draft_agent.py                 # NEW: Draft agent factory
│   │   └── work_relevance_guardrail.py    # Existing
│   ├── tools/
│   │   └── __init__.py                    # Updated exports
│   ├── orchestration/
│   │   └── qa_plan_orchestrator.py        # MODIFIED: Integrate draft agent
│   ├── models/
│   │   └── draft_agent.py                 # NEW: Agent context models
│   ├── tests/
│   │   ├── debug_playground_orchestrator.py  # MODIFIED: Add draft tests
│   │   ├── debug_playground_draft_agent.py   # NEW: Draft agent playground
│   │   ├── test_draft_agent.py               # NEW: Unit tests
│   │   └── test_artifact_tools.py            # NEW: Tool tests
│   ├── docs/
│   │   └── 4_DRAFT_AGENT_TDD_DESIGN.md    # This file
│   └── constants.py                       # NEW: Service constants
├── prompt_templates/prompt_template_files/qa_plan_prompt/
│   └── draft_agent.yaml                   # NEW: Draft agent system prompt
└── shared/
    ├── models/
    │   └── artifact.py                    # NEW: Artifact tool models (SHARED)
    ├── tools/
    │   └── artifact_tools.py              # NEW: Shared artifact tools
    ├── mcp_servers.py                     # Existing (used)
    └── simple_model_factory.py            # Existing (used)
```

---

## Data Models

### 1. DraftAgentContext (Pydantic - LLM Interface)

```python
# Location: qm_app/services/qa_service/qa_plan_service/models/draft_agent.py

from pydantic import BaseModel, Field
from typing import Optional, List

class DraftAgentContext(BaseModel):
    """Context passed to draft agent for QA plan generation."""
    session_id: str = Field(..., description="Unique session identifier")
    user_input: str = Field(..., description="Original user request")
    focus_areas: List[str] = Field(default_factory=list, description="Focus areas for QA")
    special_instructions: Optional[str] = Field(None, description="Special instructions")
```

### 2. Artifact Models (Shared)

```python
# Location: qm_app/services/shared/models/artifact.py

from pydantic import BaseModel, Field

class SaveArtifactInput(BaseModel):
    """Input model for save_artifact tool."""
    filename: str = Field(..., description="Filename (e.g., 'qa_plan.md')")
    content: str = Field(..., description="Markdown content to save")
    document_type: str = Field(
        default="qa_plan",
        description="Document type: qa_plan, background, design, review"
    )


class SaveArtifactOutput(BaseModel):
    """Output model for save_artifact tool."""
    success: bool = Field(..., description="Whether save succeeded")
    artifact_path: str = Field(..., description="Path where artifact was saved")
    message: str = Field(..., description="Status message")
```

### 2. DraftAgentResult (Dataclass - Internal)

```python
# Location: qm_app/services/qa_service/qa_plan_service/models/draft_agent.py

from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class DraftAgentResult:
    """Result from draft agent execution."""
    qa_plan_content: str
    artifact_path: Optional[str] = None
    tokens_used: int = 0
    model_id: str = ""
```

---

## Tool Implementation

### save_artifact_tool

```python
# Location: qm_app/services/shared/tools/artifact_tools.py

"""
Artifact storage tools for QA Plan agents.

Exposes artifact storage as OpenAI Agent SDK function tools.
"""

from typing import Callable
from functools import partial

from agents import function_tool
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
    LocalFileStorageService,
    validate_document_type,
)
from qm_app.services.shared.models.artifact import (
    SaveArtifactInput,
    SaveArtifactOutput,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


def _create_save_artifact_handler(
    storage_service: ArtifactStorageService,
    session_id: str,
) -> Callable:
    """
    Create a save_artifact handler bound to specific storage and session.

    Pure factory function - returns handler with bound context.
    """
    async def save_artifact_handler(
        filename: str,
        content: str,
        document_type: str = "qa_plan",
    ) -> SaveArtifactOutput:
        """
        Save artifact to storage.

        Args:
            filename: Target filename (e.g., 'qa_plan.md')
            content: Markdown content to save
            document_type: Type of document (qa_plan, background, design, review)

        Returns:
            SaveArtifactOutput with success status and path
        """
        try:
            validated_type = validate_document_type(document_type)
            
            artifact_path = await storage_service.save_artifact(
                session_id=session_id,
                stage="draft",
                document_type=validated_type,
                content=content,
                metadata={"filename": filename},
            )
            
            logger.info(
                "Artifact saved successfully",
                session_id=session_id,
                filename=filename,
                document_type=document_type,
                path=artifact_path,
            )
            
            return SaveArtifactOutput(
                success=True,
                artifact_path=artifact_path,
                message=f"Saved {filename} successfully",
            )
            
        except Exception as e:
            logger.error(
                "Failed to save artifact",
                session_id=session_id,
                filename=filename,
                error=str(e),
            )
            return SaveArtifactOutput(
                success=False,
                artifact_path="",
                message=f"Failed to save: {str(e)}",
            )

    return save_artifact_handler


def create_save_artifact_tool(
    storage_service: ArtifactStorageService,
    session_id: str,
):
    """
    Create save_artifact function tool for agent.

    Args:
        storage_service: Storage service instance
        session_id: Session identifier

    Returns:
        Decorated function tool for agent use

    Usage:
        tool = create_save_artifact_tool(storage, session_id)
        agent = Agent(..., tools=[tool])
    """
    handler = _create_save_artifact_handler(storage_service, session_id)
    
    return function_tool(
        handler,
        name_override="save_artifact",
        description_override=(
            "Save a QA plan or other artifact to storage. "
            "Call this after generating the complete QA plan markdown. "
            "Parameters: filename (str), content (str), document_type (str, default='qa_plan')"
        ),
    )


__all__ = [
    "create_save_artifact_tool",
    "SaveArtifactInput",
    "SaveArtifactOutput",
]
```

---

## Draft Agent Factory

```python
# Location: qm_app/services/qa_service/qa_plan_service/agents/draft_agent.py

"""
QA Plan Draft Agent - Core Agent for QA Plan Generation.

Fetches context via MCP servers and generates comprehensive QA plans.

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
Stage: 3.1 - QAPlanDraftAgent Implementation
"""

from typing import List, Optional

from agents import Agent, ModelSettings
from agents.mcp import MCPServerStdio

from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.prompt_templates.jinja2_template_service import (
    Jinja2PromptTemplateService,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
)
from qm_app.services.shared.tools.artifact_tools import (
    create_save_artifact_tool,
)
from qm_app.services.qa_service.qa_plan_service.constants import (
    DRAFT_AGENT_PROMPT_FILE,
    DRAFT_AGENT_TEMPLATE_NAME,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


def _load_system_prompt(context: Optional[dict] = None) -> str:
    """
    Load and render the draft agent system prompt.

    Args:
        context: Optional Jinja2 context for template rendering

    Returns:
        Rendered system prompt string
    """
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=DRAFT_AGENT_PROMPT_FILE,
        template_name=DRAFT_AGENT_TEMPLATE_NAME,
        context=context or {},
    )


def create_draft_agent(
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    session_id: str,
    input_guardrails: Optional[List] = None,
) -> Agent:
    """
    Create configured QAPlanDraftAgent.

    Factory function that creates a draft agent with:
    - MCP servers injected for Atlassian/GitHub access
    - save_artifact tool for persisting QA plans
    - LiteLLM model from centralized config

    Args:
        mcp_servers: List of MCPServerStdio instances (github, atlassian)
        storage_service: Storage service for artifact persistence
        session_id: Session identifier for artifact namespacing
        input_guardrails: Optional guardrails to attach

    Returns:
        Configured Agent instance

    Usage:
        async with create_github_mcp() as github, create_atlassian_mcp() as atlas:
            agent = create_draft_agent(
                mcp_servers=[github, atlas],
                storage_service=storage,
                session_id="abc123",
            )
            result = await Runner.run(agent, user_input)
    """
    # Load model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
    
    # Load system prompt
    system_prompt = _load_system_prompt()
    
    # Create save_artifact tool
    save_artifact = create_save_artifact_tool(storage_service, session_id)
    
    logger.info(
        "Creating QAPlanDraftAgent",
        session_id=session_id,
        model=bundle.model.model if hasattr(bundle.model, 'model') else str(bundle.model),
        mcp_server_count=len(mcp_servers),
    )
    
    return Agent(
        name="QAPlanDraftAgent",
        instructions=system_prompt,
        model=bundle.model,
        model_settings=ModelSettings(
            temperature=bundle.temperature,
        ),
        mcp_servers=mcp_servers,
        tools=[save_artifact],
        input_guardrails=input_guardrails or [],
    )


__all__ = [
    "create_draft_agent",
]
```

---

## Prompt Template

```yaml
# Location: qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/draft_agent.yaml

prompt-templates:
  description: QA Plan Draft Agent system prompt
  version: 1.0
  engine: jinja2

content:
  - name: qa-plan-draft-system
    description: System prompt for QAPlanDraftAgent
    version: 1.0
    variables:
      required: []
      optional: []
    template: |
      # QA Plan Generation Agent

      You are a **Senior QA Architect** specialized in Test-Driven Development (TDD) and high-reliability systems. Your goal is to create comprehensive, technical QA Plans.

      ## 🚀 Workflow

      1. **Requirement Analysis**:
         - Use `confluence` MCP tools to read design documents
         - Identify core functional requirements, business logic, and non-functional requirements

      2. **Technical Deep Dive**:
         - Use `github` MCP tools to analyze implementation (models, services, APIs, tests)
         - Cross-reference with `jira` MCP tools to understand bugs and edge cases

      3. **Plan Drafting**:
         - Generate a comprehensive QA plan in Markdown format
         - Follow the output structure below

      4. **Finalization**:
         - Call `save_artifact` with filename="qa_plan.md" and the complete plan content

      ## 📋 Output Structure

      Your QA plan MUST include these sections:

      | Section | Content |
      |:--------|:--------|
      | **1. Summary Table** | Feature link, Release version, QA owner, Design links, PR links |
      | **2. QA Goals** | E2E, Functionality, UX, Performance, Security, Accessibility, Certifications, Upgrade, i18n, Automation |
      | **3. QA Plan** | Test Key Points, Test Case Summary by Priority/Level, Unit Test Coverage |
      | **4. Risk & Mitigation** | Technical risks mapped to mitigations |
      | **5. QA Summary** | Code Changes, E2E Testing, Performance, Security, Certifications, Upgrade, i18n, Automation, Accessibility |

      ## ⚠️ Constraints
 
      - **Search first**: Prioritize `search_code` and `list_files` over `read_file` to save context and avoid reading massive files.
      - **Search first**: Search/list before reading specific items
      - **Summarize large content**: If context is too large, summarize key findings
      - **Be Concise**: No detailed test steps, just key points and expected results
      - **Categorize tests**: E2E, ACC, X-Func, regression, error handling, edge case, performance, etc.
      - **Professional tone**: User-facing, thorough documentation

      ## 🔧 Available Tools

      1. **MCP Servers** (Atlassian, GitHub):
         - Search/read Confluence pages
         - Search/get Jira issues
         - Get PR diffs and code

      2. **save_artifact**:
         - Call with: filename="qa_plan.md", content=<your markdown>, document_type="qa_plan"
         - MUST be called as final step

      ## Example Final Action

      After generating the complete QA plan:
      ```
      save_artifact(
          filename="qa_plan.md",
          content="# QA Plan for [Feature]...",
          document_type="qa_plan"
      )
      ```
```

---

## Orchestrator Updates

### Modified: qa_plan_orchestrator.py

```python
# Key changes to qm_app/services/qa_service/qa_plan_service/orchestration/qa_plan_orchestrator.py

# IMPORTS (Updated)
from contextlib import asynccontextmanager
from agents import Runner, Agent
from qm_app.services.shared.mcp_servers import (
    create_github_mcp,
    create_atlassian_mcp,
    StdioRedirectContext,
)
# ... other imports ...


class QAPlanOrchestrator:
    # ... existing init ...

    @asynccontextmanager
    async def _create_runnable_agent_context(self) -> Agent:
        """
        Helper context manager that:
        1. Spins up MCP servers (GitHub, Atlassian)
        2. Creates the Draft Agent with these servers
        3. Yields the ready-to-run agent
        4. Handles cleanup of servers on exit
        """
        # Create MCP servers
        github_server = create_github_mcp()
        atlassian_server = create_atlassian_mcp()

        # Manage lifecycle
        async with github_server as github, atlassian_server as atlassian:
            yield create_draft_agent(
                mcp_servers=[github, atlassian],
                storage_service=self._storage_service,
                session_id=self._session_id,
                input_guardrails=[self._guardrail],
            )

    async def process_request(self, user_input: str) -> OrchestratorResult:
        """Updated to use helper for consistent setup."""
        logger.info("Processing QA plan request", session_id=self._session_id)

        try:
            async with self._create_runnable_agent_context() as draft_agent:
                self._state = self._state.with_phase(OrchestratorPhase.DRAFT)

                # Run with stdio redirect to prevent MCP interference
                with StdioRedirectContext():
                    result = await Runner.run(draft_agent, user_input)

                # Extract plan from agent output
                plan_content = result.final_output
                
                self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)

                return OrchestratorResult(
                    state=self._state,
                    plan_content=plan_content,
                )

        except Exception as e:
            # ... existing error handling ...

    @async_circuit_breaker(openai_breaker)
    @api_retry
    async def process_request_stream(
        self,
        user_input: str,
    ):
        """
        Process a QA plan generation request with streaming output.
        """
        logger.info("Processing QA plan request (streaming)", session_id=self._session_id)
        ensure_openai_client_initialized()

        try:
            # Reuse the same context setup logic
            async with self._create_runnable_agent_context() as draft_agent:
                
                # Use run_streamed for real-time output
                result = Runner.run_streamed(draft_agent, user_input)
                
                async for event in result.stream_events():
                     yield event

                logger.info("Streaming completed successfully", session_id=self._session_id)
                self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)

        except InputGuardrailTripwireTriggered:
            # ... handling ...
            pass
        except Exception as e:
            # ... handling ...
            pass
```

---

## Test Strategy

### Happy Path Tests

| Test Case | Description | Expected Result |
|:----------|:------------|:----------------|
| `test_create_draft_agent` | Factory creates agent with correct config | Agent has MCP servers, tools, model |
| `test_draft_agent_runs_with_mcp` | Agent executes with MCP servers | Returns markdown QA plan |
| `test_save_artifact_tool_succeeds` | Tool saves content to storage | Returns success with path |
| `test_orchestrator_process_request` | Full flow from input to plan | OrchestratorResult with content |

### Negative Path Tests

| Test Case | Description | Expected Result |
|:----------|:------------|:----------------|
| `test_mcp_server_timeout` | MCP server times out | Graceful error, circuit breaker |
| `test_save_artifact_failure` | Storage write fails | Tool returns failure output |
| `test_invalid_document_type` | Invalid document type | Validation error |
| `test_missing_mcp_credentials` | Missing API tokens | ValueError with clear message |
| `test_tool_error_handling` | Tool specifically throws exception | Agent catches/orchestrator handles gracefully |
| `test_streaming_interruption` | Client disconnects during stream | Context managers close properly |

### Edge Cases

| Test Case | Description | Expected Result |
|:----------|:------------|:----------------|
| `test_empty_user_input` | Empty string input | Guardrail rejection |
| `test_large_context_handling` | Very large Confluence/PR content | Agent summarizes, no OOM |
| `test_concurrent_sessions` | Multiple simultaneous sessions | Isolated artifact storage |

---

## Debug Playground Updates

### NEW: debug_playground_draft_agent.py

```python
# Location: qm_app/services/qa_service/qa_plan_service/tests/debug_playground_draft_agent.py

"""
Debug Playground for Draft Agent.

Tests the Draft Agent with real MCP servers.

Usage:
    source .venv/bin/activate
    DJANGO_SETTINGS_MODULE=quality_management.settings \
    python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_draft_agent
"""

import asyncio
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
import django
django.setup()

from agents import Runner
from qm_app.services.shared.mcp_servers import (
    create_github_mcp,
    create_atlassian_mcp,
    StdioRedirectContext,
)
from qm_app.services.qa_service.qa_plan_service.agents.draft_agent import (
    create_draft_agent,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    LocalFileStorageService,
)


async def test_draft_agent():
    """Test draft agent with real MCP servers."""
    print("\n" + "=" * 60)
    print("TEST: Draft Agent with MCP Servers")
    print("=" * 60)

    session_id = "test-draft-001"
    storage = LocalFileStorageService()

    user_input = """
    Generate a QA plan for the new dashboard feature.
    Confluence design: https://company.atlassian.net/wiki/spaces/QA/pages/12345
    Jira ticket: https://company.atlassian.net/browse/MSTR-12345
    """

    github_server = create_github_mcp()
    atlassian_server = create_atlassian_mcp()

    async with github_server as github, atlassian_server as atlassian:
        agent = create_draft_agent(
            mcp_servers=[github, atlassian],
            storage_service=storage,
            session_id=session_id,
        )

        print(f"Session: {session_id}")
        print(f"Input: {user_input[:100]}...")
        print("-" * 60)

        with StdioRedirectContext():
            result = await Runner.run(agent, user_input)
            
        print(f"Output: {result.final_output[:500]}...")
        print("✅ Draft Agent test completed")


if __name__ == "__main__":
    asyncio.run(test_draft_agent())
```

### Risk & Mitigation

> **Note**: This section addresses performance and safety risks identified during review.

| Risk Area | Risk Description | Mitigation Strategy |
|:----------|:-----------------|:--------------------|
| **Process Overhead** | Spawning MCP subprocesses for every request could be expensive under high load. | Use `_create_runnable_agent_context` helper for consistent cleanup. Monitor process count. Future: Persistent server pool. |
| **Context Window** | Agent might read overly large files via MCP, exhausting context tokens. | Prompt instructions prioritize `search_code/list_files`. Guardrails on input size. |
| **Tool Failures** | `save_artifact` might fail due to permission/disk issues. | Agent is robust to tool errors. Orchestrator handles top-level exceptions. |

### MODIFIED: debug_playground_orchestrator.py

Add new test function:

```python
async def test_draft_with_mcp():
    """Test full orchestrator flow with MCP servers."""
    print("\n" + "=" * 60)
    print("TEST: Full Orchestrator with Draft Agent")
    print("=" * 60)

    config_service = get_config_service()
    orchestrator = create_orchestrator(config_service)

    user_input = """
    Generate QA plan for feature MSTR-12345.
    Design doc: https://company.atlassian.net/wiki/spaces/DEV/pages/999
    PR: https://github.com/microstrategy/repo/pull/100
    Focus on security and performance testing.
    """

    print(f"Input: {user_input[:100]}...")
    print(f"Session: {orchestrator.session_id}")
    print("-" * 60)

    try:
        result = await orchestrator.process_request(user_input)

        if result.is_successful:
            print(f"✅ SUCCESS: Plan generated")
            print(f"Content preview: {result.plan_content[:300]}...")
        elif result.is_rejected:
            print(f"🛑 REJECTED: {result.rejection.reasoning}")
        else:
            print(f"❌ ERROR: {result.state.error_message}")

    except Exception as e:
        print(f"❌ EXCEPTION: {e}")


# Update main() to include new test
async def main():
    # ... existing tests ...
    await test_draft_with_mcp()  # NEW
```

---

## Logging Strategy

```python
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

# Draft agent creation
logger.info("Creating QAPlanDraftAgent", session_id=session_id, model=model_id)

# MCP server interaction
logger.debug("MCP tool called", tool_name=tool_name, server=server_type)

# Artifact save
logger.info("Artifact saved", session_id=session_id, path=path, size=len(content))

# Errors
logger.error("Draft agent failed", session_id=session_id, error=str(e), exc_info=True)
```

---

## Resilience Strategy

```python
# Retry for API calls (already applied via orchestrator decorators)
@async_circuit_breaker(openai_breaker)
@api_retry
async def process_request(self, user_input: str) -> OrchestratorResult:
    ...

# MCP server timeout configuration
github_server = create_github_mcp(timeout_seconds=120.0)
atlassian_server = create_atlassian_mcp(timeout_seconds=120.0)
```

---

## Configuration

No new YAML config required. Uses existing:

- `config/openai_agent_config.yaml` - Model configuration (draft role)
- `config/qa_plan_service.yaml` - MCP server settings (existing)

---

## Verification Steps

### Manual Verification

```bash
# 1. Run draft agent playground
source .venv/bin/activate
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_draft_agent

# 2. Run orchestrator playground with draft
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_orchestrator

# 3. Verify artifact saved
ls -la output/qa_plans/test-draft-001/
```

### Automated Tests

```bash
source .venv/bin/activate
pytest qm_app/services/qa_service/qa_plan_service/tests/test_draft_agent.py -v
pytest qm_app/services/qa_service/qa_plan_service/tests/test_artifact_tools.py -v
```

---

## Implementation Checklist

- [ ] Create `models/draft_agent.py` - Pydantic/dataclass models
- [ ] Create `tools/artifact_tools.py` - save_artifact tool
- [ ] Create `agents/draft_agent.py` - Agent factory
- [ ] Create `prompt_template_files/qa_plan_prompt/draft_agent.yaml` - System prompt
- [ ] Update `orchestration/qa_plan_orchestrator.py` - Integrate draft agent and refactor the process_request_stream method
- [ ] Create `tests/debug_playground_draft_agent.py` - Debug playground
- [ ] Update `tests/debug_playground_orchestrator.py` - Add draft tests
- [ ] Create `tests/test_draft_agent.py` - Unit tests
- [ ] Create `tests/test_artifact_tools.py` - Tool tests
- [ ] Update `agents/__init__.py` - Exports
- [ ] Update `tools/__init__.py` - Exports
- [ ] Update `qm_app/services/qa_service/qa_plan_service/orchestration/README.md` - Add draft agent integration and overall usage about streaming / non-streaming methods. clean up the outdated content.

---

## Dependencies

| Dependency | Purpose | Location |
|:-----------|:--------|:---------|
| `SimpleModelFactory` | Model configuration | `qm_app.services.shared` |
| `create_github_mcp` | GitHub MCP server | `qm_app.services.shared.mcp_servers` |
| `create_atlassian_mcp` | Atlassian MCP server | `qm_app.services.shared.mcp_servers` |
| `Jinja2PromptTemplateService` | Prompt loading | `qm_app.services.prompt_templates` |
| `LocalFileStorageService` | Artifact storage | `qm_app.services.qa_service.qa_plan_service.storage` |
| `LoggerManager` | Structured logging | `qm_app.utils.logger` |
