# Backend Cost Tracking - Current State & Proposed Fixes

## Document Purpose

This document analyzes the current implementation of cost tracking in the visual diff analyzer and identifies gaps in the data flow. It provides a detailed implementation plan to ensure usage metrics are properly aggregated and persisted throughout the entire analysis pipeline.

---

## Table of Contents
1. [Current Implementation Status](#current-implementation-status)
2. [Data Flow Analysis](#data-flow-analysis)
3. [Identified Gaps](#identified-gaps)
4. [Proposed Fixes](#proposed-fixes)
5. [Implementation Plan](#implementation-plan)
6. [Testing Strategy](#testing-strategy)

---

## Current Implementation Status

### ✅ What's Already Working

| Component | Status | Location | Notes |
|-----------|--------|----------|-------|
| `OpenRouterUsageMetrics` model | ✅ Implemented | `qm_app/services/llm/models/open_router_model.py` | Has `from_response()`, `calculate_cost()`, `calculate_cost_from_config()` |
| `_analyze_with_vision_service()` | ✅ Implemented | `image_processor.py:258-351` | Extracts metrics, calculates cost, passes to result |
| `ImageAnalysisResult.usage_metrics` | ✅ Implemented | `data_model.py:148-165` | Has field and `get_usage_metrics_dict()` |
| `AnalysisResult.usage_metrics` | ✅ Implemented | `data_model.py:176-217` | Has field and `get_aggregated_usage_metrics()` |
| Report-level aggregation | ✅ Implemented | `main.py:218-245` | Manually aggregates from all results |
| `VisualDiffAnalysisReport.cost_metrics` | ✅ Implemented | Database model | JSONField exists |

### ❌ What's Missing

| Component | Status | Issue | Impact |
|-----------|--------|-------|--------|
| `aggregate_image_results()` | ❌ Incomplete | Doesn't aggregate usage_metrics | Test-level metrics lost |
| `process_test_case()` | ❌ Incomplete | Doesn't set `result.usage_metrics` | AnalysisResult has no metrics |
| `VisualDiffTestAnalysis.cost_metrics` | ❌ Missing | No database field | Per-test costs not persisted |
| `save_analysis_result_to_db()` | ❌ Incomplete | Doesn't save cost metrics | Test-level costs lost |

---

## Data Flow Analysis

### Current Flow (with gaps marked)

```
┌─────────────────────────────────────────────────────────────────┐
│ API Response (OpenRouter)                                       │
│ { usage: { prompt_tokens, completion_tokens, total_tokens } }   │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ _analyze_with_vision_service() ✅                               │
│ • Extracts OpenRouterUsageMetrics.from_response()              │
│ • Calculates cost with calculate_cost_from_config()            │
│ • Passes to convert_to_image_analysis_result()                 │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ ImageAnalysisResult ✅                                          │
│ • usage_metrics: OpenRouterUsageMetrics                        │
│ • Has cost data for single image                               │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ process_image_model() ✅                                        │
│ • Returns ImageAnalysisResult with metrics                     │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓ (multiple images)
┌─────────────────────────────────────────────────────────────────┐
│ process_test_case() ⚠️                                          │
│ • Calls aggregate_image_results()                              │
│ • ❌ Aggregation doesn't include usage_metrics                 │
│ • ❌ Doesn't set result.usage_metrics                          │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ AnalysisResult ❌                                               │
│ • usage_metrics = None (NOT SET!)                              │
│ • get_aggregated_usage_metrics() can't work                    │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓ (multiple test cases)
┌─────────────────────────────────────────────────────────────────┐
│ process_batch() ❌                                              │
│ • Returns List[AnalysisResult] with None metrics               │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ main.analyze() ⚠️ (workaround)                                  │
│ • Manually loops through all image_results                     │
│ • Bypasses AnalysisResult.get_aggregated_usage_metrics()       │
│ • Only saves report-level metrics                              │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ Database ⚠️                                                     │
│ • VisualDiffAnalysisReport.cost_metrics ✅ (report-level)      │
│ • VisualDiffTestAnalysis.cost_metrics ❌ (missing field!)      │
└─────────────────────────────────────────────────────────────────┘
```

### Expected Flow (after fixes)

```
API Response → _analyze_with_vision_service() ✅
    ↓
ImageAnalysisResult (per image) ✅
    ↓
process_image_model() ✅
    ↓
aggregate_image_results() ✅ (FIXED)
    ↓ includes usage_metrics in return dict
process_test_case() ✅ (FIXED)
    ↓ sets result.usage_metrics from aggregation
AnalysisResult (per test) ✅
    ↓ has aggregated metrics from all images
save_analysis_result_to_db() ✅ (FIXED)
    ↓ saves cost_metrics JSONField
VisualDiffTestAnalysis ✅ (per test in DB)
    ↓
main.analyze() ✅ (SIMPLIFIED)
    ↓ uses result.get_aggregated_usage_metrics()
VisualDiffAnalysisReport ✅ (report-level in DB)
```

---

## Identified Gaps

### Gap 1: `aggregate_image_results()` Doesn't Aggregate Metrics

**Location:** `qm_app/services/visual_diff/image_analyzer/image_processor_helper.py:363-493`

**Issue:**
```python
def aggregate_image_results(image_results, test_id, start_time) -> Dict[str, Any]:
    # ... aggregates differences, severity, timing ...
    
    return {
        'valid_results': valid_results,
        'all_differences': all_differences,
        'total_differences': total_differences,
        'overall_severity': overall_severity,
        'test_likely_passed': test_likely_passed,
        'needs_human_review': needs_human_review,
        'analysis_time': analysis_time,
        'aggregated_raw_response': aggregated_raw_response,
        'error_message': error_message
        # ❌ NO 'usage_metrics' in return dict!
    }
```

**Impact:** Test-level metrics are never aggregated from individual images.

---

### Gap 2: `process_test_case()` Doesn't Set `usage_metrics`

**Location:** `qm_app/services/visual_diff/image_analyzer/image_processor.py:505-525`

**Issue:**
```python
async def process_test_case(self, test_case, cache_enabled=None) -> AnalysisResult:
    # ... process images ...
    
    aggregation = aggregate_image_results(image_results, test_case.test_id, start_time)
    
    result = AnalysisResult(
        test_case=test_case,
        image_results=aggregation['valid_results'],
        differences=aggregation['all_differences'],
        # ... other fields ...
        # ❌ usage_metrics is NOT set! Defaults to None
    )
    
    return result
```

**Impact:** `AnalysisResult.usage_metrics` is always `None`, making `get_aggregated_usage_metrics()` useless.

---

### Gap 3: Database Missing Per-Test Cost Field

**Location:** `qm_app/models/visual_diff_models.py`

**Issue:**
```python
class VisualDiffTestAnalysis(models.Model):
    # ... existing fields ...
    # ❌ NO cost_metrics field!
```

**Impact:** Per-test costs cannot be persisted to database.

---

### Gap 4: `save_analysis_result_to_db()` Doesn't Save Metrics

**Location:** `qm_app/services/visual_diff/db_utils.py:18-150`

**Issue:**
```python
def save_analysis_result_to_db(analysis_result, report_id=None, analysis_mode="standard"):
    VisualDiffTestAnalysis.objects.update_or_create(
        # ... fields ...
        defaults={
            # ... existing fields ...
            # ❌ NO cost_metrics in defaults!
        }
    )
```

**Impact:** Even if we compute metrics, they won't be saved.

---

## Proposed Fixes

### Fix 1: Update `aggregate_image_results()` to Compute Aggregated Metrics

**File:** `qm_app/services/visual_diff/image_analyzer/image_processor_helper.py`

**Add after line 477 (before the return statement):**

```python
def aggregate_image_results(
    image_results: List[ImageAnalysisResult],
    test_id: str,
    start_time: float
) -> Dict[str, Any]:
    # ... existing aggregation logic ...
    
    # NEW: Aggregate usage metrics from all image results
    usage_metrics = None
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost = 0.0
    total_response_time = 0
    model_used = ""
    
    for result in valid_results:
        if result.usage_metrics:
            metrics = result.usage_metrics
            total_prompt_tokens += metrics.prompt_tokens
            total_completion_tokens += metrics.completion_tokens
            total_cost += metrics.estimated_cost_usd
            total_response_time += metrics.response_time_ms
            if not model_used:
                model_used = metrics.model_used
    
    # Only create usage_metrics dict if we have data
    if total_prompt_tokens > 0 or total_completion_tokens > 0:
        usage_metrics = {
            'prompt_tokens': total_prompt_tokens,
            'completion_tokens': total_completion_tokens,
            'total_tokens': total_prompt_tokens + total_completion_tokens,
            'response_time_ms': total_response_time,
            'model_used': model_used,
            'estimated_cost_usd': round(total_cost, 8),
            'image_count': len(valid_results),
        }
    
    # Return immutable result dictionary
    return {
        'valid_results': valid_results,
        'all_differences': all_differences,
        'total_differences': total_differences,
        'overall_severity': overall_severity,
        'test_likely_passed': test_likely_passed,
        'needs_human_review': needs_human_review,
        'analysis_time': analysis_time,
        'aggregated_raw_response': aggregated_raw_response,
        'error_message': error_message,
        'usage_metrics': usage_metrics  # NEW: Include aggregated metrics
    }
```

---

### Fix 2: Update `process_test_case()` to Set `usage_metrics`

**File:** `qm_app/services/visual_diff/image_analyzer/image_processor.py`

**Update lines 505-525:**

```python
async def process_test_case(
    self,
    test_case: TestCase,
    cache_enabled: Optional[bool] = None
) -> AnalysisResult:
    # ... existing code ...
    
    # Aggregate results from all images (using FP helper)
    aggregation = aggregate_image_results(image_results, test_case.test_id, start_time)

    result = AnalysisResult(
        test_case=test_case,
        image_results=aggregation['valid_results'],
        differences=aggregation['all_differences'],
        total_differences=aggregation['total_differences'],
        severity=aggregation['overall_severity'],
        test_likely_passed=aggregation['test_likely_passed'],
        needs_human_review=aggregation['needs_human_review'],
        vision_model=self.vision_model,
        vision_analysis_time=aggregation['analysis_time'],
        raw_response=aggregation['aggregated_raw_response'],
        error_message=aggregation['error_message'],
        usage_metrics=aggregation.get('usage_metrics')  # NEW: Set from aggregation
    )

    logger.info(
        f"[COMPLETE] Test case analysis complete for {test_case.test_id}: "
        f"{len(aggregation['valid_results'])} images processed, "
        f"{aggregation['total_differences']} total differences"
    )

    return result
```

---

### Fix 3: Add `cost_metrics` Field to Database Model

**File:** `qm_app/models/visual_diff_models.py`

**Add field to `VisualDiffTestAnalysis` model:**

```python
class VisualDiffTestAnalysis(models.Model):
    """Test-level analysis result with image references"""
    
    # ... existing fields ...
    
    # NEW: Cost tracking field (similar to VisualDiffAnalysisReport)
    cost_metrics = models.JSONField(
        null=True,
        blank=True,
        help_text="Per-test cost and usage metrics from vision API calls (aggregated from all images)"
    )
    
    # Example stored data:
    # {
    #     "prompt_tokens": 8610,        # Total from all images in this test
    #     "completion_tokens": 8766,
    #     "total_tokens": 17376,
    #     "response_time_ms": 9735,
    #     "model_used": "openai/gpt-5.1-codex-mini",
    #     "estimated_cost_usd": 0.0197,
    #     "image_count": 3
    # }
```

**Migration:**

```bash
# Generate migration for dev env:
source .venv/bin/activate && python manage.py makemigrations qm_app --name add_cost_metrics_to_test_analysis

# Migration file will be created:
# migrations/xxxx_add_cost_metrics_to_test_analysis.py

# Apply migration for dev env
onda activate qm313 && python manage.py migrate qm_app
```

---

### Fix 4: Update `save_analysis_result_to_db()` to Save Metrics

**File:** `qm_app/services/visual_diff/db_utils.py`

**Update lines 100-120 in the `defaults` dict:**

```python
def save_analysis_result_to_db(
    analysis_result: AnalysisResult,
    report_id: Optional[int] = None,
    analysis_mode: str = "standard"
) -> bool:
    # ... existing code ...
    
    # NEW: Extract cost metrics from AnalysisResult
    cost_metrics = None
    if hasattr(analysis_result, 'get_aggregated_usage_metrics'):
        cost_metrics = analysis_result.get_aggregated_usage_metrics()
    elif analysis_result.usage_metrics:
        # Fallback: if usage_metrics is already a dict
        if isinstance(analysis_result.usage_metrics, dict):
            cost_metrics = analysis_result.usage_metrics
        else:
            # It's an OpenRouterUsageMetrics object
            cost_metrics = analysis_result.usage_metrics.to_dict()
    
    with transaction.atomic():
        # Create or update test analysis record
        db_record, created = VisualDiffTestAnalysis.objects.update_or_create(
            test_id=test_case.test_id,
            scenario=test_case.scenario,
            vision_model=analysis_result.vision_model,
            analysis_mode=analysis_mode,
            defaults={
                'report': parent_report,
                'test_url': test_case.test_url,
                # ... other fields ...
                'raw_response': analysis_result.raw_response,
                'cost_metrics': cost_metrics,  # NEW: Save cost metrics
            }
        )
        
        # ... rest of function ...
```

---

### Fix 5: Simplify `main.analyze()` Aggregation

**File:** `qm_app/services/visual_diff/main.py`

**Simplify lines 218-245 to use the existing method:**

```python
# Extract cost metrics from group_analysis_results
cost_metrics = None
all_analysis_results = []
for group_result in group_analysis_results:
    all_analysis_results.extend(group_result.analysis_results)

# Aggregate cost metrics from all analysis results
if all_analysis_results:
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost = 0.0
    total_response_time = 0
    model_used = ""
    
    # NEW: Use the method instead of manual aggregation
    for result in all_analysis_results:
        metrics = result.get_aggregated_usage_metrics()  # Now works!
        if metrics:
            total_prompt_tokens += metrics.get('prompt_tokens', 0)
            total_completion_tokens += metrics.get('completion_tokens', 0)
            total_cost += metrics.get('estimated_cost_usd', 0.0)
            total_response_time += metrics.get('response_time_ms', 0)
            if not model_used:
                model_used = metrics.get('model_used', '')
    
    if total_prompt_tokens > 0 or total_completion_tokens > 0:
        cost_metrics = {
            'prompt_tokens': total_prompt_tokens,
            'completion_tokens': total_completion_tokens,
            'total_tokens': total_prompt_tokens + total_completion_tokens,
            'response_time_ms': total_response_time,
            'model_used': model_used,
            'estimated_cost_usd': round(total_cost, 8),
            'test_count': len(all_analysis_results),
        }

report_id = save_analysis_report_to_db(
    jenkins_url=self.jenkins_url,
    statistics=summary_report,
    vision_model=self.vision_model,
    analysis_mode=self.analysis_mode or 'standard',
    feature_context=self.feature_context.to_db_dict() if self.feature_context else None,
    cost_metrics=cost_metrics
)
```

---

## Implementation Plan

### Phase 1: Helper Function Update
- [ ] Update `aggregate_image_results()` in `image_processor_helper.py`
  - Add usage metrics aggregation logic
  - Include `usage_metrics` in return dict
  - Add unit tests for aggregation

### Phase 2: ImageProcessor Update
- [ ] Update `process_test_case()` in `image_processor.py`
  - Set `result.usage_metrics` from aggregation
  - Verify `get_aggregated_usage_metrics()` works

### Phase 3: Database Model Update
- [ ] Add `cost_metrics` field to `VisualDiffTestAnalysis` model
- [ ] Generate and apply migration
- [ ] Update `save_analysis_result_to_db()` to save metrics
- [ ] Update `get_analysis_result_from_db()` to load metrics

### Phase 4: Main Analyzer Simplification
- [ ] Simplify `main.analyze()` to use `get_aggregated_usage_metrics()`
- [ ] Remove manual aggregation logic
- [ ] Verify report-level metrics still work

### Phase 5: Testing & Validation
- [ ] Unit test `aggregate_image_results()` aggregation
- [ ] Integration test: API → ImageResult → AnalysisResult
- [ ] Integration test: AnalysisResult → Database persistence
- [ ] End-to-end test: Full analysis pipeline
- [ ] Verify cost metrics in both test and report records

---

## Testing Strategy

### Unit Tests

**Test 1: Aggregation Logic**
```python
def test_aggregate_image_results_with_usage_metrics():
    """Test that usage metrics are aggregated from image results"""
    # Create mock image results with usage metrics
    metrics1 = OpenRouterUsageMetrics(
        prompt_tokens=1000, completion_tokens=1500,
        estimated_cost_usd=0.005, response_time_ms=1000,
        model_used="test-model"
    )
    metrics2 = OpenRouterUsageMetrics(
        prompt_tokens=2000, completion_tokens=2500,
        estimated_cost_usd=0.010, response_time_ms=2000,
        model_used="test-model"
    )
    
    image_results = [
        ImageAnalysisResult(usage_metrics=metrics1, ...),
        ImageAnalysisResult(usage_metrics=metrics2, ...)
    ]
    
    aggregation = aggregate_image_results(image_results, "TEST-001", time.time())
    
    assert aggregation['usage_metrics'] is not None
    assert aggregation['usage_metrics']['prompt_tokens'] == 3000
    assert aggregation['usage_metrics']['completion_tokens'] == 4000
    assert aggregation['usage_metrics']['estimated_cost_usd'] == 0.015
    assert aggregation['usage_metrics']['image_count'] == 2
```

**Test 2: AnalysisResult Aggregation**
```python
def test_analysis_result_get_aggregated_usage_metrics():
    """Test that AnalysisResult correctly aggregates from image_results"""
    # Setup AnalysisResult with image_results containing metrics
    analysis_result = AnalysisResult(
        image_results=[
            ImageAnalysisResult(usage_metrics=metrics1, ...),
            ImageAnalysisResult(usage_metrics=metrics2, ...)
        ],
        ...
    )
    
    metrics = analysis_result.get_aggregated_usage_metrics()
    
    assert metrics is not None
    assert metrics['prompt_tokens'] == 3000
    assert metrics['total_tokens'] == 7000
```

### Integration Tests

**Test 3: Database Persistence**
```python
async def test_cost_metrics_saved_to_database():
    """Test that cost metrics are persisted to both test and report tables"""
    # Run analysis
    analyzer = VisualDiffAnalyzer(jenkins_url=test_url)
    result = await analyzer.analyze()
    
    # Verify report-level metrics
    report = VisualDiffAnalysisReport.objects.get(id=result['report_id'])
    assert report.cost_metrics is not None
    assert report.cost_metrics['prompt_tokens'] > 0
    
    # Verify test-level metrics
    test_analysis = VisualDiffTestAnalysis.objects.filter(report=report).first()
    assert test_analysis.cost_metrics is not None
    assert test_analysis.cost_metrics['prompt_tokens'] > 0
```

**Test 4: End-to-End Flow**
```python
async def test_cost_tracking_end_to_end():
    """Test complete cost tracking from API to database"""
    # Mock OpenRouter API response with usage data
    mock_response = {
        'usage': {
            'prompt_tokens': 2870,
            'completion_tokens': 2922,
            'total_tokens': 5792
        }
    }
    
    # Run analysis
    result = await processor.process_test_case(test_case)
    
    # Verify metrics at AnalysisResult level
    assert result.usage_metrics is not None
    metrics = result.get_aggregated_usage_metrics()
    assert metrics['prompt_tokens'] == 2870
    assert metrics['completion_tokens'] == 2922
    assert 'estimated_cost_usd' in metrics
    
    # Save and verify persistence
    save_analysis_result_to_db(result, report_id=1)
    
    db_record = VisualDiffTestAnalysis.objects.get(
        test_id=test_case.test_id,
        scenario=test_case.scenario
    )
    assert db_record.cost_metrics is not None
    assert db_record.cost_metrics['prompt_tokens'] == 2870
```

---

## Summary of Changes

| File | Changes | Lines | Priority |
|------|---------|-------|----------|
| `image_processor_helper.py` | Add usage metrics aggregation | ~30 lines | **HIGH** |
| `image_processor.py` | Set `usage_metrics` in result | 1 line | **HIGH** |
| `visual_diff_models.py` | Add `cost_metrics` field | ~10 lines | **HIGH** |
| `db_utils.py` | Save/load cost metrics | ~15 lines | **HIGH** |
| `main.py` | Simplify aggregation (optional) | -10 lines | MEDIUM |

**Estimated Implementation Time:** 2-3 hours  
**Testing Time:** 1-2 hours  
**Total:** 3-5 hours

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial analysis of current state and proposed fixes |
