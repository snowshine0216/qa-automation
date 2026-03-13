# Customer Defects Workflow

## Overview

The Customer Defects feature allows users to analyze Jira customer defects, categorize them using AI, manage proposed owners, and automatically generate Root Cause Analysis (RCA) content. This document describes the end-to-end workflow for these operations.

## Workflow Steps

### Step 1: Start Defect Analysis

Users initiate a new analysis job to fetch and categorize recent customer defects.

1.  **Configuration**: Users can select specific categories to analyze (Unscheduled, Urgent Research, Future Release, Requires RCA) or analyze all.
2.  **Execution**: Clicking "Start Analysis" triggers a background job (no blocking modal).
3.  **Button State**: While analysis is running:
    - Button text changes to "⁘ Analyzing..." with a pulsing animation
    - Button is disabled to prevent duplicate submissions
    - Button automatically restores to "▶ Start Analysis" when complete/failed
4.  **Progress**: The "Console Output" panel displays real-time logs from the analysis process via polling:
    - "Starting analysis..."
    - "Analysis started (Job ID: xxx)"
    - "Analysis completed!"
    - "Refreshing job history..."
    - "Refreshing defects table..."
    - "Data refresh complete!"
5.  **Auto-Refresh**: Upon completion, both the **Job History table** and **Defects Analysis Results table** are automatically refreshed with the latest data.

### Step 2: View Analysis Results

Once the analysis is complete (or when viewing historical data), results are displayed in a tabbed interface:

-   **Initial Load**: All defects are loaded in a single API call (`/api/jira/customer-defects/details/?status=completed&limit=500`)
-   **Tabs**: Each tab has a distinct background color matching its category:
    -   **All**: Blue gradient - Displays all analyzed defects
    -   **Unscheduled**: Gray gradient - Defects needing scheduling
    -   **Urgent Research**: Orange gradient - High-priority investigation items
    -   **Future Release**: Cyan gradient - Defects planned for future versions
    -   **Requires RCA**: Red gradient - Defects flagged for Root Cause Analysis
-   **Tab Switching**: Switching between tabs filters the data client-side (no loading modal)
-   **Filtering**: A dropdown allows filtering defects by "Proposed Owner" (populated from team owners API)
-   **Summary Display**: Issue summaries fill the available column width and truncate with ellipsis only when reaching the column border

### Step 3: Defect Details & Management

Users can interact with individual defects in the results table:

-   **View Details**: Clicking the "Eye" icon opens a modal with comprehensive defect information:
    -   Issue Key, Summary, Description
    -   Status, Priority, Assignee
    -   **AI Analysis**: Proposed Owner, Confidence Score, Assignment Reason
-   **Edit Owner**: Clicking the "Edit" icon opens a modal to override the AI-proposed owner:
    -   Select a new owner from the team dropdown.
    -   Upon saving, the system updates the record and refreshes the view.

### Step 4: RCA Generation

For defects in the "Requires RCA" category, users can generate RCA content using AI:

#### Single RCA Generation
1.  Click the "Magic Wand" icon on a specific defect row.
2.  **RCA Modal** opens and shows progress.
3.  **Review & Edit**: Generated content is displayed in a text area for review.
4.  **Update Jira**: User clicks "Update Jira" to save the RCA to the Jira issue.

#### Batch RCA Generation
1.  Select multiple defects using the checkboxes in the "Requires RCA" tab.
2.  Click the "Generate RCA" button (showing the count of selected items).
3.  **Batch Processing**: The modal shows a progress bar for the batch operation.
4.  **Review**: Once complete, a summary list allows reviewing/editing each generated RCA.
5.  **Update All**: User clicks "Update Jira" to save all generated RCAs.

## API Endpoints

### Analysis & History
-   **Start Analysis**: `POST /api/jira/customer-defects/process/`
    - Request: `{ "categories": ["unscheduled", "urgent_research"], "force_refresh": false }`
    - Response: `{ "success": true, "task_id": "uuid", "status": "started", "message": "Defect processing started", "categories": [...] }`
    - Note: Response uses `task_id` (not `job_id`). Frontend handles both for backwards compatibility.
