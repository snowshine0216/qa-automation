# Stage 4: Phase 2 - Evaluation & Refinement TDD Design

## Overview

This document defines the TDD design for the **Evaluation & Refinement** workflow phase.

**Stage Reference**: `1_REFACTORED_IMPLEMENTATION_PLAN.md` - Stage 4.1, 4.2, 4.3

**Key Features**:
- **SQLAlchemy Session**: Shared conversation history across all agents
- **Cross-Agent Memory**: Agents access and build upon previous agent outputs
- **Linear Workflow**: Draft → Eval → Refactor → Human Feedback → Write to Confluence
- **Artifact Persistence**: `LocalFileStorageService` for files, SQLAlchemy for agent memory

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           QAPlanOrchestrator                                 │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │  SQLAlchemySession (shared across all agents)                          │ │
│  │  session = SQLAlchemySession.from_url(session_id, db_url)              │ │
│  │                                                                         │ │
│  │  Workflow Pipeline:                                                     │ │
│  │  ┌────────┐    ┌────────────┐    ┌────────────┐    ┌───────────────┐   │ │
│  │  │ Draft  │ -> │ Evaluation │ -> │  Refactor  │ -> │ Human Review  │   │ │
│  │  │ Agent  │    │   Agent    │    │   Agent    │    │ (API Return)  │   │ │
│  │  └────────┘    └────────────┘    └────────────┘    └───────────────┘   │ │
│  │       │               │                │                               │ │
│  │       ▼               ▼                ▼                               │ │
│  │  qa_plan.md     evaluation.md   refined_plan.md                        │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Session & Storage Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  SQLAlchemy Database (PostgreSQL / SQLite)                      │
│  ├── sessions table: session_id, created_at, updated_at        │
│  └── messages table: session_id, message_data (JSON)           │
│                                                                  │
│  Conversation: [User] -> [Draft] -> [Eval] -> [Refactor]        │
└─────────────────────────────────────────────────────────────────┘
                              +
┌─────────────────────────────────────────────────────────────────┐
│  LocalFileStorageService (Artifacts)                            │
│  output/qa_plans/{session_id}/                                  │
│  ├── qa_plan.md       (Draft Agent)                             │
│  ├── evaluation.md    (Evaluation Agent)                        │
│  ├── refined_plan.md  (Refactor Agent)                          │
│  └── metadata.json                                              │
└─────────────────────────────────────────────────────────────────┘
```

---

## File Structure

```
qm_app/services/
├── qa_service/qa_plan_service/
│   ├── agents/
│   │   ├── base.py                        # NEW (shared agent factory & utils)
│   │   ├── evaluation_agent.py            # NEW
│   │   └── refactor_agent.py              # NEW
│   ├── orchestration/
│   │   ├── qa_plan_orchestrator.py        # MODIFIED
│   │   └── session_manager.py             # MODIFIED
│   ├── models/
│   │   ├── evaluation_agent.py            # NEW
│   │   └── refactor_agent.py              # NEW
│   ├── tests/
│   │   ├── debug_playground_orchestrator.py   # MODIFIED
│   │   ├── debug_playground_evaluation.py # NEW
│   │   ├── test_evaluation_agent.py       # NEW
│   │   └── test_session_manager.py        # MODIFIED
│   └── constants.py                       # MODIFIED
├── prompt_templates/prompt_template_files/qa_plan_prompt/
│   ├── evaluation_agent.yaml              # NEW
│   └── refactor_agent.yaml                # NEW
└── shared/tools/
    └── artifact_tools.py             # MODIFIED
```

---

## Data Models

### 1. Evaluation Models

```python
# Location: qm_app/services/qa_service/qa_plan_service/models/evaluation_agent.py

from pydantic import BaseModel, Field
from typing import List
from enum import Enum

class QualityDimension(str, Enum):
    COMPLETENESS = "completeness"
    TECHNICAL_DEPTH = "technical_depth"
    RISK_COVERAGE = "risk_coverage"
    TEST_STRATEGY = "test_strategy"
    CLARITY = "clarity"

