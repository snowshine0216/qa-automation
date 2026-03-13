# Get Defect Details API - Incremental Fetch Enhancement

## Overview

The `GET /api/jira/customer-defects/details/` endpoint now supports an **incremental fetch** mode. When enabled via the `incremental=true` parameter, the API will filter out defects that have already been fetched earlier on the same day, returning only newly identified defects.

This is useful for scenarios where you want to avoid processing the same defects multiple times within a single day.

## API Endpoint

```
GET /api/jira/customer-defects/details/
```

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `status` | string | `"completed"` | Job status to filter |
| `category` | string | (none) | Category filter (e.g., "unscheduled", "urgent_research") |
| `limit` | integer | (none) | Maximum number of results to return |
| `owner_id` | string | (none) | Filter by proposed owner name |
| `incremental` | boolean | `false` | **NEW**: If true, exclude defects already fetched today |

### Incremental Parameter Values

The `incremental` parameter accepts the following values:
- **Truthy**: `true`, `True`, `1`, `yes`
- **Falsy**: `false`, `False`, `0`, `no`
- **Invalid values**: Returns 400 error

## Response Format

### Standard Response (incremental=false or not specified)

```json
{
    "success": true,
    "total": 23,
    "job_id": "abc123-uuid",
    "defects": [
        {
            "key": "PROJ-123",
            "summary": "Issue summary",
            "category": "unscheduled",
            "status": "Open",
            "proposed_owner": "John",
            ...
        }
    ]
}
```

### Incremental Response (incremental=true)

```json
{
    "success": true,
    "total": 7,
    "job_id": "abc123-uuid",
    "incremental_info": {
        "original_count": 10,
        "filtered_count": 7,
        "excluded_count": 3,
        "fetch_date": "2026-01-10"
    },
    "defects": [
        {
            "key": "PROJ-008",
            ...
        }
    ]
}
```

### Incremental Info Fields

| Field | Type | Description |
|-------|------|-------------|
| `original_count` | integer | Total defects before filtering |
| `filtered_count` | integer | Number of defects remaining after filtering |
| `excluded_count` | integer | Number of defects excluded (already fetched today) |
| `fetch_date` | string | The date (ISO format) used for filtering (in configured timezone) |

## How It Works

### Timezone Handling

The "today" calculation uses the **Asia/Shanghai** timezone (configurable in `customer_defect_config.yaml`). This means:

| Shanghai Time | UTC Equivalent | In "Today" Range? |
|---------------|----------------|-------------------|
| Jan 10, 00:00 | Jan 9, 16:00 UTC | ✅ Start of range |
| Jan 10, 08:00 | Jan 10, 00:00 UTC | ✅ In range |
| Jan 10, 23:59 | Jan 10, 15:59 UTC | ✅ End of range |
| Jan 9, 23:59 | Jan 9, 15:59 UTC | ❌ Previous day |

### Filtering Logic

1. The API retrieves all defects from the latest completed job
2. If `incremental=true`:
   - Queries the database for defect keys with `fetch_timestamp` within today's UTC range
   - Filters out defects whose keys were already fetched today
   - Returns the filtered list with `incremental_info` metadata
3. Other filters (`owner_id`, `limit`) are applied after incremental filtering

## Usage Examples

### First Call of the Day (No Filtering)

```bash
# First call - all 10 defects returned
curl "http://localhost:8070/api/jira/customer-defects/details/?incremental=true"
```

Response:
```json
{
    "success": true,
    "total": 10,
    "job_id": "abc123",
    "incremental_info": {
        "original_count": 10,
        "filtered_count": 10,
        "excluded_count": 0,
        "fetch_date": "2026-01-10"
    },
    "defects": [...]
}
```

### Subsequent Call (With Filtering)

```bash
# Second call - only new defects returned
curl "http://localhost:8070/api/jira/customer-defects/details/?incremental=true"
```

Response:
```json
{
    "success": true,
    "total": 3,
    "job_id": "abc123",
    "incremental_info": {
        "original_count": 10,
        "filtered_count": 3,
        "excluded_count": 7,
        "fetch_date": "2026-01-10"
    },
    "defects": [...]
}
```

### Combined with Category Filter

```bash
curl "http://localhost:8000/api/jira/customer-defects/details/?category=unscheduled&incremental=true"
```

### Combined with Limit

```bash
# Returns at most 5 new defects
curl "http://localhost:8000/api/jira/customer-defects/details/?limit=5&incremental=true"
```

## Error Handling

### Invalid Incremental Parameter

```bash
curl "http://localhost:8070/api/jira/customer-defects/details/?incremental=maybe"
```

Response (400 Bad Request):
```json
{
    "success": false,
    "error": "Invalid incremental parameter: maybe. Use 'true' or 'false'."
}
```

## Configuration

The timezone used for "today" calculation is configured in `config/customer_defect_config.yaml`:

```yaml
# Timezone for date calculations (Beijing Time)
timezone: "Asia/Shanghai"
```

## Implementation Details

- Uses existing `CustomerDefectDetails.fetch_timestamp` field for tracking
- No additional database models or migrations required
- Timezone utilities centralized in `qm_app/utils/timezone_utils.py`
- Filter logic implemented in `CustomerDefectDBService.filter_incremental_async()`

## Backward Compatibility

- The `incremental` parameter is optional and defaults to `false`
- Existing API calls without the parameter work unchanged
- The `incremental_info` field is only included when `incremental=true`

---

## Related Endpoints

The incremental fetch feature is also available for the Teams Notification endpoint:

- **Endpoint**: `POST /api/jira/customer-defects/notify-teams/`
- **Parameter**: `incremental` (in request body, defaults to `true`)
- **Usage**: Only send notifications for defects not already fetched today

See [CUSTOMER_DEFECT_API_README.md](./CUSTOMER_DEFECT_API_README.md#12-send-teams-notification) for full documentation.

---

**Document Version:** 1.1  
**Created:** 2026-01-10  
**Last Updated:** 2026-01-10
