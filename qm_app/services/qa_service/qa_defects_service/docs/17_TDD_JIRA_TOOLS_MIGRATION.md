# TDD Plan: Jira Tools Migration

| Field | Value |
|:------|:------|
| **Created** | 2026-01-24 |
| **Status** | Draft |
| **Scope** | Tool Migration + Model Relocation |

---

## 1. Overview

### 1.1 Objective

Migrate Jira-related tools from `qa_defects_service/tools/standard_tools.py` to `jira_service/tools/`.

**Goals:**
- Service Cohesion: Jira tools live with Jira service
- Separation of Concerns: Each service owns its tools and models
- Maintainability: Easier to locate, modify, and test
- Reusability: Jira tools usable without importing qa_defects_service

### 1.2 Scope

#### **Items to Migrate**

| Item | Current Location | Target |
|:-----|:-----------------|:-------|
| `fetch_issue_keys_by_jql_tool` | standard_tools.py L52-112 | `jira_service/tools/jql_search_tool.py` |
| `batch_extract_jira_content_tool` | L115-242 | `jira_service/tools/content_extract_tool.py` |
| `extract_issue_key_from_jira_url_tool` | L582-630 | `jira_service/tools/url_extract_tool.py` |
| `JqlSearchResult` | qa_defects_tool_models.py | `jira_service/tools/models.py` |
| `JiraContentItem` | qa_defects_tool_models.py | `jira_service/tools/models.py` |
| `BatchJiraContentResult` | qa_defects_tool_models.py | `jira_service/tools/models.py` |
| `IssueKeyExtractResult` | qa_defects_tool_models.py | `jira_service/tools/models.py` |

#### **Out of Scope**
- `fetch_defect_context_tool` (stays as consolidation tool)
- Unified context helpers (stay with fetch_defect_context_tool)
- `DefectContextItem`, `BatchDefectContextResult` (QA-specific models)

---

## 2. Target Architecture

### 2.1 File Structure

```
jira_service/
├── tools/                       # NEW FOLDER
│   ├── __init__.py              # Exports tools and models
│   ├── jql_search_tool.py       # fetch_issue_keys_by_jql_tool
│   ├── content_extract_tool.py  # batch_extract_jira_content_tool
│   ├── url_extract_tool.py      # extract_issue_key_from_jira_url_tool
│   └── models.py                # Jira tool models
├── jira_search_service.py       # (existing)
├── jira_content_service.py      # (existing)
└── models/                      # (existing)
```

### 2.2 Dependencies

```
jira_service/tools/jql_search_tool.py
└── jira_service.jira_search_service.JiraSearchService

jira_service/tools/content_extract_tool.py
└── jira_service.jira_content_service.JiraContentService

jira_service/tools/url_extract_tool.py
└── (pure regex, no dependencies)
```

---

## 3. Module Specifications

### 3.1 `jira_service/tools/models.py`

**JqlSearchResult:**
- `issue_keys: List[str]` - Matching issue keys
- `total: int` - Total matches
- `truncated: bool` - If results were capped
- `jql_query: str` - The executed query
- `success: bool`, `error_message: Optional[str]`

**JiraContentItem:**
- `issue_key`, `summary`, `description` - Core fields
- `status`, `priority`, `issue_link` - Metadata
- `comments: List[str]`, `pr_urls: List[str]` - Related data
- `assignee`, `reporter`, `fix_versions`, `labels` - Additional fields
- `resolution`, `issue_type`, `components`
- `success: bool`, `error_message: Optional[str]`

**BatchJiraContentResult:**
- `items: List[JiraContentItem]`
- `total_requested`, `successful_count`, `failed_count`
- `all_pr_urls: List[str]`
- `success: bool`, `error_message: Optional[str]`

**IssueKeyExtractResult:**
- `issue_key: Optional[str]`
- `original_url: str`
- `success: bool`, `error_message: Optional[str]`

### 3.2 `jira_service/tools/jql_search_tool.py`

```python
async def fetch_issue_keys_by_jql_tool(
    jql: str,
    max_results: Optional[int] = None,
) -> JqlSearchResult:
    """Execute JQL query to retrieve Jira issue keys."""
```

### 3.3 `jira_service/tools/content_extract_tool.py`

```python
async def batch_extract_jira_content_tool(
    issue_keys: List[str],
) -> BatchJiraContentResult:
    """Extract content from multiple Jira issues in parallel."""
```

### 3.4 `jira_service/tools/url_extract_tool.py`

```python
def extract_issue_key_from_jira_url_tool(
    url: str,
) -> IssueKeyExtractResult:
    """Extract Jira issue key from a Jira URL."""
```