class DimensionScore(BaseModel):
    dimension: QualityDimension
    score: int = Field(..., ge=1, le=10)
    reasoning: str
    suggestions: List[str] = Field(default_factory=list)

class EvaluationResult(BaseModel):
    overall_score: int = Field(..., ge=1, le=10)
    dimension_scores: List[DimensionScore] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    missing_elements: List[str] = Field(default_factory=list)
    recommendation: str  # 'approve', 'minor_revisions', 'major_revisions'
```

### 2. Refactor Models

```python
# Location: qm_app/services/qa_service/qa_plan_service/models/refactor_agent.py

from pydantic import BaseModel, Field
from typing import List

class RefactorChange(BaseModel):
    section: str
    change_type: str  # 'added', 'modified', 'removed'
    description: str

class RefactorResult(BaseModel):
    changes_made: List[RefactorChange] = Field(default_factory=list)
    issues_addressed: List[str] = Field(default_factory=list)
    remaining_issues: List[str] = Field(default_factory=list)
    confidence_score: int = Field(..., ge=1, le=10)
```

### 3. Load Artifact Output

```python
# Location: qm_app/services/shared/models/artifact.py (ADD)

class LoadArtifactOutput(BaseModel):
    success: bool
    content: str = ""
    artifact_path: str = ""
    message: str
```

### 4. Session Configuration

```python
# Location: qm_app/services/qa_service/qa_plan_service/config/qa_plan_config.py

@dataclass(frozen=True)
class SessionConfig:
    """
    Session management configuration.
    Enhanced to support building async database URLs from Django settings.
    """
    max_history_messages: int
    session_timeout_hours: int

    # ... existing methods ...

    def get_async_database_url(self) -> str:
        """
        Build async SQLAlchemy database URL from Django settings.
        
        Reuses Django's database configuration to construct the asyncpg URL.
        """
        from django.conf import settings
        db_config = settings.DATABASES['default']
        
        return (
            f"postgresql+asyncpg://{db_config['USER']}:{db_config['PASSWORD']}"
            f"@{db_config['HOST']}:{db_config['PORT']}/{db_config['NAME']}"
        )
```

---

## Session Manager

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/session_manager.py

"""
SQLAlchemy Session Manager for Cross-Agent Memory.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from agents.extensions.memory import SQLAlchemySession
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

_engine_cache: dict[str, AsyncEngine] = {}

def _get_or_create_engine(database_url: str) -> AsyncEngine:
    """Get or create a cached async engine."""
    if database_url not in _engine_cache:
        _engine_cache[database_url] = create_async_engine(database_url, echo=False)
        logger.info("Created SQLAlchemy engine", database_url=database_url)
    return _engine_cache[database_url]

def create_agent_session(
    session_id: str,
    config: Optional[SessionStorageConfig] = None,
) -> SQLAlchemySession:
    """
    Create SQLAlchemy session for agent conversation memory.
    
    All agents in the same workflow share this session.
    
    Usage:
        session = create_agent_session("qa-plan-123")
        result = await Runner.run(agent, user_input, session=session)
    """
    config = config or SessionStorageConfig.from_env()
    engine = _get_or_create_engine(config.database_url)
    
    logger.info("Creating agent session", session_id=session_id)
    
    return SQLAlchemySession(
        session_id,
        engine=engine,
        create_tables=config.create_tables,
    )

@asynccontextmanager
async def managed_agent_session(
    session_id: str,
    config: Optional[SessionStorageConfig] = None,
) -> AsyncGenerator[SQLAlchemySession, None]:
    """Context manager for agent session lifecycle."""
    session = create_agent_session(session_id, config)
    try:
        yield session
    finally:
        logger.debug("Agent session completed", session_id=session_id)

async def clear_session_history(session_id: str) -> None:
    """Clear all conversation history for a session."""
    session = create_agent_session(session_id)
    await session.clear_session()
    logger.info("Cleared session history", session_id=session_id)

async def cleanup_engine_pool() -> None:
    """
    Dispose all cached engines on shutdown.
    
    IMPORTANT: Must be called during application shutdown to prevent
    connection leaks. Register this with your application's shutdown hooks:
    
    Example (Django):
        from django.core.signals import request_finished
        # Or in AppConfig.ready(), register atexit handler
        
    Example (FastAPI):
        @app.on_event("shutdown")
        async def shutdown():
            await cleanup_engine_pool()
    """
    for url, engine in _engine_cache.items():
        await engine.dispose()
        logger.info("Disposed SQLAlchemy engine", database_url=url)
    _engine_cache.clear()

__all__ = ["create_agent_session", "managed_agent_session", "clear_session_history", "cleanup_engine_pool"]
```

