# Cost Tracking Refactoring Design - Phase 4

**Date:** December 17, 2025  
**Status:** Design Phase  
**Author:** System Design

---

## 1. Problem Statement

The current cost tracking implementation has several issues:

1. **Duplicated Calculation**: Cost metrics are calculated in multiple places:
   - `aggregate_image_results()` in `image_processor_helper.py`
   - Manual aggregation in `main.py` after analysis completion

2. **Missing Self-Update**: `AnalysisResult.get_aggregated_usage_metrics()` doesn't update `self.usage_metrics`

3. **Incorrect Aggregation Point**: Cost aggregation happens in `main.py` instead of in the report generation service where statistics are calculated

4. **Inconsistent Data Flow**: `AnalysisResult` is created but doesn't call its own method to populate `usage_metrics`

---

## 2. Design Goals

1. **Single Source of Truth**: Cost calculation should happen once at the appropriate level
2. **Self-Contained Objects**: Data models should manage their own state
3. **Proper Layering**: Cost aggregation should be part of statistics generation
4. **Clean Separation**: Remove business logic from orchestration layer (`main.py`)

---

## 3. Proposed Solution

### 3.1 Data Model Layer (`data_model.py`)

#### Changes to `AnalysisResult.get_aggregated_usage_metrics()`

**Current Behavior:**
- Reads from `image_results` and returns aggregated metrics
- Does NOT update `self.usage_metrics`

**Proposed Behavior:**
- Calculate aggregated metrics from `image_results`
- **Update `self.usage_metrics` with aggregated result**
- Return the aggregated metrics

**Implementation:**
```python
def get_aggregated_usage_metrics(self) -> Optional[dict]:
    """
    Aggregate usage metrics from all image results and update self.usage_metrics.
    
    This method:
    1. Aggregates metrics from all image_results
    2. Updates self.usage_metrics with the aggregated dict
    3. Returns the aggregated dict
    
    Note: self.usage_metrics is typed as Optional[any], so it can store either:
    - An OpenRouterUsageMetrics object (for single image)
    - A dict (for aggregated results)
    
    Returns:
        Aggregated metrics dict, or None if no metrics available
    """
    # Aggregate from image_results (existing logic already does this)
    aggregated_dict = self._aggregate_from_image_results()
    
    # UPDATE: Store aggregated dict in self.usage_metrics
    if aggregated_dict:
        self.usage_metrics = aggregated_dict  # Store dict directly
    
    return aggregated_dict

def _aggregate_from_image_results(self) -> Optional[dict]:
    """
    Helper to aggregate metrics from image_results.
    (This is the existing logic in get_aggregated_usage_metrics)
    """
    if not self.image_results:
        return None

    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost = 0.0
    total_response_time = 0
    model_used = ""

    for img_result in self.image_results:
        if img_result.usage_metrics:
            metrics = img_result.usage_metrics
            total_prompt_tokens += metrics.prompt_tokens
            total_completion_tokens += metrics.completion_tokens
            total_cost += metrics.estimated_cost_usd
            total_response_time += metrics.response_time_ms
            if not model_used:
                model_used = metrics.model_used

    if total_prompt_tokens == 0 and total_completion_tokens == 0:
        return None

    return {
        'prompt_tokens': total_prompt_tokens,
        'completion_tokens': total_completion_tokens,
        'total_tokens': total_prompt_tokens + total_completion_tokens,
        'response_time_ms': total_response_time,
        'model_used': model_used,
        'estimated_cost_usd': round(total_cost, 8),
        'image_count': len(self.image_results),
    }
```

---

### 3.2 Helper Layer (`image_processor_helper.py`)

#### Changes to `aggregate_image_results()`

**Current Behavior:**
- Aggregates differences, severity, test status
- **ALSO calculates cost metrics** ← **REMOVE THIS**

**Proposed Behavior:**
- Only aggregate test-related data (differences, severity, status)
- **DO NOT calculate cost metrics** (let `AnalysisResult` handle it)

