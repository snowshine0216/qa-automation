# ABA Analysis & Reporting Workflow

## Overview

The ABA (Automated Build Analysis) workflow enables users to analyze test results from various builds, generate comprehensive HTML reports, and track user engagement through analytics. This document outlines the end-to-end process from data synchronization to report consumption.

## Workflow Steps

### Step 1: Data Synchronization

Before analysis can begin, data must be synchronized from external sources (e.g., test runners, build systems).

1.  **Sync Builds**: Fetches the latest build information within a specified range.
2.  **Sync Tests**: Downloads test results for specific builds.
3.  **Sync Notes**: Retrieves test notes and failure reasons.

**User Action**:
- Navigate to the **Migration & Data Synchronization** section in the ABA Analysis page.
- Enter start/end build numbers or specific build lists.
- Click the respective "Sync" buttons.

### Step 2: Analysis Preparation

This step prepares the data for deep analysis, utilizing AI and historical data.

1.  **Store RAG Data**: Indexes test data for Retrieval-Augmented Generation (RAG) to support AI analysis.
2.  **Store Notes**: Saves test notes for further processing.
3.  **Analyze Notes**: Uses LLM (Large Language Models) to categorize test failures (e.g., Product Defect, Automation Defect) based on error messages and logs.

**User Action**:
- Navigate to the **Analysis Preparation** section.
- Click "Store RAG Data" and "Store Notes".
- Select "Use Existing Analysis" if applicable and click "Analyze Notes".

### Step 3: Build Analysis

The core analysis process aggregates test results and calculates statistics.

1.  **Analyze Results**: Analyzes individual test results for a build.
2.  **Analyze Build**: Performs a full build analysis, grouping results by level (Regression, Acceptance) and calculating pass/fail rates.
    - **Consolidation**: Optionally consolidates results from multiple runs to provide a unified view.

**User Action**:
- In the **Analysis** section, enter the Build Number.
- Select the Consolidate Status (None, Unconsolidated, Consolidating, Consolidated).
- Click "Analyze Build".

### Step 4: Report Generation

Generates static HTML reports that can be shared and viewed.

1.  **Generate Report**: Creates a standalone HTML report based on the analyzed data.
2.  **Full Workflow**: A convenience feature that runs the entire pipeline (Sync -> Analyze -> Report) in one go.

**User Action**:
- In the **Report Generation** section, enter the Build Number.
- Click "Generate Report Only" or "Full Workflow".
- View the generated report from the "Recent Reports" list.

### Step 5: User Analytics

Monitors how users interact with the generated reports.

- **Page Views**: Tracks the number of times reports are viewed.
- **Interactions**: Tracks user clicks and interactions within the report.
- **Filter Activity**: Monitors which filters users apply to drill down into data.

**User Action**:
- Navigate to the **User Analytics Dashboard**.
- Filter by time range (Last 7/30/90 days) or specific Build Number.
- View charts for "Page Views Over Time" and "User Interactions Over Time".

## API Endpoints

All ABA operations use a proxy endpoint for consistent error handling and timeout management.

### Proxy Endpoint
`POST /aba/call-api/`

**Payload Structure:**
```json
{
    "endpoint": "/api/aba/<operation>",
    "payload": { ... }
}
```

### Key Operations

| Operation | Endpoint | Description |
|-----------|----------|-------------|
| **Sync Builds** | `/api/aba/sync-builds` | Syncs build metadata |
| **Sync Tests** | `/api/aba/sync-tests` | Syncs test execution results |
| **Analyze Test Results** | `/api/aba/prepare-analysis-data` | Analyzes test results |
| **Analyze Notes** | `/api/aba/analyze-notes` | AI-based failure categorization |
| **Analyze Build** | `/api/aba/analyze-build` | Aggregates results and stats |
| **Generate Report** | `/api/aba/generate-report` | Creates HTML reports |
| **Full Workflow** | `/api/aba/full-workflow` | Runs the complete pipeline |

## Frontend Architecture

### Files Modified

| File | Purpose |
|------|---------|
| `templates/aba/aba_analysis.html` | Main UI for triggering analysis workflows |
| `templates/aba/aba_user_analytics_dashboard.html` | Dashboard for viewing user engagement metrics |
| `static/aba/javascript/analysis/main.js` | Handles form submissions and API calls for analysis |
| `static/aba/javascript/analytics/dashboard.js` | Renders charts and handles filtering for analytics |
| `qm_app/services/aba_v2/docs/api_usage.md` | API documentation reference |

### Data Flow

```mermaid
graph TD
    User[User] --> UI[ABA Analysis UI]
    UI -->|Proxy Call| Proxy[API Proxy View]
    Proxy -->|Async Request| API[ABA API Layer]
    API -->|Delegate| Service[ABA Service Layer]
    
    subgraph Services
        Service --> Sync[Sync Service]
        Service --> Analyze[Analysis Service]
        Service --> Report[Report Service]
    end
    
    Sync -->|Fetch| External[External Sources]
    Sync -->|Write| DB[(Database)]
    
    Analyze -->|Read| DB
    Analyze -->|AI Process| LLM[LLM Service]
    Analyze -->|Write Stats| DB
    
    Report -->|Read| DB
    Report -->|Generate| HTML[HTML Files]
    
    User -->|View| HTML
    HTML -->|Track| Analytics[Analytics Service]
```

## Error Handling

- **API Errors**: The proxy endpoint catches exceptions and returns a standardized JSON error response.
- **UI Feedback**:
  - **Toast Notifications**: Success/Error messages are displayed as toast notifications.
  - **Status Alerts**: Detailed status messages are shown in alert boxes within the relevant sections.
  - **Loading Modals**: A blocking modal is shown during long-running synchronous operations to prevent double submission.
- **Job Tracking**: Long-running jobs (like Full Workflow) use `AsyncJobTracker` to report progress, which can be polled by the UI.

## Job Status Flow

For long-running operations like "Full Workflow":

```
Initiated ──► Running (AsyncJobTracker updates) ──► Completed
                                          │
                                          └──► Failed (Error logged)
```

## Best Practices

1.  **Sync First**: Always ensure data is synced before attempting analysis to avoid missing results.
2.  **Use Full Workflow**: For routine updates, use the "Full Workflow" button to automate the sequence.
3.  **Check Analytics**: Regularly review the User Analytics Dashboard to understand which reports are most valuable to the team.
4.  **Debug Mode**: Enable "Debug Mode" in the UI if you encounter issues to see detailed logs.

## Related Documentation

- [ABA V2 API Usage](../qm_app/services/aba_v2/docs/api_usage.md)
- [ABA V2 Architecture](../qm_app/services/aba_v2/docs/architecture.md)
- [ABA V2 Components](../qm_app/services/aba_v2/docs/components.md)
