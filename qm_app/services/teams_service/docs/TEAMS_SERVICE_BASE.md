# Teams Service - User Guide

> **Microsoft Teams Integration via Power Automate Webhooks**

## Overview

The Teams Service provides a robust, async-first solution for posting messages and Adaptive Cards to Microsoft Teams channels using Power Automate webhook triggers. It includes built-in retry mechanisms, circuit breaker protection, rate limiting, and comprehensive logging.

### Key Features

| Feature | Description |
|---------|-------------|
| **Adaptive Cards** | Rich, interactive cards with text, facts, images, and action buttons |
| **Fluent API** | Easy card building with chainable methods |
| **Retry Mechanism** | Automatic retry with exponential backoff for transient failures |
| **Circuit Breaker** | Fail-fast behavior when Teams service is unavailable |
| **Rate Limiting** | Token bucket rate limiter to prevent overwhelming webhooks |
| **Async Support** | All operations are async using `httpx` |
| **Singleton Pattern** | Single instance for connection reuse |

---

## Quick Start

### Basic Usage

```python
from qm_app.services.teams_service import TeamsBaseService

# Get service instance (singleton)
service = TeamsBaseService()

# Post a simple text message
webhook_url = "https://your-webhook-url.powerplatform.com/..."
success = await service.post_message(
    webhook_url=webhook_url,
    message="Hello, Teams! 👋"
)
```

### Building Adaptive Cards

```python
from qm_app.services.teams_service import TeamsBaseService
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock, FactSet, ActionOpenUrl, Image, Column, ColumnSet
)

service = TeamsBaseService()

# Build card body using fluent API
card_body = [
    # Header
    TextBlock("Customer Defects Report").bold().large().accent().build(),
    
    # Subtitle
    TextBlock("Weekly Summary - Q1 2026").subtle().build(),
    
    # Facts table
    FactSet.from_dict({
        "Total Issues": "15",
        "Critical": "3",
        "High": "5",
        "Resolved": "7",
    }).build(),
    
    # Two-column layout with icon and status
    ColumnSet()
        .add_column(
            Column()
            .width("auto")
            .add_item(Image("https://example.com/status-icon.png").small().build())
        )
        .add_column(
            Column()
            .add_item(TextBlock("System Status: ").bold().build())
            .add_item(TextBlock("Operational").good().build())
        )
        .build(),
]

# Action buttons
card_actions = [
    ActionOpenUrl("View in JIRA", "https://jira.example.com/browse/PROJECT").build(),
    ActionOpenUrl("Open Dashboard", "https://dashboard.example.com").build(),
]

# Post the card
success = await service.post_adaptive_card(
    webhook_url=webhook_url,
    card_body=card_body,
    card_actions=card_actions,
)
```

---

## Adaptive Card Elements

### TextBlock

Create styled text with the fluent API:

```python
from qm_app.services.teams_service.adaptive_card_elements import TextBlock

# Simple text
TextBlock("Hello World").build()

# Styled text
TextBlock("Important Alert")
    .bold()           # Weight: Bolder
    .large()          # Size: Large
    .attention()      # Color: Attention (red)
    .build()

# All styling options
TextBlock("Custom Text")
    .bold() / .light()                    # Weight
    .small() / .medium() / .large() / .extra_large()  # Size
    .accent() / .warning() / .attention() / .good()   # Color
    .subtle()                             # Muted appearance
    .no_wrap()                            # Disable text wrapping
    .with_max_lines(3)                    # Limit line count
    .build()
```

### FactSet

Display key-value pairs:

```python
from qm_app.services.teams_service.adaptive_card_elements import FactSet

# From dictionary
FactSet.from_dict({
    "Status": "Active",
    "Priority": "High",
    "Count": "42",
}).build()

# Fluent builder
FactSet()
    .add("Status", "Active")
    .add("Priority", "High")
    .add("Count", "42")
    .build()
```

### Image

Add images to your cards:

```python
from qm_app.services.teams_service.adaptive_card_elements import Image

Image("https://example.com/logo.png")
    .small() / .medium() / .large() / .auto() / .stretch()  # Size
    .with_alt("Logo Description")  # Accessibility
    .build()
```

### Columns and ColumnSet

Create multi-column layouts:

```python
from qm_app.services.teams_service.adaptive_card_elements import (
    Column, ColumnSet, TextBlock, Image
)

ColumnSet()
    .add_column(
        Column()
        .width("auto")  # "auto", "stretch", or pixel value
        .add_item(Image("https://example.com/icon.png").small().build())
    )
    .add_column(
        Column()
        .add_item(TextBlock("Title").bold().build())
        .add_item(TextBlock("Description").build())
    )
    .build()
```

### Action Buttons

Add clickable action buttons:

```python
from qm_app.services.teams_service.adaptive_card_elements import ActionOpenUrl

ActionOpenUrl("View Details", "https://example.com/details").build()
```

---

## Configuration

The service is configured via `config/teams_service.yaml`:

```yaml
teams:
  # HTTP settings
  http:
    timeout: 30.0         # Total request timeout (seconds)
    connect_timeout: 10.0 # Connection timeout (seconds)
  
  # Retry settings
  retry:
    max_attempts: 5       # Maximum retry attempts
    min_wait: 0.5         # Minimum wait between retries (seconds)
    max_wait: 60.0        # Maximum wait between retries (seconds)
    jitter: 2.0           # Random jitter range (seconds)
  
  # Circuit breaker (fail-fast when service is down)
  circuit_breaker:
    enabled: true
    failure_threshold: 5  # Open circuit after N consecutive failures
    recovery_timeout: 30  # Seconds before attempting recovery
  
  # Rate limiting (token bucket algorithm)
  rate_limit:
    enabled: true
    requests_per_second: 10  # Token replenishment rate
    burst_size: 20           # Maximum burst capacity
  
  # Message size limit (Teams ~28KB limit)
  max_message_size: 28000
```

---

## Setting Up Power Automate Webhook

### Step 1: Create a Power Automate Flow

