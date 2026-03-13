# Visual Diff Report Generator

This module provides functionality to summarize and classify visual difference analysis results using AI-powered analysis.

## Overview

The `summarize_and_classify_results` function takes a list of `AnalysisResult` objects (from Nemotron vision AI analysis) and generates:
1. A comprehensive `VisualDiffReport` database record
2. An intelligent `VisualDiffSummaryAnalysis` using Azure GPT-4o

## Key Features

- **Manual Statistics Calculation**: Automatically counts total/failed/passed tests and category distributions
- **AI-Powered Summary**: Uses Azure GPT-4o to generate intelligent root cause analysis and recommendations
- **Caching**: Redis-based caching for improved performance on repeated analyses
- **Async Operations**: Fully asynchronous for high performance
- **Database Integration**: Seamlessly saves results to Django ORM models

## Usage

### Basic Usage

```python
from qm_app.services.visual_diff.report_generator import summarize_and_classify_results
from qm_app.services.visual_diff.data_model import AnalysisResult

# Assuming you have a list of AnalysisResult objects from vision AI
analysis_results: List[AnalysisResult] = [...]

# Generate summary report
report, summary = await summarize_and_classify_results(
    analysis_results=analysis_results,
    report_url="https://jenkins.example.com/job/visual-regression/123/",
    report_date=datetime.now(),  # Optional, defaults to now
)

print(f"Report ID: {report.id}")
print(f"Overall Severity: {summary.overall_severity}")
print(f"Total Differences: {summary.total_differences_found}")
```

### Using the Service Class

```python
from qm_app.services.visual_diff.report_generator import ReportGeneratorService

service = ReportGeneratorService()
try:
    report, summary = await service.summarize_and_classify_results(
        analysis_results=analysis_results,
        report_url=report_url,
    )
finally:
    await service.close()  # Clean up resources
```

## Function Signature

```python
async def summarize_and_classify_results(
    analysis_results: List[AnalysisResult],
    report_url: str,
    report_date: Optional[datetime] = None,
) -> Tuple[VisualDiffReport, VisualDiffSummaryAnalysis]:
    """
    Summarize and classify visual diff analysis results.

    Args:
        analysis_results: List of analysis results from vision AI
        report_url: URL of the test report
        report_date: Date of the test report (defaults to now)

    Returns:
        Tuple of (VisualDiffReport, VisualDiffSummaryAnalysis)
    """
```

## Input Data Model

### AnalysisResult

```python
@dataclass
class AnalysisResult:
    test_case: TestCase
    differences: List[DifferenceDetail]
    total_differences: int
    severity: Optional[SeverityLevel]
    test_likely_passed: Optional[bool]
    vision_model: str
    vision_analysis_time: Optional[int]
    raw_response: Optional[str]
    analyzed_at: datetime
    error_message: Optional[str]
```

### DifferenceDetail

```python
@dataclass
class DifferenceDetail:
    category: DifferenceCategory
    confidence: float  # 0.0 to 1.0
    location_description: str
    location_bounds: Optional[str]
    baseline_value: Optional[str]
    current_value: Optional[str]
    summary: str
```

## Output Data Models

### VisualDiffReport (Django Model)

Stores the overall test report information:
- `url`: Test report URL
- `report_date`: Date of the test report
- `total_tests`: Total number of tests
- `passed_tests`: Number of passed tests
- `failed_tests`: Number of failed tests

### VisualDiffSummaryAnalysis (Django Model)

Stores the AI-generated summary analysis:
- `total_analyzed`: Total tests analyzed
- `total_differences_found`: Total differences found
- `tests_with_issues`: Tests with issues
- `tests_passed`: Tests that passed
- `category_distribution`: JSON data for category statistics
- `root_cause_analysis`: JSON data for root causes
- `priority_recommendations`: JSON data for recommendations
- `overall_severity`: CRITICAL/HIGH/MEDIUM/LOW
- `risk_assessment`: Business impact description
- `summary_model`: Model used (default: "gpt-4o")
- `summary_analysis_time`: Analysis time in milliseconds

