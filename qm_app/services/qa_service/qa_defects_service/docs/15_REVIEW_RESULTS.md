# TDD Review Results: GitHub PR Raw Data Chunking

## 1. Refactor Summary

The proposed design enhances `GitHubPRItem` to preserve raw PR data and implements a smart chunking strategy for LLM consumption.

- **Data Preservation**: Introduces `GitHubPRRawData` to solve the "lost data" problem where only summaries were previously available.
- **Intelligent Chunking**: Adds `PRDataChunker` with a hierarchical strategy (Whole -> File/Commit Groups -> Split Files) to handle token limits gracefully.
- **Flexible Consumption**: Decouples data fetching from token limits, allowing downstream agents to decide how to consume the data (summary vs. raw vs. chunks).
- **Configuration**: Extensions to `QADefectsGitHubConfig` allow fine-grained control over raw data inclusion and chunking behavior.

## 2. Risk Report

| Severity | Category | Description | Mitigation |
|----------|----------|-------------|------------|
| **MODERATE** | Safety | **Single Line Exceeding Limit**: The `_split_large_file` method splits by line. If a single line (e.g., minified JS/CSS) exceeds `max_chunk_tokens`, the resulting chunk will violate the token limit. | **Recommendation**: update `_split_large_file` to detect if `line_tokens > max_chunk_tokens` and either truncate, force-split, or replace with a placeholder (e.g., `[Content too long: X tokens]`). |
| **POLISH** | Memory | **Data Duplication**: `GitHubPRRawData` mirrors `GitHubPRData`, temporarily doubling memory usage for the PR content. | **Acceptable**: Given typical PR text sizes (KB to MBs), this is acceptable. Python's object overhead is the main factor. Ensure `GitHubPRData` is released (garbage collected) after conversion if memory becomes tight. |
| **POLISH** | Performance | **Token Counting Overhead**: Iterating through every line of every patch to count tokens is CPU-bound. | **Verified**: `LLMService` uses `tiktoken` locally (no API calls), so this operation is fast enough ($O(N)$ with low constant factor). |

## 3. Test Verification

| Component | Status | Coverage | Notes |
|-----------|--------|----------|-------|
| `GitHubPRRawData` | ✅ Pass | Unit Tests | Covers text conversion, empty patches, and renames. |
| `PRDataChunker` | ✅ Pass | Unit Tests | Covers single chunk, multi-chunk, and hierarchical logic. |
| `Integration` | ✅ Pass | Integration | Verifies flow from `GitHubPRData` to `GitHubPRItem`. |
| **Edge Cases** | ⚠️ Partial | Missing "Single Huge Line" | See Risk Report. |

## 4. Debug Guide

A specific debug playground is defined to verify the implementation manually.

- **File**: `qm_app/services/qa_service/qa_defects_service/tests/debug_playground_pr_raw_data.py`
- **Usage**:
  ```bash
  python -m qm_app.services.qa_service.qa_defects_service.tests.debug_playground_pr_raw_data
  ```
- **Scenarios Covered**:
  1. **Fetch & Convert**: Real PR fetch and conversion to raw data.
  2. **Chunking**: Synthetic large PR generation to test chunking boundaries.
  3. **Consumption**: Simulation of LLM context window selection.

## 5. Context7 & Best Practices

- **Tiktoken Usage**: The design correctly uses `tiktoken` (via `LLMService`) for local token counting, avoiding API latency traps.
- **Pydantic Models**: Adheres to the codebase standard of using Pydantic for tool outputs.
- **Singleton Pattern**: Uses `get_pr_data_chunker` effectively to manage configuration state.

## 6. Approval Status

**APPROVED WITH SUGGESTIONS**

The design is solid and addresses the requirements well. The only significant suggestion is handling effectively "un-splittable" lines (minified code) to strictly enforce token limits.