-   **Job Status**: `GET /api/jira/customer-defects/jobs/{task_id}/`
    - Response: `{ "status": "completed|running|started|failed", "result": {...} }`
    - Note: Status values are normalized to lowercase. Both `completed`/`success` and `failed`/`failure` are supported.
-   **Job History**: `GET /api/jira/customer-defects/jobs/history/?limit=3`
    - Response: `{ "jobs": [{ "job_id": "...", "status": "...", "category": "...", "created_at": "..." }] }`

### Defect Data
-   **Completed Defects**: `GET /api/jira/customer-defects/details/?status=completed&limit=500&category={category}`
    - Response: `{ "defects": [...], "job_id": "...", "total": 20 }`
-   **Single Defect Details**: `GET /api/jira/customer-defects/defect/?job_id={job_id}&key={issue_key}`
    - Response: `{ "defect": { "key": "...", "summary": "...", "proposed_owner": "...", ... } }`

### Owner Management
-   **Team Owners List**: `GET /api/jira/customer-defects/owners/`
    - Response: `{ "owners": ["Owner Name 1", "Owner Name 2", ...] }`
-   **Update Owner**: `POST /api/jira/customer-defects/update-owner/`
    - Request: `{ "issue_key": "BCVE-1234", "owner": "New Owner Name" }`
    - Response: `{ "success": true, "message": "..." }`

### RCA Generation (under `/api/jira/rca/`)
-   **Generate RCA (Single)**: `POST /api/jira/rca/generate/`
    - Request: `{ "issue_key": "BCVE-1234" }`
    - Response: `{ "success": true, "issue_key": "...", "rca_content": "...", "pr_urls": [...] }`
-   **Generate RCA (Batch)**: `POST /api/jira/rca/generate-batch/`
    - Request: `{ "issue_keys": ["BCVE-1234", "BCVE-5678"] }`
    - Response: `{ "success": true, "task_id": "uuid", "status": "pending", "total_issues": 2 }`
-   **Batch Status**: `GET /api/jira/rca/batch-status/{task_id}/`
    - Response: `{ "status": "completed|running", "progress": 2, "results": {...} }`
-   **Update Jira with RCA**: `POST /api/jira/rca/update/`
    - Request: `{ "updates": [{ "issue_key": "BCVE-1234", "rca_content": "..." }, ...] }`
    - Response: `{ "success": true, "updated_count": 2, "failed_count": 0, "results": [...] }`

### Reports & Export
-   **List Reports**: `GET /api/jira/customer-defects/reports/`
-   **Download Report**: `GET /api/jira/customer-defects/reports/{report_id}/download/`
-   **Export Defects**: `GET /api/jira/customer-defects/export/`

## Frontend Architecture

### Files
| File | Purpose |
|------|---------|
| `static/jira/js/customer-defects/main.js` | Main controller, state management, event listeners |
| `static/jira/js/customer-defects/services/customer-defect-api.js` | API client service |
| `static/jira/js/customer-defects/components/rca-modal.js` | RCA generation modal component (WorkflowProgressModal pattern) |
| `static/jira/js/customer-defects/config.js` | Configuration constants and API endpoints |
| `static/jira/css/customer_defects.css` | Feature-specific styles (tables, badges, modals) |
| `templates/jira/customer_defects.html` | Main HTML template |

### API Configuration (`config.js`)
```javascript
api: {
    endpoints: {
        // Customer Defect endpoints
        startAnalysis: '/api/jira/customer-defects/process/',
        jobStatus: '/api/jira/customer-defects/jobs/',
        recentReports: '/api/jira/customer-defects/jobs/history/?limit=3',
        loadDefects: '/api/jira/customer-defects/details/',
        teamOwners: '/api/jira/customer-defects/owners/',
        updateOwner: '/api/jira/customer-defects/update-owner/',
        
        // RCA endpoints (separate API namespace)
        generateRca: '/api/jira/rca/generate/',
        batchRca: '/api/jira/rca/generate-batch/',
        batchRcaStatus: '/api/jira/rca/batch-status/',
        updateJiraRca: '/api/jira/rca/update/'
    }
}
```

