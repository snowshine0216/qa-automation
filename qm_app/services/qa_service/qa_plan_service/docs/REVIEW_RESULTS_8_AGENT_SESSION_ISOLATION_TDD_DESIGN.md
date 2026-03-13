# Review Results: Agent Session Isolation TDD Design

## 1. Refactor Summary (Logic & Maintainability)

The design introduces a clear separation of concerns by isolating agent sessions. The proposed implementation is largely clean, but there are opportunities for DRY improvements and consistency.

- **DRY Violation in Session Factory**: `create_agent_session` and `create_agent_scoped_session` duplicate the configuration loading and engine retrieval logic.
  - _Recommendation_: Extract a private helper `_get_session_dependencies(config)` or `_create_session_from_id(session_id, config)` that both public functions call.
- **Missing Context Manager**: The existing `session_manager.py` includes `managed_agent_session`. The design does not mention this.
  - _Action_: Verify if `managed_agent_session` is still needed. If so, update the design to include an agent-scoped version (e.g., `managed_agent_scoped_session`).
- **Namespace Clarity**: `build_agent_session_id` uses `::` as a separator. This is a standard and robust choice.
- **Backward Compatibility**: The design correctly maintains `create_agent_session` for existing code paths, preventing breaking changes.

## 2. Risk Report (Performance & Scalability)

- **Impact on Database**:
  - **Row Growth**: The number of rows in `qm_app_qa_plan_agent_sessions` will triple (Draft + Eval + Refactor for each workflow).
    - _Assessment_: MODERATE. Ensure the table has an index on `session_id`. Standard B-tree index on primary key `session_id` (string) handles this well.
  - **Connection Pooling**: The design correctly reuses `get_cached_engine`, ensuring that multiple `SQLAlchemySession` objects share the same underlying connection pool. This avoids connection leaks.
- **Memory Usage**:
  - **Statelessness**: The functions are pure or use cached components, leading to minimal memory overhead.
- **Safety**:
  - **Isolation**: The primary goal is achieved. Session pollution is effectively eliminated by the namespace strategy.

## 3. Test Verification

The design proposes a comprehensive test strategy in `tests/test_agent_session_isolation/`.

- **Happy Path**: Covered (TC-01, TC-02, TC-03, TC-06).
- **Negative Path**: TC-05 (Non-namespaced ID) covers basic negative cases.
  - _Gap_: Add a test case for `parse_agent_session_id` with malformed strings (e.g., "id::invalid_type").
- **Edge Cases**:
  - _Gap_: What happens if `clear_agent_session_history` is called on a session that doesn't exist? (Should be no-op/safe, but worth testing).
- **Integration**: TC-07 and TC-08 cover the core integration requirement (Isolation vs Shared Artifacts).

## 4. Debug Guide

The design mentions `debug_playground.py`. To make this effective:

- **Location**: `qm_app/services/qa_service/qa_plan_service/tests/test_agent_session_isolation/debug_playground.py`
- **Requirement**: This playground should instantiate all three agents (Draft, Eval, Refactor) and run a mini-simulation where they attempt to read each other's history (and fail to do so), proving isolation in a live environment.

## 5. Next Steps

1.  **Refactor**: Extract shared logic in `session_manager.py` before implementing.
2.  **Update Design**: Explicitly handle `managed_agent_session`.
3.  **Implement**: Proceed with TDD starting with `test_session_id_functions.py`.
