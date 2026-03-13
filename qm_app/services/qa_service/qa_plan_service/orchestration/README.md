# Orchestration Layer for QA Plan Service

## Overview

This module provides orchestration services for the QA Plan Service:

1. **QA Plan Orchestrator** – Main pipeline controller (Guardrail → Draft → Eval → Refine → Publish)
2. **Draft Agent Integration** – MCP-powered QA plan generation with artifact storage
3. **Session Management** – SQLAlchemy-based conversation state persistence
4. **Content Gathering Orchestrator** – Parallel content fetching with chunk-aware processing
5. **Helper Functions** – Pure functions for content transformation and formatting

## Architecture

```
orchestration/
├── __init__.py                     # Export public API
├── qa_plan_orchestrator.py         # Main pipeline controller with Draft Agent
├── session_manager.py              # SessionManager service (SDK sessions)
├── conversation_state_service.py   # ConversationStateService (workflow state)
├── content_gathering_orchestrator.py  # Content gathering with scatter-gather pattern
├── factory.py                      # Factory functions with shared engine
├── types.py                        # OrchestratorPhase, OrchestratorState
├── helpers/
│   ├── __init__.py
│   └── content_gathering_helpers.py  # Pure formatting functions
├── tests/
│   ├── test_content_gathering_orchestrator.py
│   ├── test_content_gathering_pure.py
│   ├── test_content_gathering_resilience.py
│   └── debug_playground_orchestrator.py
└── db/
    ├── __init__.py
    ├── engine.py                   # Async SQLAlchemy engine creation
    └── models.py                   # ConversationStateRecord ORM model
```

---

## QA Plan Orchestrator

The `QAPlanOrchestrator` is the main entry point for QA plan generation. It manages the complete workflow:

```
Guardrail → Draft → Eval → Refine → Publish
```

### Features

- **Input Guardrails**: Filters irrelevant requests using LLM-based relevance check
- **MCP Server Integration**: Spins up GitHub and Atlassian MCP servers for context fetching
- **Draft Agent**: Generates comprehensive QA plans using MCP context
- **Artifact Storage**: Automatically saves generated plans to local storage
- **Streaming Support**: Real-time output for UI responsiveness
- **Circuit Breaker & Retry**: Resilience patterns for API calls

### Basic Usage (Non-Streaming)

```python
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.orchestration import (
    create_orchestrator,
)

# Create orchestrator
config_service = get_config_service()
orchestrator = create_orchestrator(config_service)

# Process request
result = await orchestrator.process_request(
    "Generate QA plan for MSTR-12345. "
    "Confluence: https://company.atlassian.net/wiki/spaces/QA/pages/123 "
    "PR: https://github.com/org/repo/pull/42"
)

# Check result
if result.is_successful:
    print(f"QA Plan:\n{result.plan_content}")
elif result.is_rejected:
    print(f"Rejected: {result.rejection.reasoning}")
else:
    print(f"Error: {result.state.error_message}")
```

### Streaming Usage

```python
from qm_app.services.qa_service.qa_plan_service.orchestration import (
    create_orchestrator,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    StreamEventFilter,
    StreamEventType,
)

orchestrator = create_orchestrator(config_service)

# Configure filter (optional)
# e.g., only messages and tool calls, no raw tokens
filter_config = StreamEventFilter(
    include_raw=False,
    include_messages=True,
    include_tool_calls=True,
    include_tool_outputs=True,
    include_phase_events=True,
)

# Stream events for real-time UI updates
async for event in orchestrator.process_request_stream(user_input, event_filter=filter_config):
    if event.event_type == StreamEventType.PHASE_STARTED:
        print(f"--- Phase Started: {event.phase.name} ---")
        print(f"Message: {event.data.message}")
    
    elif event.event_type == StreamEventType.MESSAGE:
        print(f"Content: {event.data.content}")
        
    elif event.event_type == StreamEventType.TOOL_CALL:
        print(f"Tool Call: {event.data.tool_name}")

# After stream completes
print(f"Final phase: {orchestrator.state.phase}")
```

### Pipeline Phases

| Phase | Description |
|:------|:------------|
| `GUARDRAIL` | Input validation and relevance check |
| `DRAFT` | QA plan generation with MCP context |
| `EVAL` | LLM evaluation of plan quality (Stage 4) |
| `REFINE` | Iterative refinement based on feedback (Stage 4) |
| `PUBLISH` | Confluence publication (Stage 5) |
| `COMPLETED` | Successful completion |
| `REJECTED` | Guardrail rejected the request |
| `ERROR` | Processing failed with error |