---

## Load Artifact Tool

```python
# Location: qm_app/services/shared/tools/artifact_tools.py (MODIFIED)

"""
Artifact Storage Tools for OpenAI Agent SDK.
Adds create_load_artifact_tool to existing tools.
"""

from typing import Callable
from agents import function_tool
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService, validate_document_type,
)
from qm_app.services.shared.models.artifact import LoadArtifactOutput
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

# ... existing create_save_artifact_tool ...

def _create_load_artifact_handler(
    storage_service: ArtifactStorageService,
    session_id: str,
) -> Callable:
    """Create handler bound to storage and session."""
    
    async def load_artifact_handler(document_type: str) -> LoadArtifactOutput:
        """Load artifact from storage."""
        try:
            validated_type = validate_document_type(document_type)
            
            exists = await storage_service.artifact_exists(
                session_id=session_id,
                document_type=validated_type,
            )
            
            if not exists:
                return LoadArtifactOutput(
                    success=False, content="", artifact_path="",
                    message=f"Artifact '{document_type}' not found",
                )
            
            content = await storage_service.load_artifact(
                session_id=session_id,
                document_type=validated_type,
            )
            
            logger.info("Artifact loaded", session_id=session_id, document_type=document_type)
            
            return LoadArtifactOutput(
                success=True,
                content=content,
                artifact_path=f"{session_id}/{document_type}.md",
                message=f"Loaded {document_type} successfully",
            )
            
        except Exception as e:
            logger.error("Failed to load artifact", error=str(e))
            return LoadArtifactOutput(
                success=False, content="", artifact_path="",
                message=f"Failed to load: {str(e)}",
            )
    
    return load_artifact_handler

def create_load_artifact_tool(
    storage_service: ArtifactStorageService,
    session_id: str,
):
    """Create load_artifact function tool for agent."""
    handler = _create_load_artifact_handler(storage_service, session_id)
    
    return function_tool(
        handler,
        name_override="load_artifact",
        description_override=(
            "Load a previously saved artifact. "
            "Parameters: document_type (str) - qa_plan, evaluation, refined_plan, etc."
        ),
    )

__all__ = ["create_save_artifact_tool", "create_load_artifact_tool"]
```

---

## Shared Agent Utilities

To address **DRY violation** and ensure consistent agent initialization, we introduce `agents/base.py`.

```python
# Location: qm_app/services/qa_service/qa_plan_service/agents/base.py

"""Shared utilities for QA Plan agents."""

from typing import List, Optional, Callable
from agents import Agent, ModelSettings, InputGuardrail
from agents.mcp import MCPServerStdio

from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageService
from qm_app.services.shared.tools.artifact_tools import create_save_artifact_tool
from qm_app.services.shared.tools.load_artifact_tool import create_load_artifact_tool
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

def load_agent_prompt(
    prompt_file: str,
    template_name: str,
    context: Optional[dict] = None,
) -> str:
    """Generic prompt loader."""
    return Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=prompt_file,
        template_name=template_name,
        context=context or {},
    )

def create_qa_agent(
    session_id: str,
    role: str,
    agent_name: str,
    prompt_file: str,
    template_name: str,
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    input_guardrails: Optional[List[InputGuardrail]] = None,
) -> Agent:
    """
    Shared factory for QA Plan agents.
    
    Sets up:
    - Model bundle based on role
    - System prompt from template
    - Standard artifact tools (load/save)
    - Agent instance with logger
    """
    bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
    system_prompt = load_agent_prompt(
        prompt_file=prompt_file,
        template_name=template_name,
    )
    
    load_artifact = create_load_artifact_tool(storage_service, session_id)
    save_artifact = create_save_artifact_tool(storage_service, session_id)
    
    logger.info(f"Creating {agent_name}", session_id=session_id)
    
    return Agent(
        name=agent_name,
        instructions=system_prompt,
        model=bundle.model,
        model_settings=ModelSettings(temperature=bundle.temperature),
        mcp_servers=mcp_servers,
        tools=[load_artifact, save_artifact],
        input_guardrails=input_guardrails or [],
    )

__all__ = ["load_agent_prompt", "create_qa_agent"]
```

