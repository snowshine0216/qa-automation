# QA Defects Service - Tools Refactor: Unified Defect Context

## Document Metadata

- **Status**: Draft for Review
- **Created**: 2026-01-18
- **Related Documents**:
  - `2_DESIGN_TOOLS.md` (Original design)
  - `0_OVERALL_DESIGN.md` (Orchestration pattern)
  - `1_DESIGN_MODELS.md` (Data models)

---

## 1. Executive Summary

### Problem Statement

Currently, the QA Defects Service fetches Jira content and PR data separately, then passes both datasets to the LLM. The LLM must perform the joining logic to match PRs with their respective Jira issues. This approach has several drawbacks:

1. **Non-Determinism**: LLM-based joining is unreliable and may produce inconsistent results
2. **Token Waste**: Redundant data is sent to the LLM (e.g., PR URLs appear in both Jira content and PR data)
3. **Cognitive Load**: The LLM must understand the relationship between two separate data structures
4. **Error-Prone**: The LLM may miss PRs, duplicate PRs, or incorrectly associate PRs with issues

### Proposed Solution

Introduce a **unified defect context fetching tool** (`fetch_defect_context_tool`) that:

1. Fetches Jira content for all issue keys
2. Extracts PR URLs from Jira content
3. Fetches detailed PR data for all unique PR URLs
4. **Joins PR data back to Jira issues in Python** (deterministic)
5. Returns a list of `DefectContextItem` objects, each containing:
   - Complete Jira issue data
   - Related PR details already joined and ready for consumption

### Benefits

| Aspect              | Before (Separate Fetch)                  | After (Unified Context)                    |
| ------------------- | ---------------------------------------- | ------------------------------------------ |
| **Determinism**     | LLM performs join                        | Python performs join (100% deterministic)  |
| **Token Usage**     | High (redundant data)                    | Lower (pre-joined, deduplicated)           |
| **LLM Complexity**  | High (must understand 2 data structures) | Low (single unified structure)             |
| **Maintainability** | Join logic scattered in prompts          | Join logic centralized in one tool         |
| **Testing**         | Hard to test LLM join logic              | Easy to test Python join logic             |
| **Performance**     | N/A                                      | Enables parallel fetching with single join |

---

## 2. Current Architecture (Problem)

### 2.1 Current Data Flow

```mermaid
graph TD
    A[Orchestrator] -->|issue_keys| B[batch_extract_jira_content_tool]
    B -->|JiraContentResult| A
    A -->|Extract PR URLs| C[Python Loop]
    C -->|all_pr_urls| D[fetch_multiple_prs_tool]
    D -->|BatchPRResult| A
    A -->|Jira + PRs separate| E[LLM Agent]
    E -->|Must Join| F[DefectRisk Analysis]
```

### 2.2 Current Orchestrator Code (Problematic)

From `0_OVERALL_DESIGN.md`, lines 628-640:

```python
# Batch fetch Jira content (includes PR URLs extraction)
jira_content_result = await batch_extract_jira_content_tool(issue_keys)

# Extract all PR URLs from Jira content
all_pr_urls = []
for content in jira_content_result.items:
    all_pr_urls.extend(content.pr_urls)

# Fetch PR data in parallel (if any PR URLs found)
pr_data = None
if all_pr_urls:
    pr_data = await fetch_multiple_prs_tool(all_pr_urls)

# LLM now receives TWO separate data structures and must join them
```

**Problem**: The orchestrator fetches data, but the LLM must perform the join. The join logic is implicit in the LLM prompt, making it:

- Non-deterministic
- Hard to debug
- Not testable
- Prone to hallucination

### 2.3 Current Data Passed to LLM

```python
# Simplified example
batch_analyze_defects_tool(
    issue_keys=["BCDA-001", "BCDA-002"],
    jira_content=BatchJiraContentResult(items=[
        JiraContentItem(issue_key="BCDA-001", pr_urls=["https://github.com/org/repo/pull/123"]),
        JiraContentItem(issue_key="BCDA-002", pr_urls=["https://github.com/org/repo/pull/456"])
    ]),
    pr_data=BatchPRResult(items=[
        GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", ...),
        GitHubPRItem(pr_url="https://github.com/org/repo/pull/456", ...)
    ])
)
```

The LLM must:

1. Iterate through `jira_content.items`
2. For each item, look at `pr_urls`
3. Search `pr_data.items` to find matching PRs
4. Associate the correct PR data with each issue

This is **deterministic logic** that should be in Python, not delegated to an LLM.

---

## 3. Proposed Architecture (Solution)

### 3.1 New Data Flow