### Test Commands

```bash
# Activate environment
cd /path/to/qanalyst
source .venv/bin/activate

# Run guardrail and orchestrator tests
python -m pytest qm_app/services/qa_service/qa_plan_service/tests/test_orchestrator.py -v

# Run streaming handler playground
export PYTHONPATH=$PYTHONPATH:$(pwd)
python qm_app/services/qa_service/qa_plan_service/orchestration/debug_playground_streaming.py

# Run debug playground for manual verification
DJANGO_SETTINGS_MODULE=quality_management.settings \
python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_orchestrator
```

---

## Content Gathering Orchestrator

### Features

- **Scatter-Gather Pattern**: Parallel fetching from Jira, GitHub, and Confluence
- **URL Discovery**: Automatically discovers linked PRs from Jira and URLs from Confluence
- **Chunk-Aware Processing**: Handles large content by splitting into multiple files
- **Structured Data Separation**: Tables saved as JSON, images metadata extracted for multimodal LLMs
- **Resilience**: Graceful degradation on partial failures

### Usage

#### Basic Content Gathering

```python
from qm_app.services.qa_service.qa_plan_service.orchestration import (
    ContentGatheringOrchestrator,
)
from qm_app.services.qa_service.qa_plan_service.config.content_gathering_config import (
    ContentGatheringConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialURLs,
)
from qm_app.services.qa_service.qa_plan_service.storage.artifact_storage_service import (
    ArtifactStorageService,
)

# 1. Configure
config = ContentGatheringConfig(
    max_depth=2,              # How many levels to expand discovered URLs
    max_urls_per_batch=10,    # Max concurrent fetches
    max_total_urls=50,        # Total URL limit
)

# 2. Create orchestrator
storage = ArtifactStorageService()
orchestrator = ContentGatheringOrchestrator(storage, config)

# 3. Define input materials
materials = MaterialURLs(
    jira_urls=["https://company.atlassian.net/browse/ABC-123"],
    github_urls=["https://github.com/org/repo/pull/42"],
    confluence_urls=["https://company.atlassian.net/wiki/spaces/QA/pages/123"],
)

# 4. Gather all content
result = await orchestrator.gather_all_context(
    materials=materials,
    session_id="session-001",
)

# 5. Check results
if result.success:
    print(f"Manifest: {result.manifest}")
    print(f"Design artifact: {result.design_artifact_path}")
else:
    print(f"Error: {result.error_message}")
```

#### Using Helper Functions Directly

```python
from qm_app.services.qa_service.qa_plan_service.orchestration.helpers import (
    # Basic formatting (returns strings)
    format_jira_content_as_markdown,
    format_confluence_content_as_markdown,

    # Chunk-aware formatting (returns list[str] or list[ConfluenceFormattedContent])
    format_github_content_as_markdown,            # Returns list[str]
    format_confluence_content_as_structured,       # Returns list[ConfluenceFormattedContent]
    render_confluence_formatted_as_markdown,       # Renders single chunk to markdown

    # URL extraction
    extract_pr_urls_from_jira_result,
    extract_urls_from_confluence_result,
)

# GitHub chunk-aware formatting
github_result = await fetch_prs(...)  # BatchPRResult
md_chunks: list[str] = format_github_content_as_markdown(github_result, batch_number=0)

# Each chunk can be saved as a separate file
for idx, chunk in enumerate(md_chunks):
    save_file(f"batch_00_github_{idx:03d}.md", chunk)

# Confluence structured formatting
confluence_result = await fetch_confluence(...)  # ConfluenceBatchContentResult
formatted_list = format_confluence_content_as_structured(confluence_result, batch_number=0)

for formatted in formatted_list:
    # Save text content as markdown
    md = render_confluence_formatted_as_markdown(formatted)
    save_file(f"page_{formatted.page_id}.md", md)

    # Save tables as JSON
    if formatted.tables_json != "[]":
        save_file(f"page_{formatted.page_id}_tables.json", formatted.tables_json)

    # Save images metadata for multimodal processing
    if formatted.images:
        save_file(f"page_{formatted.page_id}_images.json", json.dumps(formatted.images))
```

### Data Models