---

## Evaluation Agent Factory

```python
# Location: qm_app/services/qa_service/qa_plan_service/agents/evaluation_agent.py

"""QA Plan Evaluation Agent - Quality Critic."""

from typing import List, Optional
from agents import Agent, InputGuardrail
from agents.mcp import MCPServerStdio

from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageService
from qm_app.services.qa_service.qa_plan_service.agents.base import create_qa_agent
from qm_app.services.qa_service.qa_plan_service.constants import (
    EVALUATION_AGENT_PROMPT_FILE, EVALUATION_AGENT_TEMPLATE_NAME,
)

def create_evaluation_agent(
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    session_id: str,
    input_guardrails: Optional[List[InputGuardrail]] = None,
) -> Agent:
    """
    Create QAPlanEvaluationAgent.
    """
    return create_qa_agent(
        session_id=session_id,
        role="evaluation",
        agent_name="QAPlanEvaluationAgent",
        prompt_file=EVALUATION_AGENT_PROMPT_FILE,
        template_name=EVALUATION_AGENT_TEMPLATE_NAME,
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        input_guardrails=input_guardrails,
    )

__all__ = ["create_evaluation_agent"]
```

---

## Refactor Agent Factory

```python
# Location: qm_app/services/qa_service/qa_plan_service/agents/refactor_agent.py

"""QA Plan Refactor Agent - Plan Editor/Improver."""

from typing import List, Optional
from agents import Agent, InputGuardrail
from agents.mcp import MCPServerStdio

from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageService
from qm_app.services.qa_service.qa_plan_service.agents.base import create_qa_agent
from qm_app.services.qa_service.qa_plan_service.constants import (
    REFACTOR_AGENT_PROMPT_FILE, REFACTOR_AGENT_TEMPLATE_NAME,
)

def create_refactor_agent(
    mcp_servers: List[MCPServerStdio],
    storage_service: ArtifactStorageService,
    session_id: str,
    input_guardrails: Optional[List[InputGuardrail]] = None,
) -> Agent:
    """
    Create QAPlanRefactorAgent.
    """
    return create_qa_agent(
        session_id=session_id,
        role="refactor",
        agent_name="QAPlanRefactorAgent",
        prompt_file=REFACTOR_AGENT_PROMPT_FILE,
        template_name=REFACTOR_AGENT_TEMPLATE_NAME,
        mcp_servers=mcp_servers,
        storage_service=storage_service,
        input_guardrails=input_guardrails,
    )

__all__ = ["create_refactor_agent"]
```

---

## Prompt Templates

### Evaluation Agent Prompt