```mermaid
graph TD
    A[Orchestrator] -->|issue_keys| B[fetch_defect_context_tool]

    subgraph "fetch_defect_context_tool (Python Logic)"
        B -->|1. Fetch Jira| C[batch_extract_jira_content_tool]
        C -->|JiraContentResult| D[Extract PR URLs]
        D -->|all_pr_urls| E[fetch_multiple_prs_tool]
        E -->|BatchPRResult| F[Python Join Logic]
        C -->|JiraContentResult| F
        F -->|Build DefectContextItems| G[Return Unified Context]
    end

    G -->|BatchDefectContextResult| A
    A -->|Pre-joined contexts| H[LLM Agent]
    H -->|No Join Needed| I[DefectRisk Analysis]
```

### 3.2 Key Insight: Atomic Defect Context

The core idea is to create an **atomic unit of work** for the LLM:

```python
DefectContextItem = {
    "issue": JiraContentItem,        # The Jira issue
    "related_prs": [GitHubPRItem],   # PRs already matched and joined
}
```

The LLM receives a **self-contained dossier** for each defect, eliminating the need for cross-referencing.

---

## 4. Detailed Design

### 4.1 New Model: `DefectContextItem`

**Location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py`

```python
from pydantic import BaseModel, Field
from typing import List, Optional

class DefectContextItem(BaseModel):
    """
    A unified object containing the Jira issue and its resolved PR details.

    This is what the LLM should see: a complete, self-contained unit of work.
    No cross-referencing needed.

    Example:
        {
            "issue": JiraContentItem(issue_key="BCDA-001", ...),
            "related_prs": [
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", ...),
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/124", ...)
            ],
            "failed_pr_urls": [],
            "success": True
        }
    """
    issue: JiraContentItem = Field(
        ...,
        description="The Jira issue content"
    )
    related_prs: List[GitHubPRItem] = Field(
        default_factory=list,
        description="List of fully fetched GitHub PRs linked to this issue (already joined)"
    )
    failed_pr_urls: List[str] = Field(
        default_factory=list,
        description="List of PR URLs that failed to fetch (allows LLM to acknowledge missing data)"
    )
    success: bool = Field(
        True,
        description="Whether context assembly succeeded for this item"
    )
    error_message: Optional[str] = Field(
        None,
        description="Error message if context assembly failed"
    )

    @property
    def has_prs(self) -> bool:
        """Check if this defect has associated PRs."""
        return len(self.related_prs) > 0

    @property
    def pr_count(self) -> int:
        """Number of associated PRs."""
        return len(self.related_prs)

    @property
    def has_failed_prs(self) -> bool:
        """Check if any PRs failed to fetch."""
        return len(self.failed_pr_urls) > 0
```

### 4.2 New Model: `BatchDefectContextResult`

**Location**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py`

```python
class BatchDefectContextResult(BaseModel):
    """
    Result of fetch_defect_context_tool.

    Contains unified defect contexts (Jira + PRs) for multiple issues.
    """
    items: List[DefectContextItem] = Field(
        default_factory=list,
        description="List of unified defect contexts"
    )
    total_requested: int = Field(
        0,
        description="Number of issues requested"
    )
    successful_count: int = Field(
        0,
        description="Number of successfully assembled contexts"
    )
    failed_count: int = Field(
        0,
        description="Number of failed contexts"
    )

    # Enhanced join statistics
    total_unique_prs_fetched: int = Field(
        0,
        description="Total number of unique PRs fetched across all issues"
    )
    total_pr_associations: int = Field(
        0,
        description="Total number of PR-to-issue associations (may exceed unique PRs if PRs are shared)"
    )
    total_failed_prs: int = Field(
        0,
        description="Total number of PRs that failed to fetch"
    )
    avg_prs_per_issue: float = Field(
        0.0,
        description="Average number of PRs per issue (for performance monitoring)"
    )
    max_prs_per_issue: int = Field(
        0,
        description="Maximum number of PRs found on a single issue"
    )

    success: bool = Field(
        True,
        description="Whether the batch operation succeeded overall"
    )
    error_message: Optional[str] = Field(
        None,
        description="Error message if batch failed"
    )

    @property
    def successful_items(self) -> List[DefectContextItem]:
        """Get only successfully assembled contexts."""
        return [item for item in self.items if item.success]

    @property
    def failed_items(self) -> List[DefectContextItem]:
        """Get only failed contexts."""
        return [item for item in self.items if not item.success]

    def get_context_by_issue_key(self, issue_key: str) -> Optional[DefectContextItem]:
        """Get context for a specific issue key."""
        return next((item for item in self.items if item.issue.issue_key == issue_key), None)
```

### 4.3 New Tool: `fetch_defect_context_tool`

**Location**: `qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py`

