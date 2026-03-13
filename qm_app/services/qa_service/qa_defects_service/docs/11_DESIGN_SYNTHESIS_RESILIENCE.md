# Design: Phase 5 Synthesis Resilience - Adaptive Retry with Smaller Chunks

> **Design Document** - Created: 2026-01-20
> 
> This document describes the resilience enhancement for Phase 5 Synthesis,
> implementing adaptive retry with smaller chunks on JSON parse failures.
> 
> **Status**: 🔲 TODO - Design Complete, Implementation Pending
> 
> **Prerequisite**: Phase 5 Implementation (10_TDD_PHASE_5_SYNTHESIZE.md)

---

## 1. Problem Statement

### 1.1 Error Observed

```
ERROR | phase_synthesize:synthesize_report_phase:643 | Phase 5 failed: 
Expecting value: line 321 column 1 (char 1760)
```

### 1.2 Root Cause Analysis

The error is a **JSON parsing failure** from the OpenAI Agents SDK when attempting to parse the LLM's structured output into `CategorySynthesis` or `FeatureReport`. Key indicators:

| Indicator | Interpretation |
|:----------|:---------------|
| `"Expecting value: line 321"` | Parser expected JSON value at line 321 of response |
| `"column 1 (char 1760)"` | The response was truncated at ~1760 characters |
| Error location | Caught in `synthesize_report_phase` exception handler |

**Common Causes:**

1. **Output Token Limit** - LLM response exceeded output limit and was truncated mid-JSON
2. **Large Input Context** - Many defects produce verbose output that gets cut off
3. **Model Behavior** - Occasional non-JSON preamble/postamble in response

### 1.3 Current Mitigations

| Mitigation | Status | Limitation |
|:-----------|:-------|:-----------|
| `max_tokens=8096` in ModelSettings | ✅ Applied | Still fails for very large categories |
| Chunking within categories | ✅ Applied | Chunk size is fixed |
| No retry mechanism | ❌ Missing | Single failure fails entire phase |

---

## 2. Proposed Solution: Adaptive Retry with Smaller Chunks

### 2.1 Strategy Overview

When a synthesis operation fails with a JSON parse error:

1. **Detect Recoverable Error** - Identify if the error is a JSON parse failure
2. **Reduce Chunk Size** - Halve the chunk size for retry
3. **Retry with Smaller Chunks** - Re-run synthesis with reduced chunk size
4. **Bounded Retries** - Limit retry depth to prevent infinite loops

### 2.2 Design Goals

| Goal | Implementation |
|:-----|:---------------|
| **Minimal Invasiveness** | Add retry wrapper, don't change agent logic |
| **Functional Style** | Pure functions for error detection and chunk size calculation |
| **Configurable** | Retry behavior controlled by config |
| **Observable** | Clear logging at each retry level |
| **Bounded** | Maximum retry depth prevents runaway |

### 2.3 Configuration Extensions

**File**: `config/qa_defects_service.yaml`

```yaml
qa_defects:
  orchestration:
    # Existing synthesis config
    synthesis_chunk_size: 10
    synthesis_max_chunks: 20
    synthesis_max_categories_parallel: 5
    
    # NEW: Resilience config
    synthesis_retry_enabled: true          # Enable adaptive retry
    synthesis_retry_max_depth: 3           # Max retry attempts (chunk halvings)
    synthesis_retry_min_chunk_size: 2      # Don't retry if chunk size < this
    synthesis_retry_on_parse_error: true   # Retry on JSON parse errors
```

---

## 3. Architecture

### 3.1 Control Flow Diagram

```mermaid
graph TD
    subgraph "Resilient Synthesis Flow"
        Start[synthesize_single_category] --> TryDirect{try direct/chunk synthesis}
        
        TryDirect -->|Success| Success[Return CategorySynthesis]
        TryDirect -->|Failure| CheckError{is_recoverable_error?}
        
        CheckError -->|No| PropagateError[Raise Exception]
        CheckError -->|Yes| CheckRetry{can_retry?}
        
        CheckRetry -->|depth >= max| ExhaustError[Raise RetryExhausted]
        CheckRetry -->|chunk_size < min| ExhaustError
        CheckRetry -->|Yes| Halve[halve_chunk_size]
        
        Halve --> LogRetry[Log retry attempt]
        LogRetry --> RechunkCat[Re-chunk category]
        RechunkCat --> TryDirect
    end
```

