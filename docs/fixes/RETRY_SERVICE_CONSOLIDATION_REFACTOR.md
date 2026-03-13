# Retry Service Consolidation Refactor Design

## Overview

This document outlines the refactoring plan to consolidate retry functionality by:

1. Replacing `retry_operation_sync` in `JiraBaseService` with utilities from `qm_app/utils/retry.py`
2. Replacing `retry_with_backoff_async` usage in `GitHubAutoApproveService` and `RCABaseService` with `qm_app/utils/retry.py`
3. Deleting the deprecated `qm_app/services/retry_service/retry_service.py` and related tests

## Current State Analysis

### 1. Files Using Legacy Retry Mechanisms

#### `qm_app/services/jira_service/jira_base_service.py`

- **Method**: `retry_operation_sync` (lines 482-543)
- **Usage**: Custom synchronous retry implementation within the class
- **Current Signature**:

```python
def retry_operation_sync(
    self,
    operation_func: Callable,
    *args,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    retry_on_exceptions: tuple = (JIRAError,),
    operation_name: str = "operation",
    **kwargs
) -> Any
```

#### `qm_app/services/github_service/github_auto_approve_service.py`

- **Import**: `from qm_app.services.retry_service.retry_service import retry_with_backoff, retry_with_backoff_async` (lines 30-33)
- **Usage Locations**:
  - Line 290-296: `retry_with_backoff` in `approve_pull_request()` (sync)
  - Line 386-392: `retry_with_backoff_async` in `approve_pull_request_async()` (async)

#### `qm_app/services/rca_automation_service/rca_base_service.py`

- **Import**: `from qm_app.services.retry_service.retry_service import retry_with_backoff_async` (line 14)
- **Usage Locations**:
  - Line 123-127: `_summarize_github_pr_async()`
  - Line 197-201: `_summarize_jira_issue_async()`
  - Line 269-273: `_generate_rca_content_async()`

### 2. Target Replacement: `qm_app/utils/retry.py`

The `retry.py` module provides comprehensive retry functionality:

#### Available Decorators

| Decorator       | Purpose            | Default Config                          |
| --------------- | ------------------ | --------------------------------------- |
| `default_retry` | General use        | 3 attempts, 1-30s backoff, 1s jitter    |
| `api_retry`     | External API calls | 5 attempts, 0.5-60s backoff, 2s jitter  |
| `quick_retry`   | Fast operations    | 2 attempts, 0.1-1s backoff, 0.1s jitter |

#### Factory Functions

| Function                                    | Purpose                                        |
| ------------------------------------------- | ---------------------------------------------- |
| `create_retry_decorator()`                  | Create custom retry decorator                  |
| `create_retry_decorator_with_retry_after()` | Retry decorator respecting Retry-After headers |
| `with_retry()`                              | Decorator factory for sync functions           |
| `retry_async_call()`                        | Execute async function with retry              |

#### Circuit Breaker Integration

The module also exports circuit breaker utilities:

- `async_circuit_breaker`, `sync_circuit_breaker`
- Pre-configured breakers: `jira_breaker`, `openai_breaker`, `external_api_breaker`

### 3. Deprecated File to Delete

**File**: `qm_app/services/retry_service/retry_service.py`

Contains:

- `retry_with_backoff()` - sync retry function
- `retry_with_backoff_async()` - async retry function
- Helper functions: `_calculate_delay`, `_log_retry_attempt`, `_execute_retry_loop_sync`, `_execute_retry_loop_async`

**Note**: File header already marked as `# DEPRECATED: Use qm_app.utils.retry instead`

---

## Refactoring Plan

### Phase 1: Refactor `JiraBaseService.retry_operation_sync`

#### Current Implementation

```python
def retry_operation_sync(self, operation_func, *args, max_retries=3, ...):
    # Custom exponential backoff with jitter
    # Handles JIRAError specifically
    # Uses time.sleep for delays
```

#### Target Implementation

Replace with `with_retry` decorator factory from `qm_app/utils/retry.py`:

```python
from qm_app.utils.retry import with_retry
from jira.exceptions import JIRAError

# Option 1: Use decorator factory for flexibility
@with_retry(
    max_attempts=3,
    min_wait=1.0,
    max_wait=60.0,
    jitter=1.0,
    exceptions=(JIRAError, ConnectionError, TimeoutError)
)
def some_jira_operation():
    ...

# Option 2: Create Jira-specific retry decorator
jira_sync_retry = with_retry(
    max_attempts=4,  # 3 retries + 1 initial
    min_wait=1.0,
    max_wait=60.0,
    jitter=1.0,
    exceptions=(JIRAError, ConnectionError, TimeoutError)
)
```

#### Changes Required

1. **Remove** `retry_operation_sync` method (lines 482-543)
2. **Remove** `retry_operation_async` method (lines 401-480) - also not using shared utility
3. **Add import** at top of file:
   ```python
   from qm_app.utils.retry import with_retry, create_retry_decorator
   ```
4. **Create** module-level Jira retry decorator:
   ```python
   # Pre-configured decorator for Jira sync operations
   jira_sync_retry = with_retry(
       max_attempts=4,
       min_wait=1.0,
       max_wait=60.0,
       jitter=1.0,
       exceptions=(JIRAError, ConnectionError, TimeoutError)
   )
   ```

#### Impact Analysis

- `retry_operation_sync` is only defined in `JiraBaseService`, used internally
- No external callers detected
- `retry_operation_async` also present but uses different pattern

---

### Phase 2: Refactor `GitHubAutoApproveService`

#### Current Implementation

```python
from qm_app.services.retry_service.retry_service import (
    retry_with_backoff,
    retry_with_backoff_async
)

# Sync usage (line 290)
return retry_with_backoff(
    func=_approve,
    logger_func=logger,
    max_retries=3,
    initial_delay=1,
    backoff_factor=2
)

# Async usage (line 386)
result = await retry_with_backoff_async(
    func=_approve,
    logger_func=logger,
    max_retries=3,
    initial_delay=1,
    backoff_factor=2
)
```

#### Target Implementation

**Option A: Use `retry_async_call` utility function**

```python
from qm_app.utils.retry import retry_async_call, with_retry

# For async operations
result = await retry_async_call(
    _approve,
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    jitter=1.0
)

# For sync operations - use decorator pattern
@with_retry(max_attempts=3, min_wait=1.0)
def _approve_sync():
    ...
```

**Option B: Use decorator pattern (Recommended)**

```python
from qm_app.utils.retry import api_retry, with_retry
from github import GithubException

# Create GitHub-specific retry decorator
github_retry = with_retry(
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    jitter=1.0,
    exceptions=(GithubException, ConnectionError, TimeoutError)
)

# Apply to inner functions
@github_retry
async def _approve():
    ...
    return result
```

#### Changes Required

1. **Update imports** (lines 30-33):

   ```python
   # Before
   from qm_app.services.retry_service.retry_service import (
       retry_with_backoff,
       retry_with_backoff_async
   )

   # After
   from qm_app.utils.retry import retry_async_call, with_retry, api_retry
   ```

2. **Refactor `approve_pull_request`** (sync method, lines 244-321):

   ```python
   def approve_pull_request(self, repo_full_name, pr_number, comment=None):
       approval_comment = comment or self.approval_message

       @with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0)
       def _approve():
           repo = self.github_client.get_repo(repo_full_name)
           pr = repo.get_pull(pr_number)
           review = pr.create_review(event='APPROVE', body=approval_comment)
           # ... rest of logic
           return ApprovalResult(...)

       try:
           return _approve()
       except GithubException as e:
           # Error handling
           ...
   ```

3. **Refactor `approve_pull_request_async`** (async method, lines 323-424):

   ```python
   async def approve_pull_request_async(self, repo_full_name, pr_number, comment=None):
       # ... cache check ...

       approval_comment = comment or self.approval_message

       try:
           result = await retry_async_call(
               self._do_approve_async,
               repo_full_name, pr_number, approval_comment,
               max_attempts=3,
               min_wait=1.0,
               max_wait=10.0
           )
           # ... cache set if successful ...
           return result
       except GithubException as e:
           # Error handling
           ...

   async def _do_approve_async(self, repo_full_name, pr_number, approval_comment):
       """Inner function extracted for retry_async_call."""
       get_repo_async = sync_to_async(self.github_client.get_repo)
       repo = await get_repo_async(repo_full_name)
       # ... rest of async logic ...
       return ApprovalResult(...)
   ```