```python
@function_tool
async def fetch_defect_context_tool(
    issue_keys: List[str] = Field(
        ...,
        description="List of Jira issue keys to fetch context for"
    ),
    include_prs: bool = Field(
        True,
        description="Whether to fetch and join PR data. Set to False to only fetch Jira content."
    )
) -> BatchDefectContextResult:
    """
    Fetches Jira content AND associated PR data, returning them as unified objects.

    This tool orchestrates the complete data gathering process:
    1. Fetches Jira content for all keys (parallel)
    2. Extracts all PR URLs from the Jira content
    3. Fetches details for all unique PR URLs (parallel, deduplicated) if include_prs=True
    4. **Joins PR details back to their respective Jira issues (Python logic)**

    Why this is better than separate fetch + LLM join:
    - Deterministic: Python join logic is 100% predictable
    - Efficient: Deduplicates PR URLs before fetching
    - Atomic: Each DefectContextItem is a complete unit of work
    - Testable: Join logic can be unit tested

    Note: Caching is NOT implemented at this level due to potentially large payload sizes.
    Lower-level caching (Jira service, GitHub service) is still active.

    Args:
        issue_keys: List of Jira issue keys (e.g., ["BCDA-7997", "BCDA-7998"])
        include_prs: Whether to fetch PR data (default: True). Set False for Jira-only analysis.

    Returns:
        BatchDefectContextResult containing unified DefectContextItems,
        where each item has its related PRs already joined.
    """
    if not issue_keys:
        return BatchDefectContextResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            total_unique_prs_fetched=0,
            total_pr_associations=0,
            total_failed_prs=0,
            avg_prs_per_issue=0.0,
            max_prs_per_issue=0,
            success=True
        )

    try:
        # ═══════════════════════════════════════════════════════════════
        # STEP 1: Fetch Jira Content (includes PR URL extraction)
        # ═══════════════════════════════════════════════════════════════
        jira_result = await batch_extract_jira_content_tool(issue_keys)

        if not jira_result.success:
            return BatchDefectContextResult(
                items=[],
                total_requested=len(issue_keys),
                successful_count=0,
                failed_count=len(issue_keys),
                success=False,
                error_message=f"Jira fetch failed: {jira_result.error_message}"
            )

        # ═══════════════════════════════════════════════════════════════
        # STEP 2: Extract ALL unique PR URLs from successful Jira items
        # ═══════════════════════════════════════════════════════════════
        all_pr_urls = []
        for item in jira_result.items:
            if item.success:
                all_pr_urls.extend(item.pr_urls)

        # Deduplicate while preserving order
        unique_pr_urls = list(dict.fromkeys(all_pr_urls))

        # ═══════════════════════════════════════════════════════════════
        # STEP 3: Fetch PR Data (if any PR URLs found AND include_prs=True)
        # ═══════════════════════════════════════════════════════════════
        pr_map: Dict[str, GitHubPRItem] = {}
        failed_pr_urls_set: Set[str] = set()

        if unique_pr_urls and include_prs:
            # Use proper tool invocation format
            result = await fetch_multiple_prs_tool.on_invoke_tool(
                ctx=None,
                input=json.dumps({"pr_urls": unique_pr_urls})
            )
            pr_result = json.loads(result) if isinstance(result, str) else result

            if pr_result.get("success"):
                # Convert to map for O(1) lookup during join
                # Also track failed PRs
                for pr_item in pr_result.get("items", []):
                    if pr_item.get("success"):
                        pr_map[pr_item["pr_url"]] = pr_item
                    else:
                        failed_pr_urls_set.add(pr_item["pr_url"])

        # ═══════════════════════════════════════════════════════════════
        # STEP 4: JOIN Logic (Python Determinism)
        # ═══════════════════════════════════════════════════════════════
        # For each Jira issue, find all related PRs by URL matching
        unified_items = []
        total_pr_associations = 0
        pr_counts_per_issue = []

        for jira_item in jira_result.items:
            related_prs = []
            failed_prs_for_issue = []

            if jira_item.success and include_prs:
                # Join: Find PRs that match this issue's PR URLs
                for pr_url in jira_item.pr_urls:
                    if pr_url in pr_map:
                        related_prs.append(pr_map[pr_url])
                        total_pr_associations += 1
                    elif pr_url in failed_pr_urls_set:
                        failed_prs_for_issue.append(pr_url)

            pr_counts_per_issue.append(len(related_prs))

            # Create unified context item
            unified_items.append(
                DefectContextItem(
                    issue=jira_item,
                    related_prs=related_prs,
                    failed_pr_urls=failed_prs_for_issue,
                    success=jira_item.success,
                    error_message=jira_item.error_message
                )
            )

        # ═══════════════════════════════════════════════════════════════
        # STEP 5: Calculate Join Statistics & Return Unified Result
        # ═══════════════════════════════════════════════════════════════
        successful_count = sum(1 for item in unified_items if item.success)
        failed_count = len(unified_items) - successful_count

        # Calculate enhanced statistics
        avg_prs = sum(pr_counts_per_issue) / len(pr_counts_per_issue) if pr_counts_per_issue else 0.0
        max_prs = max(pr_counts_per_issue) if pr_counts_per_issue else 0

        result = BatchDefectContextResult(
            items=unified_items,
            total_requested=len(issue_keys),
            successful_count=successful_count,
            failed_count=failed_count,
            total_unique_prs_fetched=len(pr_map),
            total_pr_associations=total_pr_associations,
            total_failed_prs=len(failed_pr_urls_set),
            avg_prs_per_issue=round(avg_prs, 2),
            max_prs_per_issue=max_prs,
            success=True,
            error_message=None
        )

        return result

    except Exception as e:
        logger.error(f"Unified context fetch failed: {str(e)}")
        return BatchDefectContextResult(
            items=[],
            total_requested=len(issue_keys),
            successful_count=0,
            failed_count=len(issue_keys),
            total_unique_prs_fetched=0,
            total_pr_associations=0,
            total_failed_prs=0,
            avg_prs_per_issue=0.0,
            max_prs_per_issue=0,
            success=False,
            error_message=f"Unified context fetch failed: {str(e)}"
        )
```

