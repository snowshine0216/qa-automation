# QA Plan Service - Implementation Plan

## Overview

This implementation plan outlines a phased approach to building the AI-powered QA Plan Generation System. The plan covers **all three workflows** (CREATE, EDIT, UPDATE_TO_CONFLUENCE) with a **priority focus on CREATE workflow**. The MVP uses **local file storage** for artifacts, with RAG integration deferred to future enhancements.

**Key Principles**:

- ✅ **Incremental Development**: Each stage builds on the previous, with clear deliverables
- ✅ **Test-Driven**: Unit and integration tests for each component
- ✅ **Local Storage First**: Default to Markdown files, RAG mode deferred
- ✅ **Defer Integrations**: QA Defects Service integration in future phases
- ✅ **CREATE First**: Prioritize CREATE workflow, then EDIT and UPDATE

---

## Stage 0: Foundation & Infrastructure

**Objective**: Set up project structure, configuration, and core services before agent implementation.

### Stage 0.1: Project Structure Setup

**Tasks**:

- [ ] Create directory structure for `qa_plan_service/`
  ```
  qa_plan_service/
  ├── agents/               # Agent implementations
  ├── orchestration/        # Orchestrator logic
  ├── storage/              # Artifact storage services
  ├── models/               # Pydantic models
  ├── tools/                # Agent tools (REST APIs, function tools)
  ├── config/               # Configuration loading
  ├── tests/                # Unit and integration tests
  └── docs/                 # Design documents (already exists)
  ```
- [ ] Add `__init__.py` files for all modules
- [x] Set up `pyproject.toml` or `requirements.txt` with dependencies:
  - `openai-agents-python` (latest stable)
  - `sqlalchemy[asyncio]`
  - `asyncpg` (PostgreSQL driver)
  - `pydantic>=2.0`
  - `tavily-python`
  - `httpx` (for REST API calls)
  - `aiofiles` (async file I/O)

**Deliverables**:

- Clean directory structure
- Dependency configuration file
- Initial package setup

**Testing**:

- Import test: Verify all modules can be imported without errors

---

### Stage 0.2: Configuration Service

**Tasks**:

- [ ] Create `config/qa_plan_config.py`
- [ ] Define Pydantic models for configuration:
  - `SessionConfig` (database_url, max_history_messages, timeout)
  - `IntentConfig` (model)
  - `URLValidationConfig` (whitelist)
  - `DesignDocsConfig` (Figma, Confluence API settings)
  - `ResearchConfig` (Tavily settings, model, max_queries)
  - `SynthesisConfig` (model, streaming_enabled)
  - `RefactorConfig` (model, max_iterations)
  - `ArtifactStorageConfig` (mode: "local", base_path)
  - `OutputConfig` (default_format, save_local, publish_to_confluence)
- [ ] Implement `load_config()` function to read from `qanalyst/config/qa_plan_service.yaml`
- [ ] Create default `qanalyst/config/qa_plan_service.yaml` with MVP settings

**Deliverables**:

- `config/qa_plan_config.py` with Pydantic models
- `qanalyst/qa_plan_service.yaml` with default values
- Configuration loader function

**Testing**:

- Unit test: Load config and validate all fields
- Unit test: Handle missing config file gracefully

---

### Stage 0.3: Artifact Storage Service (Local Mode)

**Tasks**:

- [ ] Create `storage/artifact_storage_service.py` with abstract interface:
  - `save_artifact(session_id, stage, document_type, content, metadata) -> str`
  - `load_artifact(session_id, document_type) -> str`
  - `search_artifacts(query, filters, top_k) -> list` (raise NotImplementedError for local)
- [ ] Implement `storage/local_file_storage.py`:
  - Create session directories: `output/qa_plans/{session_id}/`
  - Save artifacts as Markdown files: `background.md`, `design.md`, `qa_plan.md`, `review.md`
  - Maintain `metadata.json` for each session
- [ ] Create `storage/storage_factory.py`:
  - Factory pattern to instantiate storage based on config mode
  - For MVP: Only support `mode: "local"`

**Deliverables**:

- Abstract `ArtifactStorageService` interface
- `LocalFileStorageService` implementation
- `ArtifactStorageFactory` with local mode support

**Testing**:

- Unit test: Save and load artifacts from local filesystem
- Unit test: Metadata.json updates correctly
- Unit test: Handle missing artifacts gracefully (FileNotFoundError)

---

### Stage 0.4: Session Management

