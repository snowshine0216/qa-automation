# Review Results: Draft Agent TDD Design 

**Design Document**: `qm_app/services/qa_service/qa_plan_service/docs/4_DRAFT_AGENT_TDD_DESIGN.md`
**Review Date**: 2026-01-26

---

## 1. Refactor Summary

### Logic & Maintainability
*   **Code Duplication (POLISH)**: The `process_request` and `process_request_stream` methods in `QAPlanOrchestrator` share identical setup logic for MCP servers and agent creation. While the `async with` context managers make extraction difficult, verify if a context-manager generator or a helper function like `_create_runnable_agent_context()` could reduce this code duplication.
*   **Model Organization (POLISH)**: `SaveArtifactInput` and `SaveArtifactOutput` are currently located in `models/draft_agent.py`. If other agents (e.g., a future `RefinementAgent`) need to save artifacts, these should be moved to a shared model file (e.g., `models/artifact.py`) to prevent circular imports or duplication.
*   **Hardcoded Paths (POLISH)**: The prompt file path `qa_plan_prompt/draft_agent.yaml` is hardcoded in the module. Consider moving this to a configuration constant or the service config if it might change.

### Context7 Best Practices
*   **Pydantic Usage**: The design correctly uses Pydantic for tool inputs (`SaveArtifactInput`) and internal data transfer (`DraftAgentContext`), aligning with the style guide.
*   **Type Hinting**: All proposed functions have proper type hints.

---

## 2. Risk Report

### Performance & Scalability
*   **Process Overhead (MODERATE)**: The design instantiates new MCP server connections (via `create_github_mcp`, etc.) for *every* request. Since MCP usually runs over stdio (subprocesses), high concurrent request volume could lead to process exhaustion.
    *   *Mitigation*: Ensure the underlying MCP implementation is lightweight or consider a server-side pool if load increases.
*   **Context Window (MODERATE)**: The agent instruction "Use github MCP tools to analyze implementation" is broad. On a large codebase, the agent might fill the context window quickly if it inadvertently reads large files or too many files.
    *   *Mitigation*: Strengthen system prompt instructions to prioritize `search_code` and `list_files` over `read_file`, and perhaps add a token usage guardrail or truncated output for file reading tools.

### Safety
*   **Stdio Interference**: The use of `StdioRedirectContext` is a crucial safety measure for MCP over stdio. This is correctly implemented.

---

## 3. Test Verification

### Coverage Analysis
*   **Happy Path**: Covered. `test_create_draft_agent`, `test_draft_agent_runs_with_mcp`, etc.
*   **Negative Path**: Covered. `test_mcp_server_timeout`, `test_save_artifact_failure`.
*   **Edge Cases**: Covered. Empty input, large context.

### Missing / Recommended Tests
*   **Tool Error Handling**: Add a test case specifically where `save_artifact` throws an exception to ensure the Agent catches it (or the orchestrator handles the crash gracefully).
*   **Streaming Interruption**: Add a test case for `step 3` (streaming) where the client disconnects or the stream is interrupted, ensuring `async with` blocks still close the MCP servers properly.

---

## 4. Debug Guide

A dedicated debug playground has been designed to facilitate rapid feedback.

*   **File**: `qm_app/services/qa_service/qa_plan_service/tests/debug_playground_draft_agent.py`
*   **Purpose**: Standalone execution of the Draft Agent with real MCP server connections.
*   **Execution**:
    ```bash
    source .venv/bin/activate
    DJANGO_SETTINGS_MODULE=quality_management.settings \
    python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_draft_agent
    ```