### 4.4 Join Logic Explanation

The join operation is **deterministic** and follows SQL-like semantics:

```python
# Pseudo-SQL equivalent:
# SELECT jira.*, GROUP_CONCAT(prs.*)
# FROM jira_items AS jira
# LEFT JOIN pr_items AS prs ON prs.pr_url IN jira.pr_urls
# GROUP BY jira.issue_key
```

**Python Implementation**:

1. Build a `pr_map: Dict[str, GitHubPRItem]` for O(1) lookup
2. For each Jira issue:
   - Iterate through its `pr_urls` list
   - Lookup each URL in `pr_map`
   - Collect matching PRs into `related_prs` list
3. Create `DefectContextItem(issue=jira_item, related_prs=related_prs)`

**Edge Cases Handled**:

- **PR shared across multiple issues**: Same `GitHubPRItem` appears in multiple `DefectContextItem.related_prs`
- **PR URL in Jira but not fetched**: PR won't be in `pr_map`, so it's excluded from `related_prs`
- **PR URL failed to fetch**: Added to `failed_pr_urls` list for transparency
- **Issue has no PRs**: `related_prs` and `failed_pr_urls` are empty lists `[]`
- **Jira fetch failed for an issue**: `DefectContextItem.success=False` with error message
- **include_prs=False**: Skip PR fetching entirely, `related_prs` remains empty

---

## 4.5 Configuration Changes

### 4.5.1 Config Model Update

**File**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_config_models.py`

Add a new field to the appropriate config class (e.g., `QADefectsGitHubConfig` or create a new unified context config):

```python
@dataclass(frozen=True)
class QADefectsUnifiedContextConfig:
    """
    Configuration for unified defect context fetching.

    Attributes:
        include_prs: Whether to fetch PR data by default (can be overridden per-call)
    """
    include_prs: bool = True

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "QADefectsUnifiedContextConfig":
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        unified_context_config = config.get("unified_context", {})

        return cls(
            include_prs=unified_context_config.get("include_prs", True),
        )
```

### 4.5.2 YAML Configuration Update

**File**: `config/qa_defects_service.yaml`

Add a new section:

```yaml
# Unified context fetching configuration
unified_context:
  # Whether to fetch and join PR data by default
  # Can be overridden per-call with include_prs parameter
  include_prs: true
```

### 4.5.3 Usage in Tool

Update `fetch_defect_context_tool` to respect config:

```python
@function_tool
async def fetch_defect_context_tool(
    issue_keys: List[str] = Field(...),
    include_prs: Optional[bool] = Field(
        None,
        description="Override config default for PR fetching. If None, uses config value."
    )
) -> BatchDefectContextResult:
    # Load config
    config = QADefectsUnifiedContextConfig.from_config(config_service)

    # Use parameter if provided, otherwise use config default
    should_include_prs = include_prs if include_prs is not None else config.include_prs

    # ... rest of implementation
```

---

## 5. Migration Guide

### 5.1 Update Tool Models

**File**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py`

Add the two new models:

- `DefectContextItem`
- `BatchDefectContextResult`

**Note**: These models are already defined in the current `2_DESIGN_TOOLS.md` (lines 286-332), so this is just a formal adoption.

### 5.2 Update Standard Tools

**File**: `qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py`

Add the new `fetch_defect_context_tool` function (see Section 4.3).

**Note**: A placeholder version exists in `2_DESIGN_TOOLS.md` (lines 542-641). Replace with the enhanced version from this document.

### 5.3 Update Orchestrator

**File**: `qm_app/services/qa_service/qa_defects_service/orchestration/orchestrator.py`

**Before** (current code from `0_OVERALL_DESIGN.md`, lines 628-640):

```python
# Batch fetch Jira content (includes PR URLs extraction)
jira_content_result = await batch_extract_jira_content_tool(issue_keys)

# Extract all PR URLs from Jira content
all_pr_urls = []
for content in jira_content_result.items:
    all_pr_urls.extend(content.pr_urls)

# Fetch PR data in parallel (if any PR URLs found)
pr_data = None
if all_pr_urls:
    pr_data = await fetch_multiple_prs_tool(all_pr_urls)

# Now pass both to agent tools
batch_result = await batch_analyze_defects_tool(
    issue_keys=issue_keys,
    jira_content=jira_content_result,  # Separate data structure
    pr_data=pr_data,                    # Separate data structure
    focus_context=intent.focus_context,
)
```