## How It Works

### 1. Manual Statistics Calculation

The function first calculates basic statistics:
- Total tests, failed tests, passed tests
- Total differences found
- Category distribution (count per category)
- Severity distribution

### 2. GPT-4o Summary Generation

The statistics and raw analysis results are sent to Azure GPT-4o for intelligent analysis:

**GPT-4o analyzes:**
- Common patterns across failures
- Root cause identification
- Category grouping and distribution
- Priority recommendations ordered by impact
- Overall severity assessment
- Business risk evaluation

**GPT-4o returns structured JSON with:**
- `category_distribution`: Breakdown by difference type
- `root_cause_analysis`: Identified root causes with confidence scores
- `priority_recommendations`: Actionable fixes ordered by priority
- `overall_severity`: CRITICAL/HIGH/MEDIUM/LOW assessment
- `risk_assessment`: Business impact description

### 3. Caching for Performance

- Cache key based on report URL and analysis results hash
- 24-hour cache expiration
- Automatic fallback if cache fails
- Uses AsyncRedisConnector for async operations

### 4. Database Persistence

Saves to database in this order:
1. `VisualDiffReport` (parent record)
2. `VisualDiffTestCase` (one per test)
3. `VisualDiffDifference` (one per difference found)
4. `VisualDiffAnalysisResult` (one per test case)
5. `VisualDiffSummaryAnalysis` (overall summary)

## Performance Considerations

### Async Operations
All database operations use `sync_to_async` for non-blocking execution.

### Caching Strategy
- Results cached for 24 hours
- Cache key based on report URL and analysis content
- Automatic cache invalidation after expiration

### Batch Processing
Multiple test cases are processed efficiently in sequence, with results saved in batches.

### Error Handling
- Fallback summary generation if GPT-4o fails
- Graceful degradation for cache failures
- Detailed error logging for debugging

## Error Handling

The function includes comprehensive error handling:

```python
try:
    report, summary = await summarize_and_classify_results(...)
except Exception as e:
    logger.error(f"Error: {str(e)}")
    # Error details logged automatically
```

**Fallback behavior:**
- If GPT-4o fails, generates basic summary from manual statistics
- If cache fails, proceeds without caching
- Database errors are propagated (critical failures)

## Example Output

### Category Distribution
```json
{
  "category": "NUMBER_FORMAT",
  "count": 7,
  "affected_tests": ["#16", "#17", "#18"],
  "percentage": 58.3
}
```

### Root Cause Analysis
```json
{
  "cause_description": "Locale configuration mismatch causing number format differences",
  "affected_categories": ["NUMBER_FORMAT", "DATE_FORMAT"],
  "affected_test_count": 10,
  "confidence": 0.95
}
```

### Priority Recommendations
```json
{
  "priority": 1,
  "title": "Fix locale configuration",
  "description": "Update application locale settings to match test environment",
  "affected_tests": ["#16", "#17", "#18"],
  "estimated_impact": "HIGH"
}
```

## Dependencies

- **Django ORM**: Database models
- **LLMService**: Azure GPT-4o integration
- **AsyncRedisConnector**: Caching layer
- **Python 3.9+**: Async/await support

## Testing

Run the example usage:

```bash
cd /path/to/qanalyst
python -m qm_app.services.visual_diff.report_generator.example_usage
```

## Logging

All operations are logged using `llm_logger`:
- Info: Normal operations and statistics
- Warning: Fallback behaviors and cache issues
- Error: Critical failures with stack traces

## Future Enhancements

- [ ] Support for multiple AI models (fallback chain)
- [ ] Historical trend analysis
- [ ] Automatic fix suggestions with code snippets
- [ ] Integration with CI/CD pipelines
- [ ] Real-time streaming results
- [ ] Custom report templates
