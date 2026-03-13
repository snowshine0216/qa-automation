# ABA V2 Components

## 1. AsyncJobTracker

**Location**: `qm_app/services/aba_v2/async_job_tracker.py`

A powerful utility for tracking the status of asynchronous jobs. It supports both decorators and context managers.

### Features
- **Automatic Job Creation**: Creates `AsyncJob` records in the database.
- **Progress Tracking**: Tracks created, updated, and error counts.
- **Error Handling**: Captures and logs errors, marking jobs as failed if necessary.
- **Thread Safety**: Uses locks for updating counters.

### Usage

**As a Decorator:**
```python
@track_async_job("my_job_name")
async def my_async_function():
    # ... logic ...
    pass
```

**As a Context Manager:**
```python
async with AsyncJobTracker("my_job_name", async_mode=True) as tracker:
    tracker.increment_created(5)
    tracker.add_error("Something went wrong")
```

## 2. ReportData

**Location**: `qm_app/services/aba_v2/aba_models/report_data.py`

A data structure class responsible for organizing and categorizing test analysis results.

### Key Methods
- `categorize_results_by_level_id`: Groups results by Regression or Acceptance levels.
- `categorize_results_by_failure_type`: Groups results by failure type (New, Recurring, etc.).
- `get_report_data`: Returns the structured data for reporting.

### Implementation Details
- Uses **Functional Programming** concepts (`reduce`, `map`, `filter`) for data transformation.
- Uses `defaultdict` for nested data structures to avoid key errors.

## 3. AnalyzeBuild

**Location**: `qm_app/services/aba_v2/aba_analyze/analyze_build.py`

The core service for analyzing a build.

### Workflow
1. **Fetch Results**: Gets build results from the database.
2. **Group Results**: Groups results by level ID using `_group_build_results`.
3. **Save Summary**: Saves the grouped summary to `ABATestAnalysisSummary`.
4. **Analyze Tests**: Fetches individual test analysis results and calculates failure numbers.
5. **Save Failure Summary**: Saves detailed failure statistics.

### Caching
- Implements caching for grouped results to improve performance on repeated runs.
- Uses MD5 hashes of content as cache keys.

## 4. AnalyzeNote

**Location**: `qm_app/services/aba_v2/aba_analyze/analyze_note.py`

Uses Large Language Models (LLM) to categorize test failure notes into categories like Product Defect, Automation Defect, etc.

### Features
- **LLM Integration**: Uses `langchain` and `langsmith` to interact with LLMs.
- **Prompt Management**: Loads prompt templates from YAML files.
- **Batch Processing**: Processes notes in batches to optimize LLM usage.
- **Caching**: Caches LLM responses to reduce costs and latency.

## 5. AnalyzeHistory

**Location**: `qm_app/services/aba_v2/aba_analyze/analzye_history.py`

Analyzes the history of test failures to determine if a failure is new, recurring, or similar to a previous one.

### Logic
- **New Failure (1)**: No previous occurrence found.
- **Recurring Failure (2)**: Exact match with a previous failure.
- **Similar Recurring Failure (3)**: Similar match (e.g., same error message but different stack trace).

## 6. PrepareReportData

**Location**: `qm_app/services/aba_v2/aba_analyze/prepare_report_data.py`

Prepares the final data structure required for generating the HTML report.

### Features
- **Batch Processing**: Efficiently retrieves extra info (logs, OS) and result links in batches.
- **Performance Monitoring**: Uses `DatabasePerformanceLogger` to track query performance.
- **Integration**: Uses `ReportData` to structure the core analysis results.

## 7. Views & APIs

**Location**: `qm_app/views/aba_api.py`

Handles HTTP requests and orchestrates the service layer.

### Key Endpoints
- `/api/aba/sync-builds`: Syncs build data.
- `/api/aba/analyze-build`: Triggers build analysis.
- `/api/aba/generate-report`: Generates the HTML report.
- `/api/aba/full-workflow`: Runs the complete pipeline (Sync -> Analyze -> Report).

### Implementation
- **Async Views**: All endpoints are `async def` to handle concurrent requests efficiently.
- **Internal API Calls**: Uses `httpx` to call other internal endpoints, ensuring a decoupled workflow.