**After** (unified approach):

```python
# Fetch unified defect contexts (Jira + PRs already joined)
defect_contexts = await fetch_defect_context_tool(issue_keys)

if not defect_contexts.success:
    return OrchestratorResult(
        success=False,
        error=defect_contexts.error_message
    )

# Now pass unified contexts to agent tools
batch_result = await batch_analyze_defects_tool(
    defect_contexts=defect_contexts,  # Single unified data structure
    focus_context=intent.focus_context,
)
```

**Benefits**:

- **Simplified**: One call instead of three (fetch Jira, extract URLs, fetch PRs)
- **Deterministic**: Join happens in Python, not in LLM
- **Cleaner**: Agent tools receive pre-joined data

### 5.4 Update Agent Tools

**File**: `qm_app/services/qa_service/qa_defects_service/tools/agent_tools.py`

Update `batch_analyze_defects_tool` signature:

**Before**:

```python
async def batch_analyze_defects_tool(
    issue_keys: List[str],
    jira_content: BatchJiraContentResult,
    pr_data: Optional[BatchPRResult],
    focus_context: Optional[str]
) -> DefectAnalysisBatch:
    # Agent must join jira_content and pr_data
    ...
```

**After**:

```python
async def batch_analyze_defects_tool(
    defect_contexts: BatchDefectContextResult,
    focus_context: Optional[str]
) -> DefectAnalysisBatch:
    # Agent receives pre-joined data
    for context in defect_contexts.successful_items:
        # context.issue has Jira data
        # context.related_prs has already-joined PR data
        ...
```

### 5.5 Update Agent Prompts[TODO]

**File**: `qm_app/services/prompt_templates/prompt_template_files/qa_defects_summarizer.yaml`

**Before** (LLM must perform join):

```yaml
You will receive:
1. Jira issue data with a list of PR URLs
2. A separate list of PR data

Your task:
1. Find the PRs associated with this issue by matching URLs
2. Analyze the issue and its PRs
...
```

**After** (LLM receives pre-joined data):

```yaml
You will receive a DefectContextItem containing:
- issue: Complete Jira issue data
- related_prs: PRs already matched to this issue

Your task:
1. Analyze the issue and its related PRs (already joined for you)
...
```

**Impact**: Simpler prompt, reduced token usage, no join logic needed.

---

## 6. Testing Strategy

### 6.1 Unit Tests for `fetch_defect_context_tool`

**File**: `qm_app/services/qa_service/qa_defects_service/tests/test_standard_tools.py`

Add the following test cases:

#### Test 1: Basic Join (1:1 Issue-PR Relationship)

```python
@pytest.mark.asyncio
async def test_fetch_defect_context_basic_join():
    """Test basic 1:1 join of issue to PR."""
    with patch("...batch_extract_jira_content_tool") as mock_jira, \
         patch("...fetch_multiple_prs_tool") as mock_prs:

        # Mock Jira response
        mock_jira.return_value = BatchJiraContentResult(
            items=[
                JiraContentItem(
                    issue_key="BCDA-001",
                    pr_urls=["https://github.com/org/repo/pull/123"],
                    success=True
                )
            ],
            success=True
        )

        # Mock PR response
        mock_prs.return_value = BatchPRResult(
            items=[
                GitHubPRItem(
                    pr_url="https://github.com/org/repo/pull/123",
                    title="Fix bug",
                    success=True
                )
            ],
            success=True
        )

        # Execute
        result = await fetch_defect_context_tool(["BCDA-001"])

        # Assert unified structure
        assert result.success is True
        assert len(result.items) == 1
        assert result.items[0].issue.issue_key == "BCDA-001"
        assert len(result.items[0].related_prs) == 1
        assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
        assert result.total_unique_prs_fetched == 1
        assert result.total_pr_associations == 1
```

#### Test 2: 1:N Join (One Issue, Multiple PRs)

```python
@pytest.mark.asyncio
async def test_fetch_defect_context_one_to_many():
    """Test 1:N join where one issue has multiple PRs."""
    with patch("...batch_extract_jira_content_tool") as mock_jira, \
         patch("...fetch_multiple_prs_tool") as mock_prs:

        mock_jira.return_value = BatchJiraContentResult(
            items=[
                JiraContentItem(
                    issue_key="BCDA-001",
                    pr_urls=[
                        "https://github.com/org/repo/pull/123",
                        "https://github.com/org/repo/pull/124"
                    ],
                    success=True
                )
            ],
            success=True
        )

        mock_prs.return_value = BatchPRResult(
            items=[
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", success=True),
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/124", success=True)
            ],
            success=True
        )

        result = await fetch_defect_context_tool(["BCDA-001"])

        assert len(result.items) == 1
        assert len(result.items[0].related_prs) == 2
        assert result.total_unique_prs_fetched == 2
        assert result.total_pr_associations == 2
```

