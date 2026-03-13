# QA Plan Service - Refactored Implementation Plan

## Overview

This implementation plan reflects the **MCP-First Architecture** defined in `0_OVERALL_DESIGN.md`. The goal is to build an AI-powered QA Plan generation system using fewer, more capable agents armed with standard Model Context Protocol (MCP) servers.

**KEY NOTE**: We need to support streaming by default.

**Key Shifts from Previous Plan:**

- **Simplified Orchestration**: Replaces "Scatter-Gather" with a single `QAPlanDraftAgent`.
- **MCP Integration**: Uses `MCPServerStdio` for "native" tool access (Atlassian, GitHub).
- **Lightweight Guardrails**: Replaces `QAPlanIntentAgent` with fast input validation.
- **Artifact Preservation**: Stronger focus on intermediate `qa_plan.md` and `evaluation.md` artifacts.

---

## Stage 1: Foundation & MCP Infrastructure

**Objective**: Set up the environment to run OpenAI Agents with MCP servers for Atlassian and GitHub.

### Stage 1.1: Project & Config Setup

- [x] **Directory Structure**: Ensure `qa_plan_service/` follows the standard layout (`agents/`, `orchestration/`, `storage/`).
- [x] **Dependencies**: Verify `pyproject.toml` includes:
  - `mcp` (Model Context Protocol SDK)
  - `openai-agents-python`
  - `uv` (for managing MCP server subprocesses)
- [ ] **Configuration Service**:
  - [ ] Create `config/mcp_config.py` to define MCP server parameters (commands, args, env vars).
  - [ ] Update `qanalyst/config/qa_plan_service.yaml` to include:
    - `mcp_servers`: Definitions for Atlassian and GitHub.
    - `agent_models`: Model IDs for Draft, Eval, Refactor.

### Stage 1.2: MCP Server Manager

- [ ] Create `orchestration/mcp_manager.py`:
  - Implement `MCPServerManager` class.
  - Method `start_servers()`: Spawns subprocesses for Atlassian and GitHub MCPs using `uvx`.
  - Method `get_tools()`: Discovers and aggregates tools from all running servers.

### Stage 1.3: Artifact Storage Service

- [] **Refine Existing Service**: Ensure `ArtifactStorageService` supports:
  - `save_artifact(session_id, step, filename, content)`
  - `load_artifact(session_id, filename)`
  - Local file system persistence (`output/qa_plans/{session_id}/`).

**Deliverables:**

- Functioning `MCPServerManager` that can list tools from real Atlassian/GitHub MCP servers.
- Configuration allowing easy swapping of MCP server versions.

---

## Stage 2: Input Guardrails & Orchestration Shell

**Objective**: Create the entry point that filters requests and manages the high-level workflow.

### Stage 2.1: Input Guardrail Agent

- [ ] Implement `agents/input_guardrail.py`:
  - **Role**: Lightweight filter (Fast LLM, e.g., `gpt-4o-mini`).
  - **Logic**: Check if input is relevant to "MicroStrategy QA/Dev" work.
  - **Output**: Boolean `is_relevant`, String `reasoning`.
- [ ] **Decorator/Middleware**:
  - Implement `@input_guardrail` to wrap the main orchestration function.
  - If irrelevant, return early with a polite refusal message.

### Stage 2.2: Main Orchestrator Shell

- [ ] Create `orchestration/qa_plan_orchestrator.py`:
  - Define `QAPlanOrchestrator` class.
  - State Management: `current_phase` (Draft, Evaluate, Refine, Publish).
  - **Flow Logic**:
    ```python
    async def process_request(user_input):
       if not guardrail(user_input): return error
       plan = await draft_agent.run(user_input)
       eval = await eval_agent.run(plan)
       return summarize(plan, eval)
    ```
- [ ] **Streaming Infrastructure**:
  - Ensure `Runner.run_streamed()` events allow piping tool calls and thoughts to the UI.

**Deliverables:**

- A functional "Save/Echo" loop where valid inputs pass the guardrail and invalid ones are rejected.

---

## Stage 3: Phase 1 - Draft Agent (The Core)

**Objective**: The single powerful agent that fetches context and writes the plan.

### Stage 3.1: QAPlanDraftAgent Implementation

- [ ] Create `agents/draft_agent.py`:
  - **Model**: High-reasoning model.
  - **Tool Injection**: Inject tools dynamically from `MCPServerManager` + `storage.save_artifact`.
  - **System Prompt**: should be put under `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt`
    - "You are a QA Architect..."
    - "Use Atlassian tools to read Jira requirements/Confluence specs."
    - "Use GitHub tools to read PR diffs/code."
    - "Output the FINAL plan as markdown."
     - "follow the qa plan template"