**Rationale:**
- `aggregate_image_results()` is for image-level aggregation
- Cost metrics should be aggregated at `AnalysisResult` level via `get_aggregated_usage_metrics()`

**Lines to Remove:**
```python
# REMOVE: Lines that calculate total_prompt_tokens, total_completion_tokens, etc.
# This duplicates the work that AnalysisResult.get_aggregated_usage_metrics() does
```

---

### 3.3 Processor Layer (`image_processor.py`)

#### Changes to `process_test_case()`

**Current Behavior:**
```python
result = AnalysisResult(
    test_case=test_case,
    image_results=aggregation['valid_results'],
    differences=aggregation['all_differences'],
    # ... other fields ...
    usage_metrics=aggregation.get('usage_metrics')  # Set from aggregation
)
```

**Proposed Behavior:**
```python
result = AnalysisResult(
    test_case=test_case,
    image_results=aggregation['valid_results'],
    differences=aggregation['all_differences'],
    # ... other fields ...
    usage_metrics=None  # Don't set from aggregation
)

# NEW: Call method to populate usage_metrics from image_results
result.get_aggregated_usage_metrics()  # This will update result.usage_metrics
```

**Rationale:**
- `AnalysisResult` should be responsible for its own cost aggregation
- Calling `get_aggregated_usage_metrics()` will update `self.usage_metrics` internally
- This ensures consistency and single responsibility

---

### 3.4 Orchestration Layer (`main.py`)

#### REMOVE: Manual Cost Aggregation

**Current Code (Lines ~228-257):**
```python
# Aggregate cost metrics from all analysis results
if all_analysis_results:
    # Use the first result's aggregation method
    first_result = all_analysis_results[0]
    if hasattr(first_result, 'get_aggregated_usage_metrics'):
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        # ... manual aggregation ...
```

**Action: DELETE THIS ENTIRE BLOCK**

**Rationale:**
- This manual aggregation is business logic that belongs in the service layer
- Should be moved to `ReportGeneratorService.generate_grouped_statistics()`

---

### 3.5 Report Generator Service (`report_generator.py`)

#### ADD: Cost Aggregation in `generate_grouped_statistics()`

**Current Signature:**
```python
async def generate_grouped_statistics(
    self,
    group_analysis_results: List[GroupAnalysisResult],
    report_url: str
) -> SummaryReport:
```

**Proposed Enhancement:**

1. **Extract All AnalysisResults:**
```python
all_analysis_results = [
    analysis_result
    for group_result in group_analysis_results
    for analysis_result in group_result.analysis_results
]
```

2. **Aggregate Cost Metrics:**
```python
# Aggregate usage metrics from all AnalysisResults
total_prompt_tokens = 0
total_completion_tokens = 0
total_cost = 0.0
total_response_time = 0
model_used = ""
test_count = len(all_analysis_results)

for result in all_analysis_results:
    if result.usage_metrics:
        metrics = result.get_aggregated_usage_metrics()
        if metrics:
            total_prompt_tokens += metrics.get('prompt_tokens', 0)
            total_completion_tokens += metrics.get('completion_tokens', 0)
            total_cost += metrics.get('estimated_cost_usd', 0.0)
            total_response_time += metrics.get('response_time_ms', 0)
            if not model_used:
                model_used = metrics.get('model_used', '')
```

3. **Create Cost Metrics Dict:**
```python
cost_metrics = None
if total_prompt_tokens > 0 or total_completion_tokens > 0:
    cost_metrics = {
        'prompt_tokens': total_prompt_tokens,
        'completion_tokens': total_completion_tokens,
        'total_tokens': total_prompt_tokens + total_completion_tokens,
        'response_time_ms': total_response_time,
        'model_used': model_used,
        'estimated_cost_usd': round(total_cost, 8),
        'test_count': test_count,
    }
```

