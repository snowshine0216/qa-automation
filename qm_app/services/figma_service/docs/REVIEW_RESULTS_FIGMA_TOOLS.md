# Code Review Results: Figma Tools TDD Plan

**Target**: `qm_app/services/figma_service/docs/FIGMA_TOOLS_TDD_PLAN.md`
**Date**: 2026-01-24
**Reviewer**: Code Review Orchestrator

## 1. Refactor Summary (Logic & Maintainability)

The TDD plan demonstrates a solid understanding of the requirements and adheres well to the project's coding standards.

*   **Strengths**:
    *   **Functional Style**: The explicit use of pure helper functions like `_flatten_nodes` and `_node_to_summary` is excellent for testability and maintainability.
    *   **Separation of Concerns**: Moving models to `models.py` avoids circular dependencies and keeps the tool logic clean.
    *   **DRY Compliance**: effectively wraps the existing `FigmaService` without duplicating core logic.
    *   **Error Handling**: The strategy to return `success: bool` instead of raising exceptions is crucial for agent reliability.

*   **Refactor Recommendations**:
    *   **OpenAI Client Initialization**: Ensure `ensure_openai_client_initialized` is called within the tool or the setup documentation is very strict about it. The plan mentions it in design principles but the code skeleton doesn't explicitly show it inside the tool function (which is fine if handled globally, but worth noting).

## 2. Risk Report (Performance & Scalability)

### CRITICAL
*   **O(N*M) Complexity in Node Transformation**:
    *   **Location**: `qm_app/services/figma_service/tools/fetch_design_metadata_tool.py` -> `_node_to_summary`
    *   **Issue**: The code checks `if node.id in renderable_ids:` where `renderable_ids` is typed as a `List[str]`. This is an O(N) operation. Since this is done for every node in the tree (M nodes), the total complexity is O(M*N). For large Figma files with thousands of nodes, this will be slow.
    *   **Fix**: Convert `renderable_ids` to a `set` before passing it to the transformation functions to achieve O(1) lookups and O(M) total complexity.

### MODERATE
*   **Potential N+1 API Calls**:
    *   **Location**: `fetch_figma_node_image_tool`
    *   **Issue**: The tool only accepts a single `node_id`. If an agent needs to retrieve images for 5 distinct nodes, it must invoke the tool 5 times, incurring network latency and service overhead 5 times.
    *   **Fix**: Modify `fetch_figma_node_image_tool` to accept `node_ids: List[str]` and return a list of results, or create a batch variant. This resolves the "Open Question #1" in the affirmative.

## 3. Test Verification (Verification & Testability)

*   **Coverage**:
    *   **Happy Path**: Well covered (metadata fetch, single image fetch).
    *   **Negative Path**: Auth errors, invalid IDs, missing nodes are covered.
    *   **Edge Cases**: Empty files, large files are listed.
*   **Debug Guide**:
    *   `debug_playground.py` is correctly included and provides a good manual verification loop.
*   **Context7**:
    *   The plan correctly identifies the need for mocking `FigmaService` to isolate tool logic from network calls.

## 4. Action Plan

1.  **Optimization**: In `fetch_design_metadata_tool.py`, change signatures to accept `Set[str]` for `renderable_ids` or convert the list to a set at the start of `_transform_nodes_to_summaries`.
2.  **Enhancement**: Update `fetch_figma_node_image_tool` signature to support `node_ids: List[str]` or confirm that single-node fetching is strict design choice (though batch is recommended for performance).
3.  **Documentation**: Update the internal helper type hints to reflect the use of `Set`.

## 5. Signed Off
*   [x] Logic Review
*   [x] Performance Review
*   [x] Test Design Review