### Key Components

#### `main.js`
-   **`startAnalysis()`**: Initiates analysis without blocking modal; updates button state and console output.
-   **`updateAnalysisButton(isAnalyzing)`**: Toggles button between "Start Analysis" and "Analyzing..." states.
-   **`pollJobStatus()`**: Polls for job completion; restores button and auto-refreshes tables on success/failure.
-   **`loadCompletedDefects()`**: Fetches all defects in a single API call, filters by category client-side, logs summary.
-   **`loadRecentReports()`**: Refreshes the job history table with recent analysis jobs.
-   **`displayCompletedDefects()`**: Renders the tabbed results table with category-specific backgrounds.
-   **`handleViewDetails()`**: Fetches and displays full defect details.
-   **`handleEditOwner()`**: Manages the owner update workflow with properly populated team owner dropdown.

#### `rca-modal.js`
-   **`reset()`**: Clears cached modal state (title, progress indicator, editors) to prevent stale UI when reopening.
-   **`showProgress()`**: Displays polling progress for generation. Calls `reset()` on initial progress (0%) to clear any previous state.
-   **`showSingleRca()` / `showBatchRca()`**: Renders the editor interface. Resets modal title before displaying.
-   **`getEditedRcaData()`**: Collects user edits for saving.

## Data Flow

```
┌──────────────┐      ┌──────────────┐      ┌───────────────────┐
│  Start Job   │ ───► │  Polling     │ ───► │ On Completion:    │
│ (no modal)   │      │ (console log)│      │ - Refresh History │
└──────────────┘      └──────────────┘      │ - Refresh Defects │
                                            └─────────┬─────────┘
                                                      │
                                                      ▼
                                            ┌──────────────────┐
                                            │  Display Tabs    │
                                            └──────┬───────────┘
                                                   │
          ┌────────────────────────────────────────┼───────────────────────────────────┐
          ▼                                        ▼                                   ▼
┌──────────────────┐                     ┌──────────────────┐                ┌──────────────────┐
│  View Details    │                     │   Edit Owner     │                │   Generate RCA   │
│  (Modal)         │                     │   (Modal)        │                │   (Modal)        │
└──────────────────┘                     └────────┬─────────┘                └────────┬─────────┘
                                                  │                                   │
                                                  ▼                                   ▼
                                         ┌──────────────────┐                ┌──────────────────┐
                                         │ Update Backend   │                │  AI Generation   │
                                         └──────────────────┘                │  & Jira Update   │
                                                                             └──────────────────┘
```

## Error Handling

-   **API Errors**: Caught in service layer, logged to console, and displayed via `ErrorHandler`.
-   **Analysis Failures**: Job status reflects failure; console shows error logs.
-   **RCA Generation Errors**: Modal displays specific error messages (e.g., generation failed, Jira update failed).
-   **Empty States**: Tables show "No defects" messages when categories are empty.

## Job Status Flow

```
started/pending ──► running ──► completed/success
                       │
                       └──► failed/failure/error
```

**Note**: The frontend normalizes all status values to lowercase and handles multiple status formats for compatibility with different backend implementations.

---

## Change Log

| Version | Date       | Author | Description |
|---------|------------|--------|-------------|
| 1.3.0   | 2026-01-10 | -      | **Incremental Fetch**: Added `incremental` parameter to get defect details API for filtering already-fetched defects |
| 1.2.0   | 2026-01-08 | -      | **Teams Notification**: Added CustomerDefectNotificationService for sending defect notifications to Microsoft Teams |
| 1.1.0   | 2026-01-05 | -      | **RCA Update with Labels**: Added support for optional labels when saving RCA to Jira |