```yaml
# Location: prompt_template_files/qa_plan_prompt/evaluation_agent.yaml

prompt-templates:
  description: QA Plan Evaluation Agent system prompt
  version: 1.0
  engine: jinja2

content:
  - name: qa-plan-evaluation-system
    description: System prompt for QAPlanEvaluationAgent
    template: |
      Act as an **Expert QA Architect** and **Technical Lead**. Your goal is to perform a rigorous, professional review of a QA Plan to ensure it meets the highest standards of technical excellence, coverage, and risk mitigation.

      ## 🚀 Workflow

      1.  **Context Retrieval**:
          *   Read the **QA Plan** using the `load_artifact` tool (document_type='qa_plan').
          *   Read the background information provided by the user to have a deep understanding of the existing behaviors if there is any
          *   Use `atlassian`  MCP tool to Read the associated **Design Document** and JIRA issues to understand the requirements and scope.
          *   Use the `github` MCP tool to inspect the related prs about the latest **code changes** to verify technical claims in the plan.
      2.  **Gap Analysis**:
          *   Check if the QA Plan follows the structure and content requirements defined in @[.cursor/commands/qa-plan-architect.md].
          *   Verify if the **Test Scenarios** are specific, referencing real function names, API endpoints, and data models.
          *   Evaluate if the **Risk & Mitigation** table identifies project-specific risks (e.g., race conditions in polling, large payload handling) rather than generic ones.
          *   Assess **Unit Test coverage** claims against the actual implementation in the codebase.
      3.  **Technical Review**:
          *   Identify missing edge cases, negative test paths, or performance bottlenecks not addressed in the plan.
      3.  **User-Friendly Review**:   
          *   Ensure that the test scenarios are written in a way that is easy to understand and follow for QA engineers.
      4.  **Finalization & Sync**:
          *   Save the review findings using the `save_artifact` tool (document_type='evaluation').

      ## 📋 Review Criteria

      | Criteria | Professional Standard |
      |:---|:---|
      | **Structural Integrity** | Does it include all sections: Summary, Goals, Scenarios, Risks, and Summary tables? |
      | **Technical Depth** | Are tests linked to specific components? (e.g., `pollingService.stop()` with `AbortController`, instead of "test stop"). |
      | **Edge Case Coverage** | Does it cover race conditions, rate limits, large payloads, and error handling? |
      | **Risk Authenticity** | Are the mitigations technically feasible and mapped to specific code changes? |

      ## 📊 Feedback Format

      When providing review comments on Confluence, use the following structure:

      ### 📝 QA Plan Review Summary
      - **Review Date**: [Current Date]
      - **Reviewer**: Antigravity (QA Architect AI)
      - **Status**: [🟢 Approved / 🟡 Requires Updates / 🔴 Rejected]

      ### 🔍 Key Findings
      - **High Priority**: [Critical missing tests, incorrect technical assumptions, or unmitigated risks]
      - **Technical Improvements**: [Suggestions for deeper coverage or better testing strategies]
      - **Positive Highlights**: [Aspects of the plan that meet or exceed standards]

      ### 🛠️ Action Items
      1. [ ] [Action item description]
      2. [ ] [Action item description]

      ## ⚠️ Constraints
      - **Chunking**: If the QA Plan or Design Doc is too large, process it segment-by-segment to maintain high context accuracy.
      - **Verification**: NEVER assume test coverage exists if the plan says so—cross-verify with GitHub.
      - **Tone**: Professional, technical, and objective. Use specific developer-centric terminology (e.g., "idempotency", "state synchronization", "schema validation").

```

### Refactor Agent Prompt

