# GitHub Service Tools

OpenAI Agent SDK function tools for interacting with GitHub Pull Requests.

## Overview

This directory contains LLM function tools that enable agents to interact with GitHub through the OpenAI Agent SDK. These tools are designed to work with the `github_service` and provide structured access to GitHub PR data.

## Migration History

**Status**: ✅ Completed (2026-01-24)

These tools were migrated from `qa_defects_service/tools/standard_tools.py` to improve:

- **Service Cohesion**: GitHub tools now live with GitHub service
- **Separation of Concerns**: Each service owns its tools and models
- **Maintainability**: Easier to locate, modify, and test
- **Reusability**: GitHub tools usable without importing qa_defects_service

See [16_TDD_GITHUB_TOOLS_MIGRATION.md](../../../qa_service/qa_defects_service/docs/16_TDD_GITHUB_TOOLS_MIGRATION.md) for detailed migration plan.

## Available Tools

### `fetch_multiple_prs_tool`

Fetches detailed information from multiple GitHub Pull Requests.

**Location**: [fetch_prs_tool.py](./fetch_prs_tool.py)

**Purpose**: Retrieve PR metadata, file changes, commits, and optionally generate LLM summaries.

**Features**:

- Batch fetching of multiple PRs
- Automatic deduplication of PR URLs
- LLM-based summaries of file changes and commits
- Raw data chunking for large PRs
- Error handling with partial results
- Configurable exclusion of PRs by author

**Usage**:

```python
from qm_app.services.github_service.tools import fetch_multiple_prs_tool

result = fetch_multiple_prs_tool(
    pr_urls=["https://github.com/owner/repo/pull/123"]
)
```

**Output**: Returns `BatchPRResult` containing list of `GitHubPRItem` objects.

## Models

### `GitHubPRItem`

Represents a single PR with all its data.

**Key Fields**:

- `pr_url`, `title`, `body`, `state` - Core PR metadata
- `additions`, `deletions`, `changed_files` - Code statistics
- `changed_files_details` - LLM summary of file changes
- `commits_summary` - LLM summary of commits
- `pr_data` - Full raw PR data (optional)
- `raw_data_chunks` - Chunked raw data for large PRs (optional)
- `success`, `error_message` - Error handling

### `BatchPRResult`

Batch operation result for multiple PRs.

**Key Fields**:

- `items: List[GitHubPRItem]` - All PR items (successful + failed)
- `total_requested` - Total URLs requested
- `successful_count` - Successfully fetched PRs
- `failed_count` - Failed PRs (errors)
- `excluded_count` - Excluded PRs (by author filter)
- `success` - Overall batch success
- `error_message` - Batch-level error (if any)

## Configuration

Tools use `QADefectsGitHubConfig` and `QADefectsRawDataConfig` from `qa_defects_service.models.qa_defects_config_models`:

**Key Settings**:

- `excluded_authors`: List of GitHub usernames to exclude



**Example YAML** (`config/qa_defects_service.yaml`):

```yaml
github:
  excluded_authors:
    - "dependabot[bot]"
    - "renovate[bot]"
  llm_summaries_enabled: true
  raw_data:
    include_raw_data: true
    chunk_raw_data: true
    max_chunk_tokens: 8000
    overlap_tokens: 200
```

## Dependencies

```python
# GitHub Service
from qm_app.services.github_service.github_pr_service import GitHubPRService

# Configuration
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsGitHubConfig,
    QADefectsRawDataConfig,
)

# Utilities (moved to github_service/utils)
from qm_app.services.github_service.utils.pr_data_chunker import (
    get_pr_data_chunker,
    ChunkingConfig,
)
```

## Testing

Tests are located in [../tests/test_fetch_prs_tool.py](../tests/test_fetch_prs_tool.py)

**Coverage**:

- ✅ Single valid PR
- ✅ Multiple PRs
- ✅ Empty list
- ✅ Duplicate URLs (deduplication)
- ✅ Invalid URLs
- ✅ API errors
- ✅ Excluded authors
- ✅ Mixed success/failure results

**Run Tests**:

```bash
pytest qm_app/services/github_service/tests/test_fetch_prs_tool.py -v
```

## Backward Compatibility

For existing code using the old import paths:

```python
# Old imports (still work via re-exports)
from qm_app.services.qa_service.qa_defects_service.tools.qa_defects_tool_models import (
    GitHubPRItem,
    BatchPRResult,
)

# New imports (recommended)
from qm_app.services.github_service.tools import (
    GitHubPRItem,
    BatchPRResult,
    fetch_multiple_prs_tool,
)
```

## Architecture

```
github_service/
├── tools/
│   ├── README.md                    # This file
│   ├── __init__.py                  # Exports tools and models
│   ├── models.py                    # GitHubPRItem, BatchPRResult
│   ├── fetch_prs_tool.py            # Main tool + helpers
│   └── debug_playground.py          # Manual testing/debugging
├── utils/                           # Utilities (chunkers, adapters)
│   ├── pr_data_chunker.py          # PR data chunking logic
│   └── pr_content_adapter.py       # Adapter for generic chunker
├── github_pr_service.py             # Core GitHub API service
└── tests/
    └── test_fetch_prs_tool.py      # Tool tests
```

## Best Practices

1. **Use Batch Operations**: Always fetch multiple PRs in one call when possible
2. **Enable Chunking for Large PRs**: Set `chunk_raw_data: true` for PRs with many file changes
3. **Filter Excluded Authors Early**: Configure `excluded_authors` to avoid processing bot PRs
4. **Handle Partial Failures**: Check `success` flag on both `BatchPRResult` and individual `GitHubPRItem`
5. **Use LLM Summaries Wisely**: Enable `include_llm_summaries` only when needed to reduce token usage

## Debug Playground

For manual testing and debugging, use [debug_playground.py](./debug_playground.py):

```python
from qm_app.services.github_service.tools.debug_playground import main

# Run with debugger to step through tool execution
if __name__ == "__main__":
    main()
```

## Related Documentation

- [16_TDD_GITHUB_TOOLS_MIGRATION.md](../../../qa_service/qa_defects_service/docs/16_TDD_GITHUB_TOOLS_MIGRATION.md) - Migration plan
- [15_TDD_GITHUB_PR_RAW_DATA_CHUNKING.md](../../../qa_service/qa_defects_service/docs/15_TDD_GITHUB_PR_RAW_DATA_CHUNKING.md) - Chunking implementation
- [CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md](../../confluence/docs/CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md) - Generic chunker design

---

**Last Updated**: 2026-01-24  
**Maintainer**: GitHub Service Team