#### Test 3: N:1 Join (Shared PR Across Issues)

```python
@pytest.mark.asyncio
async def test_fetch_defect_context_shared_pr():
    """Test N:1 join where multiple issues share the same PR."""
    with patch("...batch_extract_jira_content_tool") as mock_jira, \
         patch("...fetch_multiple_prs_tool") as mock_prs:

        # Two issues, both referencing the same PR
        mock_jira.return_value = BatchJiraContentResult(
            items=[
                JiraContentItem(
                    issue_key="BCDA-001",
                    pr_urls=["https://github.com/org/repo/pull/123"],
                    success=True
                ),
                JiraContentItem(
                    issue_key="BCDA-002",
                    pr_urls=["https://github.com/org/repo/pull/123"],
                    success=True
                )
            ],
            success=True
        )

        # Only ONE unique PR should be fetched
        mock_prs.return_value = BatchPRResult(
            items=[
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", success=True)
            ],
            success=True
        )

        result = await fetch_defect_context_tool(["BCDA-001", "BCDA-002"])

        assert len(result.items) == 2
        assert result.total_unique_prs_fetched == 1  # Only 1 unique PR fetched
        assert result.total_pr_associations == 2      # But 2 associations (one per issue)

        # Both issues should have the same PR in their related_prs
        assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
        assert result.items[1].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
```

#### Test 4: Empty PRs (Issue with No PRs)

```python
@pytest.mark.asyncio
async def test_fetch_defect_context_no_prs():
    """Test issue with no associated PRs."""
    with patch("...batch_extract_jira_content_tool") as mock_jira:

        mock_jira.return_value = BatchJiraContentResult(
            items=[
                JiraContentItem(
                    issue_key="BCDA-001",
                    pr_urls=[],  # No PRs
                    success=True
                )
            ],
            success=True
        )

        result = await fetch_defect_context_tool(["BCDA-001"])

        assert len(result.items) == 1
        assert len(result.items[0].related_prs) == 0
        assert result.total_unique_prs_fetched == 0
        assert result.total_pr_associations == 0
```

#### Test 5: Partial PR Fetch Failure

```python
@pytest.mark.asyncio
async def test_fetch_defect_context_partial_pr_failure():
    """Test graceful handling when some PRs fail to fetch."""
    with patch("...batch_extract_jira_content_tool") as mock_jira, \
         patch("...fetch_multiple_prs_tool") as mock_prs:

        mock_jira.return_value = BatchJiraContentResult(
            items=[
                JiraContentItem(
                    issue_key="BCDA-001",
                    pr_urls=[
                        "https://github.com/org/repo/pull/123",
                        "https://github.com/org/repo/pull/999"  # This one will fail
                    ],
                    success=True
                )
            ],
            success=True
        )

        # PR 999 failed to fetch
        mock_prs.return_value = BatchPRResult(
            items=[
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", success=True),
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/999", success=False, error_message="Not found")
            ],
            success=True  # Batch succeeds even if individual items fail
        )

        result = await fetch_defect_context_tool(["BCDA-001"])

        # Should only include successful PR
        assert len(result.items[0].related_prs) == 1
        assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
```

### 6.2 Integration Tests

Create end-to-end tests that verify the orchestrator works correctly with the unified tool:

```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_orchestrator_with_unified_context():
    """Integration test: orchestrator uses fetch_defect_context_tool."""
    # Real services (or well-mocked)
    result = await process_user_request("Analyze issue BCDA-7997")

    # Verify the orchestrator called fetch_defect_context_tool
    # and produced correct output
    assert result.success is True
    assert result.report is not None
```

---

## 7. Performance Considerations

### 7.1 Deduplication Efficiency

The unified tool deduplicates PR URLs **before** fetching:

```python
# Current approach (INEFFICIENT):
# If 10 issues all reference PR #123, fetch it 10 times

# Unified approach (EFFICIENT):
unique_pr_urls = list(dict.fromkeys(all_pr_urls))  # Deduplicate
pr_result = await fetch_multiple_prs_tool(unique_pr_urls)  # Fetch once
```

**Benefit**: Reduces GitHub API calls, especially when PRs are shared across multiple issues.

### 7.2 Parallel Fetching

The tool maintains parallel fetching of Jira and GitHub data:

```python
# Jira and GitHub fetches are still parallel within their respective tools
# The join happens AFTER both fetches complete
```

**Note**: For even better performance, we could parallelize Jira and PR fetching using `asyncio.gather`, but this would require refactoring the tool structure.

### 7.3 Token Usage Reduction

**Before** (separate data):

```json
{
  "jira_content": {
    "items": [
      {"issue_key": "BCDA-001", "pr_urls": ["https://github.com/org/repo/pull/123"], ...}
    ]
  },
  "pr_data": {
    "items": [
      {"pr_url": "https://github.com/org/repo/pull/123", "title": "Fix", ...}
    ]
  }
}
```

**After** (joined data):

