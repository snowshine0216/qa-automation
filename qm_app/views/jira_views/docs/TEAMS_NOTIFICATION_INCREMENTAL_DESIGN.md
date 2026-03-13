# Teams Notification Incremental Fetch - Design Document

## Overview

This document describes the design for adding **incremental fetch** support to the Teams Notification API endpoint (`POST /api/jira/customer-defects/notify-teams/`). This enhancement allows the endpoint to filter out defects that have already been fetched earlier on the same day, ensuring that only newly identified defects are notified.

**Related Documentation**: 
- [INCREMENTAL_FETCH_API.md](./INCREMENTAL_FETCH_API.md) - Existing incremental fetch implementation for GET /details/

---

## 1. Problem Statement

Currently, the Teams notification endpoint sends notifications for **all defects** in a category, regardless of whether those defects have already been notified earlier in the day. This can result in:

- Duplicate notifications for the same defects
- Notification fatigue for team members
- Unnecessary API calls to Power Automate webhooks

---

## 2. Solution

Add an optional `incremental` parameter to the `notify_teams` endpoint that:

1. Filters out defects already fetched today (using existing `fetch_timestamp` tracking)
2. Returns `incremental_info` metadata in the response
3. Maintains backward compatibility (defaults to `false`)

---

## 3. Code Changes

### 3.1 File: `qm_app/views/jira_views/customer_defect_views.py`

#### Current Implementation (lines 841-918)

```python
def notify_teams(request):
    # ... validation code ...
    
    # Get latest completed job
    latest_job = async_to_sync(db_service.get_latest_job_by_status_async)(status='completed')
    
    if not latest_job:
        return create_error_response("No completed job found", status_code=404)
    
    # Get defects for the category
    defects = async_to_sync(db_service.get_defects_by_job_async)(
        job_id=latest_job.job_id,
        category=category
    )
    
    # Apply limit if specified
    if limit:
        defects = defects[:limit]
    
    # Build API response format...
```

#### Proposed Changes

```python
def notify_teams(request):
    """
    Send customer defect notification to Microsoft Teams.

    POST /api/jira/customer-defects/notify-teams/

    Request Body:
    {
        "category": "unscheduled",  // Required: Category to notify about
        "webhook_url": "https://...",  // Optional: Override webhook URL
        "limit": 50,  // Optional: Maximum defects to include
        "incremental": true  // NEW: If true, exclude defects already fetched today
    }

    Response:
    {
        "success": true,
        "cards_sent": 1,
        "defects_notified": 5,
        "message": "Sent 1/1 cards",
        "job_id": "...",
        "category": "unscheduled",
        "incremental_info": {  // NEW: Only included when incremental=true
            "original_count": 10,
            "filtered_count": 5,
            "excluded_count": 5,
            "fetch_date": "2026-01-10"
        }
    }
    """
    try:
        from qm_app.services.teams_service.customer_defect_notification_service import (
            CustomerDefectNotificationService
        )

        data = validate_json_body(request)

        # Extract parameters
        category = data.get('category', 'unscheduled')
        webhook_url = data.get('webhook_url', None)
        limit = data.get('limit', None)
        incremental_param = data.get('incremental', True)  # NEW

        # Validate category
        valid_categories = ['unscheduled', 'urgent_research', 'future_release', 'requires_rca']
        if category not in valid_categories:
            return create_error_response(
                f"Invalid category: {category}. Valid options: {valid_categories}"
            )

        # Parse limit parameter
        if limit:
            try:
                limit = int(limit)
            except ValueError:
                return create_error_response("Invalid limit parameter")

        # NEW: Parse incremental parameter (defaults to True)
        incremental = True
        if incremental_param is not None:
            if isinstance(incremental_param, bool):
                incremental = incremental_param
            elif isinstance(incremental_param, str):
                incremental_lower = incremental_param.lower()
                if incremental_lower in ('true', '1', 'yes'):
                    incremental = True
                elif incremental_lower in ('false', '0', 'no'):
                    incremental = False
                else:
                    return create_error_response(
                        f"Invalid incremental parameter: {incremental_param}. Use 'true' or 'false'.",
                        status_code=400
                    )

        db_service = CustomerDefectDBService()

        # Get latest completed job
        latest_job = async_to_sync(db_service.get_latest_job_by_status_async)(status='completed')

        if not latest_job:
            return create_error_response("No completed job found", status_code=404)

        # Get defects for the category
        defects = async_to_sync(db_service.get_defects_by_job_async)(
            job_id=latest_job.job_id,
            category=category
        )

        # NEW: Apply incremental filtering if requested
        incremental_info = None
        if incremental:
            defects, incremental_result = async_to_sync(db_service.filter_incremental_async)(
                defects=defects,
                category=category
            )
            incremental_info = {
                'original_count': incremental_result.original_count,
                'filtered_count': incremental_result.filtered_count,
                'excluded_count': incremental_result.excluded_count,
                'fetch_date': incremental_result.fetch_date.isoformat() if incremental_result.fetch_date else None
            }

        # Apply limit if specified (after incremental filtering)
        if limit:
            defects = defects[:limit]

        # Build API response format for notification service
        api_response_data = {
            'success': True,
            'total': len(defects),
            'job_id': latest_job.job_id,
            'category': category,
            'defects': []
        }

        for defect in defects:
            api_response_data['defects'].append({
                'key': defect.key,
                'summary': defect.summary,
                # ... rest of defect fields ...
            })

        logger.info(f"Sending Teams notification for {len(defects)} {category} defects")

        # Send notification
        notification_service = CustomerDefectNotificationService()
        result = async_to_sync(notification_service.send_defect_notification)(
            api_response=api_response_data,
            webhook_url=webhook_url
        )

        if result.success:
            logger.info(
                f"Teams notification sent: {result.cards_sent} cards, "
                f"{result.defects_notified} defects"
            )
            response_data = {
                'cards_sent': result.cards_sent,
                'defects_notified': result.defects_notified,
                'message': result.message,
                'job_id': latest_job.job_id,
                'category': category
            }
            # NEW: Include incremental_info if incremental mode was used
            if incremental_info:
                response_data['incremental_info'] = incremental_info
            
            return create_success_response(response_data)
        else:
            # ... error handling unchanged ...
```