### Version 1.1.0 - RCA Update with Labels (2026-01-05)

**Feature**: Add Label Support to RCA Update Workflow

**Summary**: Users can now optionally add one or more labels to Jira issues when updating RCA content. Labels help track and filter issues that have been analyzed.

**Changes**:

#### Frontend
- **New Labels Input**: Added optional text field in RCA modal (`rcaLabelsInput`) for entering comma-separated labels
- **Modal Updates**: Updated `rca-modal.js` to reset labels input and include labels in `getEditedRcaData()`
- **API Integration**: Updated `customer-defect-api.js` to send `globalLabels` parameter in RCA update requests

#### Backend API
- **Endpoint**: `POST /api/jira/rca/update/`
- **New Request Fields**:
  - `labels` (item-level): Apply to specific issue (comma-separated string)
  - `labels` (root-level): Apply to all issues as fallback
- **New Response Field**: `labels_added` array in each result item
- **Backward Compatible**: Labels are optional; existing requests work unchanged

#### Backend Services
- **Serializers**: Added `labels` field to `RCAUpdateItemSerializer` and `UpdateJiraIssuesSerializer` with validation
- **RCA Automation Service**: New method `update_jira_issues_with_labels_batch_async()` for batch updates with labels
- **Jira Update Service**: New methods `add_labels_async()` and `add_labels_batch_async()` for adding labels to Jira issues

#### Label Validation Rules
| Rule | Description | Example |
|------|-------------|---------|
| Separator | Labels separated by comma | `label1, label2, label3` ✓ |
| Characters | Alphanumeric, underscore, hyphen only | `xuyin_q1_rca` ✓ |
| Length | Each label: 1-255 chars; Total: max 1000 chars | - |
| No Spaces | Spaces not allowed within labels | `my label` ✗ |
| Trim | Whitespace around commas is trimmed | `a , b` → `["a", "b"]` |

**Design Document**: `qm_app/services/jira_service/docs/RCA_UPDATE_WITH_LABELS_DESIGN.md`

### Version 1.2.0 - Teams Notification Support (2026-01-08)

**Feature**: Send Customer Defect Notifications to Microsoft Teams

**Summary**: Automated notifications can now be sent to Microsoft Teams channels when customer defects are processed. Notifications display defects in a tabular Adaptive Card format with clickable Jira links and optional @mention tagging for proposed owners.

**Changes**:

#### New Service: CustomerDefectNotificationService
- **Location**: `qm_app/services/teams_service/customer_defect_notification_service.py`
- **Purpose**: Transform defect API responses and send to Teams via webhooks
- **Features**:
  - Tabular Adaptive Card layout with Issue, Summary, Priority, Owner columns
  - Clickable Jira issue links (URL from `JiraBaseService.get_jira_server_info()`)
  - Optional @mention for proposed owners via `TeamOwnerService` email lookup
  - Batch splitting for large defect lists (configurable per-card limit)
  - Configuration-driven enable/disable and owner tagging

#### New Data Models
- **Location**: `qm_app/services/teams_service/models/teams_defect_model.py`
- **TeamsDefectItem**: Streamlined defect data (excludes `description` field)
- **TeamsDefectNotification**: Container for batch notifications
- **NotificationPriority**: Priority enum for card styling

#### Configuration
- **File**: `config/teams_service.yaml`
- **New Section**: `teams.customer_defect_notification`
- **Settings**:
  - `enabled`: Master toggle for notifications
  - `notify_owner`: Enable @mention for proposed owners
  - `webhook_url`: Override webhook (falls back to default)
  - `max_defects_per_card`: Batch size limit (default: 10)
  - `notify_categories`: Category filter (default: `unscheduled` only)
  - `card_style`: Color settings for priority display

#### TDD Tests
- **Model Tests**: `test_teams_defect_model.py` - 27 tests
- **Config Tests**: `test_teams_notification_config.py` - 8 tests
- **Service Tests**: `test_customer_defect_notification_service.py` - 24 tests
- **Total**: 59 tests, all passing