#### ConfluenceFormattedContent

Used for chunk-aware Confluence content handling:

```python
@dataclass(frozen=True)
class ConfluenceFormattedContent:
    page_id: str
    page_title: str
    page_url: str
    space_key: str
    chunk_index: int | None      # None if not chunked
    total_chunks: int | None     # None if not chunked
    text_content: str            # Main text/markdown content
    tables_json: str             # JSON-serialized table data
    images: tuple[dict, ...]     # Image metadata for multimodal LLMs
    extracted_urls: tuple[str, ...]  # Discovered URLs
    success: bool
    error_message: str | None
```

### Test Commands

```bash
# Activate environment
cd /path/to/qanalyst
source .venv/bin/activate

# Run all content gathering tests
python -m pytest qm_app/services/qa_service/qa_plan_service/orchestration/tests/ -v

# Run specific test suites
python -m pytest qm_app/services/qa_service/qa_plan_service/orchestration/tests/test_content_gathering_pure.py -v
python -m pytest qm_app/services/qa_service/qa_plan_service/orchestration/tests/test_content_gathering_orchestrator.py -v
python -m pytest qm_app/services/qa_service/qa_plan_service/orchestration/tests/test_content_gathering_resilience.py -v

# Run debug playground for manual verification
python -m qm_app.services.qa_service.qa_plan_service.orchestration.debug_playground
```

---

## Session Management

### Creating a New Session

```python
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    SessionConfig,
)
from qm_app.services.qa_service.qa_plan_service.orchestration import (
    create_session_manager,
    ConversationStateService,
    get_shared_engine,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

# 1. Load configuration
config_service = get_config_service()
session_config = SessionConfig.from_config(config_service)

# 2. Create session manager
session_manager = create_session_manager(session_config)

# 3. Create SDK session
sdk_session = await session_manager.create_session("user-123")
print(f"Session ID: {sdk_session.session_id}")

# 4. Create conversation state (for workflow tracking)
engine = get_shared_engine(session_config)
async_session_maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

state_service = ConversationStateService()
async with async_session_maker() as db:
    state = await state_service.create_state(
        db=db,
        session_id=sdk_session.session_id,
        user_id="user-123",
    )
    await db.commit()
```

### Updating Workflow Phase

```python
from qm_app.services.qa_service.qa_plan_service.orchestration import (
    ConversationStateService,
)

state_service = ConversationStateService()

async with async_session_maker() as db:
    updated = await state_service.update_phase(
        db=db,
        session_id="qa-plan-abc123",
        new_phase="generating",
    )
    await db.commit()
```

### Valid Phase Transitions

```
collecting_materials → collecting_focus → generating
                   ↘                    ↙
                          ↓
                      evaluating
                    ↙          ↘
              refining ←→ awaiting_approval
                              ↓
                          publishing
                              ↓
                            done
```

| Current Phase          | Valid Next Phases                 |
| :--------------------- | :-------------------------------- |
| `collecting_materials` | `collecting_focus`, `generating`  |
| `collecting_focus`     | `generating`                      |
| `generating`           | `evaluating`                      |
| `evaluating`           | `refining`, `awaiting_approval`   |
| `awaiting_approval`    | `refining`, `publishing`, `done`  |
| `refining`             | `evaluating`, `awaiting_approval` |
| `publishing`           | `done`                            |
| `done`                 | (terminal state)                  |

### Cleanup on Shutdown

```python
from qm_app.services.qa_service.qa_plan_service.orchestration import (
    dispose_shared_engine,
)

# IMPORTANT: Call during application shutdown
await dispose_shared_engine(session_config)
```

### Session Management Tests

```bash
cd /path/to/qanalyst
source .venv/bin/activate
python -m pytest qm_app/services/qa_service/qa_plan_service/tests/test_session_management/ -v
```

---

## Database Tables

### Custom Table: `qm_app_qa_plan_conversation_states`