### 3.2 Summary of Code Changes

| Location | Change Type | Description |
|----------|-------------|-------------|
| Line ~848 | ADD | Extract `incremental_param` from request body |
| Line ~860-873 | ADD | Parse and validate `incremental` parameter |
| Line ~888-896 | ADD | Apply incremental filtering using `db_service.filter_incremental_async()` |
| Line ~930-932 | ADD | Include `incremental_info` in success response |
| Docstring | UPDATE | Document new `incremental` parameter and response field |

---

## 4. Documentation Changes

### 4.1 File: `qm_app/views/jira_views/docs/CUSTOMER_DEFECT_API_README.md`

Update Section "12. Send Teams Notification" (around line 1021-1123):

#### Add to Request Body Documentation:

```markdown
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
```

#### Add Response with Incremental Info:

```markdown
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
```

#### Add cURL Examples:

```markdown
# With incremental mode (only notify new defects)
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
```

#### Add Error Response:

```markdown
**Error Responses**:

| Status | Error |
|--------|-------|
| 400 | Invalid category parameter |
| 400 | Invalid incremental parameter |
| 404 | No completed job found |
| 500 | Teams notification failed |

**Example Response (Invalid incremental)**:
```json
{
    "success": false,
    "error": "Invalid incremental parameter: maybe. Use 'true' or 'false'."
}
```
```

### 4.2 File: `qm_app/views/jira_views/docs/INCREMENTAL_FETCH_API.md`

Add reference to Teams notification endpoint at the end of the document:

```markdown
## Related Endpoints

The incremental fetch feature is also available for the Teams Notification endpoint:

- **Endpoint**: `POST /api/jira/customer-defects/notify-teams/`
- **Parameter**: `incremental` (in request body)
- **Usage**: Only send notifications for defects not already fetched today

See [CUSTOMER_DEFECT_API_README.md](./CUSTOMER_DEFECT_API_README.md#12-send-teams-notification) for full documentation.
```

---

## 5. Test Case Changes

### 5.1 File: `qm_app/views/jira_views/tests/test_teams_notification_api.py`

Add the following test cases to the existing test file:

```python
from datetime import date
from qm_app.services.jira_service.customer_defect_service.models.incremental_fetch_models import (
    IncrementalFetchResult
)


class MockDefect:
    """Mock CustomerDefectDetails for testing."""

    def __init__(self, key, **kwargs):
        self.key = key
        self.summary = kwargs.get('summary', f'Summary for {key}')
        self.description = kwargs.get('description', '')
        self.category = kwargs.get('category', 'unscheduled')
        self.status = kwargs.get('status', 'Open')
        self.priority = kwargs.get('priority', 'High')
        self.assignee = kwargs.get('assignee', 'test@example.com')
        self.reporter = kwargs.get('reporter', 'reporter@example.com')
        self.proposed_owner = kwargs.get('proposed_owner', 'John')
        self.new_proposed_owner = kwargs.get('new_proposed_owner', None)
        self.reason = kwargs.get('reason', None)
        self.confidence = kwargs.get('confidence', None)
        self.defect_created = kwargs.get('defect_created', None)
        self.defect_updated = kwargs.get('defect_updated', None)
        self.issuetype = kwargs.get('issuetype', 'Bug')
        self.project = kwargs.get('project', 'TEST')
        self.labels = kwargs.get('labels', [])
        self.components = kwargs.get('components', [])
        self.url = kwargs.get('url', f'https://jira.example.com/{key}')
        self.affected_customers_text = kwargs.get('affected_customers_text', '')


class TestTeamsNotificationIncrementalFetch(TestCase):
    """Tests for incremental fetch support in Teams notification endpoint."""

    def setUp(self):
        self.client = APIClient()
        self.url = '/api/jira/customer-defects/notify-teams/'

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_filters_defects(self, mock_db_service, mock_notification_service):
        """
        GIVEN: 10 defects, 3 already fetched today
        WHEN: POST with incremental=true
        THEN: Only notifies for 7 new defects
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        # Create mock defects
        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]
        filtered_defects = all_defects[3:]  # 7 defects after filtering

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # Mock incremental filter
        filter_result = IncrementalFetchResult(
            original_count=10,
            filtered_count=7,
            excluded_count=3,
            excluded_keys={"KEY-000", "KEY-001", "KEY-002"},
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(filtered_defects, filter_result)
        )

        # Mock notification service
        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True,
            cards_sent=1,
            defects_notified=7,
            message='Sent 1/1 cards',
            errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['defects_notified'], 7)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_true_includes_metadata(self, mock_db_service, mock_notification_service):
        """
        GIVEN: Incremental mode enabled
        WHEN: POST with incremental=true
        THEN: Response includes incremental_info object
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect("KEY-001")]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=1,
            excluded_count=4,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)
        self.assertEqual(data['incremental_info']['original_count'], 5)
        self.assertEqual(data['incremental_info']['filtered_count'], 1)
        self.assertEqual(data['incremental_info']['excluded_count'], 4)
        self.assertEqual(data['incremental_info']['fetch_date'], '2026-01-10')

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_false_no_filtering(self, mock_db_service, mock_notification_service):
        """
        GIVEN: 10 defects
        WHEN: POST with incremental=false
        THEN: All 10 defects are notified, no incremental_info in response
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect(f"KEY-{i:03d}") for i in range(10)]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=10, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': False
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['defects_notified'], 10)
        self.assertNotIn('incremental_info', data)
        mock_db.filter_incremental_async.assert_not_called()

    def test_invalid_incremental_param_returns_400(self):
        """
        GIVEN: Invalid incremental parameter value
        WHEN: POST with incremental="maybe"
        THEN: Returns 400 error (no DB/service mocks needed - validation fails first)
        """
        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': 'maybe'
        }, format='json')

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('Invalid incremental parameter', data['error'])

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_with_limit(self, mock_db_service, mock_notification_service):
        """
        GIVEN: 20 new defects, limit=10, incremental=true
        WHEN: POST with both parameters
        THEN: Limit applied after incremental filter
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(20)]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # After incremental filter, all 20 remain
        filter_result = IncrementalFetchResult(
            original_count=20,
            filtered_count=20,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(all_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=10, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True,
            'limit': 10
        }, format='json')

        self.assertEqual(response.status_code, 200)
        # Verify limit is applied (only 10 defects in notification)
        call_args = mock_service.send_defect_notification.call_args
        api_response = call_args[1].get('api_response') or call_args[0][0]
        self.assertEqual(len(api_response['defects']), 10)

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_string_true(self, mock_db_service, mock_notification_service):
        """
        GIVEN: incremental parameter as string "true"
        WHEN: POST with incremental="true"
        THEN: Correctly parses and applies incremental filtering
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect("KEY-001")]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        filter_result = IncrementalFetchResult(
            original_count=1,
            filtered_count=1,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': 'true'  # String, not boolean
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('incremental_info', data)
        mock_db.filter_incremental_async.assert_called_once()

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_without_incremental_defaults_true(self, mock_db_service, mock_notification_service):
        """
        GIVEN: Request without incremental parameter
        WHEN: POST without incremental
        THEN: Defaults to True - filtering applied, incremental_info in response
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        mock_defects = [MockDefect("KEY-001")]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=mock_defects)

        # Must mock filter_incremental_async since default is now True
        filter_result = IncrementalFetchResult(
            original_count=1,
            filtered_count=1,
            excluded_count=0,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=(mock_defects, filter_result)
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=1, defects_notified=1, message='OK', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled'
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Default is True, so incremental_info should be present
        self.assertIn('incremental_info', data)
        mock_db.filter_incremental_async.assert_called_once()

    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectNotificationService')
    @patch('qm_app.views.jira_views.customer_defect_views.CustomerDefectDBService')
    def test_incremental_all_excluded_sends_empty_notification(
        self, mock_db_service, mock_notification_service
    ):
        """
        GIVEN: All defects already fetched today
        WHEN: POST with incremental=true
        THEN: Sends notification with 0 defects
        """
        mock_db = MagicMock()
        mock_db_service.return_value = mock_db

        all_defects = [MockDefect(f"KEY-{i:03d}") for i in range(5)]

        mock_db.get_latest_job_by_status_async = AsyncMock(
            return_value=MagicMock(job_id='test-job-123')
        )
        mock_db.get_defects_by_job_async = AsyncMock(return_value=all_defects)

        # All defects excluded
        filter_result = IncrementalFetchResult(
            original_count=5,
            filtered_count=0,
            excluded_count=5,
            fetch_date=date(2026, 1, 10)
        )
        mock_db.filter_incremental_async = AsyncMock(
            return_value=([], filter_result)  # Empty list
        )

        mock_service = MagicMock()
        mock_service.send_defect_notification = AsyncMock(return_value=MagicMock(
            success=True, cards_sent=0, defects_notified=0, 
            message='No defects to notify', errors=[]
        ))
        mock_notification_service.return_value = mock_service

        response = self.client.post(self.url, {
            'category': 'unscheduled',
            'incremental': True
        }, format='json')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['defects_notified'], 0)
        self.assertEqual(data['incremental_info']['excluded_count'], 5)
```