#### API Endpoint (Planned)
- **Future**: `POST /api/jira/customer-defects/notify-teams`
- **Purpose**: Manual trigger for Teams notification

**Design Document**: `qm_app/services/jira_service/customer_defect_service/docs/CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md`

### Version 1.3.0 - Incremental Fetch Enhancement (2026-01-10)

**Feature**: Incremental Fetch Mode for Get Defect Details API

**Summary**: The `GET /api/jira/customer-defects/details/` endpoint now supports an `incremental=true` parameter. When enabled, the API filters out defects that have already been fetched earlier on the same day, returning only newly identified defects.

**Use Case**: Prevents processing the same defects multiple times within a single day when triggering notifications or other downstream operations.

**Changes**:

#### API Enhancement
- **Endpoint**: `GET /api/jira/customer-defects/details/`
- **New Parameter**: `incremental` (boolean, default: `false`)
- **New Response Field**: `incremental_info` object (when `incremental=true`)
  - `original_count`: Total defects before filtering
  - `filtered_count`: Defects remaining after filtering
  - `excluded_count`: Defects excluded (already fetched today)
  - `fetch_date`: Date used for filtering (ISO format)

#### Timezone Utilities
- **New File**: Enhanced `qm_app/utils/timezone_utils.py`
- **New Functions**:
  - `get_today_by_current_time_utc_range(timezone_str)`: Returns UTC boundaries for "today" in specified timezone
  - `get_today_date(timezone_str)`: Returns today's date in specified timezone
- **Default Timezone**: `Asia/Shanghai` (configurable in `customer_defect_config.yaml`)

#### Data Models
- **New File**: `qm_app/services/jira_service/customer_defect_service/models/incremental_fetch_models.py`
- **IncrementalFetchResult**: Dataclass for filtering operation results

#### CustomerDefectDBService
- **Enhanced**: `qm_app/services/jira_service/customer_defect_service/customer_defect_db_service.py`
- **New Methods**:
  - `get_defect_keys_in_time_range_async()`: Query defect keys within UTC range
  - `get_defect_keys_fetched_today_async()`: Query defect keys fetched today
  - `filter_incremental_async()`: Filter defects list to exclude duplicates
- **Config Integration**: Loads timezone from `customer_defect_config.yaml`

#### Tests
- **Timezone Utility Tests**: `qm_app/utils/tests/test_timezone_utils.py`
- **Config Loading Tests**: `qm_app/services/jira_service/customer_defect_service/tests/test_customer_defect_db_service_config.py`
- **Timezone Integration Tests**: `qm_app/services/jira_service/customer_defect_service/tests/test_customer_defect_db_service_timezone.py`
- **Retrieval Tests**: `qm_app/services/jira_service/customer_defect_service/tests/test_incremental_fetch_retrieval.py`
- **Filtering Tests**: `qm_app/services/jira_service/customer_defect_service/tests/test_incremental_fetch_filtering.py`
- **API Happy Path Tests**: `qm_app/views/jira_views/tests/test_incremental_fetch_api.py`
- **API Negative Tests**: `qm_app/views/jira_views/tests/test_incremental_fetch_api_negative.py`
- **API Edge Case Tests**: `qm_app/views/jira_views/tests/test_incremental_fetch_api_edge_cases.py`

#### Documentation
- **API Documentation**: `qm_app/views/jira_views/docs/INCREMENTAL_FETCH_API.md`
- **TDD Design Document**: `qm_app/services/jira_service/customer_defect_service/docs/INCREMENTAL_FETCH_TDD_PLAN.md`

**Backward Compatible**: The `incremental` parameter is optional and defaults to `false`. Existing API calls work unchanged.

**Example Usage**:
```bash
# First call of the day - returns all defects
curl "http://localhost:8070/api/jira/customer-defects/details/?incremental=true"

# Second call - returns only new defects
curl "http://localhost:8070/api/jira/customer-defects/details/?incremental=true"
```
