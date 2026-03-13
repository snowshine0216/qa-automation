# Tanzu Environment Auto-Renewal Service - Design Document

> **Document Status**: Draft - Overview Complete, Backend and Frontend sections pending
> 
> **Created**: December 24, 2025
> 
> **Author**: Quality Analyst Team
>
> **Step**: 1 of 3 (Overview Only)

---

## Table of Contents

1. [Overview](#overview)
2. [Backend Design](#backend-design)
3. [Frontend Design](#frontend-design)

---

## Overview

### Purpose

The **Tanzu Environment Auto-Renewal Service** provides automated pull request submission to renew Tanzu environment registrations before they expire. This service monitors registered environments from the [tanzu-whitelist repository](https://github.com/mstr-kiai/tanzu-whitelist/blob/m2021/production/Tanzu_whitelist.json) and automatically creates PRs to extend their expiration dates, ensuring continuous operation without manual intervention.

### Problem Statement

Currently, Tanzu environments have expiration dates that require manual renewal through pull request submissions. This creates several challenges:

- **Manual Overhead**: Teams must remember to renew environments before expiration
- **Risk of Downtime**: Forgotten renewals can lead to environment deprovisioning
- **Inconsistent Process**: Different teams may have varying renewal practices
- **Time-Consuming**: Each renewal requires creating a PR, updating JSON, and waiting for approval

### Solution

The Auto-Renewal Service automates this process by:

1. **Monitoring Registrations**: Tracking registered environments and their expiration dates
2. **Proactive Renewal**: Automatically submitting PRs `<offset>` days before expiration, tagging the owner (using email from JSON) for visibility
3. **Centralized Management**: Providing a UI for registration management
4. **Audit Trail**: Maintaining records of all auto-renewal activities

### Key Features

| Feature | Description |
|---------|-------------|
| **Environment Registration** | Register Tanzu environments for auto-renewal via UI |
| **Auto PR Submission** | Automatically create PRs to extend expiration by 60 days |
| **Owner Tagging** | Tag the environment owner (via email) in the PR for visibility and review |
| **Configurable Offset** | Trigger renewal `<offset>` days before expiration |
| **Registration Management** | View, add, and cancel environment registrations |
| **Status Tracking** | Monitor renewal status and history |
| **Email Notifications** | Notify owner of renewal actions |

### Target Repository

**Repository**: `https://github.com/mstr-kiai/tanzu-whitelist`
**Branch**: `m2021`
**File Path**: `production/Tanzu_whitelist.json`

### JSON Structure

The target JSON file contains environment definitions with the following structure:

```json
{
    "environments": [
        {
            "environmentName": "mci-u6btx-dev",
            "ownerTeam": "BI-Integrations CTC",
            "owner": "Xue Yin",
            "email": "xuyin@microstrategy.com",
            "expires": "2026-02-21",
            "description": "per-build post-merge automation environment, used by multiple teams for bots / applicaton /api regression tests"
        },
        {
            "environmentName": "mci-ac4b2-dev",
            "ownerTeam": "BI-Integrations CTC",
            "owner": "Xu, Bin",
            "email": "bxu@microstrategy.com",
            "expires": "2026-02-21",
            "description": "per-build post-merge automation environment, used by multiple teams"
        }
    ]
}
```

> **Note**: The `email` field is used to identify and tag the environment owner in auto-renewal PRs. The system will attempt to resolve the GitHub username from the email address.

### Architecture Overview

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                              Quality Analyst UI                                │
│  ┌─────────────────────────────────────────────────────────────────────────┐  │
│  │                         Automation Tab                                   │  │
│  │  ┌───────────────────────────────────────────────────────────────────┐  │  │
│  │  │              Tanzu Auto-Renewal Sub-Menu                          │  │  │
│  │  │  ┌─────────────────────────┐  ┌───────────────────────────────┐   │  │  │
│  │  │  │ Register Environments   │  │ Registered Environments Table │   │  │  │
│  │  │  │ ┌─────────────────────┐ │  │ ┌─────┬───────┬───────┬─────┐ │   │  │  │
│  │  │  │ │ u6btx,ac4b2,xyz12   │ │  │ │Name │ Owner │Expires│ Act.│ │   │  │  │
│  │  │  │ └─────────────────────┘ │  │ ├─────┼───────┼───────┼─────┤ │   │  │  │
│  │  │  │ (comma-separated IDs)   │  │ │env-1│ User1 │2026.. │[X]  │ │   │  │  │
│  │  │  │ [Register Button]       │  │ │env-2│ User2 │2026.. │[X]  │ │   │  │  │
│  │  │  └─────────────────────────┘  │ └─────┴───────┴───────┴─────┘ │   │  │  │
│  │  │                               └───────────────────────────────┘   │  │  │
│  │  └───────────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌────────────────────────────────────────────────────────────────────────────────┐
│                           Backend Services                                      │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                  TanzuAutoRenewalService                                 │   │
│  │  ┌────────────────────────────────────────────────────────────────────┐ │   │
│  │  │  1. Check Registered Environments                                  │ │   │
│  │  │  2. Calculate Expiration - Offset                                  │ │   │
│  │  │  3. Fork Repository (if needed)                                    │ │   │
│  │  │  4. Update JSON (expires + 60 days)                                │ │   │
│  │  │  5. Create Pull Request                                            │ │   │
│  │  │  6. Update Registration Status                                     │ │   │
│  │  │  7. Send Notification                                              │ │   │
│  │  └────────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                        │                                        │
│                    ┌───────────────────┼───────────────────┐                   │
│                    ▼                   ▼                   ▼                   │
│  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐     │
│  │  GitHubPRService    │  │  Database (Django)  │  │  Exposed API        │     │
│  │  (Existing)         │  │  TanzuRegistration  │  │  (Jenkins Trigger)  │     │
│  │  - Create PR        │  │  Model              │  │  POST /api/tanzu-   │     │
│  │  - Update Files     │  │  - environment_name │  │    renewal/trigger  │     │
│  │  - Fork Repo        │  │  - owner_email      │  │  - Auth Required    │     │
│  └─────────────────────┘  │  - expires          │  │  - Returns Status   │     │
│                           │  - is_active        │  └─────────────────────┘     │
│                           │  - last_renewed_at  │            ▲                 │
│                           │  - created_at       │            │                 │
│                           └─────────────────────┘            │                 │
└────────────────────────────────────────────────────────────────────────────────┘
                                        │                      │
                                        ▼                      │
                        ┌───────────────────────────────┐      │
                        │   GitHub API                   │      │
                        │   (tanzu-whitelist repo)       │      │
                        │   - Read Tanzu_whitelist.json  │      │
                        │   - Create/Update PR           │      │
                        │   - Commit Changes             │      │
                        └───────────────────────────────┘      │
                                                               │
┌──────────────────────────────────────────────────────────────┘
│
▼
┌───────────────────────────────────────────────────────────────────────────────┐
│                           Jenkins Server                                       │
│  ┌─────────────────────────────────────────────────────────────────────────┐  │
│  │  Scheduled Job: tanzu-auto-renewal-check                                 │  │
│  │  ┌────────────────────────────────────────────────────────────────────┐ │  │
│  │  │  Schedule: Daily at 00:00 UTC (cron: 0 0 * * *)                    │ │  │
│  │  │  Action: POST https://qanalyst.example.com/api/tanzu-renewal/trigger│ │  │
│  │  │  Auth: API Token / Service Account                                 │ │  │
│  │  │  Retry: 3 attempts with exponential backoff                        │ │  │
│  │  └────────────────────────────────────────────────────────────────────┘ │  │
│  └─────────────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────────────┘
```

### Workflow

#### 1. Registration Flow (Batch Support)

```
User → UI: Enter environment IDs (comma-separated, e.g., "u6btx,ac4b2,xyz12")
         Format: mci-<id>-dev where <id> is user input
UI → UI: Parse comma-separated input into list of environment IDs
UI → Backend: POST /api/tanzu-renewal/register
         Body: { "environment_ids": ["u6btx", "ac4b2", "xyz12"] }
Backend → Backend: Construct full names (mci-u6btx-dev, mci-ac4b2-dev, ...)
For each environment:
    Backend → GitHub: Verify environment exists in Tanzu_whitelist.json
    IF exists:
        Backend → DB: Create TanzuRegistration record
    ELSE:
        Backend → Backend: Add to failed list
Backend → UI: Return results (success/failure for each environment)
UI → User: Display confirmation with details
         - Successfully registered: [list]
         - Failed (not found): [list]
```

#### 2. Auto-Renewal Flow (Jenkins Triggered)

```
Jenkins (Scheduled Job) → POST /api/tanzu-renewal/trigger
API Endpoint → TanzuAutoRenewalService: Sync existing PRs
Service → GitHub: Check open PR status (merged/closed/open)
Service → DB: Update registration status based on PR outcome
API Endpoint → TanzuAutoRenewalService: Trigger new renewals
Service → DB: Query environments nearing expiration (exclude INACTIVE)
For each registration:
    Service → GitHub: Create branch in target repo
    Service → GitHub: Update JSON (expires += 60 days)
    Service → GitHub: Create Pull Request (tag owner)
    Service → DB: Update registration to PENDING_RENEWAL
API Endpoint → Jenkins: Return JSON response with summary
```

#### Jenkins Trigger API

**Endpoint**: `POST /api/tanzu-renewal/trigger`

**Authentication**: None

**Request Body** (optional):
```json
{
    "dry_run": false,
    "environment_filter": null
}
```

**Response** (200 OK):
```json
{
    "success": true,
    "triggered_at": "2025-12-24T00:00:00Z",
    "environments_checked": 15,
    "renewals_triggered": 3,
    "details": [
        {
            "environment_name": "mci-u6btx-dev",
            "status": "pr_created",
            "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/123"
        }
    ]
}
```

#### 3. Cancellation Flow

```
User → UI: Click "Cancel Registration"
UI → Backend: DELETE /api/tanzu-renewal/{id}
Backend → DB: Set is_active = False
Backend → UI: Return success
UI → User: Remove from table
```

### Configuration Parameters

Configuration follows the existing project pattern using **pydantic-settings** for validation:

#### Environment Variables (`.env`)

```bash
# Tanzu Auto-Renewal Configuration
TANZU_TARGET_REPO=mstr-kiai/tanzu-whitelist
TANZU_TARGET_BRANCH=m2021
TANZU_TARGET_FILE_PATH=production/Tanzu_whitelist.json
TANZU_RENEWAL_OFFSET_DAYS=7
TANZU_RENEWAL_EXTENSION_DAYS=60
```

#### Pydantic Settings Class (`quality_management/config.py`)

```python
class TanzuRenewalSettings(BaseSettings):
    """Tanzu environment auto-renewal configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='TANZU_',
        extra='ignore',
    )

    TARGET_REPO: str = 'mstr-kiai/tanzu-whitelist'
    TARGET_BRANCH: str = 'm2021'
    TARGET_FILE_PATH: str = 'production/Tanzu_whitelist.json'
    RENEWAL_OFFSET_DAYS: int = 7
    RENEWAL_EXTENSION_DAYS: int = 60

# Instantiate
tanzu_renewal = TanzuRenewalSettings()
```

#### Django Settings (`quality_management/settings.py`)

```python
# =============================================================================
# Tanzu Auto-Renewal Settings (from Pydantic)
# =============================================================================
TANZU_TARGET_REPO = config.tanzu_renewal.TARGET_REPO
TANZU_TARGET_BRANCH = config.tanzu_renewal.TARGET_BRANCH
TANZU_TARGET_FILE_PATH = config.tanzu_renewal.TARGET_FILE_PATH
TANZU_RENEWAL_OFFSET_DAYS = config.tanzu_renewal.RENEWAL_OFFSET_DAYS
TANZU_RENEWAL_EXTENSION_DAYS = config.tanzu_renewal.RENEWAL_EXTENSION_DAYS
```

#### Configuration Summary

| Parameter | Env Variable | Description | Default |
|-----------|--------------|-------------|---------|
| `FORKED_REPO` | `TANZU_FORKED_REPO` | Forked repo to use for PRs | `mstr-kiai/tanzu-whitelist-fork` |
| `TARGET_REPO` | `TANZU_TARGET_REPO` | Target repo to submit PRs | `mstr-kiai/tanzu-whitelist` |
| `TARGET_BRANCH` | `TANZU_TARGET_BRANCH` | Base branch for PRs | `m2021` |
| `TARGET_FILE_PATH` | `TANZU_TARGET_FILE_PATH` | Path to whitelist JSON | `production/Tanzu_whitelist.json` |
| `RENEWAL_OFFSET_DAYS` | `TANZU_RENEWAL_OFFSET_DAYS` | Days before expiration to trigger | `7` |
| `RENEWAL_EXTENSION_DAYS` | `TANZU_RENEWAL_EXTENSION_DAYS` | Days to extend expiration | `60` |

### Success Criteria

1. **Automated PR Creation**: PRs are automatically created `<offset>` days before expiration
2. **Extension Accuracy**: Expiration dates are correctly extended by 60 days
3. **UI Functionality**: Users can register/view/cancel environments via the UI
4. **Audit Trail**: All renewal actions are logged and trackable
5. **Notification Delivery**: Owners are notified of renewal actions
6. **Error Handling**: Failed renewals are retried and errors are reported

### Non-Functional Requirements

| Requirement | Target |
|-------------|--------|
| **Availability** | 99.9% uptime for the renewal service |
| **Latency** | PR creation within 5 minutes of trigger |
| **Scalability** | Support 500+ registered environments |
| **Security** | GitHub token securely stored, RBAC for UI |
| **Logging** | All operations logged for audit |

### Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| GitHub API rate limiting | Renewal delays | Implement exponential backoff, batch requests |
| JSON format changes | Parsing errors | Versioned schema validation |
| Duplicate registrations | Multiple PRs | Unique constraint on environment_name |
| PR merge conflicts | Renewal failure | Retry with fresh base, notify user |
| Service downtime | Missed renewals | Catch-up mechanism, buffer in offset |

### Dependencies

- **GitHubPRService**: Existing service for PR operations (to be extended)
- **GitHubBaseService**: Base GitHub API client
- **Django ORM**: Database operations for registration tracking
- **Django REST Framework**: API endpoint for Jenkins trigger
- **Jenkins Server**: Scheduled job execution (external)
- **Email Service**: Notification delivery

### Future Enhancements (Out of Scope for v1)

- [ ] Bulk registration via CSV upload
- [ ] Slack/Teams notifications
- [ ] Auto-merge after approval
- [ ] Customizable renewal periods per environment
- [ ] Environment grouping by team
- [ ] Dashboard with renewal analytics

---

## Backend Design

> **Status**: 🚧 TO BE COMPLETED IN STEP 2
> 
> This section will include:
> - Database models and migrations
> - API endpoints specification (including Jenkins trigger endpoint)
> - Service implementation details
> - Authentication and authorization for trigger API
> - Error handling strategies
> - Testing approach

---

## Frontend Design

> **Status**: 🚧 TO BE COMPLETED IN STEP 3
> 
> This section will include:
> - UI component hierarchy
> - Page layout and navigation
> - Form specifications
> - Table design and interactions
> - State management
> - API integration
> - Error handling and user feedback

---

## Appendix

### A. Sample PR Content

**PR Title**: `QAC-439; Extend mci-u6btx-dev expiration to 2026-04-22`

**PR Body**:
```markdown
## Tanzu Environment Auto-Renewal

This PR was automatically generated by the Quality Analyst Auto-Renewal Service.

### Environment Details
- **Name**: mci-u6btx-dev
- **Owner**: Xue Yin (xuyin@microstrategy.com)
- **Team**: BI-Integrations CTC
- **Previous Expiration**: 2026-02-21
- **New Expiration**: 2026-04-22 (+60 days)

### Reason
Environment was registered for auto-renewal and is approaching its expiration date (within 14 days).

### Owner Notification

cc: @xuyin (xuyin@microstrategy.com)

Please review this auto-renewal request. If you no longer need this environment, please close this PR and cancel the auto-renewal registration.

---
*This PR was generated automatically. Please review and merge to extend the environment.*
```

### B. Related Documentation

- [GitHub PR Service Design](./GITHUB_PR_SERVICE.md)
- [Auto-Approve PR Design](./AUTO_APPROVE_PR_DESIGN.md)
- [GitHub PR Summarization](./GITHUB_PR_SUMMARIZATION.md)

### C. Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 0.1 | 2025-12-24 | QA Team | Initial overview draft |
