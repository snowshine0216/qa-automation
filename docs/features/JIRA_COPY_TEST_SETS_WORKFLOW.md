# Jira Copy Test Sets Workflow

## Overview

The Jira Copy Test Sets feature allows users to copy test sets from one sprint/release to another. This document describes the two-step confirmation workflow implemented for safe and transparent job execution.

## Workflow Steps

### Step 1: Configure Filters and Sprint Mapping

Users must configure the following before the "Submit Copy Job" button becomes enabled:

| Field | Required | Description |
|-------|----------|-------------|
| Project | ✅ | Select one or more target projects |
| Release | ✅ | Select source release to copy from |
| Stage | ✅ | Select test stages (e.g., Release Validation) |
| Target Release | ✅ | Select destination release version |
| Sprint Mapping | ✅ | At least one valid mapping with target sprint |
| Keywords | Optional | Filter test sets by keywords |

The "Submit Copy Job" button displays a tooltip showing missing requirements when disabled.

### Step 2: Submit Job for Preview

When the user clicks "Submit Copy Job":

1. **API Call**: Frontend calls `POST /api/jobs/jira/submit/` with filter data
2. **Job Creation**: Backend creates a job with `pending_confirmation` status
3. **Preview Generation**: Backend searches for matching test sets and returns:
   - `job_id`: UUID of the pending job
   - `jql`: The JQL query used to find test sets
   - `test_set_keys`: Array of matching test set keys
   - `total_count`: Number of test sets found
   - `target_version`: Target release information
   - `sprint_mapping`: Configured sprint mappings

### Step 3: Review and Confirm

A confirmation modal displays:

- **JQL Query Used**: The exact Jira query for transparency
- **Test Sets Found**: Clickable badges linking to Jira issues
- **Target Configuration**: Target release and sprint mappings

User actions:
- **Cancel/Close**: Cancels the pending job (marks as cancelled)
- **Confirm and Start Copy**: Executes the copy operation

### Step 4: Execution

On confirmation:

1. **API Call**: Frontend calls `POST /api/jobs/jira/{job_id}/confirm/`
2. **Job Execution**: Backend starts copying test sets in background
3. **Status Updates**: Job status changes to `running`
4. **Polling**: Frontend polls for progress updates

## API Endpoints

### Submit Job (Preview)

```
POST /api/jobs/jira/submit/
```

**Request Body:**
```json
{
  "filter_criteria": {
    "project": ["BI-Integrations CTC"],
    "issue_type": "Test Set",
    "stage": ["Release Validation"],
    "sprint": [],
    "release": ["25.08"],
    "keywords": "Acceptance,Performance,...",
    "sprint_mapping": {"null": 471}
  },
  "sprint_mapping": {"null": 471},
  "target_release": {
    "id": "13208",
    "name": "26.12"
  }
}
```

**Response (201 Created):**
```json
{
  "job_id": "2c1fad82-6c13-4110-b4b2-906810c71c65",
  "status": "pending_confirmation",
  "message": "Job created successfully. Review the preview and confirm to proceed.",
  "preview": {
    "job_id": "2c1fad82-6c13-4110-b4b2-906810c71c65",
    "jql": "project = \"BI-Integrations CTC\" AND issuetype = \"Test Set\" ...",
    "test_set_keys": ["BCIN-1957", "BCIN-1954", ...],
    "total_count": 15,
    "target_version": {
      "id": "13208",
      "name": "26.12"
    },
    "sprint_mapping": {"null": 471},
    "filter_criteria": {...}
  }
}
```

### Confirm Job

```
POST /api/jobs/jira/{job_id}/confirm/
```

**Response (200 OK):**
```json
{
  "job_id": "2c1fad82-6c13-4110-b4b2-906810c71c65",
  "status": "running",
  "message": "Job confirmed and execution started successfully"
}
```

### Cancel Job

```
POST /api/jobs/jira/{job_id}/cancel/
```

**Response (200 OK):**
```json
{
  "job_id": "2c1fad82-6c13-4110-b4b2-906810c71c65",
  "status": "cancelled",
  "message": "Job cancelled successfully"
}
```

## Frontend Architecture

### Files Modified

| File | Purpose |
|------|---------|
| `static/jira/js/main.js` | Main orchestration, job submission workflow |
| `static/jira/js/components/confirmation-modal.js` | Modal for preview display and confirmation |
| `static/jira/js/components/linkbar.js` | Added `getSelectedNames()` method |
| `static/jira/js/components/sprint-mapping.js` | Sprint mapping configuration |
| `static/jira/js/services/jira-api.js` | API client methods |

### Key Methods

#### `main.js`

```javascript
// Check if button should be enabled
updateSubmitButtonState() {
  // Validates: projects, releases, stages, target release, sprint mapping
}

// Submit job and show preview modal
async initiateJobSubmission() {
  // 1. Call API to get preview
  // 2. Store pending job ID
  // 3. Show confirmation modal with preview
}

// Execute job after confirmation
async confirmAndExecuteJob() {
  // Call confirm API, start polling
}

// Cancel pending job
async cancelPendingJob() {
  // Call cancel API
}
```

#### `confirmation-modal.js`

```javascript
// Show modal with preview data
show(data) {
  this.currentJobId = data.job_id;
  this.renderPreviewContent(data);
}

// Render preview: JQL, test sets, target config
renderPreviewContent(data) {
  // Populate #previewJQL, #previewTestSetKeys, etc.
}

// Handle cancel action
handleCancel() {
  if (this.onCancel) this.onCancel();
}
```

### Data Flow

```
┌─────────────────┐
│  User configures │
│  filters & mapping│
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Button enabled   │
│ when all valid   │
└────────┬────────┘
         │ Click "Submit Copy Job"
         ▼
┌─────────────────┐
│ POST /submit/    │──► Job created with pending_confirmation
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Show Modal with  │
│ preview data     │
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
    ▼         ▼
┌───────┐  ┌──────────┐
│Cancel │  │ Confirm  │
└───┬───┘  └────┬─────┘
    │           │
    ▼           ▼
┌───────┐  ┌──────────┐
│POST   │  │POST      │
│/cancel│  │/confirm  │
└───────┘  └────┬─────┘
               │
               ▼
         ┌──────────┐
         │ Start    │
         │ polling  │
         └──────────┘
```

## Sprint Mapping Format

Sprint mapping defines how source sprints map to target sprints:

```json
{
  "null": 471,           // No source sprint filter → Sprint ID 471
  "S-38-2025": 472       // Source sprint name → Target sprint ID
}
```

- Key `"null"` means no source sprint filtering (copy all)
- Key can be a sprint name for specific mapping
- Value is always the target sprint ID

## Error Handling

| Scenario | Behavior |
|----------|----------|
| No test sets found | Warning shown in preview, job can still be confirmed |
| API error on submit | Toast error, no modal shown |
| API error on confirm | Toast error, modal stays open |
| Modal close without confirm | Pending job is cancelled |
| Network error during poll | Polling retries with backoff |

## Job Status Flow

```
pending_confirmation ──► running ──► completed
        │                   │           │
        │                   │           └──► partial_pass
        │                   │
        └──► cancelled      └──► failed
```

## Best Practices

1. **Always review the preview** before confirming to ensure correct test sets
2. **Check sprint mappings** are correctly configured
3. **Monitor job progress** after confirmation via the history panel
4. **Use specific keywords** to narrow down test set selection

## Related Documentation

- [Frontend Conventions](.cursor/rules/frontend-conventions.mdc)
- [Jira Service README](qm_app/services/jira_service/README.md)
- [API Views](qm_app/views/jira_views/jira_job_views.py)