> **📄 TDD Design Document**: [`0_4_SESSION_MANAGEMENT_TDD_DESIGN.md`](./0_4_SESSION_MANAGEMENT_TDD_DESIGN.md)

**Tasks**:

- [ ] Set up PostgreSQL database schema for sessions:
  - Use OpenAI Agents SDK's default schema via `SQLAlchemySession`
  - Create custom `qa_plan_conversation_states` table for workflow phase tracking
  - Implement async SQLAlchemy engine creation via `orchestration/db/engine.py`
- [ ] Create `orchestration/session_manager.py`:
  - `SessionManager` class with dependency injection
  - `create_session(user_id) -> SQLAlchemySession`
  - `load_session(session_id, user_id) -> SQLAlchemySession`
  - `close_session(session_id) -> bool`
- [ ] Create `orchestration/conversation_state_service.py`:
  - `ConversationStateService` class for state persistence
  - `create_state(db, session_id, user_id) -> ConversationState`
  - `load_state(db, session_id) -> ConversationState | None`
  - `save_state(db, state) -> ConversationState`
  - `update_phase(db, session_id, new_phase) -> ConversationState`
  - `add_materials(db, session_id, materials) -> ConversationState`
  - `increment_refinement(db, session_id) -> ConversationState`
- [ ] Create `orchestration/db/models.py`:
  - SQLAlchemy ORM model `ConversationStateRecord`
- [ ] Define `models/conversation_state.py`:
  - `ConversationState` Pydantic model with fields:
    - `session_id`, `user_id`, `current_phase`, `materials`, `focus_areas`, `refinement_count`, timestamps
  - `ConversationPhase` type alias (Literal)
  - `validate_phase_transition()` pure function
  - `create_initial_state()` factory function

**Deliverables**:

- Database schema migrations (SQL or SQLAlchemy auto-create)
- `SessionManager` service for SDK session lifecycle
- `ConversationStateService` for workflow state persistence
- `ConversationState` Pydantic model with phase validation
- Comprehensive test suite (27 test cases)

**Testing**:

- Unit tests: ConversationState model, phase transition validation
- Integration tests: SessionManager create/load, ConversationStateService CRUD
- Edge case tests: concurrent updates, expired sessions, max refinements

---

## Stage 1: Intent Classification (CREATE Workflow Entry Point)

**Objective**: Implement the entry point for CREATE workflow - classify user intent and extract material URLs.

### Stage 1.1: URL Validation Service ✅

**Status**: COMPLETE (Implemented in `tools/url_validation_service.py`)

**Tasks**:

- [x] Create `tools/url_validation_service.py`:
  - `validate_url(url: str) -> bool` (check against whitelist)
  - `extract_urls_from_text(text: str) -> list[str]`
  - `categorize_url(url: str) -> MaterialType` (confluence/jira/github/figma/external)
- [x] Implement whitelist checking:
  - Load whitelist from config: `["*.atlassian.net", "github.com", "figma.com"]`
  - Use pattern matching (fnmatch or regex)
  - Block non-whitelisted domains

**Deliverables**:

- `URLValidationService` with validation and categorization
- Whitelist configuration in `qa_plan_service.yaml`

**Testing**:

- Unit test: Validate whitelisted URLs (pass) ✅
- Unit test: Reject non-whitelisted URLs (fail) ✅
- Unit test: Extract URLs from natural language text ✅
- Unit test: Categorize URLs correctly (Confluence, Jira, Figma, GitHub) ✅

---

### Stage 1.2: Intent Classification Models ✅

**Status**: COMPLETE (Implemented in `models/intent.py`)

**Tasks**:

- [x] Create `models/intent.py`:
  - `MaterialReference` (type, url, metadata)
  - `QAPlanIntent` (intent_type, materials, special_instructions, focus_areas, reject_reason)
  - Intent types: `CREATE_QA_PLAN`, `EDIT_QA_PLAN`, `UPDATE_TO_CONFLUENCE`, `REJECT`

**Deliverables**:

- Pydantic models for intent classification ✅

**Testing**:

- Unit test: Validate model serialization/deserialization ✅

---

### Stage 1.3: Intent Classification Agent ✅

**Status**: COMPLETE (Implemented in `agents/intent_agent.py`)

**Tasks**:

- [x] Create `agents/intent_agent.py`:
  - Implement `QAPlanIntentAgent` using OpenAI Agents SDK
  - Model: `gpt-4o-mini` (load from config)
  - Agent tools: `extract_urls_tool`, `validate_url_tool` (created in Stage 1.1)
  - Prompt template: `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/intent_classification.yaml`
