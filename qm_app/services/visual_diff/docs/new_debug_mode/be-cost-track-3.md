# Backend Cost Tracking - Retrieval Implementation

## Document Purpose

This document details the implementation for **retrieving** cost metrics from the database at both test level (`VisualDiffTestAnalysis`) and report level (`VisualDiffAnalysisReport`). This completes the cost tracking feature by enabling the frontend to display usage and cost information.

**Previous Documents:**
- [be-cost-track.md](./be-cost-track.md) - Original cost tracking design
- [be-cost-track-2.md](./be-cost-track-2.md) - Cost metrics storage implementation

---

## Table of Contents
1. [Current State](#current-state)
2. [Identified Gaps](#identified-gaps)
3. [Implementation Plan](#implementation-plan)
4. [db_utils.py Updates](#db_utilspy-updates)
5. [report_service.py Updates](#report_servicepy-updates)
6. [API Response Format](#api-response-format)
7. [Testing Strategy](#testing-strategy)

---

## Current State

### ✅ What's Already Working (Storage)

| Component | Status | Location |
|-----------|--------|----------|
| `save_analysis_result_to_db()` | ✅ Saves `cost_metrics` | `db_utils.py:98-108, 140` |
| `save_analysis_report_to_db()` | ✅ Saves `cost_metrics` | `db_utils.py:180-226` |
| `VisualDiffTestAnalysis.cost_metrics` | ✅ JSONField exists | Database model |
| `VisualDiffAnalysisReport.cost_metrics` | ✅ JSONField exists | Database model |

### ❌ What's Missing (Retrieval)

| Component | Status | Issue |
|-----------|--------|-------|
| `get_analysis_result_from_db()` | ❌ Missing | Doesn't return `cost_metrics` in `AnalysisResult` |
| `get_report_with_details()` | ❌ Missing | Doesn't include `cost_metrics` in response dict |
| `VisualDiffReportService.get_report_with_images()` | ❌ Missing | Doesn't expose `cost_metrics` |
| Test-level cost in API response | ❌ Missing | `test_data` dict missing `cost_metrics` |

---

## Identified Gaps

### Gap 1: `get_analysis_result_from_db()` Missing Cost Metrics

**Location:** `qm_app/services/visual_diff/db_utils.py:275-393`

**Current Code (line 365-377):**
```python
# Reconstruct AnalysisResult
analysis_result = AnalysisResult(
    test_case=test_case,
    image_results=image_results,
    differences=differences,
    total_differences=db_record.total_differences,
    severity=SeverityLevel(db_record.severity) if db_record.severity else None,
    test_likely_passed=db_record.test_likely_passed,
    needs_human_review=db_record.needs_human_review,
    vision_model=db_record.vision_model,
    vision_analysis_time=db_record.vision_analysis_time,
    raw_response=db_record.raw_response or '',
    analyzed_at=db_record.analyzed_at,
    # ❌ usage_metrics NOT set from db_record.cost_metrics!
)
```

**Impact:** Cached analysis results don't include cost metrics, losing historical cost data.

---

### Gap 2: `get_report_with_details()` Missing Cost Metrics in Response

**Location:** `qm_app/services/visual_diff/db_utils.py:492-660`

**Current Code (line 532-552):**
```python
# Build report dictionary
report_data = {
    'id': report.id,
    'jenkins_url': report.jenkins_url,
    'vision_model': report.vision_model,
    'total_tests': report.total_tests,
    # ... other fields ...
    'analysis_mode': getattr(report, 'analysis_mode', 'standard'),
    'feature_context': None,
    'test_analyses': []
    # ❌ NO 'cost_metrics' in response!
}
```

**Current Code (line 603-621):**
```python
for test_analysis in report.test_analyses.all():
    test_data = {
        'id': test_analysis.id,
        'test_id': test_analysis.test_id,
        # ... other fields ...
        'image_results': test_analysis.image_results,
        'analyzed_at': test_analysis.analyzed_at.isoformat(),
        'images': []
        # ❌ NO 'cost_metrics' for test level!
    }
```

**Impact:** API responses don't include cost data, preventing frontend display.

---

## Implementation Plan

### Phase 1: Update `get_analysis_result_from_db()` ✅

Add `usage_metrics` to the reconstructed `AnalysisResult` from `db_record.cost_metrics`.

### Phase 2: Update `get_report_with_details()` ✅

1. Add `cost_metrics` to report-level response dict
2. Add `cost_metrics` to each test analysis in response

### Phase 3: Update `report_service.py` (Optional)

Add helper method to aggregate costs across all tests in a report.

### Phase 4: Testing & Validation

Verify cost metrics are returned in API responses.

---

## db_utils.py Updates

### Fix 1: Update `get_analysis_result_from_db()` to Include Cost Metrics

**File:** `qm_app/services/visual_diff/db_utils.py`

**Update lines 364-379:**

```python
def get_analysis_result_from_db(
    test_id: str,
    scenario: str,
    vision_model: str = None,
    analysis_mode: str = None,
) -> Optional[AnalysisResult]:
    """
    Query existing analysis result from database with image data and cost metrics.
    ...
    """
    # ... existing query code ...
    
    # Parse differences from JSON
    differences = _parse_differences(db_record.differences or [])

    # Parse image_results from JSON
    image_results = _parse_image_results(db_record.image_results or [], image_models)

    # NEW: Extract cost_metrics from database record
    usage_metrics = None
    if hasattr(db_record, 'cost_metrics') and db_record.cost_metrics:
        usage_metrics = db_record.cost_metrics  # Already a dict from JSONField

    # Reconstruct AnalysisResult with usage_metrics
    analysis_result = AnalysisResult(
        test_case=test_case,
        image_results=image_results,
        differences=differences,
        total_differences=db_record.total_differences,
        severity=SeverityLevel(db_record.severity) if db_record.severity else None,
        test_likely_passed=db_record.test_likely_passed,
        needs_human_review=db_record.needs_human_review,
        vision_model=db_record.vision_model,
        vision_analysis_time=db_record.vision_analysis_time,
        raw_response=db_record.raw_response or '',
        analyzed_at=db_record.analyzed_at,
        usage_metrics=usage_metrics,  # NEW: Include cost metrics from DB
    )

    return analysis_result
```

---

### Fix 2: Update `get_report_with_details()` to Include Cost Metrics

**File:** `qm_app/services/visual_diff/db_utils.py`

**Update report_data dict (line 532-552) to include cost_metrics:**

```python
def get_report_with_details(
    report_id: int,
    generate_presigned_urls: bool = True,
    presigned_url_expiry: int = 3600,
    include_feature_context_urls: bool = True
) -> Optional[Dict]:
    """
    Get analysis report with all test analyses, image data, and cost metrics.
    ...
    """
    # ... existing query code ...
    
    # Build report dictionary with cost_metrics
    report_data = {
        'id': report.id,
        'jenkins_url': report.jenkins_url,
        'vision_model': report.vision_model,
        'total_tests': report.total_tests,
        'failed_tests': report.failed_tests,
        'passed_tests': report.passed_tests,
        'needs_review_tests': report.needs_review_tests,
        'total_differences': report.total_differences,
        'total_groups': report.total_groups,
        'category_counts': report.category_counts,
        'severity_distribution': report.severity_distribution,
        'group_stats': report.group_stats,
        'analyzed_at': report.analyzed_at.isoformat(),
        'analysis_mode': getattr(report, 'analysis_mode', 'standard'),
        'analysis_mode_display': _get_analysis_mode_display(
            getattr(report, 'analysis_mode', 'standard')
        ),
        'feature_context': None,
        'cost_metrics': getattr(report, 'cost_metrics', None),  # NEW: Report-level cost
        'test_analyses': []
    }
    
    # ... feature_context handling ...
    
    # Build test analyses data with cost_metrics
    for test_analysis in report.test_analyses.all():
        test_data = {
            'id': test_analysis.id,
            'test_id': test_analysis.test_id,
            'scenario': test_analysis.scenario,
            'test_url': test_analysis.test_url,
            'report_type': test_analysis.report_type,
            'group_name': test_analysis.group_name,
            'match_result': test_analysis.match_result,
            'compare_result': test_analysis.compare_result,
            'total_differences': test_analysis.total_differences,
            'severity': test_analysis.severity,
            'test_likely_passed': test_analysis.test_likely_passed if test_analysis.test_likely_passed is not None else False,
            'needs_human_review': test_analysis.needs_human_review,
            'vision_analysis_time': test_analysis.vision_analysis_time,
            'differences': test_analysis.differences,
            'image_results': test_analysis.image_results,
            'analyzed_at': test_analysis.analyzed_at.isoformat(),
            'cost_metrics': getattr(test_analysis, 'cost_metrics', None),  # NEW: Test-level cost
            'images': []
        }
        
        # ... image handling ...
        
        report_data['test_analyses'].append(test_data)
    
    return report_data
```

---

## report_service.py Updates

### Add Cost Metrics Helper Method (Optional Enhancement)

**File:** `qm_app/services/visual_diff/report_service.py`

Add a method to compute aggregated cost statistics across all tests:

```python
class VisualDiffReportService:
    # ... existing methods ...
    
    def get_aggregated_cost_stats(self, report_id: int) -> Optional[Dict[str, Any]]:
        """
        Get aggregated cost statistics for a report.
        
        Computes total costs across all test analyses in the report.
        Useful for cost dashboards and billing summaries.
        
        Args:
            report_id: Report ID
            
        Returns:
            Dict with aggregated cost metrics, or None if report not found
        """
        report_data = self.get_report_with_images(report_id)
        if not report_data:
            return None
        
        # Start with report-level metrics
        report_cost = report_data.get('cost_metrics', {}) or {}
        
        # If report-level cost exists, return it directly
        if report_cost:
            return {
                'report_level': report_cost,
                'test_count': len(report_data.get('test_analyses', [])),
                'total_prompt_tokens': report_cost.get('prompt_tokens', 0),
                'total_completion_tokens': report_cost.get('completion_tokens', 0),
                'total_cost_usd': report_cost.get('estimated_cost_usd', 0.0),
                'model_used': report_cost.get('model_used', ''),
            }
        
        # Otherwise, aggregate from test analyses
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        total_response_time = 0
        model_used = ''
        
        test_analyses = report_data.get('test_analyses', [])
        for test in test_analyses:
            test_cost = test.get('cost_metrics', {}) or {}
            if test_cost:
                total_prompt_tokens += test_cost.get('prompt_tokens', 0)
                total_completion_tokens += test_cost.get('completion_tokens', 0)
                total_cost += test_cost.get('estimated_cost_usd', 0.0)
                total_response_time += test_cost.get('response_time_ms', 0)
                if not model_used:
                    model_used = test_cost.get('model_used', '')
        
        return {
            'report_level': None,  # Aggregated from tests
            'test_count': len(test_analyses),
            'total_prompt_tokens': total_prompt_tokens,
            'total_completion_tokens': total_completion_tokens,
            'total_tokens': total_prompt_tokens + total_completion_tokens,
            'total_response_time_ms': total_response_time,
            'total_cost_usd': round(total_cost, 8),
            'model_used': model_used,
        }
```

### Update `get_reports_list()` to Include Cost Summary

Add cost summary to the report list for dashboard display:

```python
def get_reports_list(
    self,
    page: int = 1,
    page_size: int = 20,
    jenkins_url_filter: Optional[str] = None,
    analysis_mode_filter: Optional[str] = None,
    days_limit: int = 7
) -> Dict[str, Any]:
    """
    Get paginated list of reports with cost summary.
    ...
    """
    # ... existing code ...
    
    return {
        'reports': [
            {
                'id': r.id,
                'jenkins_url': r.jenkins_url,
                'vision_model': r.vision_model,
                'analyzed_at': r.analyzed_at.isoformat(),
                'total_tests': r.total_tests,
                'passed_tests': r.passed_tests,
                'failed_tests': r.failed_tests,
                'needs_review_tests': getattr(r, 'needs_review_tests', 0),
                'analysis_mode': getattr(r, 'analysis_mode', 'standard'),
                'analysis_mode_display': db_utils._get_analysis_mode_display(
                    getattr(r, 'analysis_mode', 'standard')
                ),
                'has_feature_context': bool(getattr(r, 'feature_context', None)),
                # NEW: Add cost summary
                'cost_metrics': getattr(r, 'cost_metrics', None),
            }
            for r in reports
        ],
        'page': page,
        'page_size': page_size,
        'total': total,
        'total_pages': total_pages
    }
```

---

## API Response Format

### Report Detail Response (`/visual-diff/api/reports/{id}/`)

After implementation, the API will return:

```json
{
    "id": 123,
    "jenkins_url": "https://jenkins.example.com/...",
    "vision_model": "openai/gpt-5.1-codex-mini",
    "total_tests": 5,
    "failed_tests": 2,
    "passed_tests": 3,
    "analysis_mode": "standard",
    "cost_metrics": {
        "prompt_tokens": 14350,
        "completion_tokens": 14610,
        "total_tokens": 28960,
        "response_time_ms": 15432,
        "model_used": "openai/gpt-5.1-codex-mini",
        "estimated_cost_usd": 0.0328225,
        "test_count": 5
    },
    "test_analyses": [
        {
            "id": 456,
            "test_id": "TEST-001",
            "scenario": "Login Flow",
            "total_differences": 3,
            "cost_metrics": {
                "prompt_tokens": 2870,
                "completion_tokens": 2922,
                "total_tokens": 5792,
                "response_time_ms": 3086,
                "model_used": "openai/gpt-5.1-codex-mini",
                "estimated_cost_usd": 0.0065615,
                "image_count": 2
            },
            "images": [...]
        },
        // ... more test analyses
    ]
}
```

### Report List Response (`/visual-diff/api/reports/`)

```json
{
    "reports": [
        {
            "id": 123,
            "jenkins_url": "https://jenkins.example.com/...",
            "vision_model": "openai/gpt-5.1-codex-mini",
            "total_tests": 5,
            "passed_tests": 3,
            "failed_tests": 2,
            "analysis_mode": "standard",
            "cost_metrics": {
                "estimated_cost_usd": 0.0328225,
                "total_tokens": 28960
            }
        }
    ],
    "page": 1,
    "total": 10,
    "total_pages": 1
}
```

---

## Testing Strategy

### Unit Tests

**Test 1: Retrieval with Cost Metrics**
```python
def test_get_analysis_result_from_db_includes_cost_metrics():
    """Test that cost_metrics are included when retrieving analysis result."""
    # Setup: Save an analysis result with cost metrics
    cost_metrics = {
        'prompt_tokens': 2870,
        'completion_tokens': 2922,
        'estimated_cost_usd': 0.0065615
    }
    analysis_result = AnalysisResult(
        test_case=test_case,
        image_results=[...],
        usage_metrics=cost_metrics
    )
    save_analysis_result_to_db(analysis_result, report_id=1)
    
    # Act: Retrieve from database
    retrieved = get_analysis_result_from_db(
        test_id=test_case.test_id,
        scenario=test_case.scenario
    )
    
    # Assert: cost_metrics are present
    assert retrieved is not None
    assert retrieved.usage_metrics is not None
    assert retrieved.usage_metrics['prompt_tokens'] == 2870
    assert retrieved.usage_metrics['estimated_cost_usd'] == 0.0065615
```

**Test 2: Report Detail Includes Cost Metrics**
```python
def test_get_report_with_details_includes_cost_metrics():
    """Test that report details include cost metrics at both levels."""
    # Setup: Create report with cost metrics
    report_id = save_analysis_report_to_db(
        jenkins_url='https://jenkins.example.com',
        statistics=stats,
        cost_metrics={'estimated_cost_usd': 0.05}
    )
    
    # Act: Retrieve report with details
    report_data = get_report_with_details(report_id)
    
    # Assert: Report-level cost metrics present
    assert report_data is not None
    assert report_data['cost_metrics'] is not None
    assert report_data['cost_metrics']['estimated_cost_usd'] == 0.05
    
    # Assert: Test-level cost metrics present
    for test in report_data['test_analyses']:
        # cost_metrics key should exist (may be None if not set)
        assert 'cost_metrics' in test
```

**Test 3: Report List Includes Cost Summary**
```python
def test_get_reports_list_includes_cost_summary():
    """Test that reports list includes cost_metrics field."""
    # Setup: Create reports with cost metrics
    # ...
    
    # Act: Get reports list
    service = VisualDiffReportService()
    result = service.get_reports_list()
    
    # Assert: Each report has cost_metrics field
    for report in result['reports']:
        assert 'cost_metrics' in report
```

---

## Summary of Changes

| File | Changes | Priority |
|------|---------|----------|
| `db_utils.py` | Add `usage_metrics` to `get_analysis_result_from_db()` return | **HIGH** |
| `db_utils.py` | Add `cost_metrics` to `get_report_with_details()` response | **HIGH** |
| `report_service.py` | Add `cost_metrics` to `get_reports_list()` response | MEDIUM |
| `report_service.py` | Add `get_aggregated_cost_stats()` helper method | LOW |

**Estimated Implementation Time:** 1-2 hours  
**Testing Time:** 30 minutes  

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial retrieval implementation plan |