### 3.2 Component Diagram

```mermaid
graph LR
    subgraph "Phase 5 Resilient Components"
        PS[phase_synthesize.py] --> RW[resilient_synthesis_wrapper]
        RW --> ErrorDetect[is_recoverable_parse_error]
        RW --> ChunkCalc[calculate_reduced_chunk_size]
        RW --> SynthFn[original synthesis function]
        
        PS --> RC[RetryConfig]
        RC --> Config[QADefectsOrchestrationConfig]
    end
```

---

## 4. Data Models

### 4.1 NEW: RetryContext (Tracks Retry State)

**File**: `models/qa_defects_config_models.py` (ADD)

```python
@dataclass(frozen=True)
class SynthesisRetryContext:
    """
    Immutable context tracking retry state for synthesis operations.
    
    Passed through retry attempts to track depth and chunk size evolution.
    """
    current_depth: int = 0            # Current retry depth (0 = first attempt)
    original_chunk_size: int = 10     # Initial chunk size from config
    current_chunk_size: int = 10      # Current chunk size (decreases on retry)
    max_depth: int = 3                # Max retry depth from config
    min_chunk_size: int = 2           # Minimum chunk size to attempt
    
    @property
    def can_retry(self) -> bool:
        """Check if another retry is possible."""
        return (
            self.current_depth < self.max_depth and
            self.current_chunk_size >= self.min_chunk_size * 2
        )
    
    def with_reduced_chunk_size(self) -> "SynthesisRetryContext":
        """Create new context with halved chunk size (immutable)."""
        new_chunk_size = max(self.current_chunk_size // 2, self.min_chunk_size)
        return SynthesisRetryContext(
            current_depth=self.current_depth + 1,
            original_chunk_size=self.original_chunk_size,
            current_chunk_size=new_chunk_size,
            max_depth=self.max_depth,
            min_chunk_size=self.min_chunk_size,
        )
    
    @classmethod
    def from_config(cls, orch_config: "QADefectsOrchestrationConfig") -> "SynthesisRetryContext":
        """Create initial context from config."""
        return cls(
            current_depth=0,
            original_chunk_size=orch_config.synthesis_chunk_size,
            current_chunk_size=orch_config.synthesis_chunk_size,
            max_depth=orch_config.synthesis_retry_max_depth,
            min_chunk_size=orch_config.synthesis_retry_min_chunk_size,
        )
```

### 4.2 UPDATE: QADefectsOrchestrationConfig

**File**: `models/qa_defects_config_models.py` (MODIFY)

```python
@dataclass(frozen=True)
class QADefectsOrchestrationConfig:
    """Orchestration phase configuration."""
    
    # Existing fields...
    synthesis_chunk_size: int = 10
    synthesis_max_chunks: int = 20
    synthesis_max_categories_parallel: int = 5
    
    # NEW: Resilience fields
    synthesis_retry_enabled: bool = True
    synthesis_retry_max_depth: int = 3
    synthesis_retry_min_chunk_size: int = 2
    synthesis_retry_on_parse_error: bool = True
    
    @classmethod
    def from_config(cls, config_service) -> "QADefectsOrchestrationConfig":
        qa_defects = config_service.get("qa_defects", {})
        orchestration = qa_defects.get("orchestration", {})
        
        return cls(
            # Existing...
            synthesis_chunk_size=orchestration.get("synthesis_chunk_size", 10),
            synthesis_max_chunks=orchestration.get("synthesis_max_chunks", 20),
            synthesis_max_categories_parallel=orchestration.get("synthesis_max_categories_parallel", 5),
            
            # NEW
            synthesis_retry_enabled=orchestration.get("synthesis_retry_enabled", True),
            synthesis_retry_max_depth=orchestration.get("synthesis_retry_max_depth", 3),
            synthesis_retry_min_chunk_size=orchestration.get("synthesis_retry_min_chunk_size", 2),
            synthesis_retry_on_parse_error=orchestration.get("synthesis_retry_on_parse_error", True),
        )
```

---

## 5. Implementation

### 5.1 Pure Functions for Error Detection

**File**: `orchestration/phase_synthesize.py` (ADD)