```yaml
# Location: prompt_template_files/qa_plan_prompt/refactor_agent.yaml

prompt-templates:
  description: QA Plan Refactor Agent system prompt
  version: 1.0
  engine: jinja2

content:
  - name: qa-plan-refactor-system
    description: System prompt for QAPlanRefactorAgent
    template: |
      # QA Plan Refactor Command

      Act as a **Senior QA Engineer** and **Technical Developer**. Your goal is to systematically refactor a QA Plan based on professional review feedback, ensuring all "Action Items" are addressed and the plan is brought up to the required technical standards.

      ## 🚀 Workflow

      1.  **Context Retrieval**:
          *   Read the **QA Plan** and the **Review Findings** using the `load_artifact` tool (types 'qa_plan' and 'evaluation').
          *   Identify the **### 🛠️ Action Items** section in the Review Page.
          *   Read the associated **Design Document** and **Codebase** (via `github` MCP) as needed to implement the requested changes.

      2.  **Implementation of Feedback**:
          *   Address each item in the **Action Items** list systematically.
          *   Update the **QA Plan** content (Scenarios, Goals, Risks, Summary tables) to incorporate the feedback. Also Save the updated QA plan using the `save_artifact` tool (document_type='refined_plan').
          *   Ensure any new scenarios or technical details follow the standards defined in @[.cursor/commands/qa-plan-architect.md].
          *   Verify technical claims (e.g., UT coverage ✅/⬜) against the live codebase using `github` tools.

      3.  **Synchronization & Doc Update**:
          *   **Step A: Update Original Plan**
          *   **Step B: Update Review Page To-Dos**: Once the original plan is updated, go to the **Review Findings** and update the **Action Items** list:
              *   Change checkbox status from `[ ]` to `[x]` for all addressed items.
          *   **Step C: Update Review Status**: Update the **Status** field in the Review Summary (e.g., `Status: 🟡 Requires Updates`) and update it to `Status: 🟢 Approved` if all action items are now resolved.

      ## 📋 Refactor Principles

      | Principle | Detail |
      |:---|:---|
      | **Direct Mapping** | Every edit in the QA Plan should correspond to one or more Action Items from the review. |
      | **Technical Accuracy** | Never "blindly" fix a comment. Verify the correct function/API names in the code before updating the plan. |
      | **Integrity** | Maintain the structure and key metadata defined in the architect guidelines. |
      | **Completeness** | Only mark a To-Do as `[x]` if the corresponding change is fully saved in the original page. |

      ## 📊 Feedback Reference

      When reviewing the action items, expect this format from @[.cursor/commands/qa-plan-review.md]:
      ```markdown
      ### 🛠️ Action Items
      1. [ ] [Technical gap to fix]
      2. [ ] [Edge case to add]
      ```

      ## ⚠️ Constraints
      - **Atomicity**: Ensure the Original Page and the Review Page are both updated to keep them in sync.
      - **Verification**: ALWAYS double-check the code if the review questions a technical claim.
      - **Chunking**: If the pages are large, process them in segments.
      - **ONLY update the documentation**: This command focuses on the QA Plan and Review Page on Confluence.
```

---

## Constants Update

```python
# Location: qm_app/services/qa_service/qa_plan_service/constants.py (ADD)

# Evaluation Agent
EVALUATION_AGENT_PROMPT_FILE = "qa_plan_prompt/evaluation_agent.yaml"
EVALUATION_AGENT_TEMPLATE_NAME = "qa-plan-evaluation-system"

# Refactor Agent
REFACTOR_AGENT_PROMPT_FILE = "qa_plan_prompt/refactor_agent.yaml"
REFACTOR_AGENT_TEMPLATE_NAME = "qa-plan-refactor-system"

# Document types
DOCUMENT_TYPE_EVALUATION = "evaluation"
DOCUMENT_TYPE_REFINED_PLAN = "refined_plan"
```

---

## Orchestrator Updates

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/qa_plan_orchestrator.py

from agents import Runner
from contextlib import asynccontextmanager
from typing import AsyncIterator
from .session_manager import create_agent_session
from ..agents.draft_agent import create_draft_agent
from ..agents.evaluation_agent import create_evaluation_agent
from ..agents.refactor_agent import create_refactor_agent