- [x] Design prompt to:
  - Classify user intent into one of 4 types
  - Extract and validate material URLs
  - Identify special instructions or focus areas
  - Reject unclear or out-of-scope requests
- [x] Create `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/intent_classification.yaml`
- [x] Implemented resilience patterns:
  - Circuit breaker (openai_breaker) for fail-fast
  - Retry with exponential backoff (5 attempts)
  - Streaming support via `classify_intent_streamed()`

**Deliverables**:

- `QAPlanIntentAgent` implementation ✅
- Prompt template for intent classification ✅
- `classify_intent()` function with resilience ✅
- `classify_intent_streamed()` for real-time UI ✅
- `StreamedIntentResult` wrapper class ✅

**Testing**:

- Unit test: Classify CREATE intent with materials ✅
- Unit test: Classify EDIT intent ✅
- Unit test: Classify UPDATE intent ✅
- Unit test: Reject unclear requests ✅
- Integration test: End-to-end intent classification with session ✅

---

## Stage 2: Content Gathering Phase (Iterative Workflow)

**Objective**: Implement the **Iterative Scatter-Gather** workflow to collect, persist, and expand upon context from Jira, GitHub, and Confluence.

> **Note**: Tavily (Web Research) and Figma integrations are deferred to **Post-MVP**. The architecture supports adding them later as new "fetcher" modules.

### Stage 2.1: Artifact Storage for Raw Materials [DONE]

**Tasks**:

- [x] `ArtifactStorageService` to support raw material storage:
  - `save_artifact` etc

**Testing**:

- Unit test: Save/Load raw markdown files
- Unit test: List all files in raw_materials directory

---

### Stage 2.2: Content Fetching Tools & Agents (Design/Dev/QA) [DONE]

**Tasks**:

- [x] **Jira (QAContext)**:
  - Reuse `batch_extract_jira_content_tool` (implemented)
  - Ensure it returns `pr_urls` and `linked_issues` in structured format
- [x] **GitHub (DevContext)**:
  - Reuse `fetch_github_prs_tool` (implemented)
  - Ensure it returns distinct finding summaries
- [x] **Confluence (DesignContext)**:
  - Reuse `fetch_confluence_content_tool , fetch_confluence_contents_batch_tool` (implemented)
  - Ensure it extracts links to Jira/GitHub
- [ ] **Figma** (DEFERRED TO POST-MVP):
  - `fetch_figma_design_metadata_tool,fetch_figma_node_images_tool` (implemented)
  - do not use it yet
- [ ] **Tavily** (DEFERRED TO POST-MVP):
  - `tavily_search, tavily_extract, tavily_map, tavily_crawl, tavily_research` (implemented)
  - do not use it yet

**Deliverables**:

- Verified Toolset for Content Gathering
- Explicit "Not Implemented" stubs for future tools

---

### Stage 2.3: Content Gathering Orchestrator (Iterative Logic)

**Tasks**:

- [ ] Create `orchestration/content_gathering_orchestrator.py`:
  - `gather_all_context(materials: MaterialURLs, session_id: str) -> DesignManifest`
- [ ] Implement **Batch 0 (User Input)**:
  - Parallel fetch of user-provided URLs (skip figma link and external links, defer to POST-MVP)
  - **Write to Disk**: respect the configuration in `ArtifactStorageConfig` and if there is batch data, write by batch
- [ ] Implement **Link Discovery Logic**:
  - Parse outputs from Batch 0
  - Extract `pr_urls` from Jira results
  - Extract and Categorize `urls` from Confluence results
  - Filter against `visited_urls` (de-duplicate)
- [ ] Implement **Batch 1 (Expansion)**:
  - Parallel fetch of newly discovered "High Signal" links
  - **Write to Disk**:   respect the configuration in `ArtifactStorageConfig` and if there is batch data, write by batch
- [ ] Implement **Manifest Generation**:
  - Create `design.md` containing the **Index** of all gathered files
  - Save via `ArtifactStorageService`

**Deliverables**:

- `ContentGatheringOrchestrator` with "Scatter-Gather" loop
- Deduplication and Link Discovery logic
- `design.md` as a Manifest file

**Testing**:

- Integration: Full flow (User input -> Batch 0 fetch -> Save -> Parse -> Batch 1 fetch -> Save -> Manifest)
- Unit: Link discovery logic (regex/parsing)
- Unit: Deduplication logic (visited set)

---

### Stage 2.4: Post-MVP Extensions (Deferred)