```python
# =============================================================================
# Error Detection (Pure Functions)
# =============================================================================


def is_json_parse_error(error: Exception) -> bool:
    """
    Detect if an exception is a JSON parsing error.
    
    These typically indicate truncated or malformed LLM output.
    
    Args:
        error: The caught exception
        
    Returns:
        True if this is a recoverable JSON parse error
    """
    error_str = str(error).lower()
    
    # Common JSON parse error patterns
    parse_error_patterns = [
        "expecting value",           # json.JSONDecodeError
        "unterminated string",       # Truncated string
        "expecting property name",   # Missing key
        "expecting ',' delimiter",   # Incomplete object/array
        "expecting ':' delimiter",   # Malformed key-value
        "extra data",                # Text after JSON
        "invalid \\escape",          # Bad escape sequence
    ]
    
    return any(pattern in error_str for pattern in parse_error_patterns)


def is_validation_error(error: Exception) -> bool:
    """
    Detect if an exception is a Pydantic validation error.
    
    These may indicate the LLM produced valid JSON but wrong structure.
    """
    return "validationerror" in type(error).__name__.lower()


def is_recoverable_synthesis_error(
    error: Exception,
    retry_on_parse: bool = True,
) -> bool:
    """
    Determine if an error is recoverable via retry with smaller chunks.
    
    Args:
        error: The caught exception
        retry_on_parse: Whether to retry on parse errors
        
    Returns:
        True if retry might help
    """
    if retry_on_parse and is_json_parse_error(error):
        return True
    
    # Don't retry validation errors - they won't be fixed by smaller chunks
    if is_validation_error(error):
        return False
    
    # Don't retry other errors (API errors, network issues, etc.)
    return False
```

### 5.2 Resilient Category Synthesis Wrapper

**File**: `orchestration/phase_synthesize.py` (ADD)

```python
# =============================================================================
# Resilient Synthesis with Adaptive Retry
# =============================================================================


async def synthesize_single_category_with_retry(
    summaries: List[DefectSummary],
    category_name: str,
    category_priority: int,
    orch_config: QADefectsOrchestrationConfig,
    focus_context: Optional[str] = None,
    retry_context: Optional[SynthesisRetryContext] = None,
) -> CategorySynthesis:
    """
    Resilient wrapper for single category synthesis with adaptive retry.
    
    On JSON parse failures:
    1. Detects if error is recoverable
    2. Halves chunk size
    3. Retries with smaller chunks
    4. Repeats until success or retry exhausted
    
    Args:
        summaries: DefectSummary objects in this category
        category_name: Name of the category
        category_priority: Priority order
        orch_config: Orchestration configuration
        focus_context: Optional user focus areas
        retry_context: Current retry state (None for first attempt)
        
    Returns:
        CategorySynthesis for this category
        
    Raises:
        RuntimeError: If all retries exhausted
    """
    # Initialize retry context on first attempt
    if retry_context is None:
        retry_context = SynthesisRetryContext.from_config(orch_config)
    
    try:
        # Use current chunk size from retry context
        return await _synthesize_category_with_chunk_size(
            summaries=summaries,
            category_name=category_name,
            category_priority=category_priority,
            chunk_size=retry_context.current_chunk_size,
            max_chunks=orch_config.synthesis_max_chunks,
            focus_context=focus_context,
        )
        
    except Exception as e:
        # Check if error is recoverable
        if not is_recoverable_synthesis_error(
            e, 
            retry_on_parse=orch_config.synthesis_retry_on_parse_error,
        ):
            logger.error(
                f"Phase 5: Non-recoverable error for category '{category_name}': {e}"
            )
            raise
        
        # Check if we can retry
        if not retry_context.can_retry:
            logger.error(
                f"Phase 5: Retry exhausted for category '{category_name}' "
                f"(depth={retry_context.current_depth}, "
                f"chunk_size={retry_context.current_chunk_size})"
            )
            raise RuntimeError(
                f"Synthesis failed for '{category_name}' after "
                f"{retry_context.current_depth} retries: {e}"
            )
        
        # Retry with smaller chunks
        new_context = retry_context.with_reduced_chunk_size()
        
        logger.warning(
            f"Phase 5: Retrying category '{category_name}' with smaller chunks "
            f"(attempt {new_context.current_depth}, "
            f"chunk_size: {retry_context.current_chunk_size} → {new_context.current_chunk_size})"
        )
        
        return await synthesize_single_category_with_retry(
            summaries=summaries,
            category_name=category_name,
            category_priority=category_priority,
            orch_config=orch_config,
            focus_context=focus_context,
            retry_context=new_context,
        )


async def _synthesize_category_with_chunk_size(
    summaries: List[DefectSummary],
    category_name: str,
    category_priority: int,
    chunk_size: int,
    max_chunks: int,
    focus_context: Optional[str] = None,
) -> CategorySynthesis:
    """
    Core category synthesis with explicit chunk size.
    
    Extracted from synthesize_single_category to support dynamic chunk sizing.
    
    Args:
        summaries: DefectSummary objects in this category
        category_name: Name of the category
        category_priority: Priority order
        chunk_size: Size of each chunk
        max_chunks: Max parallel chunk synthesis calls
        focus_context: Optional user focus areas
        
    Returns:
        CategorySynthesis for this category
    """
    if len(summaries) <= chunk_size:
        # Direct synthesis for small categories
        logger.info(
            f"Phase 5: Direct synthesis for category '{category_name}' "
            f"({len(summaries)} items, chunk_size={chunk_size})"
        )
        return await synthesize_category_direct(
            summaries=summaries,
            category_name=category_name,
            category_priority=category_priority,
            focus_context=focus_context,
        )
    else:
        # Chunk-reduce for large categories
        logger.info(
            f"Phase 5: Chunk-reduce synthesis for category '{category_name}' "
            f"({len(summaries)} items, chunk_size={chunk_size})"
        )
        
        # Chunk within this category
        chunks = chunk_summaries(summaries, chunk_size)
        
        # Parallel chunk synthesis
        partials = await synthesize_chunks_parallel(
            chunks=chunks,
            category_name=category_name,
            max_concurrency=max_chunks,
            focus_context=focus_context,
        )
        
        # Merge partial reports
        merged = merge_partial_reports(partials)
        
        # Synthesize category from merged partial
        return await synthesize_category_from_partial(
            merged_partial=merged,
            category_name=category_name,
            category_priority=category_priority,
            focus_context=focus_context,
        )
```