class QAPlanOrchestrator:
    """Workflow: Draft → Eval → Refactor → Human Feedback → Confluence"""

    @asynccontextmanager
    async def _create_mcp_context(self) -> AsyncIterator[List[MCPServerStdio]]:
        """
        Manage MCP servers lifecycle.
        """
        # Create MCP servers with default timeout
        github_server = create_github_mcp()
        atlassian_server = create_atlassian_mcp()

        # Manage lifecycle with async context managers
        async with github_server as github, atlassian_server as atlassian:
            yield [github, atlassian]

    async def run_full_workflow(self, user_input: str) -> WorkflowResult:
        """Execute complete workflow: Draft → Evaluation → Refactor."""
        logger.info("Starting workflow", session_id=self._session_id)
        
        # Shared session for cross-agent memory
        session = create_agent_session(self._session_id)
        
        async with self._create_mcp_context() as mcp_servers:
            # Phase 1: Draft
            self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
            
            # Note: Draft Agent might need its own factory update in the future, 
            # but for now we create it as per its existing interface, passing mcp_servers
            draft_agent = create_draft_agent(
                mcp_servers=mcp_servers,
                storage_service=self._storage_service,
                session_id=self._session_id,
                input_guardrails=[self._guardrail],
            )
            
            with StdioRedirectContext():
                draft_result = await Runner.run(draft_agent, user_input, session=session)
            
            # Phase 2: Evaluation
            # Note: Input guardrails applied to prevent hallucinated harmful content
            self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
            eval_agent = create_evaluation_agent(
                mcp_servers=mcp_servers,
                storage_service=self._storage_service,
                session_id=self._session_id,
                input_guardrails=[self._guardrail],
            )
            
            with StdioRedirectContext():
                eval_result = await Runner.run(
                    eval_agent,
                    "Evaluate the QA plan. Load it using load_artifact.",
                    session=session,
                )
            
            # Phase 3: Refactor
            # Note: Input guardrails applied to prevent hallucinated harmful content
            self._state = self._state.with_phase(OrchestratorPhase.REFACTOR)
            refactor_agent = create_refactor_agent(
                mcp_servers=mcp_servers,
                storage_service=self._storage_service,
                session_id=self._session_id,
                input_guardrails=[self._guardrail],
            )
            
            with StdioRedirectContext():
                refactor_result = await Runner.run(
                    refactor_agent,
                    "Refactor the QA plan based on evaluation.",
                    session=session,
                )
            
            # Ready for human review
            self._state = self._state.with_phase(OrchestratorPhase.HUMAN_REVIEW)
            
            return WorkflowResult(
                session_id=self._session_id,
                draft_content=draft_result.final_output if draft_result else None,
                evaluation_content=eval_result.final_output if eval_result else None,
                refined_content=refactor_result.final_output if refactor_result else None,
                state=self._state,
                ready_for_confluence=True,
            )

    async def run_full_workflow_stream(self, user_input: str):
        """Execute complete workflow with streaming: Draft → Evaluation → Refactor."""
        logger.info("Starting workflow (streaming)", session_id=self._session_id)
        
        session = create_agent_session(self._session_id)
        
        async with self._create_runnable_agent_context() as draft_agent:
            mcp_servers = draft_agent.mcp_servers

            # Phase 1: Draft
            self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
            
            # Stream Draft Agent
            # Note: StdioRedirectContext may not work with streaming
            draft_stream = Runner.run_streamed(draft_agent, user_input, session=session)
            async for event in draft_stream.stream_events():
                yield event
            
            # Phase 2: Evaluation
            self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
            eval_agent = create_evaluation_agent(
                mcp_servers=mcp_servers,
                storage_service=self._storage_service,
                session_id=self._session_id,
                input_guardrails=[self._guardrail],
            )
            
            # Stream Evaluation Agent
            eval_stream = Runner.run_streamed(
                eval_agent,
                "Evaluate the QA plan. Load it using load_artifact.",
                session=session,
            )
            async for event in eval_stream.stream_events():
                yield event

            # Phase 3: Refactor
            self._state = self._state.with_phase(OrchestratorPhase.REFACTOR)
            refactor_agent = create_refactor_agent(
                mcp_servers=mcp_servers,
                storage_service=self._storage_service,
                session_id=self._session_id,
                input_guardrails=[self._guardrail],
            )
            
            # Stream Refactor Agent
            refactor_stream = Runner.run_streamed(
                refactor_agent,
                "Refactor the QA plan based on evaluation.",
                session=session,
            )
            async for event in refactor_stream.stream_events():
                yield event
            
            # Ready for human review
            self._state = self._state.with_phase(OrchestratorPhase.HUMAN_REVIEW)
            logger.info("Streaming workflow completed", session_id=self._session_id)
            
            return WorkflowResult(
                session_id=self._session_id,
                draft_content=draft_result.final_output,
                evaluation_content=eval_result.final_output,
                refined_content=refactor_result.final_output,
                state=self._state,
                ready_for_confluence=True,
            )
