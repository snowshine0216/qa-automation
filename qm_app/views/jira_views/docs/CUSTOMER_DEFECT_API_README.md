# Customer Defect Processing API Documentation

## Overview

This API provides endpoints for managing customer defect processing workflow, including automated defect identification, owner assignment, and reporting capabilities.

**Base URL**: `/api/jira/customer-defects/`

**Version**: 1.0

**Last Updated**: January 8, 2026

---

## Table of Contents

1. [Authentication](#authentication)
2. [Response Format](#response-format)
3. [Error Handling](#error-handling)
4. [API Endpoints](#api-endpoints)
   - [Processing Jobs](#processing-jobs)
   - [Defect Management](#defect-management)
   - [Jira Defect Details](#jira-defect-details)
   - [Team Owner Management](#team-owner-management)
   - [Reports](#reports)
   - [Teams Notifications](#teams-notifications)
   - [RCA (Root Cause Analysis)](#rca-root-cause-analysis-endpoints)
   - [Statistics](#statistics)
5. [Usage Examples](#usage-examples)
6. [Integration Guide](#integration-guide)


---

## Authentication

Currently, the API is accessible without authentication for ease of use. In production environments, consider implementing:

- Session-based authentication
- API key authentication
- OAuth 2.0

---

## Response Format

All API responses follow a consistent JSON structure:

### Success Response

```json
{
  "success": true,
  "data": { ... },
  "message": "Optional success message"
}
```

### Error Response

```json
{
  "success": false,
  "error": "Error message description"
}
```

---

## Error Handling

### HTTP Status Codes

| Code | Description |
|------|-------------|
| 200 | OK - Request successful |
| 201 | Created - Resource created successfully |
| 202 | Accepted - Request accepted for processing |
| 400 | Bad Request - Invalid parameters |
| 404 | Not Found - Resource not found |
| 409 | Conflict - Resource already exists |
| 500 | Internal Server Error - Server error |
| 501 | Not Implemented - Feature not yet available |

---

## API Endpoints

### Processing Jobs

#### 1. Trigger Defect Processing

Start a new customer defect processing job.

**Endpoint**: `POST /api/jira/customer-defects/process`

**Request Body**:
```json
{
  "categories": ["unscheduled", "urgent_research", "future_release", "requires_rca"],
  "force_refresh": false
}
```

**Parameters**:
- `categories` (optional): Array of categories to process. Valid values:
  - `unscheduled` - Defects with unscheduled/empty release
  - `urgent_research` - Urgent research defects without recent updates
  - `future_release` - Defects scheduled for future releases
  - `requires_rca` - Resolved defects requiring RCA
  - If omitted, all categories will be processed
- `force_refresh` (optional): Boolean, bypass cache (default: false)

**Response** (202 Accepted):
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "started",
  "message": "Defect processing started",
  "categories": ["unscheduled", "urgent_research", "future_release", "requires_rca"]
}
```

**Note**: The response uses `task_id` (not `job_id`) for async task tracking. Both `task_id` and `job_id` are supported in the frontend for backwards compatibility.

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/customer-defects/process \
  -H "Content-Type: application/json" \
  -d '{
    "categories": ["unscheduled"],
    "force_refresh": false
  }'
```

---

#### 2. Get Processing Job Status

Retrieve the status and results of a processing job.

**Endpoint**: `GET /api/jira/customer-defects/jobs/{task_id}/`

**URL Parameters**:
- `task_id` (required): UUID of the processing task (also accepts `job_id` for backwards compatibility)

**Response** (200 OK):
```json
{
  "success": true,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "job_type": "scheduled",
  "started_at": "2025-11-07T10:00:00Z",
  "completed_at": "2025-11-07T10:05:30Z",
  "execution_time": 330.5,
  "categories_processed": ["unscheduled", "urgent_research"],
  "total_defects_found": 40,
  "defects_by_category": {
    "unscheduled": 25,
    "urgent_research": 15
  },
  "results": {
    "unscheduled": {
      "total": 25,
      "issue_keys": ["PROJ-1", "PROJ-2", "PROJ-3"],
      "cached": false
    },
    "urgent_research": {
      "total": 15,
      "issue_keys": ["PROJ-10", "PROJ-11"],
      "cached": false
    }
  },
  "errors": [],
  "warnings": []
}
```

**Status Values**:
- `started` / `running` / `pending` - Job is currently executing
- `completed` / `success` - Job finished successfully
- `failed` / `failure` / `error` - Job encountered errors
- `partial` - Job completed with some failures

**Note**: The frontend normalizes status values to lowercase and handles both formats (e.g., `completed` and `SUCCESS`) for compatibility.

**cURL Example**:
```bash
curl -X GET http://localhost:8000/api/jira/customer-defects/jobs/550e8400-e29b-41d4-a716-446655440000
```

**Example Response (Task not found)**:
```json
{
  "success": false,
  "status": "not_found",
  "message": "Task not found"
}
```

**Example Response (Task running)**:
```json
{
  "success": true,
  "status": "running",
  "progress": 50,
  "message": "Processing category: unscheduled"
}
```

**Example Response (Task completed with 0 defects)**:
```json
{
  "success": true,
  "status": "completed",
  "progress": 100,
  "message": "Processing complete",
  "result": {
    "total_defects": 0,
    "total_assigned": 0,
    "total_unassigned": 0,
    "categories_processed": 1,
    "category_results": {
      "unscheduled": {
        "total": 0,
        "assigned": 0,
        "unassigned": 0
      }
    },
    "reports": {
      "excel": "/reports/customer_defects/customer_defects_all_20260108.xlsx",
      "json": "/reports/customer_defects/customer_defects_all_20260108.json"
    }
  }
}
```

**Example Response (Task failed)**:
```json
{
  "success": true,
  "status": "failed",
  "progress": 25,
  "message": "Error during processing",
  "error": "Failed to connect to Jira API: Connection timeout"
}
```

---

#### 3. Get Job History

Retrieve a list of processing jobs with pagination.

**Endpoint**: `GET /api/jira/customer-defects/jobs`

**Query Parameters**:
- `limit` (optional): Maximum results, default 10, max 100
- `offset` (optional): Pagination offset, default 0
- `status` (optional): Filter by job status

**Response** (200 OK):
```json
{
  "success": true,
  "total": 50,
  "limit": 10,
  "offset": 0,
  "jobs": [
    {
      "job_id": "550e8400-e29b-41d4-a716-446655440000",
      "job_type": "scheduled",
      "status": "completed",
      "started_at": "2025-11-07T10:00:00Z",
      "completed_at": "2025-11-07T10:05:30Z",
      "execution_time": 330.5,
      "total_defects_found": 40,
      "categories_processed": ["unscheduled", "urgent_research"]
    }
  ]
}
```

**cURL Example**:
```bash
curl -X GET "http://localhost:8000/api/jira/customer-defects/jobs?limit=20&status=completed"
```

**Example Response (0 jobs found)**:
```json
{
  "success": true,
  "total": 0,
  "jobs": []
}
```

**Example Response (1 job found)**:
```json
{
  "success": true,
  "total": 1,
  "jobs": [
    {
      "job_id": "550e8400-e29b-41d4-a716-446655440000",
      "category": "unscheduled",
      "status": "completed",
      "total_defects": 25,
      "processed_defects": 25,
      "error_message": null,
      "created_at": "2025-11-07T10:00:00Z",
      "updated_at": "2025-11-07T10:05:30Z"
    }
  ]
}
```

---

### Defect Management

#### 4. Get Defect Details

Retrieve detailed information for defects with filtering and pagination.

**Endpoint**: `GET /api/jira/customer-defects/details`

**Query Parameters**:
- `category` (optional): Filter by category
- `owner_id` (optional): Filter by owner ID
- `limit` (optional): Maximum results, default 100, max 500
- `offset` (optional): Pagination offset, default 0
- `include_comments` (optional): Include comments, default false

**Response** (200 OK):
```json
{
  "success": true,
  "total": 25,
  "limit": 100,
  "offset": 0,
  "category": "unscheduled",
  "defects": [
    {
      "issue_key": "PROJ-123",
      "category": "unscheduled",
      "summary": "Dashboard panel loading issue",
      "status": "In Progress",
      "project_key": "PROJ",
      "release_version": "Unscheduled",
      "owner": {
        "id": 1,
        "name": "Shuai",
        "email": "sxiong@strategy.com"
      },
      "assignment_confidence": 0.95,
      "assignment_reason": "Defect relates to dashboard panels",
      "first_identified": "2025-11-01T10:00:00Z",
      "last_checked": "2025-11-07T10:00:00Z",
      "days_in_category": 6,
      "processing_status": "identified"
    }
  ]
}
```

**cURL Example**:
```bash
curl -X GET "http://localhost:8000/api/jira/customer-defects/details/?category=unscheduled&limit=50"
```

**Example Response (0 defects found)**:
```json
{"success": true, "total": 0, "job_id": "ea9c0cf6", "defects": []}
```

**Example Response (1 defect found)**:
```json
{
  "success": true,
  "total": 1,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "defects": [
    {
      "key": "BCDA-6788",
      "defect_id": 1,
      "summary": "Dashboard panel not loading correctly",
      "description": "The dashboard panel fails to load when...",
      "category": "unscheduled",
      "status": "Open",
      "priority": "High",
      "assignee": "John Doe",
      "reporter": "Jane Smith",
      "proposed_owner": "Shuai, Xiong",
      "new_proposed_owner": null,
      "reason": "Defect relates to dashboard panels area",
      "confidence": 0.95,
      "created": "2025-11-01T10:00:00Z",
      "updated": "2025-11-07T10:00:00Z",
      "issuetype": "Bug",
      "project": "BCDA",
      "labels": ["customer-defect", "dashboard"],
      "components": ["Dashboard"],
      "fix_versions": [],
      "resolution": null,
      "url": "https://jira.example.com/browse/BCDA-6788",
      "affected_customers": "Customer A, Customer B"
    }
  ]
}
```

---

#### 4a. Get Single Defect Detail

Retrieve detailed information for a specific defect by key.

**Endpoint**: `GET /api/jira/customer-defects/defect`

**Query Parameters**:
- `key` (required): Jira issue key (e.g., `BCDA-6788`)
- `job_id` (optional): Job ID to retrieve defect from (defaults to latest completed job)

**Response** (200 OK):
```json
{
  "success": true,
  "defect": {
    "key": "BCDA-6788",
    "defect_id": 1,
    "summary": "Dashboard panel not loading correctly",
    "description": "The dashboard panel fails to load when...",
    "category": "unscheduled",
    "status": "Open",
    "priority": "High",
    "assignee": "John Doe",
    "reporter": "Jane Smith",
    "proposed_owner": "Shuai, Xiong",
    "new_proposed_owner": null,
    "reason": "Defect relates to dashboard panels area",
    "confidence": 0.95,
    "created": "2025-11-01T10:00:00Z",
    "updated": "2025-11-07T10:00:00Z",
    "issuetype": "Bug",
    "project": "BCDA",
    "labels": ["customer-defect", "dashboard"],
    "components": ["Dashboard"],
    "fix_versions": [],
    "comments": [
      {
        "author": "John Doe",
        "body": "Investigating this issue...",
        "created": "2025-11-02T14:30:00Z"
      }
    ],
    "resolution": null,
    "url": "https://jira.example.com/browse/BCDA-6788"
  }
}
```

**cURL Example**:
```bash
# Get defect from latest completed job
curl -X GET "http://localhost:8000/api/jira/customer-defects/defect?key=BCDA-6788"

# Get defect from specific job
curl -X GET "http://localhost:8000/api/jira/customer-defects/defect?key=BCDA-6788&job_id=550e8400-e29b-41d4-a716-446655440000"
```

**Example Response (Missing key parameter)**:
```json
{
  "success": false,
  "error": "Missing required parameter: key"
}
```

**Example Response (No completed job found)**:
```json
{
  "success": false,
  "error": "No completed job found"
}
```

**Example Response (Defect not found)**:
```json
{
  "success": false,
  "error": "Defect not found: BCDA-9999"
}
```

---

#### 5. Update Defect Owner

Update the proposed owner for a specific defect.

**Endpoint**: `POST /api/jira/customer-defects/update-owner`

**Request Body**:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "key": "PROJ-123",
  "new_proposed_owner": "John Doe"
}
```

**Parameters**:
- `key` (required): Jira issue key
- `new_proposed_owner` (required): New owner name to assign
- `job_id` (optional): Job ID (uses latest completed job if omitted)

**Response** (200 OK):
```json
{
  "success": true,
  "key": "PROJ-123",
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "old_proposed_owner": "Jane Smith",
  "new_proposed_owner": "John Doe",
  "updated_at": "2025-11-10T10:30:00Z"
}
```

**Error Responses**:
- 400: Missing required parameter (`key` or `new_proposed_owner`)
- 404: No completed job found or defect not found

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/customer-defects/update-owner \
  -H "Content-Type: application/json" \
  -d '{
    "key": "PROJ-123",
    "new_proposed_owner": "John Doe"
  }'
```

**Example Response (Missing key parameter)**:
```json
{
  "success": false,
  "error": "Missing required parameter: key"
}
```

**Example Response (Missing new_proposed_owner)**:
```json
{
  "success": false,
  "error": "Missing required parameter: new_proposed_owner"
}
```

**Example Response (Defect not found)**:
```json
{
  "success": false,
  "error": "Defect not found: PROJ-999"
}
```

---

#### 6. Batch Reassign Owners

Reassign owners for multiple defects using LLM or manual assignment.

**Endpoint**: `POST /api/jira/customer-defects/defects/batch-reassign`

**Request Body**:
```json
{
  "issue_keys": ["PROJ-1", "PROJ-2", "PROJ-3"],
  "use_llm": true,
  "owner_name": null
}
```

**Parameters**:
- `issue_keys` (required): Array of Jira issue keys
- `use_llm` (optional): Use LLM for intelligent assignment, default true
- `owner_name` (optional): Manually assign to specific owner by name (overrides use_llm)

**Response** (200 OK):
```json
{
  "success": true,
  "total": 3,
  "succeeded": 2,
  "failed": 1,
  "details": [
    {
      "issue_key": "PROJ-1",
      "status": "success",
      "owner": {"name": "Shuai"},
      "confidence": 0.95
    },
    {
      "issue_key": "PROJ-2",
      "status": "success",
      "owner": {"name": "Yaoli"},
      "confidence": 0.88
    },
    {
      "issue_key": "PROJ-3",
      "status": "failed",
      "error": "Issue not found"
    }
  ]
}
```

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/customer-defects/defects/batch-reassign \
  -H "Content-Type: application/json" \
  -d '{
    "issue_keys": ["PROJ-1", "PROJ-2"],
    "use_llm": true
  }'
```

**Example Response (0 issues - empty input)**:
```json
{
  "success": false,
  "error": "At least one issue key is required"
}
```

**Example Response (1 issue succeeded)**:
```json
{
  "success": true,
  "total": 1,
  "succeeded": 1,
  "failed": 0,
  "details": [
    {
      "issue_key": "PROJ-1",
      "status": "success",
      "owner": {"name": "Shuai, Xiong"},
      "confidence": 0.95
    }
  ]
}
```

---

### Jira Defect Details

This endpoint retrieves defect details directly from Jira API (not from the processed defect database).

**Base URL**: `/api/jira/defect-details`

#### 6a. Get Jira Defect Details (Batch)

Retrieve detailed information for multiple defects directly from Jira.

**Endpoint**: `GET /api/jira/defect-details`

**Query Parameters**:
- `issue_keys` (required): Comma-separated list of Jira issue keys

**Response** (200 OK):
```json
{
  "success": true,
  "total": 2,
  "defects": [
    {
      "issue_key": "BCDA-6788",
      "summary": "Dashboard panel not loading correctly",
      "priority": "High",
      "status": "Ready for Test",
      "assignee": "Shuang Wang",
      "project": "BCDA",
      "description": "The dashboard panel fails to load when accessing via mobile browser...",
      "url": "https://jira.example.com/browse/BCDA-6788"
    },
    {
      "issue_key": "BCED-1018",
      "summary": "Export functionality times out",
      "priority": "Medium",
      "status": "In Progress",
      "assignee": "John Doe",
      "project": "BCED",
      "description": "When exporting large datasets...",
      "url": "https://jira.example.com/browse/BCED-1018"
    }
  ]
}
```

**cURL Example**:
```bash
# Single issue
curl -X GET "http://localhost:8000/api/jira/defect-details?issue_keys=BCDA-6788"

# Multiple issues
curl -X GET "http://localhost:8000/api/jira/defect-details?issue_keys=BCDA-6788,BCED-1018,BCVE-2345"
```

**Example Response (Missing parameter)**:
```json
{
  "error": "issue_keys parameter is required"
}
```

**Example Response (Empty issue_keys)**:
```json
{
  "error": "At least one issue key is required"
}
```

**Example Response (0 defects found - all requests failed)**:
```json
{
  "success": true,
  "total": 0,
  "defects": []
}
```

**Example Response (1 defect found)**:
```json
{
  "success": true,
  "total": 1,
  "defects": [
    {
      "issue_key": "BCDA-6788",
      "summary": "Dashboard panel not loading correctly",
      "priority": "High",
      "status": "Ready for Test",
      "assignee": "Shuang Wang",
      "project": "BCDA",
      "description": "The dashboard panel fails to load when accessing via mobile browser. Steps to reproduce: 1. Open dashboard on mobile, 2. Select panel, 3. Panel shows loading spinner indefinitely.",
      "url": "https://jira.example.com/browse/BCDA-6788"
    }
  ]
}
```

**Note**: This endpoint uses `JiraService.batch_get_data_async()` to efficiently retrieve multiple issues in parallel. Caching is handled internally by JiraService. If an individual issue fails to fetch (e.g., not found, permission denied), it will be skipped and not included in the response.

---

### Team Owner Management

> **Note**: As of January 2026, team owner management has been refactored to use YAML-based configuration (`config/team_owner.yaml`) via the `TeamOwnerService`. This change provides:
> - **Single source of truth** for team owner configuration
> - **Out of Office handling** - Owners with `status: "Out of Office"` are automatically excluded from defect assignment
> - **Manager fallback** - Owners with `manager: true` serve as fallback for OOO assignments
> 
> CRUD operations (Create, Update, Delete) have been removed. To modify team owners, edit the `config/team_owner.yaml` file directly and use the reload endpoint.

#### 7. List Team Owners

Get a list of all team owners from YAML configuration with optional filtering.

**Endpoint**: `GET /api/jira/customer-defects/owners`

**Query Parameters**:
- `active_only` (optional): Filter available owners only (excludes "Out of Office" status), default true
- `search` (optional): Search by name or email

**Response** (200 OK):
```json
{
  "success": true,
  "total": 7,
  "source": "yaml",
  "owners": [
    {
      "name": "Shuai, Xiong",
      "email": "sxiong@strategy.com",
      "team_po": "Qiong/Irene/Season",
      "features": ["Dashboard panels", "Embedding", "Grid", "REST API"],
      "status": "active",
      "is_manager": false
    },
    {
      "name": "Lingping, Zhu",
      "email": "lizhu@strategy.com",
      "team_po": "iOS Team",
      "features": ["iOS App", "Mobile Features"],
      "status": "active",
      "is_manager": true
    }
  ]
}
```

**Response Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Team owner's display name |
| `email` | string | Team owner's email address |
| `team_po` | string | Team or PO name |
| `features` | array | List of feature areas the owner is responsible for |
| `status` | string | Availability status: `"active"` or `"out_of_office"` |
| `is_manager` | boolean | Whether this owner is the designated team manager (fallback for OOO) |

**cURL Example**:
```bash
# Get all available owners (excludes Out of Office)
curl -X GET "http://localhost:8000/api/jira/customer-defects/owners?active_only=true"

# Get all owners including Out of Office
curl -X GET "http://localhost:8000/api/jira/customer-defects/owners?active_only=false"

# Search by name or email
curl -X GET "http://localhost:8000/api/jira/customer-defects/owners?search=shuai"
```

**Example Response (0 owners found - search with no match)**:
```json
{
  "success": true,
  "total": 0,
  "source": "yaml",
  "owners": []
}
```

**Example Response (1 owner found)**:
```json
{
  "success": true,
  "total": 1,
  "source": "yaml",
  "owners": [
    {
      "name": "Shuai, Xiong",
      "email": "sxiong@strategy.com",
      "team_po": "Qiong/Irene/Season",
      "features": ["Dashboard panels", "Embedding", "Grid", "REST API"],
      "status": "active",
      "is_manager": false
    }
  ]
}
```

---

#### 8. Get Team Owner by Name

Retrieve details of a specific team owner by name.

**Endpoint**: `GET /api/jira/customer-defects/owners/{owner_name}`

**URL Parameters**:
- `owner_name` (required): Owner's name (URL encoded if contains special characters)

**Response** (200 OK):
```json
{
  "success": true,
  "owner": {
    "name": "Shuai, Xiong",
    "email": "sxiong@strategy.com",
    "team_po": "Qiong/Irene/Season",
    "features": ["Dashboard panels", "Embedding", "Grid", "REST API"],
    "status": "active",
    "is_manager": false
  }
}
```

**Error Response** (404 Not Found):
```json
{
  "success": false,
  "error": "Team owner 'Unknown Name' not found"
}
```

**cURL Example**:
```bash
curl -X GET "http://localhost:8000/api/jira/customer-defects/owners/Shuai%2C%20Xiong"
```

---

#### 9. Get Team Manager

Retrieve the designated team manager (fallback for Out of Office assignments).

**Endpoint**: `GET /api/jira/customer-defects/owners/manager`

**Response** (200 OK):
```json
{
  "success": true,
  "manager": {
    "name": "Lingping, Zhu",
    "email": "lizhu@strategy.com",
    "team_po": "iOS Team",
    "features": ["iOS App", "Mobile Features"],
    "status": "active",
    "is_manager": true
  }
}
```

**Error Response** (404 Not Found):
```json
{
  "success": false,
  "error": "No team manager configured. Add 'manager: true' to a team owner in team_owner.yaml"
}
```

**cURL Example**:
```bash
curl -X GET http://localhost:8000/api/jira/customer-defects/owners/manager
```

---

#### 10. Reload Team Owners Configuration

Reload team owner configuration from YAML file. Use this after editing `config/team_owner.yaml`.

**Endpoint**: `POST /api/jira/customer-defects/owners/reload`

**Request Body**: None required

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Team owner configuration reloaded successfully",
  "total_owners": 7,
  "available_owners": 6,
  "out_of_office_owners": 1,
  "manager": "Lingping, Zhu"
}
```

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/customer-defects/owners/reload
```

---

#### Deprecated Endpoints (Removed)

The following endpoints have been removed as team owners are now managed via YAML configuration:

| Removed Endpoint | Previous Function | Alternative |
|-----------------|-------------------|-------------|
| `POST /api/jira/customer-defects/owners` | Create team owner | Edit `config/team_owner.yaml` and call reload endpoint |
| `PUT /api/jira/customer-defects/owners/{id}` | Update team owner | Edit `config/team_owner.yaml` and call reload endpoint |
| `DELETE /api/jira/customer-defects/owners/{id}` | Delete team owner | Edit `config/team_owner.yaml` and call reload endpoint |

#### YAML Configuration Format

Team owners are configured in `config/team_owner.yaml`:

```yaml
# Standard team owner (available for assignment)
- name: "Shuai, Xiong"
  email: "sxiong@strategy.com"
  features:
    - Dashboard panels
    - Embedding
    - Grid
    - REST API

# Team manager (fallback for Out of Office assignments)
- name: "Lingping, Zhu"
  email: "lizhu@strategy.com"
  manager: true  # Designated as team manager
  features:
    - iOS App
    - Mobile Features

# Out of Office owner (excluded from assignments)
- name: "Shuang, Wang"
  email: "shuanwang@strategy.com"
  status: "Out of Office"  # Will be excluded from assignment
  features:
    - Library Home Page
    - BIWeb
```

**Configuration Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Team owner's display name |
| `email` | string | Yes | Team owner's email address |
| `features` | list | Yes | List of feature areas the owner is responsible for |
| `manager` | boolean | No | If `true`, this owner is the fallback for OOO assignments (default: `false`) |
| `status` | string | No | If `"Out of Office"`, owner is excluded from assignments (default: available) |



---

### Teams Notifications

Send customer defect notifications to Microsoft Teams channels via Power Automate webhooks.

**Configuration**: `config/teams_service.yaml` → `teams.customer_defect_notification`

#### 12. Send Teams Notification

Send a notification to Teams for defects in a specific category.

**Endpoint**: `POST /api/jira/customer-defects/notify-teams/`

**Request Body**:
```json
{
    "category": "unscheduled",
    "webhook_url": "https://optional.custom.webhook",
    "limit": 50,
    "incremental": true
}
```

**Parameters**:
- `category` (required): Category to notify about
  - Valid values: `unscheduled`, `urgent_research`, `future_release`, `requires_rca`
- `webhook_url` (optional): Override the configured webhook URL
- `limit` (optional): Maximum number of defects to include
- `incremental` (optional): If `true`, exclude defects already fetched today (default: `true`)
  - Truthy values: `true`, `True`, `1`, `yes`
  - Falsy values: `false`, `False`, `0`, `no`

**Response (200 OK)**:
```json
{
    "success": true,
    "cards_sent": 1,
    "defects_notified": 5,
    "message": "Sent 1/1 cards",
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "category": "unscheduled"
}
```

**Response with Incremental Mode (200 OK)**:
```json
{
    "success": true,
    "cards_sent": 1,
    "defects_notified": 5,
    "message": "Sent 1/1 cards",
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "category": "unscheduled",
    "incremental_info": {
        "original_count": 10,
        "filtered_count": 5,
        "excluded_count": 5,
        "fetch_date": "2026-01-10"
    }
}
```

**Incremental Info Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `original_count` | integer | Total defects before filtering |
| `filtered_count` | integer | Number of defects remaining after filtering |
| `excluded_count` | integer | Number of defects excluded (already fetched today) |
| `fetch_date` | string | The date (ISO format) used for filtering (in configured timezone) |

**Error Responses**:

| Status | Error |
|--------|-------|
| 400 | Invalid category parameter |
| 400 | Invalid incremental parameter |
| 404 | No completed job found |
| 500 | Teams notification failed |

**cURL Examples**:

```bash
# Basic notification for unscheduled defects (incremental by default)
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{"category": "unscheduled"}'

# With incremental mode explicitly enabled (only notify new defects)
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{
    "category": "unscheduled",
    "incremental": true
  }'

# Incremental with limit
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{
    "category": "urgent_research",
    "incremental": true,
    "limit": 10
  }'

# Disable incremental mode (notify all defects)
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{
    "category": "unscheduled",
    "incremental": false
  }'

# With custom webhook URL
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{
    "category": "urgent_research",
    "webhook_url": "https://custom.power-automate.webhook"
  }'

# With limit
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{
    "category": "requires_rca",
    "limit": 20
  }'
```

**Example Response (No completed job)**:
```json
{
    "success": false,
    "error": "No completed job found"
}
```

**Example Response (Invalid category)**:
```json
{
    "success": false,
    "error": "Invalid category: invalid_cat. Valid options: ['unscheduled', 'urgent_research', 'future_release', 'requires_rca']"
}
```

**Example Response (Invalid incremental)**:
```json
{
    "success": false,
    "error": "Invalid incremental parameter: maybe. Use 'true' or 'false'."
}
```

**Example Response (Notifications disabled)**:
```json
{
    "success": true,
    "cards_sent": 0,
    "defects_notified": 0,
    "message": "Notifications disabled in configuration",
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "category": "unscheduled"
}
```

**Features**:
- **Tabular Adaptive Card**: Displays defects in a table with Issue, Summary, Priority, Owner columns
- **Clickable Jira Links**: Issue keys link directly to Jira (URL from `JiraBaseService.get_jira_server_info()`)
- **Owner @Mention**: Optional tagging of proposed owners via TeamOwnerService email lookup
- **Batch Splitting**: Large defect lists are split into multiple cards (configurable via `max_defects_per_card`)
- **Category Filtering**: Only notifies for configured categories (default: `unscheduled` only)
- **Incremental Fetch**: Optional filtering to exclude defects already fetched today (default: enabled)

**Documentation**: See `qm_app/services/teams_service/docs/TEAMS_NOTIFICATION_README.md`

---

### RCA (Root Cause Analysis) Endpoints

**Base URL**: `/api/jira/rca/`

These endpoints handle RCA generation and Jira updates for defects requiring root cause analysis.

#### 14. Generate Single RCA

Generate RCA content for a single Jira issue.

**Endpoint**: `POST /api/jira/rca/generate/`

**Request Body**:
```json
{
  "issue_key": "BCVE-1234"
}
```

**Parameters**:
- `issue_key` (required): Jira issue key

**Response** (200 OK):
```json
{
  "success": true,
  "issue_key": "BCVE-1234",
  "rca_content": "RCA: This defect was caused by...",
  "pr_urls": ["https://github.com/..."],
  "processing_time_seconds": 15.5
}
```

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/rca/generate/ \
  -H "Content-Type: application/json" \
  -d '{"issue_key": "BCVE-1234"}'
```

---

#### 15. Generate Batch RCA

Start batch RCA generation for multiple issues.

**Endpoint**: `POST /api/jira/rca/generate-batch/`

**Request Body**:
```json
{
  "issue_keys": ["BCVE-1234", "BCVE-5678", "BCDA-9012"]
}
```

**Parameters**:
- `issue_keys` (required): Array of Jira issue keys (max 100)

**Response** (202 Accepted):
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "Batch RCA generation started",
  "total_issues": 3
}
```

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/rca/generate-batch/ \
  -H "Content-Type: application/json" \
  -d '{"issue_keys": ["BCVE-1234", "BCVE-5678"]}'
```

**Example Response (Empty issue_keys)**:
```json
{
  "success": false,
  "error": "At least one issue key is required"
}
```

**Example Response (1 issue)**:
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "Batch RCA generation started",
  "total_issues": 1
}
```

---

#### 16. Get Batch RCA Status

Check the status of a batch RCA generation task.

**Endpoint**: `GET /api/jira/rca/batch-status/{task_id}/`

**URL Parameters**:
- `task_id` (required): Task ID from batch generation

**Response** (200 OK):
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "progress": 3,
  "total": 3,
  "results": {
    "BCVE-1234": {
      "success": true,
      "rca_content": "RCA: ...",
      "pr_urls": []
    },
    "BCVE-5678": {
      "success": true,
      "rca_content": "RCA: ...",
      "pr_urls": ["https://github.com/..."]
    }
  }
}
```

**Status Values**:
- `pending` - Task queued
- `running` - Processing in progress
- `completed` - All issues processed
- `failed` - Task failed

**cURL Example**:
```bash
curl -X GET http://localhost:8000/api/jira/rca/batch-status/550e8400-e29b-41d4-a716-446655440000/
```

---

#### 17. Update Jira Issues with RCA

Save generated RCA content to Jira issues.

**Endpoint**: `POST /api/jira/rca/update/`

**Request Body**:
```json
{
  "updates": [
    {
      "issue_key": "BCVE-1234",
      "rca_content": "RCA: This defect was caused by a missing validation check..."
    },
    {
      "issue_key": "BCVE-5678",
      "rca_content": "RCA: The issue occurred due to incorrect state handling..."
    }
  ]
}
```

**Parameters**:
- `updates` (required): Array of update objects (max 100)
  - `issue_key` (required): Jira issue key
  - `rca_content` (required): RCA content to save to the issue

**Response** (200 OK):
```json
{
  "success": true,
  "updated_count": 2,
  "failed_count": 0,
  "results": [
    {
      "issue_key": "BCVE-1234",
      "success": true,
      "message": "RCA updated successfully"
    },
    {
      "issue_key": "BCVE-5678",
      "success": true,
      "message": "RCA updated successfully"
    }
  ]
}
```

**Error Response** (400 Bad Request):
```json
{
  "success": false,
  "error": "Validation error",
  "details": {
    "updates": {
      "0": {
        "rca_content": ["This field is required."]
      }
    }
  }
}
```

**cURL Example**:
```bash
curl -X POST http://localhost:8000/api/jira/rca/update/ \
  -H "Content-Type: application/json" \
  -d '{
    "updates": [
      {
        "issue_key": "BCVE-1234",
        "rca_content": "RCA: This defect was caused by..."
      }
    ]
  }'
```

---

### Statistics

#### 18. Get Statistics

Retrieve current defect statistics for dashboard display.

**Endpoint**: `GET /api/jira/customer-defects/statistics`

**Response** (200 OK):
```json
{
  "success": true,
  "statistics": {
    "by_category": {
      "unscheduled": 25,
      "urgent_research": 15,
      "future_release": 30,
      "requires_rca": 10
    },
    "by_status": {
      "identified": 50,
      "in_progress": 20,
      "resolved": 10
    },
    "by_owner": {
      "Shuai": 15,
      "Yaoli": 12,
      "Snow": 10,
      "unassigned": 43
    },
    "total_defects": 80,
    "last_updated": "2025-11-07T10:00:00Z"
  }
}
```

**cURL Example**:
```bash
curl -X GET http://localhost:8000/api/jira/customer-defects/statistics
```

**Example Response (No data available)**:
```json
{
  "success": true,
  "statistics": {
    "by_category": {
      "unscheduled": 0,
      "urgent_research": 0,
      "future_release": 0,
      "requires_rca": 0
    },
    "by_status": {},
    "by_owner": {},
    "total_defects": 0,
    "last_updated": null
  }
}
```

---

## Usage Examples

### Example 1: Complete Processing Workflow

```bash
# 1. Trigger processing for specific categories
JOB_RESPONSE=$(curl -X POST http://localhost:8000/api/jira/customer-defects/process \
  -H "Content-Type: application/json" \
  -d '{"categories": ["unscheduled", "urgent_research"]}')

# Extract job_id from response
JOB_ID=$(echo $JOB_RESPONSE | jq -r '.job_id')

# 2. Check job status
curl -X GET http://localhost:8000/api/jira/customer-defects/jobs/$JOB_ID

# 3. Get defect details once completed
curl -X GET "http://localhost:8000/api/jira/customer-defects/details?category=unscheduled&limit=100"

# 4. Generate Excel report
REPORT_RESPONSE=$(curl -X POST http://localhost:8000/api/jira/customer-defects/reports \
  -H "Content-Type: application/json" \
  -d "{\"job_id\": \"$JOB_ID\", \"format\": \"excel\"}")

# Extract report_id
REPORT_ID=$(echo $REPORT_RESPONSE | jq -r '.report_id')

# 5. Download report
curl -X GET http://localhost:8000/api/jira/customer-defects/reports/$REPORT_ID/download \
  -o defect_report.xlsx
```

### Example 2: Team Owner Management

```bash
# 1. List all active owners
curl -X GET "http://localhost:8000/api/jira/customer-defects/owners?active_only=true"

# 2. Create new owner
curl -X POST http://localhost:8000/api/jira/customer-defects/owners \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Alice",
    "email": "alice@strategy.com",
    "team_po": "Team B",
    "features": ["Analytics", "Reports"]
  }'

# 3. Update owner features
curl -X PUT http://localhost:8000/api/jira/customer-defects/owners/8 \
  -H "Content-Type: application/json" \
  -d '{
    "features": ["Analytics", "Reports", "Dashboard"]
  }'

# 4. Search for owner
curl -X GET "http://localhost:8000/api/jira/customer-defects/owners?search=alice"
```

### Example 3: Batch Operations

```bash
# 1. Get unassigned defects
DEFECTS=$(curl -X GET "http://localhost:8000/api/jira/customer-defects/details?limit=100")

# 2. Extract issue keys (using jq)
ISSUE_KEYS=$(echo $DEFECTS | jq -r '.defects[].issue_key' | jq -R -s -c 'split("\n")[:-1]')

# 3. Batch reassign using LLM
curl -X POST http://localhost:8000/api/jira/customer-defects/defects/batch-reassign \
  -H "Content-Type: application/json" \
  -d "{\"issue_keys\": $ISSUE_KEYS, \"use_llm\": true}"
```

### Example 4: Python Integration

```python
import requests
import json

BASE_URL = "http://localhost:8000/api/jira/customer-defects"

# Trigger processing
response = requests.post(
    f"{BASE_URL}/process",
    json={
        "categories": ["unscheduled"],
        "force_refresh": False
    }
)
job_data = response.json()
job_id = job_data['job_id']

# Poll for completion
import time
while True:
    status_response = requests.get(f"{BASE_URL}/jobs/{job_id}")
    status_data = status_response.json()
    
    if status_data['status'] in ['completed', 'failed']:
        break
    
    print(f"Job status: {status_data['status']}")
    time.sleep(5)

# Get results
if status_data['status'] == 'completed':
    defects_response = requests.get(
        f"{BASE_URL}/details",
        params={'category': 'unscheduled', 'limit': 100}
    )
    defects = defects_response.json()['defects']
    
    print(f"Found {len(defects)} defects")
    for defect in defects:
        print(f"  {defect['issue_key']}: {defect['summary']}")
```

### Example 5: JavaScript/Fetch Integration

```javascript
// Trigger processing and handle response
async function processDefects() {
  const baseUrl = 'http://localhost:8000/api/jira/customer-defects';
  
  // Start processing
  const processResponse = await fetch(`${baseUrl}/process`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      categories: ['unscheduled', 'urgent_research'],
      force_refresh: false
    })
  });
  
  const { job_id } = await processResponse.json();
  
  // Poll for completion
  let status = 'running';
  while (status === 'running') {
    await new Promise(resolve => setTimeout(resolve, 5000));
    
    const statusResponse = await fetch(`${baseUrl}/jobs/${job_id}`);
    const statusData = await statusResponse.json();
    status = statusData.status;
    
    console.log(`Job status: ${status}`);
  }
  
  // Get statistics
  const statsResponse = await fetch(`${baseUrl}/statistics`);
  const stats = await statsResponse.json();
  
  console.log('Statistics:', stats.statistics);
  
  return stats;
}

// Create team owner
async function createOwner(ownerData) {
  const baseUrl = 'http://localhost:8000/api/jira/customer-defects';
  
  const response = await fetch(`${baseUrl}/owners`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(ownerData)
  });
  
  return await response.json();
}
```

---

## Integration Guide

### Adding to Django URLs

Add the following to your `qm_app/urls.py`:

```python
from django.urls import path
from qm_app.views.jira_views import customer_defect_views

urlpatterns = [
    # ... existing patterns ...
    
    # Customer Defect Processing APIs
    path('api/jira/customer-defects/process', 
         customer_defect_views.trigger_defect_processing, 
         name='trigger_defect_processing'),
    
    path('api/jira/customer-defects/jobs/<str:job_id>', 
         customer_defect_views.get_processing_status, 
         name='get_processing_status'),
    
    path('api/jira/customer-defects/jobs', 
         customer_defect_views.get_job_history, 
         name='get_job_history'),
    
    path('api/jira/customer-defects/details', 
         customer_defect_views.get_defect_details, 
         name='get_defect_details'),
    
    path('api/jira/customer-defects/defects/batch-reassign', 
         customer_defect_views.batch_reassign_owners, 
         name='batch_reassign_owners'),


    path('api/jira/customer-defects/owners', 
         customer_defect_views.list_team_owners, 
         name='list_team_owners'),
    
    path('api/jira/customer-defects/owners', 
         customer_defect_views.create_team_owner, 
         name='create_team_owner'),
    
    path('api/jira/customer-defects/owners/<int:owner_id>', 
         customer_defect_views.manage_team_owner, 
         name='manage_team_owner'),
    
    path('api/jira/customer-defects/statistics', 
         customer_defect_views.get_statistics, 
         name='get_statistics'),
]
```

### Testing the APIs

Use the provided cURL examples or tools like:
- **Postman**: Import the API endpoints for interactive testing
- **HTTPie**: Alternative to cURL with better formatting
- **Insomnia**: REST client with good UX

```bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst && source .venv/bin/activate && DEBUG=0 python manage.py test qm_app.views.jira_views.tests.test_teams_notification_api --settings=quality_management.test_settings --verbosity=2 2>&1 | tail -30
```

### Frontend Integration

The APIs are designed to support:
- AJAX calls from Django templates
- React/Vue.js SPA integration
- Mobile app backends

---

## Best Practices

1. **Pagination**: Always use pagination for large datasets
2. **Error Handling**: Check `success` field in responses
3. **Polling**: When polling job status, use exponential backoff
4. **Caching**: Use `force_refresh=false` unless necessary
5. **Batch Operations**: Use batch endpoints for multiple operations
6. **Validation**: Validate input on client side before API calls

---

## Future Enhancements

Planned features for future releases:

- [X] WebSocket support for real-time job updates
- [X] Webhook notifications for job completion
- [X] Advanced filtering and search capabilities
- [ ] Export to additional formats (PDF, XML)
- [ ] Scheduled processing configuration API
- [ ] Analytics and trend analysis endpoints
- [ ] API rate limiting and throttling
- [ ] API versioning support

---

## Support

For issues, questions, or feature requests:

- **Developer**: Snow (xuyin@strategy.com)
- **Documentation**: See `CUSTOMER_DEFECT_AUTOMATION_DESIGN.md`
- **Logs**: Check `logs/jira_service.log` for API operation logs

---

## Changelog

### Version 1.2 (January 9, 2026)
- **NEW**: Teams Notification endpoint (`POST /api/jira/customer-defects/notify-teams/`)
  - Send customer defect notifications to Microsoft Teams channels
  - Tabular Adaptive Card layout with Issue, Summary, Priority, Owner columns
  - Clickable Jira issue links (dynamically generated from Jira API)
  - Optional @mention for proposed owners via TeamOwnerService email lookup
  - Batch splitting for large defect lists (configurable per-card limit)
  - Configuration-driven enable/disable and owner tagging
- **NEW**: CustomerDefectNotificationService for programmatic Teams notifications
- **NEW**: TeamsDefectItem and TeamsDefectNotification data models
- **Configuration**: New `teams.customer_defect_notification` section in `config/teams_service.yaml`
- **Tests**: 59 TDD tests for notification feature (models, config, service)
- See: `qm_app/services/jira_service/customer_defect_service/docs/TEAMS_NOTIFICATION_README.md`

### Version 1.1 (January 8, 2026)
- Added Jira Defect Details endpoint (`/api/jira/defect-details`)
- Added List Reports endpoint (`/api/jira/customer-defects/reports`)
- Enhanced documentation with example responses for 0 items and 1 item scenarios
- Added cURL examples for all endpoints
- Added error response examples

### Version 1.0 (November 7, 2025)
- Initial API implementation
- Core endpoints for processing, owners, and reports
- Comprehensive documentation
- Mock responses for testing

---

*Last Updated: January 9, 2026*

