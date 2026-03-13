# Jira Service Tools

This module provides OpenAI Agent SDK-compatible tools for interacting with Jira.

## Overview

The Jira tools provide functionality to:

- **Search Issues**: Execute JQL queries to retrieve issue keys
- **Extract Content**: Batch extract detailed content from multiple Jira issues
- **Parse URLs**: Extract issue keys from Jira URLs

## Installation

These tools are part of the `qm_app` package. No additional installation required.

## Usage

### Direct Function Usage

All tools are exported as raw async functions that can be called directly:

```python
import asyncio
from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql,
    batch_extract_jira_content,
    extract_issue_key_from_jira_url,
)

async def main():
    # Search for issues using JQL
    result = await fetch_issue_keys_by_jql(
        jql="project = PROJ AND status = Open",
        max_results=10
    )
    print(f"Found {result.total} issues: {result.issue_keys}")

    # Extract content from issues
    content = await batch_extract_jira_content(result.issue_keys)
    for item in content.items:
        print(f"{item.issue_key}: {item.summary}")

    # Extract issue key from URL
    url_result = extract_issue_key_from_jira_url(
        "https://jira.company.com/browse/PROJ-123"
    )
    print(f"Issue key: {url_result.issue_key}")

asyncio.run(main())
```

### With OpenAI Agent SDK

To use these functions as Agent SDK tools, wrap them with `@function_tool`:

```python
from agents import function_tool
from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql,
    batch_extract_jira_content,
    extract_issue_key_from_jira_url,
)

# Create Agent SDK tools
fetch_issue_keys_by_jql_tool = function_tool(fetch_issue_keys_by_jql)
batch_extract_jira_content_tool = function_tool(batch_extract_jira_content)
extract_issue_key_from_jira_url_tool = function_tool(extract_issue_key_from_jira_url)

# Use in agent definition
agent = Agent(
    name="jira_agent",
    tools=[
        fetch_issue_keys_by_jql_tool,
        batch_extract_jira_content_tool,
        extract_issue_key_from_jira_url_tool,
    ],
    ...
)
```

## API Reference

### `fetch_issue_keys_by_jql`

Execute a JQL query to retrieve Jira issue keys.

**Arguments:**

- `jql` (str): JQL query string (e.g., "project = PROJ AND status = Open")
- `max_results` (Optional[int]): Maximum number of results to return. If None, returns all matching issues.

**Returns:** `JqlSearchResult`

- `issue_keys`: List of matching issue keys
- `total`: Total number of matches
- `truncated`: Whether results were truncated
- `jql_query`: The executed JQL query
- `success`: Whether the search succeeded
- `error_message`: Error message if failed

### `batch_extract_jira_content`

Extract content from multiple Jira issues in parallel.

**Arguments:**

- `issue_keys` (List[str]): List of Jira issue keys (e.g., ["PROJ-123", "PROJ-456"])

**Returns:** `BatchJiraContentResult`

- `items`: List of `JiraContentItem` objects
- `total_requested`: Number of issues requested
- `successful_count`: Number successfully extracted
- `failed_count`: Number of failed extractions
- `all_pr_urls`: Deduplicated list of all PR URLs found
- `success`: Whether the batch operation succeeded

### `extract_issue_key_from_jira_url`

Extract a Jira issue key from a Jira URL.

**Arguments:**

- `url` (str): Jira URL (e.g., "https://company.atlassian.net/browse/PROJ-123")

**Returns:** `IssueKeyExtractResult`

- `issue_key`: Extracted issue key (or None if failed)
- `original_url`: The original URL that was parsed
- `success`: Whether extraction succeeded
- `error_message`: Error message if failed

## Debug Playground

For manual debugging and step-through testing with real-world scenarios:

```bash
# Run the debug playground
python qm_app/services/jira_service/tools/debug_playground.py

# Or use VS Code debugger:
# 1. Open debug_playground.py
# 2. Set breakpoints in tool files
# 3. Press F5 or click "Debug Python File"
# 4. Step through scenarios to inspect execution
```

The playground includes:

- Happy path scenarios for all tools
- Edge cases (empty inputs, max results caps)
- Error scenarios (invalid JQL, missing issue keys)
- Mock data that simulates production usage

## Running Tests

### Run All Jira Tools Tests

```bash
# From the project root directory
source .venv/bin/activate
python -m pytest qm_app/services/jira_service/tests/test_jira_tools.py -v
```

### Run Specific Test Classes

```bash
# Test JQL search tool
python -m pytest qm_app/services/jira_service/tests/test_jira_tools.py::TestFetchIssueKeysByJql -v

# Test content extraction tool
python -m pytest qm_app/services/jira_service/tests/test_jira_tools.py::TestBatchExtractJiraContent -v

# Test URL extraction tool
python -m pytest qm_app/services/jira_service/tests/test_jira_tools.py::TestExtractIssueKeyFromJiraUrl -v
```

### Run with Coverage

```bash
python -m pytest qm_app/services/jira_service/tests/test_jira_tools.py --cov=qm_app/services/jira_service/tools --cov-report=term-missing
```

## Architecture

```
jira_service/tools/
├── __init__.py              # Public exports (functions + models)
├── README.md                # This file
├── models.py                # Pydantic output models (re-exported)
├── jql_search_tool.py       # JQL search implementation
├── content_extract_tool.py  # Content extraction implementation
├── url_extract_tool.py      # URL parsing implementation
└── debug_playground.py      # Debug sandbox for manual testing
```

### Design Principles

1. **Pure Functions**: All helper functions are pure (no side effects, deterministic output)
2. **Functional Style**: Functions are small (10-20 lines) and composable
3. **Error Handling**: Tools never raise exceptions; they return result objects with `success` and `error_message` fields
4. **Testability**: Raw functions exported for direct testing without Agent SDK wrapper

## Models Location

The Pydantic models are canonically defined in:

```
qm_app/services/jira_service/tools/models.py
```

## Related Documentation

- [TDD Design Document](../../../qa_service/qa_defects_service/docs/17_TDD_JIRA_TOOLS_MIGRATION.md)
- [QA Defects Service Tools Design](../../../qa_service/qa_defects_service/docs/2_DESIGN_TOOLS.md)
