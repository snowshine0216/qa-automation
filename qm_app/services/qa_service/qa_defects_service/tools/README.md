# QA Defects Service - Standard Tools

Phase 2 implementation of function tools for the QA Defects & Feature Risk Analysis System.

## Overview

This module provides function tools that wrap existing Jira and GitHub services for use with the OpenAI Agents SDK. These tools follow the `@function_tool` decorator pattern and are designed to:

- **Never crash the agent loop** - All exceptions are caught and returned as error responses
- **Support partial failures** - Batch operations return successful results even if some items fail
- **Provide structured outputs** - All tools return Pydantic models with consistent `success`/`error_message` fields

## Tools

### Jira Tools

#### `fetch_issue_keys_by_jql_tool`

Execute a JQL query to retrieve Jira issue keys.

**Usage:**

```python
from qm_app.services.qa_service.qa_defects_service.tools import fetch_issue_keys_by_jql_tool

# With an agent
agent = Agent(
    name="MyAgent",
    tools=[fetch_issue_keys_by_jql_tool],
    ...
)

# Or invoke directly for testing
import json
result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
    ctx=None,
    input=json.dumps({"jql": "project = BCDA AND issuetype = Defect", "max_results": 50})
)
```

**Parameters:**

- `jql` (str): JQL query string (max 2000 chars)
- `max_results` (int, optional): Maximum results to return

**Returns:** `JqlSearchResult`

---

#### `batch_extract_jira_content_tool`

Extract content from multiple Jira issues in parallel.

**Usage:**

```python
from qm_app.services.qa_service.qa_defects_service.tools import batch_extract_jira_content_tool

result = await batch_extract_jira_content_tool.on_invoke_tool(
    ctx=None,
    input=json.dumps({"issue_keys": ["BCDA-001", "BCDA-002", "BCDA-003"]})
)
```

**Parameters:**

- `issue_keys` (List[str]): List of Jira issue keys to extract

**Returns:** `BatchJiraContentResult`

---

### GitHub Tools

#### `fetch_multiple_prs_tool`

Fetch details for multiple GitHub Pull Requests with detailed file changes and commit summaries.

**Enhanced Features:**

- **File Change Summaries**: Each file change is converted to an LLM-friendly summary using `FileChangeData.to_llm_summary()`
- **Commit Summaries**: Each commit is converted to an LLM-friendly summary using `CommitActivityData.get_llm_summary()`
- **Author Exclusion**: PRs from QA automation accounts are marked as `excluded=True` and skip detailed fetching
- **Automatic Deduplication**: Duplicate PR URLs are automatically deduplicated
- **Raw Data Access**: Direct reference to `GitHubPRData` for full text extraction via `to_text()` (NEW)
- **Automatic Chunking**: Large PRs are automatically chunked for LLM consumption (NEW)

**Default Excluded Authors:**

```
pchen_mstr, bxu_mstr, shuanwang_mstr, yihu_mstr, lizhu_mstr,
xuezhang_mstr, sxiong_mstr, yaolli_mstr, jying_mstr
```

**Usage:**

```python
from qm_app.services.qa_service.qa_defects_service.tools import fetch_multiple_prs_tool

result = await fetch_multiple_prs_tool.on_invoke_tool(
    ctx=None,
    input=json.dumps({"pr_urls": ["https://github.com/org/repo/pull/123"]})
)

# Access enhanced fields
for item in result.items:
    print(f"PR: {item.title} (State: {item.state})")
    print(f"Excluded: {item.excluded}")
    print(f"File changes: {item.changed_files_details}")
    print(f"Commits: {item.commits_summary}")
    
    # NEW: Access raw data
    if item.has_raw_data:
        print(f"Token count: {item.raw_data_token_count}")
        print(f"Is chunked: {item.is_chunked}")
        print(f"Chunk count: {item.chunk_count}")
        
        # Get full raw text
        raw_text = item.get_raw_data_text()
        
        # Get summary (no patches)
        summary = item.get_raw_data_summary()
```

**Parameters:**

- `pr_urls` (List[str]): List of GitHub PR URLs (duplicates are automatically deduplicated)

**Returns:** `BatchPRResult` with `GitHubPRItem` containing:

| Field                   | Type           | Description                                            |
| ----------------------- | -------------- | ------------------------------------------------------ |
| `pr_url`                | str            | GitHub PR URL                                          |
| `title`                 | str            | PR title                                               |
| `body`                  | str            | PR description                                         |
| `state`                 | str            | PR state (open, closed, merged)                        |
| `additions`             | int            | Lines added                                            |
| `deletions`             | int            | Lines deleted                                          |
| `changed_files`         | int            | Number of changed files                                |
| `changed_files_details` | List[str]      | LLM-friendly file change summaries                     |
| `commits_summary`       | List[str]      | LLM-friendly commit summaries                          |
| `merged`                | bool           | Whether PR was merged                                  |
| `excluded`              | bool           | Whether PR was excluded due to author filtering        |
| `success`               | bool           | Whether fetch succeeded                                |
| `error_message`         | Optional[str]  | Error message if fetch failed                          |
| **`pr_data`** (NEW)     | Optional[Any]  | Reference to `GitHubPRData` for raw text access        |
| **`raw_data_token_count`** (NEW) | int   | Token count for `pr_data.to_text()`                    |
| **`raw_data_chunks`** (NEW) | List[str]   | Pre-computed chunks when data exceeds token limit      |
| **`raw_data_chunk_token_limit`** (NEW) | int | Token limit used for chunking               |

**Computed Properties (NEW):**

| Property        | Type | Description                                |
| --------------- | ---- | ------------------------------------------ |
| `has_raw_data`  | bool | Check if `pr_data` reference is available  |
| `is_chunked`    | bool | Check if raw data was chunked              |
| `chunk_count`   | int  | Number of chunks (0 if not chunked)        |

**Helper Methods (NEW):**

| Method                  | Returns | Description                              |
| ----------------------- | ------- | ---------------------------------------- |
| `get_raw_data_text()`   | str     | Full raw text via `pr_data.to_text()`    |
| `get_raw_data_summary()` | str    | Summary text (no patches, no commits)    |

---

### Utility Tools

#### `extract_issue_key_from_jira_url_tool`

Extract a Jira issue key from a Jira URL.

**Usage:**

```python
from qm_app.services.qa_service.qa_defects_service.tools import extract_issue_key_from_jira_url_tool

result = await extract_issue_key_from_jira_url_tool.on_invoke_tool(
    ctx=None,
    input=json.dumps({"url": "https://company.atlassian.net/browse/BCDA-7997"})
)
```

**Parameters:**

- `url` (str): Jira URL to parse

**Returns:** `IssueKeyExtractResult`

**Supported URL formats:**

- `/browse/BCDA-7997`
- `/issues/BCDA-7997`
- `?selectedIssue=BCDA-7997`

---

## PR Data Chunking (NEW)

Large PRs with many file changes or commit history can exceed LLM token limits. The `PRDataChunker` utility automatically handles this.

### Using PRDataChunker Directly

```python
from qm_app.services.qa_service.qa_defects_service.utils import (
    PRDataChunker,
    ChunkingConfig,
    OversizedLineStrategy,
    get_pr_data_chunker,
)

# Using singleton factory (recommended)
chunker = get_pr_data_chunker()

# Or with custom config
config = ChunkingConfig(
    max_chunk_tokens=8000,
    overlap_tokens=200,
    oversized_line_strategy=OversizedLineStrategy.TRUNCATE,
)
chunker = PRDataChunker(config=config)

# Chunk PR data
chunks, total_tokens = chunker.chunk(pr_data)

# Process chunks individually
for i, chunk in enumerate(chunks):
    result = await llm.analyze(chunk)
    print(f"Chunk {i+1} result: {result}")
```

### Oversized Line Handling

Single lines exceeding token limits (e.g., minified JS/CSS) are handled with configurable strategies:

| Strategy     | Behavior                                             |
| ------------ | ---------------------------------------------------- |
| `TRUNCATE`   | Keep first/last N characters, truncate middle        |
| `FORCE_SPLIT`| Split line into multiple chunks (preserves all data) |
| `PLACEHOLDER`| Replace with `[Content too long: X tokens]`          |

### Configuration (YAML)

```yaml
# config/qa_defects_service.yaml
qa_defects:
  github:
    raw_data:
      include_pr_data: true           # Include pr_data reference
      compute_token_count: true       # Compute token counts
      auto_chunk: true                # Auto-chunk large PRs
      max_chunk_tokens: 8000          # Max tokens per chunk
      chunk_overlap_tokens: 200       # Overlap between chunks
      oversized_line_strategy: truncate  # truncate, force_split, placeholder
      oversized_line_context_chars: 500  # Chars to preserve when truncating
```

### Downstream Consumption Pattern