### 5.3 Update synthesize_all_categories to Use Resilient Wrapper

**File**: `orchestration/phase_synthesize.py` (MODIFY)

```python
async def synthesize_all_categories(
    category_groups: Dict[str, List[DefectSummary]],
    category_plan: Optional[IssueCategoryPlan],
    orch_config: QADefectsOrchestrationConfig,
    focus_context: Optional[str] = None,
) -> List[CategorySynthesis]:
    """
    Synthesize all categories in parallel with bounded concurrency.
    
    Uses resilient wrapper with adaptive retry on parse failures.
    
    Args:
        category_groups: Dict of category_name -> summaries
        category_plan: Optional IssueCategoryPlan from Phase 4 (for priority info)
        orch_config: Orchestration configuration
        focus_context: Optional user focus areas
        
    Returns:
        List of CategorySynthesis objects (one per category, sorted by priority)
        
    Raises:
        RuntimeError: If all category syntheses fail
    """
    semaphore = asyncio.Semaphore(orch_config.synthesis_max_categories_parallel)
    
    def get_priority(cat_name: str) -> int:
        """Get priority from category plan, default to 99."""
        if category_plan:
            bucket = category_plan.get_bucket_by_name(cat_name)
            if bucket:
                return bucket.priority_order
        return 99
    
    async def synthesize_with_semaphore(
        cat_name: str,
        cat_summaries: List[DefectSummary],
    ) -> CategorySynthesis:
        async with semaphore:
            # USE RESILIENT WRAPPER (CHANGED)
            if orch_config.synthesis_retry_enabled:
                return await synthesize_single_category_with_retry(
                    summaries=cat_summaries,
                    category_name=cat_name,
                    category_priority=get_priority(cat_name),
                    orch_config=orch_config,
                    focus_context=focus_context,
                    retry_context=None,  # Will be initialized inside
                )
            else:
                # Fallback to original behavior if retry disabled
                return await synthesize_single_category(
                    summaries=cat_summaries,
                    category_name=cat_name,
                    category_priority=get_priority(cat_name),
                    orch_config=orch_config,
                    focus_context=focus_context,
                )
    
    # ... rest of function unchanged
```

---

## 6. Test Cases

### 6.1 Unit Tests for Error Detection

**File**: `tests/test_phase_synthesize_resilience.py`