- [ ] **Example prompt content**:
  ```
  # QA Plan Generation Command

Act as a **Senior QA Architect** specialized in Test-Driven Development (TDD) and high-reliability systems. Your goal is to create or update a comprehensive, technical QA Plan based on requirements, architecture, and existing code.

## 🚀 Workflow

1.  **Requirement Analysis**:
    *   Read the background information provided by the user firstly to have a deep understanding of the existing behaviors.
    *   Use the `confluence` MCP tool to read the design document
    *   Identify core functional requirements, business logic, and non-functional requirements (performance, security).
2.  **Technical Deep Dive**:
    *   Use the `github` MCP tool to analyze the implementation (models, services, APIs, frontend components, unit tests).
    *   Cross-reference with the `jira` MCP tool to understand current bugs, edge cases identified in tickets, and project status.
3.  **Plan Drafting**:
    *   If the source context (Design/Code/Jira) is too large, process it in chunks and save key findings to `.temp_qa_analysis.md` in the workspace to maintain context.
4.  **Finalization**:
    *  create a local markdown file following the standard project structure.


### Stage 3.2: Prompt Engineering & Tool Usage

- [ ] **Prompt Template**: should use `Jinja2PromptTemplateService` to load the prompt template from `qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt`
- [ ] **Optimized Prompting**:
  - Instruct agent to _search_ first, then _read_ specific items.
  - Handle large context: "Summarize tickets before adding to context."
- [ ] **Artifact Saving**:
  - Agent must call `save_artifact(filename="qa_plan.md", content=...)` as its final step.


### Stage 3.3: Integration Testing (Draft Phase)

- [ ] Test with real Jira/GitHub URLs.
- [ ] Verify `qa_plan.md` is created in local storage.

**Deliverables:**

- `QAPlanDraftAgent` capable of taking a Jira link and producing a comprehensive Markdown QA plan.

---

## Stage 4: Phase 2 - Evaluation & Refinement Loop

**Objective**: Self-correction and Human-in-the-loop refinement.

### Stage 4.1: QAPlanEvaluationAgent

- [ ] Create `agents/evaluation_agent.py`:
  - **Role**: Critic.
  - **Input**: The content of `qa_plan.md`.
  - **Tools**: Same as `QAPlanDraftAgent`.
  - **Output**: `evaluation.md` (Risks, Missing Scope, Score).
- [ ] **Orchestrator Update**: Auto-run Evaluation after Draft.
- [ ] **Prompt Template**: should use `Jinja2PromptTemplateService` to load the prompt template from `qm_app/services/prompt_templates/prompt_template_files/qa_plan_evaluation_prompt`

### Stage 4.2: Human Review Interaction [OUT OF MCP]

- [ ] **Mock UI Interaction**:
  - Orchestrator pauses -> Returns `qa_plan.md` + `evaluation.md` to user.
  - Waits for `feedback` signal (Approve, or Change Request).

### Stage 4.3: QAPlanRefactorAgent

- [ ] Create `agents/refactor_agent.py`:
  - **Role**: Editor.
  - **Input**: `qa_plan.md`, `evaluation.md`, `user_feedback`.
  - **Tools**: `load_artifact`, `save_artifact`.
  - **Logic**: Modifies the markdown plan based on specific instructions.
- [ ] **Orchestrator Loop**:
  - `Draft -> Eval -> [Human] -> Refactor -> Eval -> [Human] ...`

**Deliverables:**

- A working feedback loop where the plan improves based on critique.

---

## Stage 5: Phase 3 - Publication

**Objective**: Publish the approved plan to Confluence.

### Stage 5.1: WriteToConfluenceAgent

- [ ] Create `agents/publish_agent.py`:
  - **Role**: Scribe.
  - **Tools**: `confluence_create_page`, `confluence_update_page` (from Atlassian MCP).
  - **Logic**:
    - Check if page exists (if updating).
    - Convert Markdown to Confluence Storage Format (if MCP doesn't handle it auto-magically, otherwise leverage MCP's capabilities).
    - Publish.
- [ ] **Orchestrator Final Step**: Triggered on "Approve".

**Deliverables:**

- Successful post of the generated plan to a real Confluence instance.

---

## Stage 6: Operationalization & Polish

### Stage 6.1: Docker & Env

- [ ] **Dockerfile**: Ensure `uv`, `node`, `npm` are present for MCP servers.
- [ ] **Env Vars**: Document all required tokens (JIRA_API_TOKEN, GITHUB_TOKEN, etc.).

### Stage 6.2: E2E Testing

- [ ] Run full flow: Link -> Guardrail -> Draft -> Eval -> Refactor -> Publish.
- [ ] **Latency Check**: Measure time-to-first-token and total generation time.

### Stage 6.3: UI WebSocket

- [ ] Expose the Orchestrator via a simplified WebSocket API (Django Channels).
- [ ] Stream "Agent Thoughts" (e.g., "Reading Jira Ticket...") to frontend.