```json
{
  "defect_contexts": [
    {
      "issue": {"issue_key": "BCDA-001", ...},
      "related_prs": [
        {"pr_url": "https://github.com/org/repo/pull/123", "title": "Fix", ...}
      ]
    }
  ]
}
```

**Savings**:

- No duplicate PR URLs (they appeared in both Jira content and PR data before)
- Cleaner structure = fewer tokens for structural overhead

**Estimated Token Reduction**: 10-20% for typical use cases with multiple PRs

---

## 8. Backward Compatibility

### 8.1 Deprecation Path

To maintain backward compatibility during migration:

1. **Keep existing tools** (`batch_extract_jira_content_tool`, `fetch_multiple_prs_tool`) for now
2. **Add new tool** (`fetch_defect_context_tool`) alongside them
3. **Update orchestrator** to use new tool
4. **Update agent tools** to accept new data structure
5. **Deprecate old approach** after validation

---

## 9. Design Decisions & Resolutions

### 9.1 Context-Level Caching ❌ REJECTED

**Decision**: Do NOT implement context-level caching for unified defect contexts.

**Rationale**:

- **Content Size**: Unified contexts (Jira issues + full PR data) can be very large
- **Cache Limits**: Exceeds reasonable cache payload sizes (typically 512KB limit)
- **Memory Pressure**: Would consume excessive Redis memory for short-lived data
- **Lower-Level Caching**: Jira and GitHub services already have their own caches

**Alternative**:

- Rely on existing service-level caches (Jira service, GitHub PR service)
- These cache individual issues/PRs, which are much smaller
- Join operation is fast (O(n) with hashmap lookup), re-joining is acceptable

### 9.2 PR Fetch Failure Handling ✅ IMPLEMENTED

**Decision**: Added `failed_pr_urls: List[str]` field to `DefectContextItem`.

**Rationale**:

- Allows LLM to acknowledge missing PR data in analysis
- Improves transparency ("2 PRs analyzed, 1 PR failed to fetch")
- Helps debug GitHub API issues

**Implementation**:

- Track failed PRs in `failed_pr_urls_set` during fetch
- For each issue, separate successful PRs from failed PR URLs
- LLM can mention: "Note: 1 PR could not be fetched"

### 9.3 Configurable PR Fetching ✅ IMPLEMENTED

**Decision**: Added `include_prs: bool = True` parameter to `fetch_defect_context_tool`.

**Rationale**:

- Use case: User only wants Jira analysis without PR details
- Reduces execution time and cost when PRs not needed
- Cache key includes this flag to avoid cache pollution

**Usage**:

```python
# Fetch with PRs (default)
context = await fetch_defect_context_tool(issue_keys=["BCDA-001"])

# Fetch Jira only (faster, cheaper)
context = await fetch_defect_context_tool(issue_keys=["BCDA-001"], include_prs=False)
```

### 9.4 Enhanced Join Statistics ✅ IMPLEMENTED

**Decision**: Added `total_failed_prs`, `avg_prs_per_issue`, and `max_prs_per_issue` to `BatchDefectContextResult`.

**Rationale**:

- Debugging: Identify issues with many PRs (performance bottlenecks)
- Monitoring: Track PR fetch success rate
- Optimization: Guide caching and batching strategies

**Statistics Exposed**:

```python
result.total_unique_prs_fetched  # How many unique PRs were fetched
result.total_pr_associations     # How many issue-PR links created
result.total_failed_prs          # How many PRs failed to fetch
result.avg_prs_per_issue         # Average PRs per issue (float)
result.max_prs_per_issue         # Max PRs on single issue (int)
```

### 9.5 Tool Invocation Format ✅ DOCUMENTED

**Decision**: Use `on_invoke_tool` with JSON serialization for tool calls.

**Format**:

```python
result = await extract_issue_key_from_jira_url_tool.on_invoke_tool(
    ctx=None,
    input=json.dumps({"url": url})
)
```

**Rationale**:

- Aligns with OpenAI Agents SDK tool invocation pattern
- Provides proper context management
- Enables better error handling and logging

### 9.6 Open Question: Parallelization ⏳ FUTURE CONSIDERATION

**Question**: Should we parallelize Jira and PR fetching?

**Current State**: PR fetch happens AFTER Jira fetch (sequential)

**Potential Improvement**: Use `asyncio.gather` to fetch both in parallel if we pre-extract URLs

**Trade-off**: More complex code vs. faster execution

**Decision**: Defer to Phase 2 optimization. Current sequential approach is simpler and easier to debug.

---

## 10. Implementation Checklist

- [x] **Phase 1: Models** (1-2 hours)
  - [x] Add `DefectContextItem` to `qa_defects_tool_models.py`
  - [x] Add `BatchDefectContextResult` to `qa_defects_tool_models.py`
  - [x] Write unit tests for model validation

