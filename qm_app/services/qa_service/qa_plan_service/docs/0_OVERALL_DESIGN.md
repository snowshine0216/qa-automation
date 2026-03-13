## QA Plan Generation System — Overall Design

### 1. Purpose

This document defines the high-level architecture for an AI-powered QA Plan generation workflow using the **OpenAI Agents SDK** and **Model Context Protocol (MCP)** servers. The goal is to help QA teams automatically generate comprehensive QA plans through an interactive, human-in-the-loop conversational workflow.

**Core Philosophy: Fewer Agents, More Capabilities**
We utilize powerful agents armed with standard MCP servers to reduce orchestration complexity while maximizing capability.

**Workflow Summary:**

1.  **Draft**: Gathers context (Confluence/Jira/GitHub/Web) and synthesizes a plan.
2.  **Evaluate**: Critiques and refines the plan through review cycles.
3.  **Publish**: Writes the final plan to Confluence.

**Artifact Storage**: Artifacts are saved via `ArtifactStorageService` to preserve draft plans and evaluation results (`qa_plan.md`, `evaluation.md`) before final publication. This supports both **Local Mode** (Markdown files) and future **RAG Mode** (Vector DB).

---

### 2. High-Level Workflow

#### 2.1 Workflow Scope

| Workflow Stage  | Agent Responsible        | Description                                                                                                                    |
| :-------------- | :----------------------- | :----------------------------------------------------------------------------------------------------------------------------- |
| **1. Draft**    | `QAPlanDraftAgent`       | Armed with MCP servers (Atlassian, GitHub) + Web Search. Gathers all necessary context and generates the initial `qa_plan.md`. |
| **2. Evaluate** | `QAPlanEvaluationAgent`  | critiquing the draft for missing scope, risks, or format issues. Produces `evaluation.md`.                                     |
| **3. Refine**   | `QAPlanRefactorAgent`    | Applies feedback from the evaluation or human review specific changes.                                                         |
| **4. Publish**  | `WriteToConfluenceAgent` | Uses Atlassian MCP to publish the final plan to Confluence.                                                                    |

#### 2.2 Architecture Overview

```mermaid
graph TD
    UserInput[User Input:<br/>NL + URLs] --> Guardrails[Input Guardrails<br/>(Validation/Work Relevance)]

    Guardrails -->|Pass| DraftPhase
    Guardrails -->|Fail| Reject[Reject Request]

    subgraph "Phase 1: Draft"
        DraftPhase --> DraftAgent[QAPlanDraftAgent]

        DraftAgent <--> MCP_Atlassian[Atlassian MCP Server<br/>(Jira/Confluence)]
        DraftAgent <--> MCP_GitHub[GitHub MCP Server<br/>(PRs/Code)]
        DraftAgent <--> WebSearch[Web Search Tool<br/>(Tavily)]

        DraftAgent --> SaveDraft[Save Artifact:<br/>qa_plan.md]
    end

    subgraph "Phase 2: Evaluate & Refine"
        SaveDraft --> EvalAgent[QAPlanEvaluationAgent]
        EvalAgent --> SaveEval[Save Artifact:<br/>evaluation.md]

        SaveEval --> HumanReview{Human Review}
        HumanReview -->|Request Changes| RefactorAgent[QAPlanRefactorAgent]
        RefactorAgent --> SaveDraft
        HumanReview -->|Approve| PublishPhase
    end

    subgraph "Phase 3: Publish"
        PublishPhase --> PublishAgent[WriteToConfluenceAgent]
        PublishAgent <--> MCP_Atlassian_Write[Atlassian MCP Server<br/>(Create/Update Page)]
        PublishAgent --> FinalDone[Done]
    end
```

### 3. Key Design Decisions

#### 3.1 MCP First Architecture

Instead of building custom REST API wrappers, we leverage standard **Model Context Protocol (MCP)** servers. This allows our agents to "native" speak to external tools.

- **Atlassian MCP Server**: Handles reading/searching Jira issues and Confluence pages. Also handles **writing** to Confluence.
- **GitHub MCP Server**: Handles reading Pull Requests, diffs, and repository content.