4. **Return Cost Metrics:**
- Add `cost_metrics` to `SummaryReport` (if needed)
- Or return as part of the statistics dict

---

## 4. Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│ ImageProcessor.process_image_model()                            │
│ ├─ Call VisionAPIService                                        │
│ └─ Returns ImageAnalysisResult with usage_metrics               │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ ImageProcessor.process_test_case()                              │
│ ├─ Process all images → List[ImageAnalysisResult]               │
│ ├─ Aggregate via aggregate_image_results() [NO COST CALC]       │
│ ├─ Create AnalysisResult(usage_metrics=None)                    │
│ └─ Call result.get_aggregated_usage_metrics() ← UPDATE SELF     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ ImageProcessor.process_test_groups()                            │
│ ├─ Process all test cases → List[AnalysisResult]                │
│ └─ Returns List[GroupAnalysisResult]                            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ VisualDiffAnalyzer.analyze() [main.py]                          │
│ ├─ Get group_analysis_results                                   │
│ ├─ REMOVE: Manual cost aggregation ← DELETE THIS                │
│ └─ Call report_generator.generate_grouped_statistics()          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ ReportGeneratorService.generate_grouped_statistics()            │
│ ├─ Extract all AnalysisResults from groups                      │
│ ├─ FOR each result: aggregate result.usage_metrics              │
│ ├─ Calculate total cost metrics                                 │
│ └─ Return SummaryReport (with cost_metrics)                     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ VisualDiffAnalyzer.analyze() [main.py]                          │
│ ├─ Get summary_report (includes cost_metrics)                   │
│ ├─ Save report to DB with cost_metrics                          │
│ └─ Return results                                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## 5. Implementation Checklist

### 5.1 Data Model Changes (`data_model.py`)

- [ ] Update `AnalysisResult.get_aggregated_usage_metrics()`
  - [ ] Calculate aggregated metrics from `image_results`
  - [ ] **Update `self.usage_metrics` with result**
  - [ ] Return aggregated dict

### 5.2 Helper Changes (`image_processor_helper.py`)

- [ ] Update `aggregate_image_results()`
  - [ ] **Remove cost calculation logic** (lines that calculate tokens/cost)
  - [ ] Keep only: differences, severity, test status aggregation
  - [ ] Remove `usage_metrics` from return dict

### 5.3 Processor Changes (`image_processor.py`)

- [ ] Update `process_test_case()`
  - [ ] Change `usage_metrics=aggregation.get('usage_metrics')` to `usage_metrics=None`
  - [ ] **Add call to `result.get_aggregated_usage_metrics()`** after creating `AnalysisResult`
  - [ ] This populates `result.usage_metrics` from `image_results`

### 5.4 Main Orchestrator Changes (`main.py`)

- [ ] Update `analyze()` method
  - [ ] **Delete lines ~228-257** (manual cost aggregation)
  - [ ] Remove `cost_metrics` variable
  - [ ] Pass `None` or remove `cost_metrics` param from `save_analysis_report_to_db()`

### 5.5 Report Generator Changes (`report_generator/report_generator.py`)

- [ ] Update `generate_grouped_statistics()` method
  - [ ] Extract all `AnalysisResult` from `group_analysis_results`
  - [ ] Loop through results and aggregate `usage_metrics`
  - [ ] Calculate total cost metrics
  - [ ] Add cost metrics to return value or `SummaryReport`

### 5.6 Database Changes (`db_utils.py`)

- [ ] Update `save_analysis_report_to_db()`
  - [ ] Accept `cost_metrics` from report statistics instead of main.py
  - [ ] Or extract from `SummaryReport` if embedded there

---

## 6. Benefits of This Design

1. **Single Responsibility**: Each layer handles its own concerns
   - `AnalysisResult` manages its own cost aggregation
   - `ReportGeneratorService` handles report-level statistics

2. **No Duplication**: Cost calculation happens once at the correct level