---

### Phase 3: Refactor `RCABaseService`

#### Current Implementation

```python
from qm_app.services.retry_service.retry_service import retry_with_backoff_async

# Usage pattern (3 locations)
return await retry_with_backoff_async(
    func=_inner_function,
    logger_func=self.logger,
    max_retries=3
)
```

#### Target Implementation

```python
from qm_app.utils.retry import retry_async_call, api_retry

# Option A: Use retry_async_call
return await retry_async_call(
    _inner_function,
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0
)

# Option B: Use api_retry decorator (simpler)
@api_retry
async def _inner_function():
    ...
```

#### Changes Required

1. **Update import** (line 14):

   ```python
   # Before
   from qm_app.services.retry_service.retry_service import retry_with_backoff_async

   # After
   from qm_app.utils.retry import retry_async_call, api_retry
   ```

2. **Refactor `_summarize_github_pr_async`** (lines 75-137):

   ```python
   async def _summarize_github_pr_async(self, pr_url: str) -> GitHubPRSummary:
       @api_retry
       async def _fetch_and_summarize():
           # ... existing logic ...
           return GitHubPRSummary(...)

       try:
           return await _fetch_and_summarize()
       except Exception as e:
           # Error handling
           return GitHubPRSummary(url=pr_url, success=False, error_message=str(e))
   ```

3. **Refactor `_summarize_jira_issue_async`** (lines 139-211):

   ```python
   async def _summarize_jira_issue_async(self, description, comments, summary):
       @api_retry
       async def _summarize():
           # ... existing logic ...
           return JiraIssueSummary(...)

       try:
           return await _summarize()
       except Exception as e:
           return JiraIssueSummary(summary=summary, success=False, error_message=str(e))
   ```

4. **Refactor `_generate_rca_content_async`** (lines 213-280):
   ```python
   async def _generate_rca_content_async(self, issue_summary, pr_summaries, issue_key):
       @api_retry
       async def _generate():
           # ... existing logic ...
           return rca_content

       try:
           return await _generate()
       except Exception as e:
           return f"Error generating RCA: {str(e)}"
   ```

---

### Phase 4: Delete Deprecated Files

#### Files to Delete

1. `qm_app/services/retry_service/retry_service.py`

#### Verification Checklist

Before deletion, verify no remaining imports:

```bash
grep -r "from qm_app.services.retry_service" --include="*.py" .
grep -r "import retry_service" --include="*.py" .
```

#### Files to Update (Remove imports/references)

1. Any `__init__.py` files exporting retry_service
2. Any documentation referencing retry_service directly

---

## Test Refactoring

### 1. Update `test_github_auto_approve_service.py`

**Current** (line 140):

```python
@patch('qm_app.services.github_service.github_auto_approve_service.retry_with_backoff')
def test_approve_pull_request(self, mock_retry):
    ...
```

**After**:

```python
@patch('qm_app.utils.retry.with_retry')
def test_approve_pull_request(self, mock_retry):
    # Update mock to handle decorator pattern
    mock_retry.return_value = lambda f: f  # Pass-through decorator
    ...
```

Or use integration testing approach:

```python
def test_approve_pull_request(self):
    """Test PR approval with real retry logic (mocked API)."""
    # Mock only the GitHub API, let retry logic execute
    ...
```

### 2. Create/Update Tests for New Patterns

Add tests to verify retry behavior:

```python
# tests/test_retry_integration.py

import pytest
from unittest.mock import Mock, patch
from qm_app.utils.retry import retry_async_call, with_retry

class TestRetryIntegration:

    @pytest.mark.asyncio
    async def test_retry_async_call_success_on_third_attempt(self):
        """Test that retry_async_call retries and succeeds."""
        call_count = 0

        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Transient failure")
            return "success"

        result = await retry_async_call(
            flaky_func,
            max_attempts=5,
            min_wait=0.01,
            max_wait=0.1
        )

        assert result == "success"
        assert call_count == 3

    def test_with_retry_decorator_exhausts_retries(self):
        """Test that with_retry raises after max attempts."""
        call_count = 0

        @with_retry(max_attempts=3, min_wait=0.01, max_wait=0.1)
        def always_fails():
            nonlocal call_count
            call_count += 1
            raise ConnectionError("Always fails")

        with pytest.raises(ConnectionError):
            always_fails()

        assert call_count == 3
```