```python
# Iterating over chunks for deep analysis
item = GitHubPRItem(...)

if item.is_chunked:
    # Large PR - analyze each chunk
    for i, chunk in enumerate(item.raw_data_chunks):
        result = await deep_analyze(chunk)
        results.append(result)
    # Synthesize results
    final_analysis = await synthesize(results)
else:
    # Small PR - analyze in full
    raw_text = item.get_raw_data_text()
    final_analysis = await deep_analyze(raw_text)
```

---

## Output Models

All tools return Pydantic models with consistent error handling:

```python
class ToolResult(BaseModel):
    success: bool = True
    error_message: Optional[str] = None
    # ... tool-specific fields
```

### Available Models

| Model                    | Tool                                   | Description                     |
| ------------------------ | -------------------------------------- | ------------------------------- |
| `JqlSearchResult`        | `fetch_issue_keys_by_jql_tool`         | Issue keys matching a JQL query |
| `BatchJiraContentResult` | `batch_extract_jira_content_tool`      | Extracted Jira issue content    |
| `BatchPRResult`          | `fetch_multiple_prs_tool`              | PR data from GitHub             |
| `IssueKeyExtractResult`  | `extract_issue_key_from_jira_url_tool` | Extracted issue key from URL    |

---

## Integration with OpenAI Agents SDK

Register tools with an agent:

```python
from agents import Agent
from qm_app.services.qa_service.qa_defects_service.tools import (
    fetch_issue_keys_by_jql_tool,
    batch_extract_jira_content_tool,
    fetch_multiple_prs_tool,
    extract_issue_key_from_jira_url_tool,
)

qa_defects_orchestrator = Agent(
    name="QADefectsOrchestrator",
    instructions="You are a QA risk analysis assistant...",
    tools=[
        fetch_issue_keys_by_jql_tool,
        batch_extract_jira_content_tool,
        fetch_multiple_prs_tool,
        extract_issue_key_from_jira_url_tool,
    ],
)
```

---

## Testing

### Run Unit Tests

```bash
source .venv/bin/activate
python -m pytest qm_app/services/qa_service/qa_defects_service/tests/test_standard_tools.py -v
python -m pytest qm_app/services/qa_service/qa_defects_service/tests/test_pr_data_chunker.py -v
```

### Run Debug Playground

For real-world verification with actual Jira/GitHub:

```bash
source .venv/bin/activate

# Standard tools playground
python qm_app/services/qa_service/qa_defects_service/tools/debug_playground.py

# PR raw data chunking playground (NEW)
python -m qm_app.services.qa_service.qa_defects_service.tests.debug_playground_pr_raw_data
python -m qm_app.services.qa_service.qa_defects_service.tests.debug_playground_pr_raw_data --test minified
```

---

## Dependencies

| Tool                                   | Service Dependency                                    |
| -------------------------------------- | ----------------------------------------------------- |
| `fetch_issue_keys_by_jql_tool`         | `JiraSearchService.search_issues_async`               |
| `batch_extract_jira_content_tool`      | `JiraContentService.extract_jira_content_batch_async` |
| `fetch_multiple_prs_tool`              | `GitHubPRService.fetch_multiple_prs_async`            |
| `extract_issue_key_from_jira_url_tool` | None (pure function with regex)                       |
| `PRDataChunker` (NEW)                  | `LLMService.count_tokens`                             |

---

## File Structure

```
qm_app/services/qa_service/qa_defects_service/
├── tools/
│   ├── __init__.py               # Package exports
│   ├── standard_tools.py         # Tool implementations
│   └── debug_playground.py       # Real-world testing script
├── utils/
│   ├── __init__.py               # Package exports
│   ├── jql_validation.py         # JQL validation utility
│   └── pr_data_chunker.py        # PR data chunking utility (NEW)
├── models/
│   ├── qa_defects_tool_models.py # Pydantic output models
│   └── qa_defects_config_models.py # Configuration models
└── tests/
    ├── test_standard_tools.py    # Unit tests
    ├── test_pr_data_chunker.py   # Chunker tests (NEW)
    └── debug_playground_pr_raw_data.py # Chunking playground (NEW)
```

---

## Design Reference

- Overall Design: `docs/0_OVERALL_DESIGN.md`
- Tools Design: `docs/2_DESIGN_TOOLS.md`
- Models Design: `docs/1_DESIGN_MODELS.md`
- PR Raw Data Chunking: `docs/15_TDD_GITHUB_PR_RAW_DATA_CHUNKING.md` (NEW)