The following will be implemented after MVP release:

- **Web Research (Tavily)**:
  - `BackgroundEvaluationAgent` to decide if research is needed.
  - `WebResearchAgent` to fetch external URLs.
- **Figma Integration**:
  - `DesignDocContextAgent` enhanced with `fetch_figma_nodes`.
- **Deep Crawling**:
  - Support Depth > 1 extraction.

---

## Stage 3: Synthesis Phase (CREATE Workflow - Core)

**Objective**: Synthesize research and context into a structured QA plan artifact.

### Stage 3.1: QA Plan Output Models

**Tasks**:

- [ ] Create `models/qa_plan.py`:
  - `TestScenario` (scenario_name, priority, description, preconditions, test_steps, expected_results)
  - `QAPlan` (plan_id, title, summary, risk_areas, test_scenarios, edge_cases, open_questions, generated_at)

**Deliverables**:

- Pydantic models for QA Plan output

**Testing**:

- Unit test: Validate model serialization/deserialization

---

### Stage 3.2: Synthesis Agent

**Tasks**:

- [ ] Create `agents/synthesis_agent.py`:
  - Implement `QAPlanSynthesisAgent`
  - Model: `openai/gpt-5-mini` (better reasoning for synthesis)
  - Enable streaming: Use `Runner.run_streamed()` for real-time updates
  - Input: `background.md` + `design.md` + user intent
  - Output: `QAPlan` object (structured)
- [ ] Create prompt template: `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompts/qa_plan_synthesis.yaml`:
  - Synthesize all materials into comprehensive QA plan
  - Structure: Test scope → Scenarios (P0-P3) → Edge cases → Risks → Open questions
- [ ] Implement streaming logic:
  - Emit progress events: "Analyzing test scope...", "Generating P0 scenarios...", etc.

**Deliverables**:

- `QAPlanSynthesisAgent` with streaming
- Synthesis prompt template

**Testing**:

- Unit test: Synthesize QA plan from mock background + design
- Integration test: Streaming events emitted during synthesis
- Integration test: QA plan saved as `qa_plan.md` via storage service

---

### Stage 3.3: QA Plan Markdown Renderer

**Tasks**:

- [ ] Create `orchestration/qa_plan_renderer.py`:
  - `render_qa_plan_to_markdown(qa_plan: QAPlan) -> str`
  - Format QA plan as human-readable Markdown
  - Structure: Title → Summary → Risk Areas → Test Scenarios (grouped by priority) → Edge Cases → Open Questions
- [ ] Save rendered Markdown to storage:
  - Path: `output/qa_plans/{session_id}/qa_plan.md`

**Deliverables**:

- `render_qa_plan_to_markdown()` function
- Formatted Markdown output

**Testing**:

- Unit test: Render QA plan to Markdown (verify formatting)
- Integration test: Save rendered plan to storage

---

## Stage 4: Review & Refinement Loop (CREATE Workflow - Core)

**Objective**: Implement human-in-the-loop refinement workflow with document tracking.

### Stage 4.1: Approval Gate & State Management

**Tasks**:

- [ ] Update `ConversationState` model to support phases:
  - Phases: `collecting_materials`, `generating`, `awaiting_approval`, `refining`, `publishing`, `done`
- [ ] Implement approval gate in orchestrator:
  - After synthesis, set phase to `awaiting_approval`
  - Present `qa_plan.md` content to user via UI
  - Wait for user input: `approve`, `request_changes`, `reject`
- [ ] Track refinement iterations:
  - Increment `refinement_count` on each change request
  - Enforce max iterations (default: 3, configurable)

**Deliverables**:

- Updated `ConversationState` with phase tracking
- Approval gate logic in orchestrator

**Testing**:

- Integration test: Orchestrator pauses at approval gate
- Unit test: Enforce max refinement iterations

---

### Stage 4.2: Review Artifact Tracking

**Tasks**:

- [ ] Create `models/review.py`:
  - `ReviewEntry` (timestamp, feedback, status, changes)
- [ ] Create `orchestration/review_tracker.py`:
  - `append_feedback_entry(review_content, feedback, timestamp, status) -> str`
  - `update_review_entry(review_content, feedback, status, changes) -> str`
  - `generate_diff_summary(old_plan, new_plan) -> str`
- [ ] Implement review artifact workflow:
  1. User provides feedback
  2. Append to `review.md` with status="pending"
  3. RefactorAgent applies changes
  4. Update `review.md` with status="applied" + diff summary
  5. Save updated `review.md` to storage

