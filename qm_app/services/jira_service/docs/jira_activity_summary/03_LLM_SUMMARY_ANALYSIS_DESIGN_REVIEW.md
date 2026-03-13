# Design Review: LLM Summary Analysis

## 1. Refactor Summary
### Logic Cleanup & Integrity
- **Critical Batching Refactor**: The current design proposes handling batching by concatenating all issues into a single text block and then splitting by `\n\n` (`_split_text_into_batches`).
  - **Issue**: This is fragile. If an issue's description or comments contain `\n\n`, it will be incorrectly split, corrupting data boundaries.
  - **Solution**: Refactor to **Object-Based Batching**. Pass the list of `JiraIssueActivity` objects to the batching logic. Iterate through objects, sum their token counts, and create batches of *objects*. Only convert to text (via `to_llm_context()`) when constructing the final prompt for each batch.
  - **Action**: Replace `_split_text_into_batches` with logic that utilizes `_split_activity_into_batches` strategies for all category types.

### DRY & Structure
- **Centralized Constants**: Hardcoded strings like `"gpt-4o"` and magic numbers for cost calculation ($2.50, $10.00) appear in `cost_metrics.py` and service methods.
  - **Action**: Move these to a constant definition section in `cost_metrics.py` or `JiraActivityLLMConfig` to ensure consistency and easy updates.

## 2. Risk Report
### Performance & Safety
- **Data Integrity Risk (High)**: As noted above, `text.split('\n\n')` poses a high risk of malformed context if user content contains double newlines.
- **Blocking Event Loop (Low/Medium)**: `_count_tokens` calls `tiktoken.encode` synchronously. For very large input texts (approaching 100k tokens), this could briefly block the asyncio event loop.
  - **Mitigation**: Ensure `max_input_tokens` configuration is strictly enforced before token counting if possible, or accept the minor block as it's usually sub-millisecond for typical batch sizes.
- **Resource Management**: `asyncio.gather` with a large number of users could create many tasks at once. The `semaphore` limits *execution*, but the *tasks* are created immediately. For massive user lists (>1000), consider chunking the user list itself.

## 3. Test Verification
### Coverage Gaps
- **Batching Integrity**: No test case currently verifies behavior when an issue's content contains `\n\n`.
  - **Add Test**: Create a test case in `TestTokenManagement` where a single issue contains multiple `\n\n` sequences, and verify that it remains a single atomic unit during batching (requires Object-Based Batching refactor).
- **Object-Based Batching**: Existing tests for `_split_activity_into_batches` look good, but we need to ensure this method is used *instead* of the text-splitting one.

## 4. Debug Guide
### Playground File
- **Path**: `qm_app/services/jira_service/debug_playground_llm.py`
- **Purpose**: A standalone script to run the LLM summarization flow with mocked or real data (if env vars set) to verify the fix for batching and overall flow.
