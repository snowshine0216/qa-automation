# TeamsBaseService Implementation Plan

> **TDD Implementation Plan for Microsoft Teams Webhook Integration**

## Table of Contents

- [Overview](#overview)
- [Requirements](#requirements)
- [Design Decisions](#design-decisions)
- [Test Cases](#test-cases)
- [Stub Functions](#stub-functions)
- [Dependencies](#dependencies)
- [Changelog](#changelog)

---

## Overview

`TeamsBaseService` is a singleton base service for posting messages and Adaptive Cards to Microsoft Teams channels using Power Automate webhook triggers. This service follows the established patterns from `ConfluenceBaseService`, `GitHubBaseService`, and `JiraBaseService`.

### Key Features

- **Singleton Pattern**: Single instance per class for connection reuse
- **Retry Mechanism**: Uses `qm_app/utils/retry.py` for exponential backoff with jitter
- **Async Support**: All HTTP operations are async using `httpx`
- **Adaptive Card Support**: Build and post rich Adaptive Cards
- **Usage Statistics**: Track operations for monitoring
- **Comprehensive Logging**: Structured logging with context

### Reference Documents

- [TEAMS_WEBHOOK_POSTING.md](./TEAMS_WEBHOOK_POSTING.md) - Webhook posting guide
- [POWER_AUTOMATE_MENTIONS_GUIDE.md](./POWER_AUTOMATE_MENTIONS_GUIDE.md) - @Mention configuration guide
- [MSTEAMS_ENTITIES_FIX.md](./MSTEAMS_ENTITIES_FIX.md) - @Mention entity implementation details
- [RETRY_BEST_PRACTICES.md](/docs/best_practices/RETRY_BEST_PRACTICES.md) - Retry mechanism best practices

---

## Requirements

### Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | Post plain text messages to Teams channel via webhook | High |
| FR-02 | Post Adaptive Cards to Teams channel via webhook | High |
| FR-03 | Validate webhook URL format | High |
| FR-04 | Handle authentication modes (Anyone vs OAuth) | Medium |
| FR-05 | Build Adaptive Cards from Python data structures | High |
| FR-06 | Support common Adaptive Card elements (TextBlock, FactSet, ColumnSet, Image, Action.OpenUrl) | Medium |
| FR-07 | Track usage statistics (operation count, success rate) | Medium |

### Non-Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| NFR-01 | Retry on transient failures (429, 5xx) with exponential backoff | High |
| NFR-02 | Do NOT retry on client errors (400, 401, 403, 404) | High |
| NFR-03 | Configurable timeout (default 30s) | Medium |
| NFR-04 | Async-first design for better performance | High |
| NFR-05 | Structured logging for all operations | Medium |

---

## Design Decisions

### 1. Singleton Pattern

Following the established pattern from `ConfluenceBaseService`:

```python
class TeamsBaseService:
    _instances = {}
    _initialized_flags = {}
```

**Rationale**: Ensures connection reuse and consistent state across the application.

### 2. Configuration via ConfigurationService

All configuration is stored in `config/teams_service.yaml` and loaded via `ConfigurationService`:

```python
from qm_app.services.configuration_service import get_config_service

config = get_config_service()
teams_config = config.get_config('teams_service')
```

**Configuration File**: `config/teams_service.yaml`

```yaml
# Teams Service Configuration
teams:
  # Default webhook URL (can be overridden per call)
  default_webhook_url: ""
  
  # HTTP settings
  http:
    timeout: 30.0
    connect_timeout: 10.0
  
  # Retry settings (using qm_app/utils/retry.py)
  retry:
    max_attempts: 5
    min_wait: 0.5
    max_wait: 60.0
    jitter: 2.0
  
  # Circuit breaker settings
  circuit_breaker:
    enabled: true
    failure_threshold: 5
    recovery_timeout: 30
    half_open_max_calls: 3
  
  # Rate limiting settings
  rate_limit:
    enabled: true
    requests_per_second: 10
    burst_size: 20
  
  # Message size limit (bytes) - Teams ~28KB limit
  max_message_size: 28000
  
  # Authentication (v1: disabled, future: OAuth support)
  auth:
    enabled: false
    # Future OAuth settings (not implemented in v1)
    # oauth:
    #   tenant_id: ""
    #   client_id: ""
    #   client_secret_env: "TEAMS_OAUTH_SECRET"
```

**Rationale**: Centralized configuration management, consistent with other services.

### 3. Retry Strategy with Circuit Breaker

Use `qm_app/utils/retry.py` with circuit breaker integration:

```python
from qm_app.utils.retry import (
    api_retry,
    create_retry_decorator,
    async_circuit_breaker,
    create_circuit_breaker,
    external_api_breaker,
)

# Create Teams-specific circuit breaker
teams_breaker = create_circuit_breaker(
    name="teams_webhook",
    failure_threshold=5,
    recovery_timeout=30,
)

# Teams-specific retry decorator
teams_retry = create_retry_decorator(
    max_attempts=5,
    min_wait=0.5,
    max_wait=60.0,
    jitter=2.0,
)

# Combined resilience pattern
@async_circuit_breaker(teams_breaker)
@teams_retry
async def _post_to_webhook(...):
    ...
```

**Rationale**: Circuit breaker provides fail-fast behavior when Teams webhook is consistently failing.

### 4. Rate Limiting

Implement client-side rate limiting using token bucket algorithm:

```python
from asyncio import Semaphore
import time

class RateLimiter:
    """Token bucket rate limiter for Teams API calls."""
    
    def __init__(self, requests_per_second: float = 10, burst_size: int = 20):
        self.rate = requests_per_second
        self.burst = burst_size
        self.tokens = burst_size
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()
    
    async def acquire(self) -> None:
        """Acquire a token, waiting if necessary."""
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_update
            self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
            self.last_update = now
            
            if self.tokens < 1:
                wait_time = (1 - self.tokens) / self.rate
                await asyncio.sleep(wait_time)
                self.tokens = 0
            else:
                self.tokens -= 1
```

**Rationale**: Prevents overwhelming Power Automate endpoints, respects rate limits proactively.

### 5. Message Size Handling - Split Oversized Messages

When message exceeds ~28KB Teams limit, automatically split into multiple cards:

```python
async def post_message(self, webhook_url: str, message: str) -> List[bool]:
    """Post message, splitting if oversized."""
    # Load max message size from config (default: 28000 bytes)
    max_message_size = self._config.get('teams', {}).get('max_message_size', 28000)
    
    payload = self.build_text_message_payload(message)
    payload_size = len(json.dumps(payload).encode('utf-8'))
    
    if payload_size <= max_message_size:
        return [await self._post_single(webhook_url, payload)]
    
    # Split into multiple messages
    chunks = self._split_message(message, max_message_size)
    results = []
    for i, chunk in enumerate(chunks, 1):
        chunk_payload = self.build_text_message_payload(
            f"[{i}/{len(chunks)}] {chunk}"
        )
        results.append(await self._post_single(webhook_url, chunk_payload))
    return results
```

**Rationale**: User preference to split rather than truncate or error.

### 6. OAuth Authentication (Future-Ready Design)

**V1**: No OAuth support - uses "Anyone" trigger mode.

**Future Extension Point**:

```python
class TeamsBaseService:
    def __init__(self):
        self._auth_provider: Optional[TeamsAuthProvider] = None
    
    def set_auth_provider(self, provider: "TeamsAuthProvider") -> None:
        """Set authentication provider for tenant-restricted webhooks."""
        self._auth_provider = provider
    
    async def _get_auth_headers(self) -> Dict[str, str]:
        """Get auth headers if provider is set."""
        if self._auth_provider:
            return await self._auth_provider.get_headers()
        return {}  # No auth for "Anyone" trigger

# Future implementation
class TeamsOAuthProvider:
    """OAuth provider for tenant-restricted webhooks (not implemented in v1)."""
    async def get_headers(self) -> Dict[str, str]:
        token = await self._get_oauth_token()
        return {"Authorization": f"Bearer {token}"}
```

**Rationale**: Design allows OAuth addition without breaking changes.

### 7. HTTP Client

Use `httpx.AsyncClient` for async HTTP operations:

```python
async with httpx.AsyncClient(timeout=30.0) as client:
    response = await client.post(webhook_url, json=payload)
```

**Rationale**: Modern async HTTP library with excellent timeout handling.

---

## Test Cases

### 1. Unit Tests: Singleton Pattern

```python
# File: qm_app/services/teams_service/tests/test_teams_base_service.py

class TestTeamsBaseServiceSingleton:
    """Test singleton pattern implementation."""

    def test_singleton_returns_same_instance(self):
        """
        GIVEN: TeamsBaseService class
        WHEN: Creating multiple instances
        THEN: Return the same instance
        """
        pass

    def test_singleton_reset_creates_new_instance(self):
        """
        GIVEN: An existing TeamsBaseService instance
        WHEN: Calling close() and creating new instance
        THEN: Return a new instance
        """
        pass

    def test_subclass_has_separate_singleton(self):
        """
        GIVEN: A subclass of TeamsBaseService
        WHEN: Creating instances of both base and subclass
        THEN: Each class has its own singleton instance
        """
        pass
```

### 2. Unit Tests: Webhook URL Validation

```python
class TestWebhookURLValidation:
    """Test webhook URL validation."""

    def test_valid_powerplatform_url(self):
        """
        GIVEN: A valid Power Platform webhook URL
        WHEN: Validating the URL
        THEN: Return True / no exception raised
        """
        pass

    def test_invalid_url_missing_protocol(self):
        """
        GIVEN: A URL without https://
        WHEN: Validating the URL
        THEN: Raise ValueError with descriptive message
        """
        pass

    def test_invalid_url_wrong_domain(self):
        """
        GIVEN: A URL not from powerplatform.com
        WHEN: Validating the URL (if strict validation enabled)
        THEN: Log warning but allow the URL
        """
        pass

    def test_invalid_url_empty_string(self):
        """
        GIVEN: An empty string as webhook URL
        WHEN: Validating the URL
        THEN: Raise ValueError
        """
        pass

    def test_invalid_url_none_value(self):
        """
        GIVEN: None as webhook URL
        WHEN: Validating the URL
        THEN: Raise ValueError
        """
        pass
```

### 3. Unit Tests: Message Payload Building

```python
class TestMessagePayloadBuilding:
    """Test message payload construction."""

    def test_build_simple_text_message(self):
        """
        GIVEN: A plain text message
        WHEN: Building the payload
        THEN: Return valid Adaptive Card JSON with TextBlock
        """
        pass

    def test_build_adaptive_card_with_header(self):
        """
        GIVEN: A title and body text
        WHEN: Building Adaptive Card payload
        THEN: Return JSON with TextBlock header (Bolder, Large)
        """
        pass

    def test_build_adaptive_card_with_facts(self):
        """
        GIVEN: A dictionary of key-value pairs
        WHEN: Building Adaptive Card with FactSet
        THEN: Return JSON with properly formatted FactSet
        """
        pass

    def test_build_adaptive_card_with_action_button(self):
        """
        GIVEN: A button title and URL
        WHEN: Building Adaptive Card with OpenUrl action
        THEN: Return JSON with Action.OpenUrl element
        """
        pass

    def test_required_fields_present(self):
        """
        GIVEN: Any message payload
        WHEN: Building the payload
        THEN: Ensure type="message", contentType, version are present
        """
        pass
```

### 4. Unit Tests: Retry Mechanism

```python
class TestRetryMechanism:
    """Test retry behavior using qm_app/utils/retry.py."""

    @pytest.mark.asyncio
    async def test_retry_on_500_error(self):
        """
        GIVEN: Webhook returns 500 Internal Server Error
        WHEN: Posting message with retry enabled
        THEN: Retry up to max_attempts times
        """
        pass

    @pytest.mark.asyncio
    async def test_retry_on_503_service_unavailable(self):
        """
        GIVEN: Webhook returns 503 Service Unavailable
        WHEN: Posting message with retry enabled
        THEN: Retry with exponential backoff
        """
        pass

    @pytest.mark.asyncio
    async def test_retry_on_429_rate_limit(self):
        """
        GIVEN: Webhook returns 429 Too Many Requests
        WHEN: Posting message with retry enabled
        THEN: Retry with longer backoff (respecting Retry-After if present)
        """
        pass

    @pytest.mark.asyncio
    async def test_no_retry_on_400_bad_request(self):
        """
        GIVEN: Webhook returns 400 Bad Request
        WHEN: Posting message
        THEN: Do NOT retry, raise exception immediately
        """
        pass

    @pytest.mark.asyncio
    async def test_no_retry_on_401_unauthorized(self):
        """
        GIVEN: Webhook returns 401 Unauthorized
        WHEN: Posting message
        THEN: Do NOT retry, raise exception immediately
        """
        pass

    @pytest.mark.asyncio
    async def test_no_retry_on_403_forbidden(self):
        """
        GIVEN: Webhook returns 403 Forbidden
        WHEN: Posting message
        THEN: Do NOT retry, raise exception immediately
        """
        pass

    @pytest.mark.asyncio
    async def test_success_after_transient_failure(self):
        """
        GIVEN: Webhook fails with 503 then succeeds
        WHEN: Posting message
        THEN: Return success after retry
        """
        pass

    @pytest.mark.asyncio
    async def test_max_retries_exhausted(self):
        """
        GIVEN: Webhook consistently returns 500
        WHEN: Posting message with 3 max retries
        THEN: Raise exception after all retries exhausted
        """
        pass

    @pytest.mark.asyncio
    async def test_retry_on_connection_error(self):
        """
        GIVEN: Network connection failure
        WHEN: Posting message
        THEN: Retry on ConnectionError
        """
        pass

    @pytest.mark.asyncio
    async def test_retry_on_timeout(self):
        """
        GIVEN: Request times out
        WHEN: Posting message
        THEN: Retry on TimeoutError
        """
        pass
```

### 5. Unit Tests: Post Message

```python
class TestPostMessage:
    """Test posting messages to Teams."""

    @pytest.mark.asyncio
    async def test_post_simple_message_success(self):
        """
        GIVEN: A valid webhook URL and message text
        WHEN: Calling post_message()
        THEN: Return True, log success
        """
        pass

    @pytest.mark.asyncio
    async def test_post_adaptive_card_success(self):
        """
        GIVEN: A valid webhook URL and Adaptive Card dict
        WHEN: Calling post_adaptive_card()
        THEN: Return True, log success
        """
        pass

    @pytest.mark.asyncio
    async def test_post_message_with_invalid_webhook(self):
        """
        GIVEN: An invalid webhook URL
        WHEN: Calling post_message()
        THEN: Raise ValueError before making HTTP request
        """
        pass

    @pytest.mark.asyncio
    async def test_post_increments_operation_count(self):
        """
        GIVEN: A successful post operation
        WHEN: Checking usage stats
        THEN: Operation count is incremented
        """
        pass
```

### 6. Unit Tests: Usage Statistics

```python
class TestUsageStatistics:
    """Test usage statistics tracking."""

    def test_get_usage_stats_returns_expected_fields(self):
        """
        GIVEN: An initialized service
        WHEN: Calling get_usage_stats()
        THEN: Return dict with operations_count, duration_seconds, etc.
        """
        pass

    def test_operation_count_increments_on_success(self):
        """
        GIVEN: Initial operation count of 0
        WHEN: Posting a successful message
        THEN: Operation count becomes 1
        """
        pass

    def test_operations_per_second_calculated_correctly(self):
        """
        GIVEN: 10 operations over 5 seconds
        WHEN: Calling get_usage_stats()
        THEN: operations_per_second equals 2.0
        """
        pass
```

### 7. Integration Tests

```python
class TestTeamsIntegration:
    """Integration tests (require actual webhook or mock server)."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_post_to_real_webhook(self):
        """
        GIVEN: A real Power Automate webhook URL (from env)
        WHEN: Posting a test message
        THEN: Message appears in Teams channel
        
        Note: Skip if TEAMS_WEBHOOK_URL env var not set
        """
        pass

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_post_adaptive_card_to_real_webhook(self):
        """
        GIVEN: A real webhook URL
        WHEN: Posting an Adaptive Card with FactSet
        THEN: Card renders correctly in Teams
        """
        pass
```

### 8. Edge Case Tests

```python
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_empty_message_text(self):
        """
        GIVEN: Empty string as message text
        WHEN: Calling post_message()
        THEN: Raise ValueError
        """
        pass

    @pytest.mark.asyncio
    async def test_very_long_message_splits_into_multiple(self):
        """
        GIVEN: Message text exceeding 28KB (Teams limit)
        WHEN: Calling post_message()
        THEN: Automatically split into multiple messages with [1/N] prefix
        """
        pass

    @pytest.mark.asyncio
    async def test_message_split_returns_list_of_results(self):
        """
        GIVEN: Message that splits into 3 parts
        WHEN: Calling post_message()
        THEN: Return list of 3 boolean results
        """
        pass

    @pytest.mark.asyncio
    async def test_special_characters_in_message(self):
        """
        GIVEN: Message with special chars (emojis, unicode, newlines)
        WHEN: Calling post_message()
        THEN: Characters are properly escaped in JSON
        """
        pass

    @pytest.mark.asyncio
    async def test_concurrent_posts(self):
        """
        GIVEN: Multiple concurrent post_message calls
        WHEN: Awaiting all tasks
        THEN: All messages posted successfully, no race conditions
        """
        pass
```

### 9. Circuit Breaker Tests

```python
class TestCircuitBreaker:
    """Test circuit breaker integration."""

    @pytest.mark.asyncio
    async def test_circuit_opens_after_consecutive_failures(self):
        """
        GIVEN: 5 consecutive failures (failure_threshold=5)
        WHEN: Making another request
        THEN: Circuit breaker is OPEN, raises CircuitBreakerOpenError immediately
        """
        pass

    @pytest.mark.asyncio
    async def test_circuit_half_open_after_recovery_timeout(self):
        """
        GIVEN: Circuit is OPEN
        WHEN: Waiting for recovery_timeout (30s)
        THEN: Circuit moves to HALF_OPEN, allows test request
        """
        pass

    @pytest.mark.asyncio
    async def test_circuit_closes_on_success_in_half_open(self):
        """
        GIVEN: Circuit is HALF_OPEN
        WHEN: Request succeeds
        THEN: Circuit moves to CLOSED, normal operation resumes
        """
        pass

    @pytest.mark.asyncio
    async def test_circuit_breaker_respects_config(self):
        """
        GIVEN: Custom circuit breaker config in teams_service.yaml
        WHEN: Initializing service
        THEN: Circuit breaker uses configured thresholds
        """
        pass
```

### 10. Rate Limiter Tests

```python
class TestRateLimiter:
    """Test token bucket rate limiter."""

    @pytest.mark.asyncio
    async def test_rate_limiter_allows_burst(self):
        """
        GIVEN: Rate limiter with burst_size=20
        WHEN: Making 20 immediate requests
        THEN: All 20 requests proceed without delay
        """
        pass

    @pytest.mark.asyncio
    async def test_rate_limiter_throttles_after_burst(self):
        """
        GIVEN: Burst capacity exhausted
        WHEN: Making additional request
        THEN: Request waits until token available
        """
        pass

    @pytest.mark.asyncio
    async def test_rate_limiter_replenishes_over_time(self):
        """
        GIVEN: Empty token bucket
        WHEN: Waiting for 1/rate seconds
        THEN: One token is replenished
        """
        pass

    @pytest.mark.asyncio
    async def test_rate_limiter_disabled_in_config(self):
        """
        GIVEN: rate_limit.enabled=false in config
        WHEN: Making unlimited requests
        THEN: No throttling applied
        """
        pass
```

### 11. Configuration Tests

```python
class TestConfiguration:
    """Test ConfigurationService integration."""

    def test_loads_config_from_yaml(self):
        """
        GIVEN: config/teams_service.yaml exists
        WHEN: Initializing service
        THEN: Configuration is loaded correctly
        """
        pass

    def test_uses_default_values_when_config_missing(self):
        """
        GIVEN: config/teams_service.yaml does not exist
        WHEN: Initializing service
        THEN: Use sensible defaults without error
        """
        pass

    def test_reload_config_updates_settings(self):
        """
        GIVEN: Running service
        WHEN: Calling reload_config()
        THEN: New configuration values are applied
        """
        pass

    def test_invalid_config_raises_error(self):
        """
        GIVEN: Invalid YAML syntax in config file
        WHEN: Initializing service
        THEN: Raise ConfigurationError with helpful message
        """
        pass
```


---

## Stub Functions

### File: `qm_app/services/teams_service/teams_base_service.py`

```python
"""
Teams Base Service

Singleton base service for posting messages and Adaptive Cards to Microsoft Teams
channels using Power Automate webhook triggers.

Features:
    - Singleton pattern for connection reuse
    - Async HTTP operations using httpx
    - Retry with exponential backoff using qm_app/utils/retry.py
    - Adaptive Card builder helpers
    - Usage statistics tracking

Usage:
    from qm_app.services.teams_service import TeamsBaseService

    service = TeamsBaseService()
    await service.post_message(
        webhook_url="https://...",
        message="Hello from QM App!"
    )

See Also:
    - docs/TEAMS_WEBHOOK_POSTING.md for webhook documentation
    - qm_app/utils/retry.py for retry mechanism
"""

import asyncio
import time
from typing import Any, Dict, List, Optional, Union

import httpx

from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import (
    api_retry,
    create_retry_decorator,
    NON_RETRIABLE_STATUS_CODES,
    RETRIABLE_STATUS_CODES,
)

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Custom Exceptions
# =============================================================================

class TeamsWebhookError(Exception):
    """Base exception for Teams webhook errors."""
    pass


class TeamsWebhookValidationError(TeamsWebhookError):
    """Raised when webhook URL or payload validation fails."""
    pass


class TeamsWebhookPostError(TeamsWebhookError):
    """Raised when posting to webhook fails after all retries."""
    pass


# =============================================================================
# Retry Configuration
# =============================================================================

# Teams-specific retry decorator following api_retry pattern
teams_retry = create_retry_decorator(
    max_attempts=5,
    min_wait=0.5,
    max_wait=60.0,
    jitter=2.0,
)


# =============================================================================
# TeamsBaseService
# =============================================================================

class TeamsBaseService:
    """
    Singleton service for Microsoft Teams webhook integration.

    Uses Power Automate webhook triggers to post messages and Adaptive Cards
    to Teams channels.

    Attributes:
        _instances: Class-level dict for singleton pattern
        _initialized_flags: Track initialization state per class

    Example:
        service = TeamsBaseService()
        await service.post_message(
            webhook_url="https://...",
            message="Hello, Teams!"
        )
    """

    _instances: Dict[type, "TeamsBaseService"] = {}
    _initialized_flags: Dict[type, bool] = {}

    # -------------------------------------------------------------------------
    # Singleton Pattern
    # -------------------------------------------------------------------------

    def __new__(cls) -> "TeamsBaseService":
        """
        Implement singleton pattern to ensure single instance per class.

        Returns:
            The singleton instance of this class.
        """
        # TODO: Implement - follow ConfluenceBaseService pattern
        pass

    def __init__(self) -> None:
        """
        Initialize the Teams service.

        Sets up:
            - Created timestamp for usage stats
            - Operation counter
            - Logger instance
        """
        # TODO: Implement initialization logic
        pass

    # -------------------------------------------------------------------------
    # Lifecycle Management
    # -------------------------------------------------------------------------

    def close(self) -> None:
        """
        Close the service and log usage statistics.

        Resets singleton state for this specific class.
        """
        # TODO: Implement - follow ConfluenceBaseService.close() pattern
        pass

    def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get usage statistics for monitoring purposes.

        Returns:
            Dictionary with:
                - operations_count: Total operations performed
                - success_count: Successful operations
                - failure_count: Failed operations
                - duration_seconds: Time since initialization
                - operations_per_second: Average operation rate
                - is_initialized: Initialization status
        """
        # TODO: Implement - follow existing pattern
        pass

    # -------------------------------------------------------------------------
    # URL Validation
    # -------------------------------------------------------------------------

    def validate_webhook_url(self, webhook_url: str) -> bool:
        """
        Validate the webhook URL format.

        Args:
            webhook_url: The Power Automate webhook URL to validate.

        Returns:
            True if valid.

        Raises:
            TeamsWebhookValidationError: If URL is invalid.

        Validation rules:
            - Must not be None or empty
            - Must start with https://
            - Logs warning if not from powerplatform.com (but allows it)
        """
        # TODO: Implement URL validation
        pass

    # -------------------------------------------------------------------------
    # Payload Building
    # -------------------------------------------------------------------------

    def build_text_message_payload(self, text: str) -> Dict[str, Any]:
        """
        Build a simple text message payload for Teams.

        Args:
            text: The message text to send.

        Returns:
            Dict with Adaptive Card JSON structure.

        Raises:
            TeamsWebhookValidationError: If text is empty.

        Example output:
            {
                "type": "message",
                "attachments": [{
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.2",
                        "body": [{"type": "TextBlock", "text": "...", "wrap": true}]
                    }
                }]
            }
        """
        # TODO: Implement payload building
        pass

    def build_adaptive_card_payload(
        self,
        body: List[Dict[str, Any]],
        actions: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Build an Adaptive Card payload with custom body and actions.

        Args:
            body: List of Adaptive Card body elements.
            actions: Optional list of Adaptive Card actions.

        Returns:
            Dict with complete Adaptive Card JSON structure.

        Example:
            payload = service.build_adaptive_card_payload(
                body=[
                    {"type": "TextBlock", "text": "Title", "weight": "Bolder"},
                    {"type": "FactSet", "facts": [{"title": "Key", "value": "Val"}]}
                ],
                actions=[
                    {"type": "Action.OpenUrl", "title": "View", "url": "https://..."}
                ]
            )
        """
        # TODO: Implement payload building
        pass

    # -------------------------------------------------------------------------
    # Adaptive Card Element Builders (Dataclass + Fluent API)
    # -------------------------------------------------------------------------
    # See separate file: adaptive_card_elements.py


# =============================================================================
# Adaptive Card Elements (Dataclass + Fluent API Pattern)
# =============================================================================
# File: qm_app/services/teams_service/adaptive_card_elements.py

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Literal
from enum import Enum


class TextWeight(str, Enum):
    """Adaptive Card TextBlock weight options."""
    DEFAULT = "Default"
    LIGHTER = "Lighter"
    BOLDER = "Bolder"


class TextSize(str, Enum):
    """Adaptive Card TextBlock size options."""
    DEFAULT = "Default"
    SMALL = "Small"
    MEDIUM = "Medium"
    LARGE = "Large"
    EXTRA_LARGE = "ExtraLarge"


class TextColor(str, Enum):
    """Adaptive Card TextBlock color options."""
    DEFAULT = "Default"
    DARK = "Dark"
    LIGHT = "Light"
    ACCENT = "Accent"
    GOOD = "Good"
    WARNING = "Warning"
    ATTENTION = "Attention"


class ImageSize(str, Enum):
    """Adaptive Card Image size options."""
    AUTO = "Auto"
    STRETCH = "Stretch"
    SMALL = "Small"
    MEDIUM = "Medium"
    LARGE = "Large"


@dataclass
class TextBlock:
    """
    Adaptive Card TextBlock element with fluent API.
    
    Usage (Fluent API):
        text_block = (
            TextBlock("Hello World")
            .bold()
            .large()
            .accent()
            .no_wrap()
            .build()
        )
    
    Usage (Direct):
        text_block = TextBlock(
            text="Hello",
            weight=TextWeight.BOLDER,
            size=TextSize.LARGE
        ).build()
    """
    text: str
    weight: Optional[TextWeight] = None
    size: Optional[TextSize] = None
    color: Optional[TextColor] = None
    wrap: bool = True
    is_subtle: bool = False
    max_lines: Optional[int] = None
    
    # Fluent API methods
    def bold(self) -> "TextBlock":
        """Set weight to Bolder."""
        self.weight = TextWeight.BOLDER
        return self
    
    def light(self) -> "TextBlock":
        """Set weight to Lighter."""
        self.weight = TextWeight.LIGHTER
        return self
    
    def small(self) -> "TextBlock":
        """Set size to Small."""
        self.size = TextSize.SMALL
        return self
    
    def medium(self) -> "TextBlock":
        """Set size to Medium."""
        self.size = TextSize.MEDIUM
        return self
    
    def large(self) -> "TextBlock":
        """Set size to Large."""
        self.size = TextSize.LARGE
        return self
    
    def extra_large(self) -> "TextBlock":
        """Set size to ExtraLarge."""
        self.size = TextSize.EXTRA_LARGE
        return self
    
    def accent(self) -> "TextBlock":
        """Set color to Accent."""
        self.color = TextColor.ACCENT
        return self
    
    def warning(self) -> "TextBlock":
        """Set color to Warning."""
        self.color = TextColor.WARNING
        return self
    
    def attention(self) -> "TextBlock":
        """Set color to Attention (red)."""
        self.color = TextColor.ATTENTION
        return self
    
    def good(self) -> "TextBlock":
        """Set color to Good (green)."""
        self.color = TextColor.GOOD
        return self
    
    def subtle(self) -> "TextBlock":
        """Make text subtle."""
        self.is_subtle = True
        return self
    
    def no_wrap(self) -> "TextBlock":
        """Disable text wrapping."""
        self.wrap = False
        return self
    
    def with_max_lines(self, lines: int) -> "TextBlock":
        """Set maximum lines."""
        self.max_lines = lines
        return self
    
    def build(self) -> Dict[str, Any]:
        """Build the TextBlock dict for Adaptive Card JSON."""
        result: Dict[str, Any] = {
            "type": "TextBlock",
            "text": self.text,
            "wrap": self.wrap,
        }
        if self.weight:
            result["weight"] = self.weight.value
        if self.size:
            result["size"] = self.size.value
        if self.color:
            result["color"] = self.color.value
        if self.is_subtle:
            result["isSubtle"] = True
        if self.max_lines:
            result["maxLines"] = self.max_lines
        return result


@dataclass
class FactSet:
    """
    Adaptive Card FactSet element.
    
    Usage:
        facts = (
            FactSet()
            .add("Status", "Active")
            .add("Priority", "High")
            .add("Assignee", "John Doe")
            .build()
        )
        
        # Or from dict
        facts = FactSet.from_dict({"Status": "Active", "Priority": "High"}).build()
    """
    facts: List[Dict[str, str]] = field(default_factory=list)
    
    def add(self, title: str, value: str) -> "FactSet":
        """Add a fact (key-value pair)."""
        self.facts.append({"title": title, "value": value})
        return self
    
    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> "FactSet":
        """Create FactSet from dictionary."""
        instance = cls()
        for title, value in data.items():
            instance.add(title, str(value))
        return instance
    
    def build(self) -> Dict[str, Any]:
        """Build the FactSet dict for Adaptive Card JSON."""
        return {
            "type": "FactSet",
            "facts": self.facts,
        }


@dataclass
class ActionOpenUrl:
    """
    Adaptive Card Action.OpenUrl element.
    
    Usage:
        action = ActionOpenUrl("View in JIRA", "https://jira.example.com/browse/ABC-123").build()
    """
    title: str
    url: str
    
    def build(self) -> Dict[str, Any]:
        """Build the Action.OpenUrl dict."""
        return {
            "type": "Action.OpenUrl",
            "title": self.title,
            "url": self.url,
        }


@dataclass 
class Image:
    """
    Adaptive Card Image element with fluent API.
    
    Usage:
        image = Image("https://example.com/logo.png").medium().with_alt("Logo").build()
    """
    url: str
    size: ImageSize = ImageSize.MEDIUM
    alt_text: Optional[str] = None
    
    def small(self) -> "Image":
        self.size = ImageSize.SMALL
        return self
    
    def medium(self) -> "Image":
        self.size = ImageSize.MEDIUM
        return self
    
    def large(self) -> "Image":
        self.size = ImageSize.LARGE
        return self
    
    def auto(self) -> "Image":
        self.size = ImageSize.AUTO
        return self
    
    def stretch(self) -> "Image":
        self.size = ImageSize.STRETCH
        return self
    
    def with_alt(self, text: str) -> "Image":
        self.alt_text = text
        return self
    
    def build(self) -> Dict[str, Any]:
        """Build the Image dict."""
        result: Dict[str, Any] = {
            "type": "Image",
            "url": self.url,
            "size": self.size.value,
        }
        if self.alt_text:
            result["altText"] = self.alt_text
        return result


@dataclass
class Column:
    """
    Adaptive Card Column element.
    
    Usage:
        column = Column().width("auto").add_item(TextBlock("Left").build()).build()
    """
    items: List[Dict[str, Any]] = field(default_factory=list)
    _width: str = "stretch"
    
    def width(self, value: str) -> "Column":
        """Set column width ('auto', 'stretch', or pixel value)."""
        self._width = value
        return self
    
    def add_item(self, item: Dict[str, Any]) -> "Column":
        """Add an element to the column."""
        self.items.append(item)
        return self
    
    def build(self) -> Dict[str, Any]:
        """Build the Column dict."""
        return {
            "type": "Column",
            "width": self._width,
            "items": self.items,
        }


@dataclass
class ColumnSet:
    """
    Adaptive Card ColumnSet element.
    
    Usage:
        column_set = (
            ColumnSet()
            .add_column(Column().width("auto").add_item(TextBlock("Left").build()))
            .add_column(Column().add_item(TextBlock("Right").build()))
            .build()
        )
    """
    columns: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_column(self, column: "Column") -> "ColumnSet":
        """Add a column."""
        self.columns.append(column.build())
        return self
    
    def build(self) -> Dict[str, Any]:
        """Build the ColumnSet dict."""
        return {
            "type": "ColumnSet",
            "columns": self.columns,
        }


# =============================================================================
# Usage Examples
# =============================================================================
#
# # Fluent API - clean and readable
# card_body = [
#     TextBlock("Customer Defects Report").bold().large().build(),
#     TextBlock("Weekly Summary").subtle().build(),
#     FactSet.from_dict({
#         "Total Issues": "15",
#         "Critical": "3",
#         "High": "5",
#     }).build(),
#     ColumnSet()
#         .add_column(Column().width("auto").add_item(Image("https://...").small().build()))
#         .add_column(Column().add_item(TextBlock("Description").build()))
#         .build(),
# ]
#
# card_actions = [
#     ActionOpenUrl("View in JIRA", "https://jira.example.com").build(),
# ]
#

    # -------------------------------------------------------------------------
    # HTTP Operations
    # -------------------------------------------------------------------------

    @teams_retry
    async def _post_to_webhook(
        self,
        webhook_url: str,
        payload: Dict[str, Any],
        timeout: float = 30.0,
    ) -> httpx.Response:
        """
        Internal method to POST payload to webhook with retry.

        Uses @teams_retry decorator for automatic retry on transient failures.

        Args:
            webhook_url: The webhook URL.
            payload: The JSON payload to send.
            timeout: Request timeout in seconds.

        Returns:
            httpx.Response object.

        Raises:
            httpx.HTTPStatusError: If response has non-2xx status after retries.
            httpx.RequestError: If request fails after retries.
        """
        # TODO: Implement - use httpx.AsyncClient
        pass

    # -------------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------------

    async def post_message(
        self,
        webhook_url: str,
        message: str,
        timeout: float = 30.0,
    ) -> bool:
        """
        Post a simple text message to Teams channel.

        Args:
            webhook_url: Power Automate webhook URL.
            message: Text message to post.
            timeout: Request timeout in seconds.

        Returns:
            True if message posted successfully.

        Raises:
            TeamsWebhookValidationError: If URL or message is invalid.
            TeamsWebhookPostError: If posting fails after all retries.

        Example:
            success = await service.post_message(
                webhook_url="https://...",
                message="Build completed successfully!"
            )
        """
        # TODO: Implement
        pass

    async def post_adaptive_card(
        self,
        webhook_url: str,
        card_body: List[Dict[str, Any]],
        card_actions: Optional[List[Dict[str, Any]]] = None,
        timeout: float = 30.0,
    ) -> bool:
        """
        Post an Adaptive Card to Teams channel.

        Args:
            webhook_url: Power Automate webhook URL.
            card_body: List of Adaptive Card body elements.
            card_actions: Optional list of Adaptive Card actions.
            timeout: Request timeout in seconds.

        Returns:
            True if card posted successfully.

        Raises:
            TeamsWebhookValidationError: If URL or card is invalid.
            TeamsWebhookPostError: If posting fails after all retries.

        Example:
            success = await service.post_adaptive_card(
                webhook_url="https://...",
                card_body=[
                    TeamsBaseService.create_text_block("Report", weight="Bolder", size="Large"),
                    TeamsBaseService.create_fact_set({"Total": "15", "Critical": "3"}),
                ],
                card_actions=[
                    TeamsBaseService.create_action_open_url("View in JIRA", "https://jira...")
                ]
            )
        """
        # TODO: Implement
        pass

    async def post_payload(
        self,
        webhook_url: str,
        payload: Dict[str, Any],
        timeout: float = 30.0,
    ) -> bool:
        """
        Post a raw payload to Teams channel.

        Use this for custom/pre-built payloads.

        Args:
            webhook_url: Power Automate webhook URL.
            payload: Complete message payload.
            timeout: Request timeout in seconds.

        Returns:
            True if posted successfully.

        Raises:
            TeamsWebhookValidationError: If URL is invalid.
            TeamsWebhookPostError: If posting fails after all retries.
        """
        # TODO: Implement
        pass
```

### File: `qm_app/services/teams_service/__init__.py`

```python
"""
Teams Service Package

Provides services for Microsoft Teams integration via Power Automate webhooks.

Usage:
    from qm_app.services.teams_service import TeamsBaseService

    service = TeamsBaseService()
    await service.post_message(webhook_url="...", message="Hello!")
"""

from qm_app.services.teams_service.teams_base_service import (
    TeamsBaseService,
    TeamsWebhookError,
    TeamsWebhookValidationError,
    TeamsWebhookPostError,
)

__all__ = [
    "TeamsBaseService",
    "TeamsWebhookError",
    "TeamsWebhookValidationError",
    "TeamsWebhookPostError",
]
```

### File: `qm_app/services/teams_service/tests/__init__.py`

```python
"""
Teams Service Tests Package
"""
```

### File: `qm_app/services/teams_service/tests/test_teams_base_service.py`

```python
"""
Unit tests for TeamsBaseService

Run with: pytest qm_app/services/teams_service/tests/test_teams_base_service.py -v
"""

import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

import httpx

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.services.teams_service import (
    TeamsBaseService,
    TeamsWebhookValidationError,
    TeamsWebhookPostError,
)


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def reset_singleton():
    """Reset singleton state before and after each test."""
    TeamsBaseService._instances.clear()
    TeamsBaseService._initialized_flags.clear()
    yield
    TeamsBaseService._instances.clear()
    TeamsBaseService._initialized_flags.clear()


@pytest.fixture
def valid_webhook_url():
    """Provide a valid webhook URL for testing."""
    return (
        "https://default901c038b46384259b115c1753c7735.aa.environment.api.powerplatform.com:443"
        "/powerautomate/automations/direct/workflows/2cf117cd92574428bce8b138e7b5ff60"
        "/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0"
        "&sig=test-signature"
    )


@pytest.fixture
def mock_httpx_response_success():
    """Mock successful httpx response."""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 200
    response.is_success = True
    response.raise_for_status = MagicMock()
    return response


@pytest.fixture
def mock_httpx_response_500():
    """Mock 500 error response."""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 500
    response.is_success = False
    
    def raise_for_status():
        raise httpx.HTTPStatusError(
            "Internal Server Error",
            request=MagicMock(),
            response=response
        )
    response.raise_for_status = raise_for_status
    return response


# =============================================================================
# Singleton Pattern Tests
# =============================================================================

class TestTeamsBaseServiceSingleton:
    """Test singleton pattern implementation."""

    def test_singleton_returns_same_instance(self, reset_singleton):
        """Test that multiple instantiations return same instance."""
        # TODO: Implement test
        pass

    def test_singleton_reset_creates_new_instance(self, reset_singleton):
        """Test that close() resets singleton."""
        # TODO: Implement test
        pass

    def test_subclass_has_separate_singleton(self, reset_singleton):
        """Test that subclasses have their own singleton."""
        # TODO: Implement test
        pass


# =============================================================================
# Webhook URL Validation Tests
# =============================================================================

class TestWebhookURLValidation:
    """Test webhook URL validation."""

    def test_valid_powerplatform_url(self, reset_singleton, valid_webhook_url):
        """Test validation of valid Power Platform URL."""
        # TODO: Implement test
        pass

    def test_invalid_url_missing_protocol(self, reset_singleton):
        """Test that URL without https:// raises error."""
        # TODO: Implement test
        pass

    def test_invalid_url_empty_string(self, reset_singleton):
        """Test that empty string raises error."""
        # TODO: Implement test
        pass

    def test_invalid_url_none_value(self, reset_singleton):
        """Test that None raises error."""
        # TODO: Implement test
        pass


# =============================================================================
# Message Payload Building Tests
# =============================================================================

class TestMessagePayloadBuilding:
    """Test message payload construction."""

    def test_build_simple_text_message(self, reset_singleton):
        """Test building simple text message payload."""
        # TODO: Implement test
        pass

    def test_build_adaptive_card_with_header(self, reset_singleton):
        """Test building Adaptive Card with header."""
        # TODO: Implement test
        pass

    def test_build_adaptive_card_with_facts(self, reset_singleton):
        """Test building Adaptive Card with FactSet."""
        # TODO: Implement test
        pass

    def test_required_fields_present(self, reset_singleton):
        """Test that required fields are in payload."""
        # TODO: Implement test
        pass


# =============================================================================
# Retry Mechanism Tests
# =============================================================================

class TestRetryMechanism:
    """Test retry behavior using qm_app/utils/retry.py."""

    @pytest.mark.asyncio
    async def test_retry_on_500_error(self, reset_singleton, valid_webhook_url):
        """Test retry on 500 Internal Server Error."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_retry_on_503_service_unavailable(self, reset_singleton, valid_webhook_url):
        """Test retry on 503 Service Unavailable."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_retry_on_429_rate_limit(self, reset_singleton, valid_webhook_url):
        """Test retry on 429 Too Many Requests."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_no_retry_on_400_bad_request(self, reset_singleton, valid_webhook_url):
        """Test NO retry on 400 Bad Request."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_no_retry_on_401_unauthorized(self, reset_singleton, valid_webhook_url):
        """Test NO retry on 401 Unauthorized."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_no_retry_on_403_forbidden(self, reset_singleton, valid_webhook_url):
        """Test NO retry on 403 Forbidden."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_success_after_transient_failure(self, reset_singleton, valid_webhook_url):
        """Test success after transient failures."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_max_retries_exhausted(self, reset_singleton, valid_webhook_url):
        """Test exception raised after max retries."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_retry_on_connection_error(self, reset_singleton, valid_webhook_url):
        """Test retry on ConnectionError."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_retry_on_timeout(self, reset_singleton, valid_webhook_url):
        """Test retry on TimeoutError."""
        # TODO: Implement test
        pass


# =============================================================================
# Post Message Tests
# =============================================================================

class TestPostMessage:
    """Test posting messages to Teams."""

    @pytest.mark.asyncio
    async def test_post_simple_message_success(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test successful simple message post."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_post_adaptive_card_success(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test successful Adaptive Card post."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_post_message_with_invalid_webhook(self, reset_singleton):
        """Test posting with invalid webhook URL."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_post_increments_operation_count(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test that posting increments operation count."""
        # TODO: Implement test
        pass


# =============================================================================
# Usage Statistics Tests
# =============================================================================

class TestUsageStatistics:
    """Test usage statistics tracking."""

    def test_get_usage_stats_returns_expected_fields(self, reset_singleton):
        """Test that usage stats has expected fields."""
        # TODO: Implement test
        pass

    def test_operation_count_increments_on_success(self, reset_singleton):
        """Test operation count incrementation."""
        # TODO: Implement test
        pass


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_empty_message_text(self, reset_singleton, valid_webhook_url):
        """Test empty message raises error."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_special_characters_in_message(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test special characters are handled."""
        # TODO: Implement test
        pass

    @pytest.mark.asyncio
    async def test_concurrent_posts(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test concurrent posting."""
        # TODO: Implement test
        pass


# =============================================================================
# Adaptive Card Helper Tests
# =============================================================================

class TestAdaptiveCardHelpers:
    """Test Adaptive Card builder helper methods."""

    def test_create_text_block_default(self):
        """Test creating TextBlock with defaults."""
        # TODO: Implement test
        pass

    def test_create_text_block_with_styling(self):
        """Test creating styled TextBlock."""
        # TODO: Implement test
        pass

    def test_create_fact_set(self):
        """Test creating FactSet from dict."""
        # TODO: Implement test
        pass

    def test_create_action_open_url(self):
        """Test creating Action.OpenUrl."""
        # TODO: Implement test
        pass

    def test_create_column_set(self):
        """Test creating ColumnSet."""
        # TODO: Implement test
        pass

    def test_create_image(self):
        """Test creating Image element."""
        # TODO: Implement test
        pass
```

---

## Dependencies

### Required Packages

| Package | Purpose | Version |
|---------|---------|---------|
| `httpx` | Async HTTP client | >=0.24.0 |
| `tenacity` | Retry mechanism (via qm_app/utils/retry.py) | >=8.0.0 |
| `pybreaker` | Circuit breaker (via qm_app/utils/circuit_breaker.py) | >=0.7.0 |
| `pyyaml` | YAML configuration parsing | >=6.0 |
| `pytest` | Testing framework | >=7.0.0 |
| `pytest-asyncio` | Async test support | >=0.21.0 |

### Internal Dependencies

| Module | Purpose |
|--------|---------|
| `qm_app/utils/retry.py` | Retry decorators, circuit breaker integration |
| `qm_app/utils/logger.py` | Logging infrastructure |
| `qm_app/services/configuration_service` | YAML configuration loading |

### Configuration Files

| File | Purpose |
|------|---------|
| `config/teams_service.yaml` | Teams service configuration (NEW) |

---

## Changelog

| Date | Version | Description |
|------|---------|-------------|
| 2026-01-08 | 0.1.0 | Initial implementation plan created |
| 2026-01-08 | 0.2.0 | Updated based on user feedback: ConfigurationService, circuit breaker, rate limiting, message splitting, fluent API for Adaptive Card elements |

---

## Resolved Design Decisions

The following questions have been resolved:

| # | Question | Decision |
|---|----------|----------|
| 1 | **OAuth Token Support** | ❌ Not in v1. Design is extensible via `TeamsAuthProvider` interface for future OAuth support. |
| 2 | **Message Size Limit** | ✅ Split oversized messages into multiple cards with `[1/N]` prefix. |
| 3 | **Configuration Storage** | ✅ Use `config/teams_service.yaml` via `ConfigurationService`. |
| 4 | **Circuit Breaker** | ✅ Integrate with `qm_app/utils/retry.py` circuit breaker pattern. |
| 5 | **Rate Limiting** | ✅ Implement client-side token bucket rate limiter. |
| 6 | **Adaptive Card Helpers** | ✅ Use dataclass + fluent API pattern (e.g., `TextBlock("Hi").bold().large().build()`). |

---

## Files to Create

| File | Description |
|------|-------------|
| `qm_app/services/teams_service/__init__.py` | Package exports |
| `qm_app/services/teams_service/teams_base_service.py` | Main service class |
| `qm_app/services/teams_service/adaptive_card_elements.py` | Dataclass Adaptive Card builders |
| `qm_app/services/teams_service/rate_limiter.py` | Token bucket rate limiter |
| `qm_app/services/teams_service/tests/__init__.py` | Test package |
| `qm_app/services/teams_service/tests/test_teams_base_service.py` | Unit tests |
| `qm_app/services/teams_service/tests/test_adaptive_card_elements.py` | Adaptive Card element tests |
| `qm_app/services/teams_service/tests/test_rate_limiter.py` | Rate limiter tests |
| `config/teams_service.yaml` | Service configuration |

---

**Status**: ✅ Design approved - Ready for implementation

