# Artifact Tools Vague Match TDD Design

## 1. Objective

Enhance the `LocalFileStorageService` to support vague matching for artifacts. Currently, `artifact_exists` and `load_artifact` require the artifact filename to exactly match the `document_type` (e.g., `qa_plan.md` for `document_type="qa_plan"`). The goal is to allow loading files that *contain* the `document_type` in their filename (e.g., `20231027_qa_plan.md` for `document_type="qa_plan"`).

## 2. Requirements

- **Vague Matching**: If an exact match for `{document_type}.md` (or `.json`) is not found, search for any file in the session directory that contains `{document_type}` in its name.
- **Priority**: Exact matches should take precedence over vague matches.
- **Extensions**: Respect valid extensions (`.md` or `.json` based on type).
- **Interface**: The `ArtifactStorageService` interface (and `local_file_storage.py` implementation) should remain compatible with existing callers. `document_type` validation still applies to the *input* type.

## 3. Implementation Plan

### 3.1 Modify `LocalFileStorageService` in `qm_app/services/qa_service/qa_plan_service/storage/local_file_storage.py`

1.  **Add `_sync_find_artifact_path` (Helper)**:
    -   A synchronous helper (to be run in thread) that logic:
        -   Construct exact path. If exists, return it.
        -   If not, iterate through files in `session_dir` with valid extensions.
        -   Return the first file path where `filename` contains `document_type`.
        -   Return `None` if not found.

2.  **Update `artifact_exists`**:
    -   Use `_sync_find_artifact_path`.
    -   Return `True` if path found, `False` otherwise.

3.  **Update `load_artifact`**:
    -   Use `_sync_find_artifact_path`.
    -   If path found, read content.
    -   If not found, raise `FileNotFoundError`.

4.  **Update `load_artifact_stream`**:
    -   Use `_sync_find_artifact_path`.

5.  **Update `delete_artifact`**:
    -   Use `_sync_find_artifact_path`.

6.  **Update `get_artifact_size`**:
    -   Use `_sync_find_artifact_path`.

### 3.2 Impact Analysis

-   **`save_artifact`**: Remains unchanged. It always saves with exact name or user-provided filename from metadata.
-   **`metadata.json`**: Metadata tracking keys are `document_type` (e.g., "qa_plan"). If we load `prefix_qa_plan.md` via `document_type="qa_plan"`, we are decoupling the internal storage filename from the logical document type. This is acceptable for read operations.

## 4. Test Strategy

We will use existing tests for `LocalFileStorageService` as a base and add specific test cases for vague matching.

### 4.1 Test Cases

1.  **`test_artifact_exists_vague_match`**:
    -   Setup: Create file `prefix_qa_plan.md`.
    -   Action: Call `artifact_exists(..., document_type="qa_plan")`.
    -   Assert: Returns `True`.

2.  **`test_load_artifact_vague_match`**:
    -   Setup: Create file `prefix_qa_plan.md` with content.
    -   Action: Call `load_artifact(..., document_type="qa_plan")`.
    -   Assert: Returns correct content.

3.  **`test_exact_match_priority`**:
    -   Setup: Create `qa_plan.md` and `prefix_qa_plan.md`.
    -   Action: Call `load_artifact(..., document_type="qa_plan")`.
    -   Assert: Returns content of `qa_plan.md`.

4.  **`test_vague_match_fails_if_no_match`**:
    -   Setup: Create `other_file.md`.
    -   Action: Call `load_artifact(..., document_type="qa_plan")`.
    -   Assert: Raises `FileNotFoundError`.

5.  **`test_artifact_exists_fails_if_no_match`**:
    -   Setup: Create `other_file.md`.
    -   Action: Call `artifact_exists(..., document_type="qa_plan")`.
    -   Assert: Returns `False`.

## 5. File Locations

-   **Implementation**: `qm_app/services/qa_service/qa_plan_service/storage/local_file_storage.py`
-   **Tests**: Create new test file `qm_app/services/qa_service/qa_plan_service/storage/tests/test_vague_matching.py` (assuming tests location, need to verify).

## 6. Verification Steps

1.  Run the newly created tests.
2.  Verify no regressions in existing storage tests.
