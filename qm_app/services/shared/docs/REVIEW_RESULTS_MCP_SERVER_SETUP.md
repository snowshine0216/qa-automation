# Review Results: MCP Server Setup Design

## 1. Refactor Summary (Logic & Maintainability)
**Status: APPROVED with Suggestions**

The design successfully addresses the goal of centralizing MCP server configuration and removing the deprecated YAML-based approach.

*   **DRY & Centralization**: The move to `services/shared/mcp_servers.py` eliminates code duplication across services. The factory pattern (`create_github_mcp`, `create_atlassian_mcp`) abstracts the complexity of environment variable setup effectively.
*   **Deprecation Strategy**: Section 3 (Deprecation Plan) clearly outlines a 4-phase approach to migrate from `qa_plan_service/config/mcp_config.py`, which ensures a smooth transition.
*   **SRP (Single Responsibility)**: Functional separation is clean:
    *   `mcp_servers.py`: Factory logic & Env resolution.
    *   `mcp_server_models.py`: Data definitions.
    *   `StdioRedirectContext`: IO safety.
*   **Stdio Safety**: The addition of `StdioRedirectContext` is a specific, well-thought-out fix for the "stdio interference" problem common in MCP servers.

**Suggestion**:
*   **Error Handling**: The `_build_*_env` functions raise `ValueError` for missing credentials. Ensure the consumer of these factories (e.g., the Agent Runner) catches these errors gracefully and provides a clear user-facing message, rather than crashing the application stack.

## 2. Risk Report (Performance & Scalability)
**Status: LOW RISK**

*   **Complexity**: The proposed operations are $O(1)$ (reading settings, instantiating objects). There are no expensive loops or recursive calls defined in this setup module.
*   **Resource Management**:
    *   The design uses `async with` context managers for server instances (`MCPServerStdio`). This is the correct pattern for ensuring subprocesses are terminated and file handles are closed, preventing zombie processes.
    *   **Lazy Initialization**: Servers are created on-demand, which saves resources when MCP tools are not in use.
*   **Concurrency**: The design assumes usage within an `asyncio` loop. Ensure that `StdioRedirectContext` (which is likely thread-local or process-global regarding `sys.stdout`) does not interfere if multiple agents are running in *parallel threads* (though asyncio usually runs in a single thread, so `sys.stdout` redirection is global).
    *   **Risk**: If multiple agents run concurrently in the same process, `redirect_stdout` redirects it for *all* of them. Since they all likely want to suppress stdout, this is acceptable, but be aware that valid `print` debugging from *other* async tasks will also be redirected to stderr during this context.

## 3. Test Verification (Verification & Testability)
**Status: ACTION REQUIRED**

*   **Coverage**: The test strategy (Section 9.1) covers Happy Paths, Negative Paths (missing creds), and specific Edge Cases (immutability).
*   **Mocking**: The plan relies heavily on mocking Django settings (`mock_github_settings`). This is good for unit tests.
*   **Missing Manual Verification (The Sandbox)**:
    *   **Issue**: While Section 7 lists `Usage Examples`, the design **does not explicitly plan for a `debug_playground.py`** file.
    *   **Requirement**: Per the `/test-review` workflow, a dedicated, committed playground file (e.g., `qm_app/services/shared/tests/debug_playground_mcp_factory.py`) is mandatory. This file should run the *actual* factories against *real* environment variables (no mocks) to verify that the `github-mcp-server` or `uvx` commands actually start successfully on the host machine.

## 4. Debug Guide
**Status: NEEDS UPDATE**

*   **Location**: Please add the following planned file to the design:
    *   `qm_app/services/shared/tests/debug_playground_mcp_factory.py`
*   **Purpose**: To verify that the host system has the necessary prerequisites (e.g., `uv`, `npx` if needed, `python`) and that the generated command definitions actually spawn a process.

---

### **Consolidated Recommendations**

1.  **[CRITICAL] Add Debug Playground**: Update the design to include a `debug_playground_mcp_factory.py`. This script should:
    *   Load real Django settings.
    *   Call `create_github_mcp()`.
    *   Print the generated command/env (masking secrets).
    *   Attempt to simple "ping" or start the context manager to prove the subprocess launches.
2.  **[POLISH] Clarify Stdout Redirection Scope**: Add a comment or docstring noting that `StdioRedirectContext` affects the global `sys.stdout` and should be used carefully in threaded environments (though fine for standard asyncio).
3.  **[POLISH] Logging**: Explicitly mention that while stdout is redirected, application logs should be sent to the standard Python `logging` facility (which should be configured to write to stderr or a file), so they aren't lost.