**Deliverables**:

- `ReviewEntry` model
- Review tracking functions
- Diff generation logic

**Testing**:

- Unit test: Append feedback to review.md
- Unit test: Generate diff summary between plan versions
- Integration test: Full review cycle (feedback → refactor → track changes)

---

### Stage 4.3: Refactor Agent

**Tasks**:

- [ ] Create `agents/refactor_agent.py`:
  - Implement `QAPlanRefactorAgent`
  - Model: `openai/gpt-5-mini` (precision editing)
  - Input: Current `qa_plan.md` + user feedback
  - Output: Updated `QAPlan` object
  - Agent workflow:
    1. Parse existing QA plan
    2. Apply user-requested modifications (add sections, update priorities, expand edge cases, etc.)
    3. Preserve structure and formatting
    4. Return updated plan
- [ ] Create prompt template: `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompts/qa_plan_refactor.yaml`
- [ ] Implement partial updates:
  - Support focused edits: "Add more security tests" → only modify relevant sections
  - Avoid regenerating entire plan

**Deliverables**:

- `QAPlanRefactorAgent` implementation
- Refactor prompt template

**Testing**:

- Unit test: Apply feedback to existing plan (mock)
- Integration test: Refactor agent with real plan + feedback
- Unit test: Verify only relevant sections modified

---

### Stage 4.4: Refinement Loop Integration

**Tasks**:

- [ ] Implement full refinement loop in orchestrator:
  1. Present plan to user (awaiting_approval phase)
  2. User requests changes → append to review.md (status="pending")
  3. Run RefactorAgent → generate updated plan
  4. Calculate diff and update review.md (status="applied")
  5. Save updated `qa_plan.md` to storage
  6. Increment `refinement_count`
  7. Re-present to user → repeat until approved or max iterations
- [ ] Handle edge cases:
  - User approval → proceed to publishing
  - User rejection → abort and save conversation state
  - Max iterations reached → notify user and save final state

**Deliverables**:

- Complete refinement loop in orchestrator
- Edge case handling

**Testing**:

- Integration test: Full refinement loop (1 iteration)
- Integration test: Multiple refinement iterations (2-3 rounds)
- Integration test: User approval after refinement
- Integration test: User rejection (abort workflow)
- Integration test: Max iterations enforced

---

## Stage 5: EDIT Workflow

**Objective**: Implement workflow to edit existing QA plans (simpler than CREATE).

### Stage 5.1: Load Existing Plan

**Tasks**:

- [ ] Create `tools/plan_loader_tool.py`:
  - `load_qa_plan_tool(session_id: str) -> QAPlan`
  - Load from storage service
  - Support loading from current session or user-provided plan (text)
- [ ] Update Intent Agent to handle EDIT requests:
  - Extract existing plan reference (session_id or inline plan text)

**Deliverables**:

- `load_qa_plan_tool` implementation
- Updated Intent Agent for EDIT workflow

**Testing**:

- Unit test: Load QA plan from storage
- Unit test: Parse user-provided plan text
- Integration test: Intent Agent classifies EDIT intent with plan reference

---

### Stage 5.2: Apply Modifications

**Tasks**:

- [ ] Reuse `QAPlanRefactorAgent` for EDIT workflow:
  - Load existing plan via `load_qa_plan_tool`
  - Apply user-specified modifications
  - Generate change summary
- [ ] Update orchestrator for EDIT workflow:
  - Skip content gathering and synthesis phases
  - Directly invoke RefactorAgent
  - Save updated plan to new session
- [ ] Support EDIT-specific operations:
  - Add sections (e.g., "Add performance test scenarios")
  - Update priorities (e.g., "Upgrade P2 security tests to P1")
  - Remove sections (e.g., "Remove mobile test cases")

**Deliverables**:

- EDIT workflow orchestration logic
- Reuse RefactorAgent for modifications

**Testing**:

- Integration test: EDIT workflow end-to-end (load → modify → save)
- Unit test: Apply specific modifications (add, update, remove sections)
- Integration test: Generate change summary for EDIT

---

### Stage 5.3: EDIT Review Loop

**Tasks**:

- [ ] Implement review loop for EDIT workflow:
  - Same pattern as CREATE: awaiting_approval → refine → approve/reject
  - Reuse RefactorAgent and review tracking logic
- [ ] Track EDIT history in review.md:
  - Original plan version
  - Requested modifications
  - Applied changes

**Deliverables**:

- EDIT review loop integrated into orchestrator

**Testing**:

- Integration test: EDIT workflow with refinement iterations

---

## Stage 6: UPDATE_TO_CONFLUENCE Workflow

**Objective**: Implement workflow to publish QA plans to Confluence.

### Stage 6.1: Confluence Write Tools

**Tasks**:

- [ ] Create `tools/confluence_write_tools.py`:
  - `create_confluence_page_tool(space_key, parent_id, title, content) -> str` (returns page URL)
  - `update_confluence_page_tool(page_id, content) -> str` (returns page URL)
  - `search_confluence_pages_tool(space_key, title) -> list[PageResult]` (find existing pages)
  - Reuse existing `ConfluenceContentService` for API calls
- [ ] Implement Markdown → Confluence format conversion:
  - Convert Markdown to Confluence storage format (HTML-like)
  - Handle tables, code blocks, lists, headings
  - Attach images if needed

**Deliverables**:

- Confluence write tools
- Markdown → Confluence converter

**Testing**:

- Unit test: Create Confluence page (mock API)
- Unit test: Update existing page (mock API)
- Unit test: Search for pages by title (mock API)
- Unit test: Markdown → Confluence format conversion

---

### Stage 6.2: WriteToConfluenceAgent

**Tasks**:

- [ ] Create `agents/write_to_confluence_agent.py`:
  - Implement `WriteToConfluenceAgent`
  - Model: `meta-llama/llama-3.3-70b-instruct` (simple task)
  - Agent tools: `create_confluence_page_tool`, `update_confluence_page_tool`, `search_confluence_pages_tool`
  - Agent workflow:
    1. Check if page exists (search by title)
    2. If exists → update existing page
    3. If not exists → create new page
    4. Return page URL for confirmation
- [ ] Create prompt template: `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompts/confluence_publish.yaml`

**Deliverables**:

- `WriteToConfluenceAgent` implementation
- Publish prompt template

**Testing**:

- Unit test: Agent creates new Confluence page (mock)
- Unit test: Agent updates existing page (mock)
- Integration test: Agent searches and decides create vs update

---

### Stage 6.3: UPDATE Workflow Orchestration

**Tasks**:

- [ ] Implement UPDATE_TO_CONFLUENCE workflow in orchestrator:
  - Load QA plan (from current session or user-provided)
  - Invoke `WriteToConfluenceAgent`
  - Confirm success and return page URL
- [ ] Handle optional publishing in CREATE/EDIT workflows:
  - After user approval, ask: "Publish to Confluence?"
  - If yes → invoke WriteToConfluenceAgent
  - If no → save locally only

**Deliverables**:

- UPDATE_TO_CONFLUENCE workflow orchestration
- Optional publishing in CREATE/EDIT flows

**Testing**:

- Integration test: UPDATE workflow end-to-end (load plan → publish → confirm)
- Integration test: CREATE workflow with optional publish
- Integration test: EDIT workflow with optional publish

---

## Stage 7: Main Orchestrator Integration

**Objective**: Integrate all workflows into a unified orchestrator with streaming support.

### Stage 7.1: Main Orchestrator

**Tasks**:

- [ ] Create `orchestration/qa_plan_orchestrator.py`:
  - `process_qa_plan_request(user_input, session, config) -> str`
  - Python orchestrator (not LLM-driven)
  - Workflow routing:
    1. Run IntentAgent → classify intent
    2. Route to CREATE, EDIT, or UPDATE workflow
    3. Return final result to user
- [ ] Implement streaming support:
  - Use `Runner.run_streamed()` for agent executions
  - Emit progress events at each stage
  - Send events to UI via WebSocket
- [ ] Session management integration:
  - Load session history on each request
  - Save conversation state after each phase
  - Persist artifacts to storage after each stage

**Deliverables**:

- Main `QAPlanOrchestrator` class
- Streaming event handling
- Session persistence logic

**Testing**:

- Integration test: CREATE workflow end-to-end
- Integration test: EDIT workflow end-to-end
- Integration test: UPDATE workflow end-to-end
- Integration test: Streaming events emitted correctly
- Integration test: Session state persists across phases

---

### Stage 7.2: Error Handling & Resilience

**Tasks**:

- [ ] Implement error handling:
  - Graceful degradation: If one context agent fails, continue with partial results
  - Retry logic: Retry transient API failures (max 3 attempts with exponential backoff)
  - User-friendly error messages
- [ ] Add logging:
  - Log all agent executions
  - Log API calls to external services
  - Log errors with stack traces
