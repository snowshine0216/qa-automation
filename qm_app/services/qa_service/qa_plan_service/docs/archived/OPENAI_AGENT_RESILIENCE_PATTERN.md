# OpenAI Agent Resilience Pattern: Retry & Circuit Breaker

> **Reference**: Extracted from `1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md` for reuse across all OpenAI Agent implementations.

## Summary

| Question | Answer |
|----------|--------|
| Is retry/circuit breaker required for all OpenAI agent calls? | **YES, strongly recommended** |
| Which decorator to use? | `@async_circuit_breaker(openai_breaker)` + `@api_retry` (outer to inner) |
| Are the utilities already implemented? | **YES** - `qm_app/utils/retry.py` and `qm_app/utils/circuit_breaker.py` |
| Pre-configured breaker available? | **YES** - `openai_breaker` with fail_max=5, reset_timeout=30s |
| Apply to streaming functions? | **YES** - Wrap the initialization, not the generator itself |

---

## Why It's Required

The OpenAI Agents SDK does **not** provide built-in retry or circuit breaker mechanisms. The SDK's `Runner.run()` and `Runner.run_streamed()` make raw HTTP calls to OpenAI APIs. To ensure fault tolerance, you must wrap agent calls with the existing resilience utilities.

---

## Available Utilities

| Module | Key Exports | Purpose |
|--------|-------------|---------|
| `qm_app/utils/retry.py` | `api_retry`, `default_retry`, `with_retry()` | Exponential backoff retry with jitter |
| `qm_app/utils/circuit_breaker.py` | `openai_breaker`, `async_circuit_breaker`, `with_resilience` | Fail-fast when OpenAI is unavailable |

### Pre-Configured OpenAI Circuit Breaker

```python
# From: qm_app/utils/circuit_breaker.py

openai_breaker = create_circuit_breaker(
    name="openai_api",
    fail_max=5,
    reset_timeout=30,
)
```

---

## Implementation Pattern

### Option 1: Combined Decorator (Recommended)

```python
from qm_app.utils.retry import api_retry
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker

@async_circuit_breaker(openai_breaker)
@api_retry
async def classify_intent(
    user_message: str,
    intent_config: IntentConfig,
    url_validation_config: URLValidationConfig,
    session: SQLAlchemySession | None = None,
) -> QAPlanIntent:
    """
    Classify user intent and extract materials.
    
    Resilience:
        - Retries up to 5 times with exponential backoff (0.5s - 60s)
        - Circuit breaker opens after 5 consecutive failures
        - Fails fast when circuit is open (saves cost, improves UX)
    """
    agent = create_intent_agent(intent_config, url_validation_config)
    result = await Runner.run(agent, user_message, session=session)
    return result.final_output
```

### Option 2: Using with_resilience Helper

```python
from qm_app.utils.retry import with_resilience, api_retry, openai_breaker

classify_intent_resilient = with_resilience(
    circuit_breaker=openai_breaker,
    retry_decorator=api_retry,
)(classify_intent_base)
```

---

## Handling Circuit Breaker Open State

```python
from qm_app.utils.circuit_breaker import CircuitBreakerOpenError

async def process_qa_plan_request(user_message: str, session: SQLAlchemySession):
    try:
        intent = await classify_intent(user_message, config, url_config, session)
        return {"success": True, "intent": intent}
        
    except CircuitBreakerOpenError as e:
        return {
            "success": False,
            "error": "service_unavailable",
            "message": "QA Plan service is temporarily unavailable. Please try again in 30 seconds.",
            "retry_after": 30,
        }
```

---

## Streaming with Resilience

For streaming functions, wrap the initialization (not the generator):

```python
async def classify_intent_streamed(...):
    agent = create_intent_agent(intent_config, url_validation_config)
    result = await _create_stream_with_resilience(agent, user_message, session)
    
    async for event in result.stream_events():
        yield event
    
    return result.final_output


@async_circuit_breaker(openai_breaker)
@api_retry
async def _create_stream_with_resilience(agent, user_message, session):
    """Create stream runner with resilience."""
    return Runner.run_streamed(agent, user_message, session=session)
```

---

## Decision Matrix: When to Apply Resilience

| Agent/Function | Apply Resilience? | Reason |
|----------------|-------------------|--------|
| `classify_intent()` | ✅ **YES** | Entry point, all API calls pass through |
| `classify_intent_streamed()` | ✅ **YES** | Production-facing, user-visible latency |
| `extract_urls_tool()` | ❌ No | Pure function, no external calls |
| `validate_url_tool()` | ❌ No | Pure function, no external calls |
| Future: `generate_qa_plan()` | ✅ **YES** | Longest-running agent, most API calls |
| Future: `publish_to_confluence()` | ⚠️ Separate | Use `external_api_breaker`, different service |

---

## Health Monitoring

```python
from qm_app.utils.circuit_breaker import circuit_breaker_health_check, get_breaker_status, openai_breaker

# Endpoint: GET /api/health/circuits
async def circuit_health_endpoint(request):
    return JsonResponse(circuit_breaker_health_check())

# Endpoint: GET /api/health/openai
async def openai_health_endpoint(request):
    status = get_breaker_status(openai_breaker)
    return JsonResponse({
        "service": "openai",
        "status": "healthy" if status["is_healthy"] else "degraded",
        "details": status,
    })
```

---

## Changelog

| Date | Version | Notes |
|------|---------|-------|
| 2026-01-23 | 1.0 | Extracted from `1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md` |
