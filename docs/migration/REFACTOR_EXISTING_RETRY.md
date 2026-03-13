# Refactor Existing Retry Logic Migration Guide

> Step-by-step guide to migrate existing `@retry` decorators to use the centralized retry and circuit breaker utilities.

## Table of Contents

- [Overview](#overview)
- [Current State Analysis](#current-state-analysis)
- [Migration Priority](#migration-priority)
- [Migration Reference Table](#migration-reference-table)
- [Detailed Migration Steps](#detailed-migration-steps)
- [Testing Strategy](#testing-strategy)
- [Rollback Plan](#rollback-plan)

---

## Overview

### Objective

Standardize all retry logic across the codebase by:
1. **Replacing inline `@retry` decorators** with centralized decorators from `qm_app/utils/retry.py`
2. **Adding circuit breaker protection** for external API calls that warrant fail-fast behavior
3. **Using jitter** to prevent thundering herd issues
4. **Improving observability** with structured logging

### Key Benefits

| Benefit | Description |
|---------|-------------|
| **Consistency** | Same retry behavior across all services |
| **Jitter** | Prevents thundering herd with randomized backoff |
| **Circuit Breaker** | Fast failure when services are down |
| **Observability** | Structured logging for all retry events |
| **Configurability** | Environment-based configuration via Pydantic |

---

## Current State Analysis

### Files with `@retry` Decorators

| File | Count | Service Type | Priority |
|------|-------|--------------|----------|
| `jira_service/jira_update_service.py` | 7 | External API (Jira) | 🔴 High |
| `jira_service/jira_service.py` | 1 | External API (Jira) | 🔴 High |
| `jira_service/jira_base_service.py` | 1 | External API (Jira) | 🔴 High |
| `llm/llm_service.py` | 2 | External API (Azure OpenAI) | 🔴 High |
| `llm/openrouter_service.py` | 2 | External API (OpenRouter) | 🔴 High |
| `aws_service/aws_helper.py` | 2 | External API (AWS/JFrog) | 🔴 High |
| `confluence_service/confluence_content_service.py` | 1 | External API (Confluence) | 🟡 Medium |
| `github_service/github_pr_service.py` | 1 | External API (GitHub) | 🟡 Medium |
| `image_convert_service/image_download_service.py` | 1 | External API (Image URLs) | 🟡 Medium |
| `test_result_service/test_result_service.py` | 2 | External API | 🟡 Medium |
| `scraping/web_scraper.py` | 1 | External API (Web) | 🟢 Low |

### Current Retry Pattern Analysis

Most files use the same pattern:
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
def some_function():
    ...
```

**Issues with current pattern:**
- ❌ No jitter (thundering herd risk)
- ❌ No circuit breaker (wastes resources when service is down)
- ❌ No structured logging (hard to monitor)
- ❌ Duplicated configuration across files

---

## Migration Priority

### Phase 1: Critical External APIs (Week 1)

Services that call expensive or rate-limited APIs:

1. **LLM Services** (`llm_service.py`, `openrouter_service.py`)
   - **Circuit Breaker**: ✅ Required (`openai_breaker`)
   - **Reason**: Expensive API calls, rate limits

2. **Jira Services** (`jira_*_service.py`)
   - **Circuit Breaker**: ✅ Required (`jira_breaker`)
   - **Reason**: Central integration, many API calls

### Phase 2: Supporting Services (Week 2)

3. **AWS/Infrastructure** (`aws_helper.py`)
   - **Circuit Breaker**: ✅ Required (`external_api_breaker`)
   - **Reason**: Infrastructure operations

4. **Confluence** (`confluence_content_service.py`)
   - **Circuit Breaker**: Optional
   - **Reason**: Similar to Jira

5. **GitHub** (`github_pr_service.py`)
   - **Circuit Breaker**: Optional
   - **Reason**: Less frequent calls

### Phase 3: Other Services (Week 3)

6. **Image Download** (`image_download_service.py`)
   - **Circuit Breaker**: ✅ Required (`image_service_breaker`)
   - **Reason**: External image URLs

7. **Test Result Service** (`test_result_service.py`)
   - **Circuit Breaker**: Optional

8. **Web Scraper** (`web_scraper.py`)
   - **Circuit Breaker**: Optional

---

## Migration Reference Table

Quick reference for each file migration:

| File | Old Import | New Import | Decorator Change |
|------|------------|------------|------------------|
| `jira_update_service.py` | `from tenacity import ...` | `from qm_app.utils.retry import api_retry, async_circuit_breaker, jira_breaker` | See below |
| `jira_service.py` | `from tenacity import ...` | `from qm_app.utils.retry import api_retry, async_circuit_breaker, jira_breaker` | See below |
| `llm_service.py` | `from tenacity import ...` | `from qm_app.utils.retry import api_retry, async_circuit_breaker, openai_breaker` | See below |
| `aws_helper.py` | `from tenacity import ...` | `from qm_app.utils.retry import sync_circuit_breaker, external_api_breaker, with_retry` | See below |

---

## Detailed Migration Steps

### 1. Jira Update Service (`jira_update_service.py`)

**Current:**
```python
from tenacity import retry, stop_after_attempt, wait_exponential

class JiraUpdateService(JiraService):

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    async def update_issue_field_async(self, ...):
        ...

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    async def update_issue_field_with_adf_async(self, ...):
        ...

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    async def update_latest_status_append_async(self, ...):
        ...
```

**After Migration:**
```python
from qm_app.utils.retry import (
    api_retry,
    async_circuit_breaker,
    jira_breaker,
)

class JiraUpdateService(JiraService):

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_issue_field_async(self, ...):
        ...

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_issue_field_with_adf_async(self, ...):
        ...

    @async_circuit_breaker(jira_breaker)
    @api_retry
    async def update_latest_status_append_async(self, ...):
        ...
```

**Note:** Remove all 7 `@retry` decorators and replace with the pattern above.

---

### 2. LLM Service (`llm_service.py`)

**Current:**
```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

class RateLimitError(Exception):
    pass

class LLMService:

    @retry(
        retry=retry_if_exception_type(RateLimitError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True
    )
    async def _invoke_with_retry(self, prompt: str, **kwargs) -> str:
        try:
            response = await self._llm.ainvoke(prompt, **kwargs)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            if '429' in str(e).lower() or 'rate limit' in str(e).lower():
                raise RateLimitError(f"Rate limit exceeded: {e}") from e
            raise
```

**After Migration:**
```python
from qm_app.utils.retry import (
    create_retry_decorator,
    async_circuit_breaker,
    openai_breaker,
)

class RateLimitError(Exception):
    """Raised when API rate limit is exceeded (429)."""
    pass

# Custom retry for LLM with rate limit handling
llm_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    jitter=1.0,
    exception_types=(RateLimitError,),  # Only retry rate limit errors
)

class LLMService:

    @async_circuit_breaker(openai_breaker)
    @llm_retry
    async def _invoke_with_retry(self, prompt: str, **kwargs) -> str:
        try:
            response = await self._llm.ainvoke(prompt, **kwargs)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            if '429' in str(e).lower() or 'rate limit' in str(e).lower():
                raise RateLimitError(f"Rate limit exceeded: {e}") from e
            raise
```

**Benefits:**
- Circuit breaker prevents wasting money on OpenAI when service is down
- `openai_breaker` opens after just 3 failures (fail fast for expensive APIs)
- Jitter prevents thundering herd when rate limit resets

---

### 3. AWS Helper (`aws_helper.py`)

**Current:**
```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from qm_app.services.aws_service.config import (
    RETRY_ATTEMPTS,
    RETRY_WAIT_MIN,
    RETRY_WAIT_MAX
)

@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
    retry=retry_if_exception_type((requests.RequestException, ConnectionError)),
    reraise=True
)
def get_latest_version(branch: str, service: str, session=None) -> str:
    ...

class AWSHelperService:

    @retry(
        stop=stop_after_attempt(RETRY_ATTEMPTS),
        wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
        retry=retry_if_exception_type((requests.RequestException, ConnectionError)),
        reraise=True
    )
    def _get_environment_info(self) -> Dict[str, str]:
        ...
```

**After Migration:**
```python
from qm_app.utils.retry import (
    with_retry,
    sync_circuit_breaker,
    external_api_breaker,
)

from qm_app.services.aws_service.config import (
    RETRY_ATTEMPTS,
    RETRY_WAIT_MIN,
    RETRY_WAIT_MAX
)

# Create custom retry matching existing config
aws_retry = with_retry(
    max_attempts=RETRY_ATTEMPTS,
    min_wait=RETRY_WAIT_MIN,
    max_wait=RETRY_WAIT_MAX,
    jitter=1.0,
    exceptions=(requests.RequestException, ConnectionError),
)

@sync_circuit_breaker(external_api_breaker)
@aws_retry
def get_latest_version(branch: str, service: str, session=None) -> str:
    ...

class AWSHelperService:

    @sync_circuit_breaker(external_api_breaker)
    @aws_retry
    def _get_environment_info(self) -> Dict[str, str]:
        ...
```

---

### 4. Confluence Content Service (`confluence_content_service.py`)

**Current:**
```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type
)

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=10),
    retry=retry_if_exception_type((requests.RequestException,)),
    reraise=True
)
async def some_method(self):
    ...
```

**After Migration:**
```python
from qm_app.utils.retry import api_retry

class ConfluenceContentService:

    @api_retry
    async def some_method(self):
        ...
```

**Note:** This service already uses `wait_exponential_jitter`, so migration is simpler.

---

### 5. GitHub PR Service (`github_pr_service.py`)

**Current:**
```python
from tenacity import retry, stop_after_attempt, wait_exponential

class GitHubPRService:

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    def get_pr_details(self, ...):
        ...
```

**After Migration:**
```python
from qm_app.utils.retry import api_retry

class GitHubPRService:

    @api_retry  # Sync-compatible tenacity decorator
    def get_pr_details(self, ...):
        ...
```

---

### 6. Image Download Service (`image_download_service.py`)

**Current:**
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
def download_image(url: str) -> bytes:
    ...
```

**After Migration:**
```python
from qm_app.utils.retry import (
    api_retry,
    sync_circuit_breaker,
    image_service_breaker,
)

@sync_circuit_breaker(image_service_breaker)
@api_retry
def download_image(url: str) -> bytes:
    ...
```

---

### 7. Web Scraper (`scraping/web_scraper.py`)

**Current:**
```python
from tenacity import retry, stop_after_attempt, wait_exponential

class WebScraper:

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
    def scrape(self, url: str):
        ...
```

**After Migration:**
```python
from qm_app.utils.retry import default_retry

class WebScraper:

    @default_retry  # 3 attempts, 1-30s backoff with jitter
    def scrape(self, url: str):
        ...
```

---

## Migration Checklist per File

For each file being migrated:

- [ ] **Update imports**: Replace `from tenacity import ...` with `from qm_app.utils.retry import ...`
- [ ] **Replace decorators**: Change `@retry(...)` to appropriate centralized decorator
- [ ] **Add circuit breaker** (if needed): Add `@async_circuit_breaker(breaker)` or `@sync_circuit_breaker(breaker)`
- [ ] **Remove unused imports**: Remove tenacity imports if no longer used
- [ ] **Run tests**: Verify functionality with existing tests
- [ ] **Test circuit breaker**: Verify circuit breaker behavior with simulated failures

---

## Decorator Quick Reference

### Pre-configured Retry Decorators

| Decorator | Attempts | Wait | Use Case |
|-----------|----------|------|----------|
| `@default_retry` | 3 | 1-30s + jitter | General use |
| `@api_retry` | 5 | 0.5-60s + jitter | External APIs |
| `@quick_retry` | 2 | 0.1-1s + jitter | Fast operations |

### Pre-configured Circuit Breakers

| Breaker | Fail Max | Reset Timeout | Use Case |
|---------|----------|---------------|----------|
| `jira_breaker` | 5 | 60s | Jira API calls |
| `openai_breaker` | 3 | 30s | OpenAI/LLM APIs |
| `external_api_breaker` | 5 | 30s | Generic external APIs |
| `image_service_breaker` | 5 | 45s | Image download services |

### Custom Retry Creation

```python
from qm_app.utils.retry import create_retry_decorator, with_retry

# For async functions (also works for sync)
custom_retry = create_retry_decorator(
    max_attempts=5,
    min_wait=2.0,
    max_wait=30.0,
    jitter=2.0,
    exception_types=(MyCustomError,),
)

# For sync functions (convenience wrapper)
@with_retry(max_attempts=3, min_wait=1.0)
def my_sync_function():
    ...
```

---

## Testing Strategy

### Unit Tests

For each migrated service, ensure:

1. **Retry behavior works:**
   ```python
   @pytest.mark.asyncio
   async def test_retry_on_transient_error():
       """Verify retry happens on transient errors."""
       call_count = 0

       @api_retry
       async def flaky_function():
           nonlocal call_count
           call_count += 1
           if call_count < 3:
               raise httpx.ConnectError("Connection failed")
           return "success"

       result = await flaky_function()
       assert result == "success"
       assert call_count == 3  # Retried twice
   ```

2. **Circuit breaker trips:**
   ```python
   @pytest.mark.asyncio
   async def test_circuit_breaker_opens():
       """Verify circuit breaker opens after max failures."""
       breaker = create_circuit_breaker("test", fail_max=2, reset_timeout=1)

       @async_circuit_breaker(breaker)
       async def always_fails():
           raise Exception("Service error")

       # First two calls should attempt
       with pytest.raises(Exception):
           await always_fails()
       with pytest.raises(Exception):
           await always_fails()

       # Third call should fail immediately
       with pytest.raises(CircuitBreakerOpenError):
           await always_fails()
   ```

### Integration Tests

Run existing integration tests to verify no regression:

```bash
# Run all tests
pytest tests/

# Run specific service tests
pytest tests/test_jira_service.py
pytest tests/test_llm_service.py
```

---

## Rollback Plan

If issues are discovered after migration:

1. **Revert to previous imports:**
   ```python
   # Revert from:
   from qm_app.utils.retry import api_retry
   
   # Back to:
   from tenacity import retry, stop_after_attempt, wait_exponential
   ```

2. **Revert decorator:**
   ```python
   # Revert from:
   @async_circuit_breaker(jira_breaker)
   @api_retry
   
   # Back to:
   @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
   ```

3. **Deploy previous version** if critical issues in production

## Migration Status ✅

> **All migrations completed on 2024-12-19**
> **All tenacity imports fully replaced with self-defined decorators**

| File | Status | Custom Retry Decorator | Circuit Breaker |
|------|--------|------------------------|-----------------|
| `jira_service/jira_update_service.py` | ✅ Complete | `@api_retry` | `jira_breaker` |
| `jira_service/jira_service.py` | ✅ Complete | `@api_retry` | `jira_breaker` |
| `jira_service/jira_base_service.py` | ✅ Complete | `@api_retry` | `jira_breaker` |
| `llm/llm_service.py` | ✅ Complete | `@llm_rate_limit_retry` (custom for RateLimitError) | `openai_breaker` |
| `llm/openrouter_service.py` | ✅ Complete | `@openrouter_rate_limit_retry` (custom for OpenRouterRateLimitError) | `openai_breaker` |
| `aws_service/aws_helper.py` | ✅ Complete | `@aws_retry` (custom with RETRY_ATTEMPTS config) | `external_api_breaker` |
| `confluence_service/confluence_content_service.py` | ✅ Complete | `@confluence_image_retry` (custom for ConnectionError/TimeoutError) | `external_api_breaker` |
| `github_service/github_pr_service.py` | ✅ Complete | `@api_retry` | `external_api_breaker` |
| `image_convert_service/image_download_service.py` | ✅ Complete | `@api_retry` | `image_service_breaker` |
| `test_result_service/test_result_service.py` | ✅ Complete | `@api_retry` | `external_api_breaker` |
| `scraping/web_scraper.py` | ✅ Complete | `@api_retry` | `external_api_breaker` |

---

## Questions?

For questions about this migration:
1. Review the retry module: `qm_app/utils/retry.py`
2. Review the circuit breaker module: `qm_app/utils/circuit_breaker.py`
3. Check the design doc: `docs/migration/RETRY_WITH_CIRCUITBREAKER.md`
4. Consult with the team lead

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2024-12-19 | - | Initial migration guide |
| 1.1 | 2024-12-19 | - | **Migration Complete** - All 11 files migrated with circuit breaker protection |
| 1.2 | 2024-12-19 | - | **Tenacity Fully Removed** - All raw `@retry` decorators replaced with self-defined `create_retry_decorator` |
