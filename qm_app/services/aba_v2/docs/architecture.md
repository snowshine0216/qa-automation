# ABA V2 Architecture

## High-Level Architecture

The ABA V2 system follows a layered architecture, separating concerns between the presentation layer (Views), the service layer (Business Logic), and the data layer (Models).

```mermaid
graph TD
    Client[Client / Browser] --> Views[Django Views]
    Views -->|Async API Calls| API[ABA API]
    API --> Service[Service Layer (aba_v2)]
    Service -->|Read/Write| DB[(Database)]
    Service -->|Cache| Cache[(Cache)]
    Service -->|Generate| Reports[HTML Reports]
```

## Layers

### 1. Presentation Layer (Views)
- **Location**: `qm_app/views/`
- **Files**: `aba_analysis.py`, `aba_report_views.py`, etc.
- **Responsibility**: 
  - Render HTML templates.
  - Handle user interactions.
  - Coordinate workflows by calling internal APIs.

### 2. API Layer
- **Location**: `qm_app/views/aba_api.py`
- **Responsibility**:
  - Expose RESTful endpoints for async operations.
  - Handle request validation.
  - Delegate tasks to the service layer.
  - Return JSON responses with job status.

### 3. Service Layer
- **Location**: `qm_app/services/aba_v2/`
- **Responsibility**:
  - **Analysis**: `aba_analyze/` contains logic to categorize failures (`AnalyzeBuild`, `AnalyzeNote`).
  - **Data Preparation**: `ReportData` and `PrepareReportData` structure data for reporting.
  - **Job Tracking**: `AsyncJobTracker` manages the state of long-running tasks.
  - **ETL**: `aba_etl/` handles data ingestion.

### 4. Data Layer
- **Models**: `qm_app/models/aba_models.py` (Django Models).
- **Data Structures**: `qm_app/services/aba_v2/aba_models/report_data.py` (Custom classes).

## Data Flow

1. **Data Sync**: 
   - `initial_sync` or `sync_builds` fetches data from external sources.
   - Data is stored in `ABABuildResult` and `ABATestResult` tables.

2. **Analysis**:
   - `analyze_build` is triggered.
   - `AnalyzeBuild` service fetches results, groups them by level (Regression, Acceptance), and calculates statistics.
   - Results are saved to `ABATestAnalysisSummary`.

3. **Reporting**:
   - `generate_report` is triggered.
   - `PrepareReportData` fetches analyzed data and enriches it with extra info (logs, links).
   - `ReportData` structures the data for the template.
   - HTML report is generated and saved to disk.

## Concurrency & Performance

- **Asyncio**: The system heavily utilizes Python's `asyncio` for I/O-bound operations (DB queries, API calls).
- **Caching**: `safe_cache_get` and `safe_cache_set` are used to cache expensive query results (e.g., grouped build results).
- **Batch Processing**: Data is processed in batches to avoid memory issues and optimize DB round-trips.
- **Job Tracking**: Long-running jobs are tracked via `AsyncJobTracker`, allowing the UI to poll for status.
