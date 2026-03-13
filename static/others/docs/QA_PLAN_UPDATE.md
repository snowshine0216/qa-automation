# Activity Summary UI - QA Plan

## 1. Feature Overview
The **Activity Summary UI** provides a centralized interface for Engineering Managers and Team Leads to view combined activity metrics from **Jira** and **GitHub** for selected team members over a specified date range.

### Key Capabilities
- **Multi-Source Aggregation**: parallel retrieval of Jira tickets and GitHub commits/PRs.
- **Team Selection**: Dynamic loading of team members from configuration.
- **Async Processing**: Long-running summarization tasks handled via background workers with real-time progress polling.
- **Interactive Reports**: Tabulated data with expandable summaries and key metrics.

---

## 2. Architecture & Components

### 2.1 Frontend Architecture
The frontend is built using a modular, component-based approach without a heavy framework (Vanilla JS + ES Modules):

| Component | Responsibility |
|-----------|----------------|
| **ActivitySummaryApp** (`main.js`) | Main orchestrator. Manages initialization, event binding, and lifecycle (setup/teardown). |
| **DualPollingService** | Manages parallel polling of two independent async tasks (GitHub/Jira). Handles success/failure independently. |
| **TeamMemberSelector** | Multi-select dropdown. Maps display names to `email` (Jira) and `github_user` (GitHub). |
| **DateRangePicker** | Validates and formats date ranges. Defaults to "Last 7 Days". |
| **SummaryRenderer** | Renders complex data tables. Handles "Unknown User" fallbacks and expandable text. |

### 2.2 Backend Architecture
The backend exposes RESTful endpoints for initiating tasks and checking status:

- **Team Members**: `GET /api/others/team-members/` (Source: `config/team_owner.yaml`)
- **GitHub**: `POST /api/github/activity-summary/` -> `GET /api/github/activity-summary/{task_id}/`
- **Jira**: `POST /api/jira/activity-summary/` -> `GET /api/jira/activity-summary/{task_id}/`

### 2.3 Data Flow
1. **User Action**: Selects members + dates -> Clicks "Generate".
2. **Initiation**: `ActivitySummaryApp` calls `startGitHubSummary` and `startJiraSummary` in parallel.
3. **Polling**: `DualPollingService` polls both status endpoints every 2s (recursive).
4. **Completion**: 
   - If payload is small: Returned inline in JSON.
   - If payload is large: Stored in **MinIO**, returns `result_url` (Frontend fetches JSON).
5. **Rendering**: `SummaryRenderer` merges and displays data in tabs.

---

## 3. Test Strategy

### 3.1 Unit Testing (Frontend)
Focus on logic-heavy components and services.

- **DualPollingService**:
  - Test cancellation (calling `stop()` aborts requests).
  - Test independent failure (GitHub succeeds, Jira fails -> Show partial result).
  - Test rate limit handling (429 response -> exponential backoff).
- **TeamMemberSelector**:
  - Verify mapping integrity (display name -> email/github_user).
  - Test selection limits (max 50).
- **DateUtils**:
  - Verify Timezone handling (client browser timezone sent to API).

### 3.2 Integration Testing
- **End-to-End Flow**:
  - `Generate -> Polling (updates progress bar) -> Completion -> Table Rendering`.
- **Error Scenarios**:
  - **Network Error**: Show "System is busy" toast.
  - **Validation Error**: "Please select at least one member".

### 3.3 Manual QA Checklist
- [ ] **Date Defaults**: Verify Start Date is (Today - 7 days) and End Date is Today.
- [ ] **Zombie Polling**: Start generation -> Refresh page -> Verify network tab shows polling stops.
- [ ] **Large Data**: Select date range > 1 month. Verify MinIO retrieval works (transparent to user).
- [ ] **Partial Failure**: Simulate Jira downtime. Verify GitHub tab still loads with data.
- [ ] **Expandable Summaries**: Click "Show more" on a long summary text. Verify expansion.

---

## 4. Risk Analysis & Mitigation

| Risk | Impact | Mitigation |
|------|--------|------------|
| **Zombie Polling** | Network congestion if user leaves page while polling. | `ActivitySummaryApp` calls `pollingService.stop()` on `beforeunload` and `pagehide`. |
| **API Rate Limiting** | GitHub/Jira APIs block requests. | `DualPollingService` interprets 429 codes, applies backoff, and warns user "System Busy". |
| **Large Payload Size** | Browser crash or timeout on large JSON. | Backend offloads >1MB results to S3/MinIO. Frontend fetches only when needed. |
| **Timezone Mismatch** | Reports reference wrong days (e.g., UTC vs Local). | Client detects timezone (`Intl.DateTimeFormat`) and sends it in `request_params`. |
| **Missing User Mapping** | "Unknown User" in reports. | `SummaryRenderer` has robust fallback: `name` -> `email` -> `github_user` -> "Unknown". |

## 5. Deployment & Configuration
- **Feature Flag**: Currently enabled by default under "Others" menu.
- **Dependencies**: Requires `team_owner.yaml` to be populated in production config.