### 3.5 `jira_service/tools/__init__.py`

Re-exports all tools and models for clean imports.

---

## 4. Migration Steps

### Phase 1: Create Folder Structure
```bash
mkdir -p jira_service/tools
touch jira_service/tools/__init__.py
```

### Phase 2: Create New Files
1. Create `jira_service/tools/models.py`
2. Create `jira_service/tools/jql_search_tool.py`
3. Create `jira_service/tools/content_extract_tool.py`
4. Create `jira_service/tools/url_extract_tool.py`
5. Create `jira_service/tools/__init__.py`

### Phase 3: Update standard_tools.py
```python
# Update imports to use new location
from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql_tool,
    batch_extract_jira_content_tool,
    extract_issue_key_from_jira_url_tool,
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
)
```

### Phase 4: Remove Migrated Code
- Remove Lines 47-112 (JQL tool)
- Remove Lines 115-242 (Content tool)  
- Remove Lines 577-630 (URL extract tool)
- Keep tools in `__all__` (re-exported)

### Phase 5: Add Backward Compatibility
Add re-exports in `qa_defects_tool_models.py`:
```python
from qm_app.services.jira_service.tools.models import (
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
)
```

---

## 5. Test Strategy

### 5.1 Test Location
`jira_service/tests/test_jira_tools.py`

### 5.2 Test Cases

#### JQL Search Tool Tests

| Type | Test | Expected |
|:-----|:-----|:---------|
| Happy | Valid JQL | JqlSearchResult with issue keys |
| Happy | Empty results | Empty list, success=True |
| Negative | Invalid JQL syntax | success=False with error |
| Negative | JQL too long (>2000 chars) | success=False with error |
| Edge | max_results caps results | truncated=True |

#### Content Extract Tool Tests

| Type | Test | Expected |
|:-----|:-----|:---------|
| Happy | Single issue | BatchResult with 1 item |
| Happy | Multiple issues | All items returned |
| Happy | Empty list | Empty success result |
| Negative | Non-existent issue | Item with success=False |
| Edge | Mixed results | Correct counts |

#### URL Extract Tool Tests

| Type | Test | Expected |
|:-----|:-----|:---------|
| Happy | /browse/PROJ-123 URL | Extracts PROJ-123 |
| Happy | /issues/PROJ-123 URL | Extracts PROJ-123 |
| Happy | selectedIssue param | Extracts issue key |
| Negative | No issue key in URL | success=False |
| Edge | Lowercase issue key | Uppercased result |

---

## 6. Verification Checklist

| # | Item | Command |
|:--|:-----|:--------|
| 1 | New tests pass | `pytest jira_service/tests/test_jira_tools.py` |
| 2 | Existing tests pass | `pytest qa_defects_service/tests/test_standard_tools.py` |
| 3 | Import from new location | Manual test |
| 4 | Import from old location | Manual test (backward compat) |
| 5 | fetch_defect_context_tool works | Integration test |

---

## 7. Post-Migration standard_tools.py Structure

After both migrations, `standard_tools.py` will contain:

```python
"""
QA Defects Service - Standard Tools (Phase 2)

This file now re-exports tools from their respective service locations
and contains the unified context tool that orchestrates across services.
"""

# Re-export from github_service
from qm_app.services.github_service.tools import (
    fetch_multiple_prs_tool,
    GitHubPRItem,
    BatchPRResult,
)

# Re-export from jira_service
from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql_tool,
    batch_extract_jira_content_tool,
    extract_issue_key_from_jira_url_tool,
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
)

# Unified context tool (stays here as orchestration)
from agents import function_tool


async def fetch_defect_context_tool(...) -> BatchDefectContextResult:
    """Orchestrates Jira + GitHub tools."""
    ...

# Helper functions for unified context
def normalize_tool_result(...): ...
def _extract_all_pr_urls(...): ...
def _build_pr_lookup_map(...): ...
def _join_prs_to_issue(...): ...
def _calculate_join_statistics(...): ...

__all__ = [
    "fetch_issue_keys_by_jql_tool",
    "batch_extract_jira_content_tool",
    "fetch_multiple_prs_tool",
    "extract_issue_key_from_jira_url_tool",
    "fetch_defect_context_tool",
]
```

---

## 8. Open Questions

| # | Question | Resolution |
|:--|:---------|:-----------|
| 1 | Create jira_service/tools folder first? | Yes, folder needs to be created |
| 2 | Order of migration (GitHub or Jira first)? | Refactor Jira first|
| 3 | Deprecation warnings for old paths? | remove all old paths|