```python
"""
Unit tests for Phase 5 Synthesis Resilience.

Tests the adaptive retry mechanism for handling JSON parse failures.
"""

import pytest
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize import (
    is_json_parse_error,
    is_validation_error,
    is_recoverable_synthesis_error,
)


class TestErrorDetection:
    """Tests for error detection pure functions."""
    
    def test_is_json_parse_error_expecting_value(self):
        """Detects 'Expecting value' JSON parse error."""
        error = json.JSONDecodeError(
            "Expecting value: line 321 column 1 (char 1760)",
            doc="",
            pos=1760,
        )
        assert is_json_parse_error(error) is True
    
    def test_is_json_parse_error_unterminated_string(self):
        """Detects unterminated string error."""
        error = json.JSONDecodeError(
            "Unterminated string starting at: line 50 column 10",
            doc="",
            pos=500,
        )
        assert is_json_parse_error(error) is True
    
    def test_is_json_parse_error_non_json_error(self):
        """Does not match non-JSON errors."""
        error = RuntimeError("Connection timeout")
        assert is_json_parse_error(error) is False
    
    def test_is_recoverable_parse_enabled(self):
        """Recoverable when parse retry enabled."""
        error = json.JSONDecodeError("Expecting value", doc="", pos=0)
        assert is_recoverable_synthesis_error(error, retry_on_parse=True) is True
    
    def test_is_recoverable_parse_disabled(self):
        """Not recoverable when parse retry disabled."""
        error = json.JSONDecodeError("Expecting value", doc="", pos=0)
        assert is_recoverable_synthesis_error(error, retry_on_parse=False) is False
```

### 6.2 Unit Tests for RetryContext

**File**: `tests/test_phase_synthesize_resilience.py` (CONTINUE)

```python
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    SynthesisRetryContext,
)


class TestSynthesisRetryContext:
    """Tests for SynthesisRetryContext dataclass."""
    
    def test_initial_state(self):
        """Initial context has correct defaults."""
        ctx = SynthesisRetryContext()
        assert ctx.current_depth == 0
        assert ctx.current_chunk_size == 10
        assert ctx.can_retry is True
    
    def test_can_retry_at_max_depth(self):
        """Cannot retry when at max depth."""
        ctx = SynthesisRetryContext(current_depth=3, max_depth=3)
        assert ctx.can_retry is False
    
    def test_can_retry_at_min_chunk_size(self):
        """Cannot retry when chunk size is at minimum."""
        ctx = SynthesisRetryContext(current_chunk_size=2, min_chunk_size=2)
        assert ctx.can_retry is False
    
    def test_with_reduced_chunk_size_halves(self):
        """Reducing chunk size halves it."""
        ctx = SynthesisRetryContext(current_chunk_size=10)
        new_ctx = ctx.with_reduced_chunk_size()
        
        assert new_ctx.current_chunk_size == 5
        assert new_ctx.current_depth == 1
    
    def test_with_reduced_chunk_size_respects_minimum(self):
        """Chunk size doesn't go below minimum."""
        ctx = SynthesisRetryContext(current_chunk_size=3, min_chunk_size=2)
        new_ctx = ctx.with_reduced_chunk_size()
        
        assert new_ctx.current_chunk_size == 2  # Clamped to min
    
    def test_immutability(self):
        """Reducing chunk size creates new context, original unchanged."""
        ctx = SynthesisRetryContext(current_chunk_size=10)
        new_ctx = ctx.with_reduced_chunk_size()
        
        assert ctx.current_chunk_size == 10  # Unchanged
        assert new_ctx.current_chunk_size == 5
```

### 6.3 Integration Tests

**File**: `tests/test_phase_synthesize_resilience.py` (CONTINUE)