3. **Better Encapsulation**: `get_aggregated_usage_metrics()` updates internal state

4. **Cleaner Orchestration**: `main.py` doesn't contain business logic

5. **Testability**: Each component can be tested independently

---

## 7. Testing Strategy

### 7.1 Unit Tests

1. **Test `AnalysisResult.get_aggregated_usage_metrics()`**
   - Verify it aggregates from `image_results`
   - Verify it updates `self.usage_metrics`
   - Verify it returns correct dict

2. **Test `aggregate_image_results()`**
   - Verify it does NOT return `usage_metrics`
   - Verify it only returns test-related aggregations

3. **Test `ImageProcessor.process_test_case()`**
   - Verify it calls `result.get_aggregated_usage_metrics()`
   - Verify `result.usage_metrics` is populated

4. **Test `ReportGeneratorService.generate_grouped_statistics()`**
   - Verify it correctly aggregates cost from all `AnalysisResult`
   - Verify cost metrics are included in output

### 7.2 Integration Tests

1. **End-to-End Cost Tracking**
   - Run full analysis pipeline
   - Verify cost metrics flow from API → Image → Test → Report
   - Verify no duplication in calculations

---

## 8. Migration Notes

### 8.1 Backward Compatibility

- Changes are internal; API remains the same
- Existing callers of `get_aggregated_usage_metrics()` still work
- Database schema unchanged

### 8.2 Rollout Plan

1. **Phase 1**: Update `data_model.py` (self-update in getter)
2. **Phase 2**: Remove cost calc from `aggregate_image_results()`
3. **Phase 3**: Update `image_processor.py` to call getter
4. **Phase 4**: Remove manual aggregation from `main.py`
5. **Phase 5**: Add aggregation to `report_generator.py`
6. **Phase 6**: Test and validate

---

## 9. Code Examples

### 9.1 Before: Multiple Aggregation Points

```python
# aggregate_image_results() - DUPLICATED
total_cost = sum(...)

# main.py - DUPLICATED
for result in all_analysis_results:
    total_cost += result.get_aggregated_usage_metrics()['cost']

# Report generator - MISSING
```

### 9.2 After: Single Aggregation Point

```python
# aggregate_image_results() - REMOVED

# AnalysisResult - SELF-UPDATE
def get_aggregated_usage_metrics(self):
    metrics = aggregate(...)
    self.usage_metrics = metrics  # ← UPDATE SELF
    return metrics

# ImageProcessor - CALL GETTER
result = AnalysisResult(...)
result.get_aggregated_usage_metrics()  # ← POPULATE

# main.py - NO BUSINESS LOGIC
summary_report = await self.report_generator.generate_grouped_statistics(...)

# Report generator - SINGLE AGGREGATION POINT
def generate_grouped_statistics(self, ...):
    for result in all_results:
        total_cost += result.usage_metrics
```

---

## 10. Open Questions

1. **Should `SummaryReport` include cost metrics?**
   - Option A: Add `cost_metrics` field to `SummaryReport`
   - Option B: Return cost metrics separately from statistics generation
   - **Recommendation**: Option A for better encapsulation

2. **Should cost metrics be optional in DB?**
   - Currently it's optional
   - Should it be required for new reports?
   - **Recommendation**: Keep optional for backward compatibility

3. **How to handle missing usage_metrics?**
   - Some older `AnalysisResult` may not have metrics
   - Should we skip them or error?
   - **Recommendation**: Skip and log warning

---

## 11. Conclusion

This refactoring will:
- **Eliminate duplication** in cost calculation
- **Improve encapsulation** by having objects manage their own state
- **Clean up orchestration** by moving business logic to service layer
- **Make testing easier** with clear separation of concerns

The changes are minimal but impactful, improving code quality without breaking existing functionality.

---

**Next Steps:**
1. Review this design with team
2. Get approval on approach
3. Implement changes in order listed in checklist
4. Write tests for each change
5. Deploy and validate