---

## Migration Steps

### Step 1: Preparation

1. [ ] Ensure all tests pass before refactoring
2. [ ] Create branch: `refactor/consolidate-retry-service`
3. [ ] Review this design document

### Step 2: Implementation Order

#### 2.1 JiraBaseService (Low Risk)

1. [ ] Add new imports
2. [ ] Create `jira_sync_retry` decorator at module level
3. [ ] Delete `retry_operation_sync` method
4. [ ] Delete `retry_operation_async` method (optional, also unused externally)
5. [ ] Run Jira service tests

#### 2.2 GitHubAutoApproveService (Medium Risk)

1. [ ] Update imports
2. [ ] Refactor `approve_pull_request` to use `with_retry`
3. [ ] Refactor `approve_pull_request_async` to use `retry_async_call`
4. [ ] Update test file
5. [ ] Run GitHub service tests

#### 2.3 RCABaseService (Medium Risk)

1. [ ] Update imports
2. [ ] Refactor `_summarize_github_pr_async`
3. [ ] Refactor `_summarize_jira_issue_async`
4. [ ] Refactor `_generate_rca_content_async`
5. [ ] Run RCA service tests

#### 2.4 Cleanup (Final)

1. [ ] Verify no remaining imports of retry_service
2. [ ] Delete `qm_app/services/retry_service/retry_service.py`
3. [ ] Update `qm_app/services/retry_service/__init__.py` if exists
4. [ ] Run full test suite

### Step 3: Verification

1. [ ] All unit tests pass
2. [ ] Integration tests pass
3. [ ] Manual testing of affected features
4. [ ] Code review

---

## Rollback Plan

If issues are discovered:

1. Revert the commit
2. Re-add the `retry_service.py` file
3. Restore original imports

---

## Benefits of This Refactoring

1. **Single Source of Truth**: All retry logic in `qm_app/utils/retry.py`
2. **Better Configurability**: Tenacity-based decorators with more options
3. **Circuit Breaker Integration**: Can combine retry with circuit breaker
4. **Standardized HTTP Handling**: Status code classification for retriable errors
5. **Reduced Code Duplication**: Delete ~120 lines of deprecated code
6. **Improved Testability**: Decorator pattern easier to mock/test
7. **Better Logging**: Built-in structured logging with retry state

---

## Files Changed Summary

| File                                                                       | Action | Lines Affected                   |
| -------------------------------------------------------------------------- | ------ | -------------------------------- |
| `qm_app/services/jira_service/jira_base_service.py`                        | Modify | Remove ~140 lines, add ~10 lines |
| `qm_app/services/github_service/github_auto_approve_service.py`            | Modify | ~30 lines changed                |
| `qm_app/services/rca_automation_service/rca_base_service.py`               | Modify | ~20 lines changed                |
| `qm_app/services/github_service/tests/test_github_auto_approve_service.py` | Modify | ~10 lines changed                |
| `qm_app/services/retry_service/retry_service.py`                           | Delete | -118 lines                       |

---

## Appendix: API Comparison

### Old API (retry_service.py)

```python
# Sync
retry_with_backoff(func, logger_func, max_retries=3, initial_delay=1, backoff_factor=2)

# Async
await retry_with_backoff_async(func, logger_func, max_retries=3, initial_delay=1, backoff_factor=2)
```

### New API (qm_app/utils/retry.py)

```python
# Decorator (sync/async)
@with_retry(max_attempts=3, min_wait=1.0, max_wait=10.0, jitter=1.0)
def/async def some_function():
    ...

# Utility function (async only)
await retry_async_call(func, *args, max_attempts=3, min_wait=1.0, max_wait=10.0, **kwargs)

# Pre-configured decorators
@default_retry  # 3 attempts, 1-30s backoff
@api_retry      # 5 attempts, 0.5-60s backoff (for external APIs)
@quick_retry    # 2 attempts, 0.1-1s backoff (fast operations)

# With circuit breaker
@async_circuit_breaker(jira_breaker)
@api_retry
async def call_jira_api():
    ...
```

---

_Document Created: 2026-01-30_
_Author: AI Assistant_
_Status: Design Complete - Ready for Implementation_