**Why?**

- **Reduced Maintenance**: We don't maintain fragile API wrappers.
- **Rich Functionality**: MCP servers expose comprehensive toolsets (e.g., `jira_get_issue`, `confluence_create_page`, `github_get_pr`).
- **Flexibility**: Adding new capabilities is as simple as exposing more tools from the server.

#### 3.2 Simplified Agent Orchestration

We replaced the complex "Iterative Scatter-Gather" pattern with a **single powerful Draft Agent**.

- **Old Way**: 4 specialized agents (Design, Dev, QA, Research) running in parallel, coordinated by complex Python logic.
- **New Way**: **One `QAPlanDraftAgent`** armed with all necessary tools (MCPs + Search). The agent itself decides what to fetch based on the prompt. Use `system prompt` + `user prompt` to guide its behavior.

#### 3.3 Input Guardrails (No Intent Agent)

We removed the heavy `QAPlanIntentAgent`. Instead, we use lightweight **Input Guardrails** (implemented via the `@input_guardrail` pattern) to strictly validate intent before any expensive processing occurs.

**Primary Guardrail Logic:**
The system uses a fast, lightweight LLM check to verify:

1.  **Relevance**: Is the input related to **MicroStrategy** or **Quality Assurance (QA)** work?
2.  **Context**: Does the input contain enough context to form a plan?

**Behavior**:

- **Pass**: If the request is relevant, it proceeds to the `QAPlanDraftAgent`.
- **Fail**: If the request is unrelated (e.g., "Write a poem" or "Solve math homework"), the system **rejects it politely** with a helpful message explaining the tool's purpose.

This prevents wasted resources on irrelevant tasks.

#### 3.4 Artifact Storage Preservation

We serve `ArtifactStorageService` (Local/RAG) to ensure we have intermediate checkpoints.

- **Benefit**: If Confluence publishing fails, we still have the `qa_plan.md` on disk.
- **Benefit**: Takes advantage of `evaluation.md` for historical quality tracking.

---

### 4. Agent Definitions

#### 4.0 InputGuardrailAgent

(Run via `input_guardrail` decorator)

**Role**: The bouncer. strictly validates if the user request is within scope.
**Instructions**: "Check if the user input is related to MicroStrategy software development or Quality Assurance tasks."
**Output**: `GuardrailOutput` (Boolean `is_relevant`, String `reasoning`).
**Behavior**: If `is_relevant` is False, the flow terminates immediately with a polite rejection.

#### 4.1 QAPlanDraftAgent

**Role**: The primary worker. Fetches context and writes the plan.
**Tools**:

- **Atlassian MCP**: `confluence_get_page`, `jira_get_issue`, `jira_search`.
- **GitHub MCP**: `get_pull_request`, `read_file`.
- **Web Search**: `tavily_search` (for external research/background). [out of mvp]
  **Input**: User Prompt + System Prompt ("You are a QA Architect...").
  **Output**: `qa_plan` artifact (Markdown).

#### 4.2 QAPlanEvaluationAgent

**Role**: The critic. Reads the draft and checks for quality.
**Tools**:

- `load_artifact` (reads `qa_plan.md`).
  **Tools**:

- **Atlassian MCP**: `confluence_get_page`, `jira_get_issue`, `jira_search`.
- **GitHub MCP**: `get_pull_request`, `read_file`.
  **Input**: The generated plan.
  **Output**: `evaluation` artifact (Markdown) containing risk analysis, missing scope, and scoring.
  **Logic**: If score < threshold, it might auto-trigger refinement (optional) or just present to user.

#### 4.3 QAPlanRefactorAgent

**Role**: The editor. Applies changes to the plan.
**Tools**: `load_artifact`, `save_artifact`.
**Input**: Current Plan + Feedback (Human or Eval Agent).
**Output**: Updated `qa_plan` artifact.

#### 4.4 WriteToConfluenceAgent

**Role**: The publisher.
**Tools**:

- **Atlassian MCP**: `confluence_create_page`, `confluence_update_page`.
  **Input**: Final `qa_plan` artifact.
  **Output**: URL of the published page.

---

### 5. Implementation Details

#### 5.1 MCP Server Configuration

The system uses `MCPServerStdio` to run MCP servers.
_(Based on Proof of Concept spikes)_

**Atlassian MCP**:

```python
atlassian_server = MCPServerStdio(
    name="Atlassian",
    params={
        "command": "uvx",
        "args": ["mcp-atlassian", "--enabled-tools", "confluence_search,confluence_get_page,confluence_create_page,confluence_update_page,jira_get_issue,jira_search"],
        "env": {
            "JIRA_URL": settings.JIRA_SERVER,
            "JIRA_USERNAME": settings.JIRA_EMAIL,
            "JIRA_API_TOKEN": settings.JIRA_API_TOKEN,
            "CONFLUENCE_URL": settings.CONFLUENCE_SERVER,
            # ... credentials
        }
    }
)
```

**GitHub MCP**:

```python
github_server = MCPServerStdio(
    name="GitHub",
    params={
        "command": "github-mcp-server", # or uvx equivalent
        "args": ["stdio"],
        "env": {
            "GITHUB_PERSONAL_ACCESS_TOKEN": settings.GITHUB_TOKEN,
            "GITHUB_TOOLSETS": "repos,pull_requests"
        }
    }
)
```

#### 5.2 Storage Service Integration

The `ArtifactStorageService` remains the backbone for data persistence between stages.

```python
# Save Draft
await storage.save_artifact(session_id, "draft", "qa_plan", plan_content, metadata)

# Save Evaluation
await storage.save_artifact(session_id, "evaluate", "evaluation", eval_content, metadata)
```

#### 5.3 Streaming Support

Real-time feedback is critical. The orchestrator uses `Runner.run_streamed()` to pipe events from the `QAPlanDraftAgent` (which might arguably be slow due to multiple tool calls) back to the UI.

---

### 6. Modules Overview

| Module                     | Purpose                                                                                      | Status   |
| :------------------------- | :------------------------------------------------------------------------------------------- | :------- |
| **Orchestrator**           | `process_qa_plan_request.py`. Manages the pipeline (Guardrails -> Draft -> Eval -> Publish). | New      |
| **InputGuardrails**        | Validates input (URL whitelist, work relevance).                                             | New      |
| **QAPlanDraftAgent**       | Armed with MCPs. draft generation.                                                           | New      |
| **QAPlanRefactorAgent**    | Updates plan based on feedback.                                                              | New      |
| **WriteToConfluenceAgent** | Publishes to Confluence using MCP.                                                           | New      |
| **StorageService**         | Manages local/RAG artifacts.                                                                 | Existing |

### 7. Implementation Roadmap

1.  **Infrastructure**: Setup `MCPServerStdio` configuration and `ArtifactStorageService`.
2.  **Draft Agent**: Implement `QAPlanDraftAgent` with Atlassian + GitHub MCPs. Verify tool access.
3.  **App Workflow**: Connect Guardrails -> Draft -> Storage.
4.  **Eval & Refine**: Implement `EvaluationAgent` and `RefactorAgent` loop.
5.  **Publish**: Implement `WriteToConfluenceAgent` with MCP write tools.
6.  **UI/Streaming**: Expose via WebSocket with streaming events.

---

### 8. Open Questions / Risks (Self-Answered)

1.  **Docker Compatibility with MCP**: `MCPServerStdio` requires starting subprocesses (e.g., `uvx`). Ensure the container image includes necessary runtimes (Node.js/Python/uv).
2.  **Context Window**: Feeding raw Jira tickets and PR diffs can consume large context.
    - _Mitigation_: The Drafting Agent prompt should instruct it to extract _summaries_ or focused key points, or use specific MCP tools that return concise data.
3.  **Latency**: Sequential tool calling by one agent might be slower than parallel specialized agents.
    - _Mitigation_: The simplicity / reduced maintenance outweighs the speed cost for MVP. If needed, we can split the Draft Agent later.