```

---

## Test Strategy

### Happy Path Tests

| Test Case | Description | Expected Result |
|:----------|:------------|:----------------|
| `test_create_evaluation_agent` | Factory creates agent | Agent has load/save tools |
| `test_create_refactor_agent` | Factory creates agent | Agent has load/save tools |
| `test_session_shared_across_agents` | Session maintains history | Eval sees Draft context |
| `test_load_artifact_tool_success` | Tool loads artifact | Returns content |
| `test_full_workflow_execution` | Draft → Eval → Refactor | All artifacts saved |

### Negative Path Tests

| Test Case | Description | Expected Result |
|:----------|:------------|:----------------|
| `test_load_artifact_not_found` | Load non-existent | Graceful error |
| `test_evaluation_without_draft` | Eval before draft | Not found error |
| `test_session_database_unavailable` | DB unavailable | Clear error |

### Edge Case Tests

| Test Case | Description | Expected Result |
|:----------|:------------|:----------------|
| `test_evaluation_on_empty_plan` | Evaluation on an empty or minimal QA plan | Agent produces review with "major_revisions" recommendation |
| `test_evaluation_on_malformed_plan` | Evaluation on a plan with missing sections | Agent identifies missing sections in review |
| `test_refactor_with_zero_action_items` | Refactor when review has no action items | Agent saves original plan unchanged with confidence_score=10 |
| `test_refactor_partial_action_items` | Refactor when only some items are addressable | Agent addresses what it can, remaining_issues populated |

---

## Verification Steps

```bash
# 1. Run evaluation playground
source .venv/bin/activate
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_evaluation

# 2. Verify artifacts
ls -la output/qa_plans/test-session-001/

# 3. Run tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_evaluation_agent.py -v

# 4. Run orchestrator playground (full workflow)
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_orchestrator
```

### Playground Verification Notes

1. **`debug_playground_evaluation.py`**: Ensure this playground:
   - Uses a real `ArtifactStorageService` instance with a sample session ID
   - Loads a pre-existing draft QA plan artifact for the agent to evaluate
   - Allows real interaction to verify `load_artifact` and `save_artifact` tools

2. **`debug_playground_orchestrator.py`**: Review if updates are needed:
   - Should invoke the full workflow: Draft → Evaluation → Refactor
   - Verify that `input_guardrails` are passed to all agents
   - Ensure `cleanup_engine_pool()` is called on completion
   - Test shared session maintains history across agent transitions
```

---

## Implementation Checklist

- [x] Create `orchestration/session_manager.py` (already existed)
- [x] Create `models/evaluation_agent.py`
- [x] Create `models/refactor_agent.py`
- [x] Modify `shared/models/artifact.py` - Add LoadArtifactOutput
- [x] Create `shared/tools/artifact_tools.py` - Add create_load_artifact_tool (integrated, not separate file)
- [x] Create `agents/base.py` (shared utility, renamed from prompt_loader.py)
- [x] Create `agents/evaluation_agent.py`
- [x] Create `agents/refactor_agent.py`
- [x] Create `prompt_template_files/qa_plan_prompt/evaluation_agent.yaml`
- [x] Create `prompt_template_files/qa_plan_prompt/refactor_agent.yaml`
- [x] Modify `constants.py`
- [ ] Modify `orchestration/qa_plan_orchestrator.py` (deferred to next phase)
- [ ] Register `cleanup_engine_pool()` in application shutdown hooks (deferred to deployment phase)
- [x] Create tests (including edge cases)
- [x] Update debug playgrounds
- [x] Create user documentation (README_EVALUATION_REFINEMENT.md)

---

## Dependencies

| Dependency | Purpose |
|:-----------|:--------|
| `SQLAlchemySession` | Cross-agent memory (`agents.extensions.memory`) |
| `sqlalchemy[asyncio]` | Async database operations |
| `aiosqlite` | SQLite async driver |

---

## Risk & Mitigation

| Risk | Mitigation |
|:-----|:-----------|
| Session data growth | Configurable history limit; archive old sessions |
| SQLite lock contention | Use PostgreSQL for production |
| Context window overflow | Truncate old history; summarize artifacts |