- [x] **Phase 2: Tool Implementation** (3-4 hours)
  - [x] Implement `fetch_defect_context_tool` in `standard_tools.py`
  - [x] Write unit tests for join logic (all edge cases)
  - [x] Add integration tests

- [ ] **Phase 3: Orchestrator Update** (2-3 hours)
  - [ ] Update `process_user_request` to use `fetch_defect_context_tool`
  - [ ] Add feature flag for gradual rollout
  - [ ] Update error handling

- [ ] **Phase 4: Agent Tools Update** (2-3 hours)
  - [ ] Update `batch_analyze_defects_tool` signature
  - [ ] Update agent logic to use unified context
  - [ ] Update prompts to reflect new data structure

- [ ] **Phase 5: Testing & Validation** (3-4 hours)
  - [x] Run full test suite
  - [ ] Manual testing with real Jira issues
  - [x] Update `debug_playground.py` with manual test entry point
  - [ ] Performance benchmarking (token usage, execution time)
  - [ ] Validate with edge cases (shared PRs, no PRs, partial failures)

- [ ] **Phase 6: Documentation** (1-2 hours)
  - [ ] Update `2_DESIGN_TOOLS.md` with unified approach
  - [ ] Add changelog entry to `1_DESIGN_MODELS.md`
  - [ ] Update `0_OVERALL_DESIGN.md` orchestrator example
  - [ ] Create migration guide (this document)

- [ ] **Phase 7: Deprecation** (1-2 hours)
  - [ ] Mark old approach as deprecated
  - [ ] Remove old code after validation period
  - [ ] Clean up feature flag

**Total Estimated Effort**: 13-20 hours

---

## 11. Success Criteria

This refactor will be considered successful if:

1. ✅ **Determinism**: 100% of join operations produce identical results across runs
2. ✅ **Token Reduction**: 10-20% reduction in token usage for typical queries
3. ✅ **Test Coverage**: ≥95% coverage for `fetch_defect_context_tool`
4. ✅ **Performance**: No regression in overall execution time
5. ✅ **Maintainability**: Join logic is readable, testable, and well-commented
6. ✅ **Backward Compatibility**: Existing functionality works unchanged during migration

---

## 12. Changelog

| Date       | Change                                                                                             | Author        |
| ---------- | -------------------------------------------------------------------------------------------------- | ------------- |
| 2026-01-18 | Initial refactor plan created for review                                                           | TDD Architect |
| 2026-01-19 | Added PR failure handling, `include_prs` config, enhanced statistics, proper tool invocation       | TDD Architect |
| 2026-01-19 | Removed context-level caching due to payload size concerns (rely on service-level caching instead) | TDD Architect |

---

## Appendix A: Comparison Table

| Aspect               | Current (Separate Fetch)                                                             | Proposed (Unified Context)                   |
| -------------------- | ------------------------------------------------------------------------------------ | -------------------------------------------- |
| **Tool Calls**       | 3 calls: `batch_extract_jira_content_tool` + Python loop + `fetch_multiple_prs_tool` | 1 call: `fetch_defect_context_tool`          |
| **Join Logic**       | LLM prompt (non-deterministic)                                                       | Python (100% deterministic)                  |
| **Token Usage**      | High (redundant PR URLs)                                                             | Lower (deduplicated, pre-joined)             |
| **LLM Complexity**   | High (must understand 2 data structures + join)                                      | Low (single unified structure)               |
| **Testability**      | Hard (LLM join logic not unit-testable)                                              | Easy (Python join logic fully unit-testable) |
| **PR Deduplication** | None (fetches duplicate PRs)                                                         | Automatic (deduplicates before fetch)        |
| **Error Handling**   | Scattered (3 different error paths)                                                  | Centralized (single error handling in tool)  |
| **Debugging**        | Hard (must trace LLM reasoning)                                                      | Easy (Python code with explicit logic)       |
| **Maintainability**  | Low (join logic in prompts)                                                          | High (join logic in testable Python code)    |

---

## Appendix B: Example Usage Comparison

### Before (Current Approach)

```python
# Orchestrator
jira_content = await batch_extract_jira_content_tool(["BCDA-001", "BCDA-002"])
all_pr_urls = []
for item in jira_content.items:
    all_pr_urls.extend(item.pr_urls)
pr_data = await fetch_multiple_prs_tool(all_pr_urls)

# Agent receives TWO separate structures
batch_analyze_defects_tool(
    issue_keys=["BCDA-001", "BCDA-002"],
    jira_content=jira_content,
    pr_data=pr_data
)

# LLM Prompt must say:
"You receive Jira data and PR data separately. Match PRs to issues by URL."
```

### After (Unified Approach)

```python
# Orchestrator
defect_contexts = await fetch_defect_context_tool(["BCDA-001", "BCDA-002"])

# Agent receives ONE unified structure
batch_analyze_defects_tool(
    defect_contexts=defect_contexts
)

# LLM Prompt just says:
"You receive DefectContextItems. Each has issue data and related PRs already joined."
```

**Result**: Simpler code, clearer semantics, better testability.