- [ ] Implement cost controls:
  - Track token usage per request
  - Enforce max context size limits
  - Warn user if approaching limits

**Deliverables**:

- Error handling middleware
- Logging configuration
- Cost tracking

**Testing**:

- Integration test: Handle partial failures in content gathering
- Unit test: Retry logic with exponential backoff
- Integration test: Error messages presented to user

---

## Stage 8: UI Integration (Chatbox)

**Objective**: Build frontend chatbox interface with WebSocket streaming.

### Stage 8.1: Conversation State Management (Backend)

**Tasks**:

- [ ] Create `orchestration/conversation_manager.py`:
  - `handle_user_message(session_id, user_id, message) -> ConversationState`
  - Manage state transitions:
    - `collecting_materials` → `generating` → `awaiting_approval` → `refining`/`publishing` → `done`
  - Validate state transitions
  - Save state to database after each transition
- [ ] Implement guided conversation logic:
  - If user provides minimal info → ask for materials
  - If materials provided → ask for focus areas (optional)
  - If complete → proceed to content gathering

**Deliverables**:

- `ConversationManager` with state machine
- Guided conversation prompts

**Testing**:

- Unit test: State transitions (valid and invalid)
- Integration test: Guided conversation flow (minimal input → prompt for materials → generate)

---

### Stage 8.2: WebSocket Endpoint

**Tasks**:

- [ ] Create FastAPI WebSocket endpoint:
  - `/ws/qa_plan/{session_id}` for bidirectional communication
  - Authenticate user via JWT token
  - Stream progress events from orchestrator to frontend
  - Receive user messages from frontend
- [ ] Implement streaming event serialization:
  - Convert agent events to JSON
  - Send events: `{type: "progress", data: "Fetching Figma designs..."}`
  - Send completion: `{type: "complete", data: qa_plan_preview}`

**Deliverables**:

- WebSocket endpoint for chatbox
- Event serialization logic

**Testing**:

- Integration test: WebSocket connection and authentication
- Integration test: Stream events from orchestrator to client
- Integration test: Receive user messages from client

---

### Stage 8.3: Chatbox Frontend (React)

**Tasks**:

- [ ] Build chatbox UI component:
  - Message history display
  - User input field
  - Progress indicators (streaming events)
  - Approval buttons (Approve, Request Changes, Reject)
- [ ] Implement WebSocket client:
  - Connect to `/ws/qa_plan/{session_id}`
  - Receive and display streaming events
  - Send user messages to backend
- [ ] Add conversation history:
  - Load previous messages on mount
  - Display full conversation thread

**Deliverables**:

- React chatbox component
- WebSocket client integration

**Testing**:

- E2E test: Full chatbox interaction (user sends message → receives response)
- E2E test: Streaming progress updates displayed in UI

---

## Stage 9: Testing & Documentation

**Objective**: Comprehensive testing and documentation.

### Stage 9.1: Unit Testing

**Tasks**:

- [ ] Write unit tests for all modules:
  - Configuration loading
  - Storage services
  - Agent implementations
  - Tools (Tavily, Figma, Confluence, GitHub, Jira)
  - Models (validation)
  - Orchestrator logic
- [ ] Achieve >80% code coverage
- [ ] Mock all external API calls

**Deliverables**:

- Comprehensive unit test suite
- Coverage report

---

### Stage 9.2: Integration Testing

**Tasks**:

- [ ] Write integration tests for workflows:
  - CREATE workflow (end-to-end)
  - EDIT workflow (end-to-end)
  - UPDATE workflow (end-to-end)
- [ ] Test error scenarios:
  - Partial failures in content gathering
  - API rate limits
  - User rejection/abort
- [ ] Test session persistence:
  - Mid-workflow interruption → resume from saved state

**Deliverables**:

- Integration test suite
- Error scenario tests

---

### Stage 9.3: Documentation

**Tasks**:

- [ ] Create operational documentation:
  - Setup guide (dependencies, database, configuration)
  - API documentation (if exposing REST API)
  - WebSocket protocol specification
- [ ] Create user guide:
  - How to use chatbox
  - Supported workflows
  - Example conversations
- [ ] Update design documents:
  - Mark implemented features
  - Document deviations from design (if any)

**Deliverables**:

- Operational documentation
- User guide
- Updated design docs

---

## Future Enhancements (Post-MVP)

### Future Phase 1: RAG Integration

**Tasks**:

- [ ] Implement `RAGStorageService`:
  - Document chunking and embedding
  - Vector database integration (Chroma, Pinecone, Weaviate)
  - Semantic search across artifacts
- [ ] Add `search_artifacts()` support:
  - Find similar QA plans for context
  - Retrieve relevant past test scenarios
- [ ] RAG-enhanced synthesis:
  - Query past QA plans during synthesis
  - Suggest test scenarios based on history
- [ ] Migration tool:
  - Migrate existing local artifacts to RAG storage

**Deliverables**:

- RAG storage implementation
- Semantic search capabilities
- Migration tool

---

### Future Phase 2: QA Defects Service Integration

**Tasks**:

- [ ] Create `commands/defect_service_integration_command.py`:
  - Command pattern to invoke `qa_defects_service.orchestrator.process_user_request()`
  - Input: Jira feature key from materials
  - Output: `FeatureReport` with risk analysis
- [ ] Merge risk insights into QA plan:
  - Add "Risk Focus Areas" section with defect analysis
  - Prioritize test scenarios based on risk levels
- [ ] Configuration:
  - `defect_integration.enabled: true`
  - `defect_integration.orchestrator_config: "config/qa_defects_service.yaml"`

**Deliverables**:

- Defect service integration command
- Risk merging logic
- Configuration support

---

### Future Phase 3: Advanced Features

**Tasks**:

- [ ] Multi-format output:
  - PDF export (via Markdown → PDF converter)
  - HTML export (via Markdown → HTML + styling)
- [ ] Advanced Confluence integration:
  - Attach screenshots/diagrams
  - Create child pages for detailed test cases
  - Update existing pages with version tracking
- [ ] Advanced refinement:
  - Compare plan versions side-by-side
  - Rollback to previous versions
  - Merge multiple plans
- [ ] Analytics:
  - Track most common test scenarios
  - Identify knowledge gaps
  - Suggest improvements based on historical data

**Deliverables**:

- Multi-format output support
- Advanced Confluence features
- Version control and analytics

---

## Summary Timeline (Estimated)

| Stage                                  | Estimated Duration | Priority      |
| :------------------------------------- | :----------------- | :------------ |
| **Stage 0**: Foundation                | 1 week             | 🔴 Critical   |
| **Stage 1**: Intent Classification     | 3 days             | 🔴 Critical   |
| **Stage 2**: Content Gathering         | 2 weeks            | 🔴 Critical   |
| **Stage 3**: Synthesis                 | 1 week             | 🔴 Critical   |
| **Stage 4**: Review & Refinement       | 1 week             | 🔴 Critical   |
| **Stage 5**: EDIT Workflow             | 3 days             | 🟡 High       |
| **Stage 6**: UPDATE Workflow           | 3 days             | 🟡 High       |
| **Stage 7**: Orchestrator Integration  | 1 week             | 🔴 Critical   |
| **Stage 8**: UI Integration            | 1 week             | 🔴 Critical   |
| **Stage 9**: Testing & Documentation   | 1 week             | 🔴 Critical   |
| **Future Phase 1**: RAG Integration    | 2 weeks            | 🟢 Low (Post) |
| **Future Phase 2**: Defect Integration | 1 week             | 🟢 Low (Post) |
| **Future Phase 3**: Advanced Features  | 2-4 weeks          | 🟢 Low (Post) |

**Total MVP Timeline**: ~8-10 weeks

---

## Success Criteria

### MVP Success Criteria

- ✅ **CREATE Workflow**: User can generate comprehensive QA plan from materials (Confluence, Figma, Jira, GitHub, web)
- ✅ **EDIT Workflow**: User can modify existing QA plans with specific changes
- ✅ **UPDATE Workflow**: User can publish QA plan to Confluence
- ✅ **Human-in-the-Loop**: User can review and refine plans iteratively (max 3 iterations)
- ✅ **Streaming**: Real-time progress updates displayed in UI during long operations
- ✅ **Session Persistence**: Conversations saved and can be resumed
- ✅ **Local Storage**: Artifacts saved as Markdown files in `output/qa_plans/{session_id}/`
- ✅ **Error Handling**: Graceful degradation when external APIs fail
- ✅ **Test Coverage**: >80% unit test coverage

### Post-MVP Success Criteria

- ✅ **RAG Integration**: Semantic search across all QA plan artifacts
- ✅ **Defect Integration**: Risk insights from QA Defects Service merged into plans
- ✅ **Multi-Format Output**: Export to PDF, HTML, Confluence
- ✅ **Advanced Refinement**: Version control and rollback support