```python
from unittest.mock import AsyncMock, patch
import json


class TestResilientCategorySynthesis:
    """Integration tests for resilient category synthesis."""
    
    @pytest.mark.asyncio
    async def test_success_on_first_attempt(self):
        """No retry when first attempt succeeds."""
        # Mock successful synthesis
        with patch(
            "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize"
            "._synthesize_category_with_chunk_size"
        ) as mock_synth:
            mock_synth.return_value = CategorySynthesis(
                category_name="Test",
                category_risk_level="LOW",
                # ... other fields
            )
            
            result = await synthesize_single_category_with_retry(
                summaries=[...],
                category_name="Test",
                category_priority=1,
                orch_config=orch_config,
            )
            
            assert mock_synth.call_count == 1
            assert result.category_name == "Test"
    
    @pytest.mark.asyncio
    async def test_retry_on_json_parse_error(self):
        """Retries with smaller chunks on JSON parse error."""
        call_count = 0
        
        async def mock_synth(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            
            if call_count == 1:
                # First call fails with parse error
                raise json.JSONDecodeError("Expecting value", doc="", pos=0)
            else:
                # Second call succeeds
                return CategorySynthesis(
                    category_name="Test",
                    category_risk_level="LOW",
                    # ...
                )
        
        with patch(
            "...._synthesize_category_with_chunk_size",
            side_effect=mock_synth,
        ):
            result = await synthesize_single_category_with_retry(
                summaries=[...],
                category_name="Test",
                category_priority=1,
                orch_config=orch_config,
            )
            
            assert call_count == 2  # Retried once
            assert result.category_name == "Test"
    
    @pytest.mark.asyncio
    async def test_exhausted_retries(self):
        """Raises RuntimeError when retries exhausted."""
        async def always_fail(*args, **kwargs):
            raise json.JSONDecodeError("Expecting value", doc="", pos=0)
        
        with patch(
            "...._synthesize_category_with_chunk_size",
            side_effect=always_fail,
        ):
            with pytest.raises(RuntimeError, match="after .* retries"):
                await synthesize_single_category_with_retry(
                    summaries=[...],
                    category_name="Test",
                    category_priority=1,
                    orch_config=orch_config,
                )
```

---

## 7. Logging and Observability

### 7.1 Log Messages

| Level | Message | When |
|:------|:--------|:-----|
| `INFO` | `"Phase 5: Direct synthesis for category..."` | Normal direct synthesis |
| `INFO` | `"Phase 5: Chunk-reduce synthesis for category..."` | Normal chunk synthesis |
| `WARNING` | `"Phase 5: Retrying category 'X' with smaller chunks (attempt N, chunk_size: A → B)"` | On retry |
| `ERROR` | `"Phase 5: Non-recoverable error for category..."` | Non-retryable error |
| `ERROR` | `"Phase 5: Retry exhausted for category..."` | All retries failed |

### 7.2 Metrics (Future)

For observability in production, consider adding metrics:

```python
# Future: Metrics to track
synthesis_retries_total = Counter(
    "qa_defects_synthesis_retries_total",
    "Total synthesis retry attempts",
    ["category_name", "attempt"],
)

synthesis_failures_total = Counter(
    "qa_defects_synthesis_failures_total",
    "Total synthesis failures after retries",
    ["category_name", "error_type"],
)
```

---

## 8. Implementation Checklist

### 8.1 Code Changes

- [ ] Update `QADefectsOrchestrationConfig` with retry fields
- [ ] Add `SynthesisRetryContext` dataclass
- [ ] Add error detection pure functions to `phase_synthesize.py`
- [ ] Add `synthesize_single_category_with_retry` wrapper
- [ ] Extract `_synthesize_category_with_chunk_size` helper
- [ ] Update `synthesize_all_categories` to use retry wrapper
- [ ] Update `qa_defects_service.yaml` with retry config

### 8.2 Tests

- [ ] Unit tests for `is_json_parse_error`
- [ ] Unit tests for `is_recoverable_synthesis_error`
- [ ] Unit tests for `SynthesisRetryContext`
- [ ] Integration test: success on first attempt
- [ ] Integration test: retry on parse error
- [ ] Integration test: exhausted retries
- [ ] Integration test: non-recoverable error

### 8.3 Documentation

- [ ] Update `10_TDD_PHASE_5_SYNTHESIZE.md` with resilience section reference
- [ ] Add log message documentation

---

## 9. Rollback Plan

If the resilience feature causes issues:

1. Set `synthesis_retry_enabled: false` in config
2. The code path falls back to original `synthesize_single_category`
3. No code changes required

---

## 10. Open Questions

| Question | Decision |
|:---------|:---------|
| Should we also retry `synthesize_final_from_categories`? | **Yes** - Add similar wrapper for Tier 2 |
| Exponential backoff between retries? | **No** - Smaller chunks should be the fix, not waiting |
| Retry on validation errors? | **No** - These indicate schema mismatch, not truncation |
| Alert on retry exhaustion? | **Consider** - Add alerting in future iteration |

---

## 11. Version History

| Version | Date | Author | Changes |
|:--------|:-----|:-------|:--------|
| 1.0 | 2026-01-20 | AI Assistant | Initial design |