### 5.2 Summary of Test Cases

| Test Case | Mocks | Description | Expected Outcome |
|-----------|-------|-------------|------------------|
| `test_incremental_true_filters_defects` | DB + Notification | 10 defects, 3 already fetched | Notifies 7 defects |
| `test_incremental_true_includes_metadata` | DB + Notification | Incremental mode enabled | Response has `incremental_info` |
| `test_incremental_false_no_filtering` | DB + Notification | Incremental explicitly false | All defects notified, no metadata |
| `test_invalid_incremental_param_returns_400` | **None** | Invalid value "maybe" | 400 error (validation fails first) |
| `test_incremental_with_limit` | DB + Notification | Both limit and incremental | Limit applied after filtering |
| `test_incremental_string_true` | DB + Notification | String "true" value | Correctly parsed and applied |
| `test_without_incremental_defaults_true` | DB + Notification | No incremental param | Defaults to **true**, filtering applied |
| `test_incremental_all_excluded_sends_empty` | DB + Notification | All defects excluded | Sends empty notification |

---

## 6. Implementation Steps

### Step 1: Update View Code
1. Add `incremental` parameter extraction
2. Add parameter validation
3. Add filtering logic using `filter_incremental_async`
4. Update response to include `incremental_info`

### Step 2: Update Documentation
1. Update CUSTOMER_DEFECT_API_README.md with new parameter
2. Add cross-reference in INCREMENTAL_FETCH_API.md

### Step 3: Add Test Cases
1. Add new test class for incremental fetch
2. Add MockDefect helper class
3. Run test suite to verify

### Step 4: Manual Testing
1. Start dev server
2. Test with `curl` commands
3. Verify incremental filtering works correctly

---

## 7. Backward Compatibility

- ⚠️ `incremental` parameter defaults to **`true`** (breaking change from previous behavior)
- ✅ Existing API calls without the parameter will now use incremental mode by default
- ✅ `incremental_info` field is only included when `incremental=true`
- ✅ Set `incremental=false` explicitly to restore previous behavior
- ✅ No database migrations required

---

## 8. Dependencies

This implementation reuses existing components:

| Component | Location | Purpose |
|-----------|----------|---------|
| `filter_incremental_async()` | `CustomerDefectDBService` | Filters defects by fetch history |
| `IncrementalFetchResult` | `incremental_fetch_models.py` | Result dataclass |
| Timezone utilities | `qm_app/utils/timezone_utils.py` | Shanghai timezone handling |

---

**Document Version:** 1.0  
**Created:** 2026-01-10  
**Author:** AI Assistant  
**Status:** Design Review
