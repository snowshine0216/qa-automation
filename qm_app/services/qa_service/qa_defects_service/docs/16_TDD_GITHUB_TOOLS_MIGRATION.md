# TDD Plan: GitHub Tools Migration

| Field | Value |
|:------|:------|
| **Created** | 2026-01-24 |
| **Status** | Draft |
| **Scope** | Tool Migration + Model Relocation |

---

## 1. Overview

### 1.1 Objective

Migrate GitHub-related tools from `qa_defects_service/tools/standard_tools.py` to `github_service/tools/`.

**Goals:**
- Service Cohesion: GitHub tools live with GitHub service
- Separation of Concerns: Each service owns its tools and models
- Maintainability: Easier to locate, modify, and test
- Reusability: GitHub tools usable without importing qa_defects_service

### 1.2 Scope

#### **Items to Migrate**

| Item | Current Location | Target |
|:-----|:-----------------|:-------|
| `fetch_multiple_prs_tool` | standard_tools.py L250-326 | `github_service/tools/fetch_prs_tool.py` |
| `_generate_file_change_summaries` | L329-341 | fetch_prs_tool.py |
| `_generate_commit_summaries` | L344-356 | fetch_prs_tool.py |
| `_build_base_pr_item` | L362-389 | fetch_prs_tool.py |
| `_compute_raw_data_token_count` | L392-405 | fetch_prs_tool.py |
| `_build_chunking_config` | L408-429 | fetch_prs_tool.py |
| `_apply_raw_data_enhancements` | L432-479 | fetch_prs_tool.py |
| `_create_successful_pr_item` | L482-512 | fetch_prs_tool.py |
| `_create_failed_pr_item` | L515-540 | fetch_prs_tool.py |
| `_transform_pr_data_list` | L543-559 | fetch_prs_tool.py |
| `_filter_excluded_pr_data_list` | L562-574 | fetch_prs_tool.py |
| `GitHubPRItem` | qa_defects_tool_models.py | `github_service/tools/models.py` |
| `BatchPRResult` | qa_defects_tool_models.py | `github_service/tools/models.py` |

#### **Out of Scope**
- `fetch_defect_context_tool` (stays as consolidation tool)
- Config models (`QADefectsGitHubConfig`) - QA-specific

---

## 2. Target Architecture

### 2.1 File Structure

```
github_service/
├── tools/
│   ├── __init__.py              # Exports tools and models
│   ├── fetch_prs_tool.py        # fetch_multiple_prs_tool + helpers
│   └── models.py                # GitHubPRItem, BatchPRResult
├── github_pr_service.py         # (existing)
└── models/                      # (existing)
```

### 2.2 Dependencies

```
github_service/tools/fetch_prs_tool.py
├── github_service.github_pr_service.GitHubPRService
├── configuration_service.get_config_service
├── qa_defects_service.models.qa_defects_config_models
│   ├── QADefectsGitHubConfig (imported, not moved)
│   └── QADefectsRawDataConfig (imported, not moved)
└── qa_defects_service.utils.pr_data_chunker (imported, not moved)
```

---

## 3. Module Specifications

### 3.1 `github_service/tools/models.py`

Define `GitHubPRItem` and `BatchPRResult` Pydantic models.

**Key Fields for GitHubPRItem:**
- `pr_url`, `title`, `body`, `state` - Core PR data
- `additions`, `deletions`, `changed_files` - Stats
- `changed_files_details`, `commits_summary` - LLM summaries
- `success`, `error_message` - Error handling
- `pr_data`, `raw_data_token_count`, `raw_data_chunks` - Raw data access

**Key Fields for BatchPRResult:**
- `items: List[GitHubPRItem]`
- `total_requested`, `successful_count`, `failed_count`, `excluded_count`
- `success`, `error_message`

### 3.2 `github_service/tools/fetch_prs_tool.py`

Contains `` decorated `fetch_multiple_prs_tool` and all helper functions.

### 3.3 `github_service/tools/__init__.py`

Re-exports tool and models for clean imports.

---

## 4. Migration Steps

### Phase 1: Create New Files
1. Create `github_service/tools/models.py`
2. Create `github_service/tools/fetch_prs_tool.py`
3. Create `github_service/tools/__init__.py`

### Phase 2: Update standard_tools.py
```python
# Update imports to use new location
from qm_app.services.github_service.tools import (
    fetch_multiple_prs_tool,
    GitHubPRItem,
    BatchPRResult,
)
```

### Phase 3: Remove Migrated Code
- Remove Lines 245-574 from standard_tools.py
- Keep tool in `__all__` (re-exported)

### Phase 4: Add Backward Compatibility
Add re-exports in `qa_defects_tool_models.py`:
```python
from qm_app.services.github_service.tools.models import GitHubPRItem, BatchPRResult
```

---

## 5. Test Strategy

### 5.1 Test Location
`github_service/tests/test_fetch_prs_tool.py`

### 5.2 Test Cases

| Type | Test | Expected |
|:-----|:-----|:---------|
| Happy | Single valid PR | BatchPRResult with 1 success |
| Happy | Multiple PRs | All items returned |
| Happy | Empty list | Empty success result |
| Happy | Duplicate URLs | Deduplicated |
| Negative | Invalid URL | Item with error |
| Negative | API error | Batch failure |
| Edge | Excluded author | Filtered from items |
| Edge | Mixed results | Correct counts |

---

## 6. Verification Checklist

| # | Item | Command |
|:--|:-----|:--------|
| 1 | New tests pass | `pytest github_service/tests/test_fetch_prs_tool.py` |
| 2 | Existing tests pass | `pytest qa_defects_service/tests/test_standard_tools.py` |
| 3 | Import from new location | Manual test |
| 4 | Import from old location | Manual test (backward compat) |
| 5 | Type checking | `mypy github_service/tools/` |
