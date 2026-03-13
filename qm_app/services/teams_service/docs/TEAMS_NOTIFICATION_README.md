# Customer Defects Teams Notification

## Overview

This feature enables automatic notification of customer defects to Microsoft Teams channels. When customer defects are processed, notifications can be sent to Teams with a rich Adaptive Card display showing defect summaries, priorities, and proposed owners.

**Key Features:**
- 📊 **Tabular Adaptive Card layout** with Issue, Summary, Priority, Owner columns
- 🔗 **Clickable Jira links** for each defect (URLs generated dynamically)
- 👤 **Optional @mention** for proposed owners via email lookup
- 📦 **Batch splitting** for large defect lists (configurable per-card limit)
- ⚙️ **Configuration-driven** enable/disable and owner tagging

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Configuration](#configuration)
3. [Service Usage](#service-usage)
4. [API Usage](#api-usage)
5. [Running Tests](#running-tests)
6. [Troubleshooting](#troubleshooting)

---

## Quick Start

### 1. Configure Teams Webhook

Edit `config/teams_service.yaml` to set your Teams webhook URL:

```yaml
teams:
  default_webhook_url: "https://your-power-automate-webhook-url"
  
  customer_defect_notification:
    enabled: true
    notify_owner: true
    webhook_url: ""  # Uses default_webhook_url if empty
    max_defects_per_card: 10
    notify_categories:
      - unscheduled
```

### 2. Send a Notification (API)

```bash
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{"category": "unscheduled"}'
```

### 3. Send a Notification (Service)

```python
from qm_app.services.teams_service import CustomerDefectNotificationService

service = CustomerDefectNotificationService()
result = await service.send_defect_notification(api_response_data)

if result.success:
    print(f"Sent {result.cards_sent} cards with {result.defects_notified} defects")
```

---

## Configuration

Configuration is managed in `config/teams_service.yaml`:

```yaml
teams:
  # Default webhook URL for all Teams notifications
  default_webhook_url: "https://your-webhook.url"
  
  customer_defect_notification:
    # Master toggle for sending defect notifications to Teams
    enabled: true
    
    # Whether to tag/mention the proposed_owner in the notification
    # When true: Includes @mention for proposed_owner in the card
    # When false: Shows owner name as plain text without mention
    notify_owner: true
    
    # Webhook URL for customer defect notifications
    # If empty, uses default_webhook_url above
    webhook_url: ""
    
    # Maximum defects per card (to avoid oversized payloads)
    # If more defects, will split into multiple cards
    max_defects_per_card: 10
    
    # Categories to notify (empty = all categories)
    # Valid values: unscheduled, urgent_research, future_release, requires_rca
    notify_categories:
      - unscheduled
    
    # Card styling colors
    card_style:
      critical_color: "#FF0000"   # Red
      high_color: "#FF6600"       # Orange  
      medium_color: "#FFCC00"     # Yellow
      low_color: "#00CC00"        # Green
      default_color: "#0078D4"    # Blue
```

### Configuration Options

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `enabled` | boolean | `true` | Master toggle for notifications |
| `notify_owner` | boolean | `true` | Enable @mention for proposed owners |
| `webhook_url` | string | `""` | Override webhook (falls back to default) |
| `max_defects_per_card` | integer | `10` | Maximum defects per Adaptive Card |
| `notify_categories` | list | `["unscheduled"]` | Categories to notify |

---

## Service Usage

### Basic Usage

```python
from qm_app.services.teams_service import CustomerDefectNotificationService

# Create service instance
service = CustomerDefectNotificationService()

# Prepare API response data (from customer defect details endpoint)
api_response = {
    "success": True,
    "total": 5,
    "job_id": "job-123",
    "category": "unscheduled",
    "defects": [
        {
            "key": "BCDA-001",
            "summary": "Dashboard not loading",
            "priority": "High",
            "status": "Open",
            "proposed_owner": "Shuai, Xiong",
            # ... other fields
        },
        # ... more defects
    ]
}

# Send notification
result = await service.send_defect_notification(api_response)

# Check result
if result.success:
    print(f"✅ Sent {result.cards_sent} cards")
    print(f"   Defects notified: {result.defects_notified}")
else:
    print(f"❌ Failed: {result.errors}")
```

### Using Custom Webhook URL

```python
result = await service.send_defect_notification(
    api_response=api_response,
    webhook_url="https://custom.webhook.url"
)
```

### Transforming API Response

```python
from qm_app.services.teams_service.models import TeamsDefectNotification

# Transform API response to notification format
notification = service.transform_api_response(api_response)

# Access defect data (description field is excluded)
for defect in notification.defects:
    print(f"{defect.key}: {defect.summary}")
    print(f"  Owner: {defect.get_effective_owner()}")
    print(f"  Jira URL: {defect.get_jira_url('https://jira.example.com')}")
```

### Building Adaptive Card Manually

```python
# Build card body
card_body = service.build_defect_card(notification)

# Build card actions (e.g., "View All in Jira" button)
card_actions = service.build_defect_card_actions(notification)

# Post using TeamsBaseService directly
from qm_app.services.teams_service import TeamsBaseService

teams_service = TeamsBaseService()
result = await teams_service.post_adaptive_card(
    webhook_url="https://...",
    card_body=card_body,
    card_actions=card_actions
)
```

### Checking Configuration

```python
service = CustomerDefectNotificationService()

# Check if notifications are enabled
if service._is_notification_enabled():
    print("Notifications are enabled")

# Check if owner tagging is enabled
if service._should_notify_owner():
    print("Owner @mention is enabled")

# Get effective webhook URL
webhook = service._get_webhook_url()
print(f"Webhook URL: {webhook}")

# Check if category is allowed
if service._is_category_allowed("unscheduled"):
    print("Unscheduled category will be notified")
```

### Reloading Configuration

```python
# Reload configuration after editing teams_service.yaml
service.reload_config()
```

---

## API Usage

### Send Teams Notification

**Endpoint**: `POST /api/jira/customer-defects/notify-teams/`

Send a notification to Teams for defects in a specific category.

**Request Body**:
```json
{
    "category": "unscheduled",
    "webhook_url": "https://optional.custom.webhook",
    "limit": 50
}
```

**Parameters**:
- `category` (required): Category to notify about
  - Valid values: `unscheduled`, `urgent_research`, `future_release`, `requires_rca`
- `webhook_url` (optional): Override the configured webhook URL
- `limit` (optional): Maximum number of defects to include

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

**Error Responses**:

| Status | Description |
|--------|-------------|
| 400 | Invalid category parameter |
| 404 | No completed job found |
| 500 | Teams notification failed |

**cURL Examples**:

```bash
# Basic notification for unscheduled defects
curl -X POST http://localhost:8000/api/jira/customer-defects/notify-teams/ \
  -H "Content-Type: application/json" \
  -d '{"category": "unscheduled"}'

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

# without incremental
 POST /api/jira/customer-defects/notify-teams/

    Request Body:
    {
        "category": "unscheduled",  // Required: Category to notify about
        "webhook_url": "https://...",  // Optional: Override webhook URL
        "limit": 50,  // Optional: Maximum defects to include
        "incremental": true  // Optional: If true, exclude defects already fetched today. Defaults to true.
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
            "fetch_date": "YYYY-MM-DD"
            }
      }
    
```

---

## Running Tests

### Run All Notification Tests

```bash
# Run all Teams notification tests (59 tests)
cd /path/to/qanalyst
source .venv/bin/activate

# Model tests (27 tests)
python -m pytest qm_app/services/teams_service/tests/test_teams_defect_model.py -v

# Configuration tests (8 tests)
python -m pytest qm_app/services/teams_service/tests/test_teams_notification_config.py -v

# Service tests (24 tests)
python -m pytest qm_app/services/teams_service/tests/test_customer_defect_notification_service.py -v

# Run all together
python -m pytest qm_app/services/teams_service/tests/test_teams_defect_model.py \
    qm_app/services/teams_service/tests/test_teams_notification_config.py \
    qm_app/services/teams_service/tests/test_customer_defect_notification_service.py -v
```

### Run API Endpoint Tests

```bash
# Run with Django test runner (handles app initialization)
python manage.py test qm_app.views.jira_views.tests.test_teams_notification_api --verbosity=2
```

### Test Categories

| Test File | Tests | Description |
|-----------|-------|-------------|
| `test_teams_defect_model.py` | 27 | Data model serialization, field exclusion, URL generation |
| `test_teams_notification_config.py` | 8 | Configuration loading, defaults, reload |
| `test_customer_defect_notification_service.py` | 24 | Service logic, card building, owner lookup |
| `test_teams_notification_api.py` | 6 | API endpoint integration tests |

---

## Troubleshooting

### Notifications Not Being Sent

1. **Check if notifications are enabled**:
   ```python
   from qm_app.services.teams_service import CustomerDefectNotificationService
   service = CustomerDefectNotificationService()
   print(f"Enabled: {service._is_notification_enabled()}")
   ```

2. **Verify webhook URL is configured**:
   ```python
   print(f"Webhook URL: {service._get_webhook_url()}")
   ```

3. **Check category is allowed**:
   ```python
   print(f"Allowed: {service._is_category_allowed('unscheduled')}")
   ```

### Owner @Mention Not Working

1. **Ensure notify_owner is enabled** in `teams_service.yaml`
2. **Verify owner has email** in `config/team_owner.yaml`
3. **Check TeamOwnerService can find the owner**:
   ```python
   from qm_app.services.team_owner import get_team_owner_service
   service = get_team_owner_service()
   owner = service.get_owner_by_name("Shuai, Xiong")
   print(f"Email: {owner.email if owner else 'Not found'}")
   ```

### Card Not Displaying Correctly

1. **Check Adaptive Card version** - Requires v1.4+ for Table element
2. **Verify webhook accepts Adaptive Cards** - Some Power Automate flows may need configuration
3. **Check card payload size** - Reduce `max_defects_per_card` if cards are too large

### Viewing Logs

```bash
# Check application logs
tail -f logs/qm_app.log | grep -i "teams\|notification"
```

---

## Data Models

### TeamsDefectItem

Represents a single defect for Teams notification (excludes `description` field).

```python
from qm_app.services.teams_service.models import TeamsDefectItem

defect = TeamsDefectItem.from_api_response({
    "key": "BCDA-001",
    "summary": "Issue summary",
    "priority": "High",
    "status": "Open",
    "proposed_owner": "Owner Name",
    # ... other fields
})

# Methods
defect.get_effective_owner()  # Returns new_proposed_owner or proposed_owner
defect.get_jira_url("https://jira.example.com")  # Returns full URL
defect.get_key_as_link("https://jira.example.com")  # Returns markdown link
defect.get_priority_emoji()  # Returns emoji based on priority
defect.to_dict()  # Serialize to dictionary
```

### TeamsDefectNotification

Container for batch notifications.

```python
from qm_app.services.teams_service.models import TeamsDefectNotification

notification = TeamsDefectNotification.from_api_response(api_response)

# Properties
notification.total  # Total defect count
notification.category  # Defect category
notification.defects  # List of TeamsDefectItem
notification.get_owners_to_notify()  # List of unique owner names
```

---

## Related Documentation

- **Implementation Plan**: `CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md`
- **Teams Base Service**: `qm_app/services/teams_service/README.md`
- **API Documentation**: `qm_app/views/jira_views/docs/CUSTOMER_DEFECT_API_README.md`
- **Workflow Documentation**: `docs/features/CUSTOMER_DEFECTS_WORKFLOW.md`

---

## Changelog

| Date | Version | Changes |
|------|---------|---------|
| 2026-01-08 | 1.0.0 | Initial implementation with TDD tests |

---

*Last Updated: January 9, 2026*