1. Go to [Power Automate](https://make.powerautomate.com)
2. Click **+ Create** → **Instant cloud flow**
3. Name your flow (e.g., "Teams Notification Webhook")
4. Select **When an HTTP request is received** trigger
5. Click **Create**

### Step 2: Configure the Trigger

1. In the HTTP trigger, set **Who can trigger the flow** to:
   - **Anyone** (simplest, no auth required)
   - OR **Only people in my organization** (requires OAuth - not implemented in v1)

2. Define the JSON Schema (optional but recommended):

```json
{
    "type": "object",
    "properties": {
        "type": {"type": "string"},
        "attachments": {"type": "array"}
    }
}
```

### Step 3: Add Teams Action

1. Add a new step: **Post adaptive card in a chat or channel**
2. Configure:
   - **Post as**: Flow bot
   - **Post in**: Channel
   - **Team**: Select your team
   - **Channel**: Select target channel
   - **Adaptive Card**: Use expression `body('When_an_HTTP_request_is_received')?['attachments'][0]['content']`

### Step 4: Get the Webhook URL

1. Save your flow
2. Go back to the HTTP trigger
3. Copy the **HTTP POST URL** - this is your webhook URL

---

## Error Handling

The service throws specific exceptions for different error scenarios:

```python
from qm_app.services.teams_service import (
    TeamsBaseService,
    TeamsWebhookError,
    TeamsWebhookValidationError,
    TeamsWebhookPostError,
)

try:
    success = await service.post_message(webhook_url, message)
except TeamsWebhookValidationError as e:
    # Invalid webhook URL or empty message
    logger.error(f"Validation error: {e}")
except TeamsWebhookPostError as e:
    # Failed to post after all retries
    logger.error(f"Post error: {e}")
except TeamsWebhookError as e:
    # Base exception for all Teams errors
    logger.error(f"Teams error: {e}")
```

---

## Usage Statistics

Monitor service usage:

```python
service = TeamsBaseService()

# Get usage statistics
stats = service.get_usage_stats()
print(f"Operations: {stats['operations_count']}")
print(f"Success rate: {stats['success_count'] / max(stats['operations_count'], 1) * 100:.1f}%")
print(f"Duration: {stats['duration_seconds']:.1f}s")
```

---

## Running Tests

### Prerequisites

```bash
# Activate virtual environment
source .venv/bin/activate

# Ensure pytest and pytest-asyncio are installed
pip install pytest pytest-asyncio
```

### Run All Teams Service Tests

```bash
# Run all tests
python -m pytest qm_app/services/teams_service/tests/ -v

# Run with coverage
python -m pytest qm_app/services/teams_service/tests/ --cov=qm_app/services/teams_service --cov-report=html
```

### Run Specific Test Modules

```bash
# Adaptive Card Elements tests (32 tests)
python -m pytest qm_app/services/teams_service/tests/test_adaptive_card_elements.py -v

# Rate Limiter tests (15 tests)
python -m pytest qm_app/services/teams_service/tests/test_rate_limiter.py -v

# TeamsBaseService tests (32 tests)
python -m pytest qm_app/services/teams_service/tests/test_teams_base_service.py -v
```

### Run Specific Test Classes

```bash
# Test singleton pattern
python -m pytest qm_app/services/teams_service/tests/test_teams_base_service.py::TestTeamsBaseServiceSingleton -v

# Test Adaptive Card TextBlock
python -m pytest qm_app/services/teams_service/tests/test_adaptive_card_elements.py::TestTextBlock -v
```

### Test Output

```
======================== 79 passed, 1 warning in 2.07s =========================
```

---

## Best Practices

### 1. Reuse Service Instance

The service is a singleton - create it once and reuse:

```python
# Good - singleton pattern
service = TeamsBaseService()
await service.post_message(url1, "Message 1")
await service.post_message(url2, "Message 2")

# The same instance is returned each time
assert TeamsBaseService() is service
```

### 2. Use Fluent API for Cards

The fluent API makes card building readable:

```python
# Good - fluent API
header = TextBlock("Report").bold().large().accent().build()

# Less readable - direct construction
header = {
    "type": "TextBlock",
    "text": "Report",
    "weight": "Bolder",
    "size": "Large",
    "color": "Accent"
}
```

### 3. Handle Errors Appropriately

```python
try:
    await service.post_message(webhook_url, message)
except TeamsWebhookValidationError:
    # Fix the input and retry
    pass
except TeamsWebhookPostError:
    # Log and potentially alert - service may be down
    pass
```

### 4. Monitor Circuit Breaker State

Check circuit breaker health for operational monitoring:

```python
from qm_app.utils.circuit_breaker import get_breaker_status, get_registered_breakers

breakers = get_registered_breakers()
if "teams_webhook" in breakers:
    status = get_breaker_status(breakers["teams_webhook"])
    print(f"Circuit state: {status['state']}")
```

---

## Troubleshooting

### Common Issues

| Issue | Possible Cause | Solution |
|-------|---------------|----------|
| `TeamsWebhookValidationError: URL must start with https://` | Invalid webhook URL | Ensure URL starts with `https://` |
| `TeamsWebhookPostError` after retries | Teams service unavailable | Check Power Automate flow status |
| Circuit breaker OPEN | Too many failures | Wait for recovery timeout |
| Rate limited | Sending too fast | Reduce request frequency |
| Message not appearing | Flow misconfigured | Check Power Automate run history |

### Debug Logging

Enable debug logging for troubleshooting:

```python
import logging
logging.getLogger("qm_app.services.teams_service").setLevel(logging.DEBUG)
```

---

## API Reference

### TeamsBaseService

| Method | Description |
|--------|-------------|
| `post_message(webhook_url, message, timeout=30.0)` | Post plain text message |
| `post_adaptive_card(webhook_url, card_body, card_actions=None, timeout=30.0)` | Post Adaptive Card |
| `post_payload(webhook_url, payload, timeout=30.0)` | Post raw payload |
| `validate_webhook_url(url)` | Validate webhook URL format |
| `build_text_message_payload(text)` | Build text message payload |
| `build_adaptive_card_payload(body, actions=None)` | Build Adaptive Card payload |
| `get_usage_stats()` | Get usage statistics |
| `close()` | Close service and reset singleton |

### Adaptive Card Elements

| Element | Description |
|---------|-------------|
| `TextBlock(text)` | Text with styling (bold, size, color) |
| `FactSet()` | Key-value pairs display |
| `Image(url)` | Image element |
| `Column()` | Column container |
| `ColumnSet()` | Multi-column layout |
| `ActionOpenUrl(title, url)` | Clickable URL button |

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-01-08 | Initial release with full feature set |

---

## See Also

- [TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md](./TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md) - Design document
- [TEAMS_WEBHOOK_POSTING.md](./TEAMS_WEBHOOK_POSTING.md) - Webhook posting guide
- [Adaptive Cards Documentation](https://adaptivecards.io/) - Microsoft Adaptive Cards reference