| Column                   | Type         | Description                        |
| :----------------------- | :----------- | :--------------------------------- |
| `id`                     | INTEGER      | Primary key                        |
| `session_id`             | VARCHAR(255) | Unique session identifier          |
| `user_id`                | VARCHAR(255) | User who owns the session          |
| `current_phase`          | VARCHAR(50)  | Current workflow phase             |
| `materials`              | JSONB        | List of material URLs              |
| `focus_areas`            | JSONB        | User-specified focus areas         |
| `auto_refinement_count`  | INTEGER      | Internal LLM evaluation loop count |
| `human_refinement_count` | INTEGER      | Human-requested refinement count   |
| `max_auto_refinements`   | INTEGER      | Max auto-refinements (default: 2)  |
| `max_human_refinements`  | INTEGER      | Max human-refinements (default: 3) |
| `created_at`             | TIMESTAMP    | Session creation time              |
| `updated_at`             | TIMESTAMP    | Last update time                   |
| `expires_at`             | TIMESTAMP    | Session expiration time            |

### SDK Tables (auto-created)

- `qm_app_qa_plan_agent_sessions`: Session metadata
- `qm_app_qa_plan_agent_messages`: Message history per session

---

## Implementation Checklist

### Session Management

- [x] ConversationState Pydantic model
- [x] Phase transition validation
- [x] ConversationStateRecord ORM model
- [x] Async engine creation with caching
- [x] SessionManager for SDK sessions
- [x] ConversationStateService for state CRUD
- [x] Factory functions for dependency injection
- [x] Unit tests for model (80 tests passing)
- [x] Integration tests with in-memory SQLite
- [ ] Alembic migration for production

### Content Gathering Orchestrator

- [x] MaterialURLs input model
- [x] ContentGatheringOrchestrator class
- [x] Scatter-gather parallel fetching
- [x] URL discovery from Jira/Confluence
- [x] Chunk-aware GitHub formatting (`list[str]`)
- [x] Chunk-aware Confluence formatting (`ConfluenceFormattedContent`)
- [x] Structured data separation (tables JSON, images JSON)
- [x] `save_github_batch_chunks` function
- [x] `save_confluence_batch_chunks` function
- [x] Pure helper tests (42 tests passing)
- [x] Orchestrator tests (12/13 passing)
- [x] Resilience tests (7 tests passing)
- [x] Debug playground for manual verification

---

## Changelog

- **2026-01-26**: Stage 7 - Streaming Event Handler
  - **NEW**: `process_stream_events` dedicated event handler function
  - **NEW**: `StreamEventFilter` for customizing event stream output
  - **NEW**: Enriched `OrchestrationEvent` model with phase context
  - Refactored `process_request_stream` to use composable event processing
  - Added support for tool call extraction and typed event payloads
  - Design Reference: `docs/7_STREAMING_EVENT_HANDLER_TDD_DESIGN.md`

- **2026-01-26**: Stage 6 - Orchestrator Refactoring
  - **BREAKING**: Removed `process_full_workflow()` method
  - `process_request()` now runs full pipeline (Draft → Eval → Refactor)
  - `process_request_stream()` now streams all phases
  - Added `PhaseResult` dataclass for internal phase result passing
  - Added `WorkflowContext` dataclass for shared workflow resources
  - Added `_execute_workflow()` private method for core orchestration
  - Added phase-specific methods: `_run_draft_phase`, `_run_evaluation_phase`, `_run_refactor_phase`
  - `dispose_engine` guaranteed to be called exactly once in finally block
  - Updated tests for new API (31 tests passing)
  - Design Reference: `docs/6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md`

- **2026-01-25**: Content Gathering Orchestrator chunk-aware refactoring
  - Added `ConfluenceFormattedContent` dataclass for structured content
  - Updated `format_github_content_as_markdown` to return `list[str]`
  - Added `format_confluence_content_as_structured` for chunk-aware Confluence
  - Added `render_confluence_formatted_as_markdown` helper
  - Added `save_github_batch_chunks` for multi-file GitHub saving
  - Added `save_confluence_batch_chunks` for multi-file Confluence saving
  - Created debug playground for manual verification

- **2026-01-22**: Initial implementation of session management
  - Created ConversationState Pydantic model with phase validation
  - Created ConversationStateRecord SQLAlchemy ORM model
  - Implemented SessionManager for SDK session lifecycle
  - Implemented ConversationStateService for workflow state persistence
  - Added 80 comprehensive unit and integration tests

---

## Migration Guide (Stage 7)

### New Event Models

```python
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    StreamEventType,
    StreamEventFilter,
    OrchestrationEvent,
)

# Phase filtering
filter_cfg = StreamEventFilter(include_raw=False)

# Typed events
async for event in stream:
    if event.event_type == StreamEventType.TOOL_CALL:
        print(event.data.tool_name)
```

