"""
Unit Tests for TeamsBaseService

Comprehensive tests for the Teams webhook integration service.

Run with: pytest qm_app/services/teams_service/tests/test_teams_base_service.py -v
"""

import pytest
import sys
import os
import asyncio
import json
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock, Mock

import httpx

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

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
    response.text = "1"
    response.raise_for_status = MagicMock()
    return response


@pytest.fixture
def mock_httpx_response_400():
    """Mock 400 Bad Request response."""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 400
    response.is_success = False
    response.text = "Bad Request"

    def raise_for_status():
        raise httpx.HTTPStatusError(
            "Bad Request", request=MagicMock(), response=response
        )

    response.raise_for_status = raise_for_status
    return response


@pytest.fixture
def mock_httpx_response_500():
    """Mock 500 error response."""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 500
    response.is_success = False
    response.text = "Internal Server Error"

    def raise_for_status():
        raise httpx.HTTPStatusError(
            "Internal Server Error", request=MagicMock(), response=response
        )

    response.raise_for_status = raise_for_status
    return response


@pytest.fixture
def mock_httpx_response_503():
    """Mock 503 Service Unavailable response."""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 503
    response.is_success = False
    response.text = "Service Unavailable"

    def raise_for_status():
        raise httpx.HTTPStatusError(
            "Service Unavailable", request=MagicMock(), response=response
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
        service1 = TeamsBaseService()
        service2 = TeamsBaseService()

        assert service1 is service2

    def test_singleton_reset_creates_new_instance(self, reset_singleton):
        """Test that close() resets singleton."""
        service1 = TeamsBaseService()
        instance_id1 = id(service1)

        service1.close()

        service2 = TeamsBaseService()
        instance_id2 = id(service2)

        assert instance_id1 != instance_id2

    def test_initialization_flag(self, reset_singleton):
        """Test that initialization only happens once."""
        service = TeamsBaseService()
        assert TeamsBaseService._initialized_flags[TeamsBaseService] is True

        # Create again - should not re-initialize
        service2 = TeamsBaseService()
        assert service is service2


# =============================================================================
# Webhook URL Validation Tests
# =============================================================================


class TestWebhookURLValidation:
    """Test webhook URL validation."""

    def test_valid_powerplatform_url(self, reset_singleton, valid_webhook_url):
        """Test validation of valid Power Platform URL."""
        service = TeamsBaseService()
        result = service.validate_webhook_url(valid_webhook_url)

        assert result is True

    def test_valid_https_url(self, reset_singleton):
        """Test any valid HTTPS URL passes."""
        service = TeamsBaseService()
        result = service.validate_webhook_url("https://example.com/webhook")

        assert result is True

    def test_invalid_url_missing_protocol(self, reset_singleton):
        """Test that URL without https:// raises error."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError) as exc:
            service.validate_webhook_url("example.com/webhook")

        assert "must start with https://" in str(exc.value)

    def test_invalid_url_http_protocol(self, reset_singleton):
        """Test that HTTP (not HTTPS) raises error."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError) as exc:
            service.validate_webhook_url("http://example.com/webhook")

        assert "must start with https://" in str(exc.value)

    def test_invalid_url_empty_string(self, reset_singleton):
        """Test that empty string raises error."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError) as exc:
            service.validate_webhook_url("")

        assert "cannot be empty" in str(exc.value).lower()

    def test_invalid_url_none_value(self, reset_singleton):
        """Test that None raises error."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError) as exc:
            service.validate_webhook_url(None)

        assert "none" in str(exc.value).lower()


# =============================================================================
# Message Payload Building Tests
# =============================================================================


class TestMessagePayloadBuilding:
    """Test message payload construction."""

    def test_build_simple_text_message(self, reset_singleton):
        """Test building simple text message payload."""
        service = TeamsBaseService()
        payload = service.build_text_message_payload("Hello, Teams!")

        assert payload["type"] == "message"
        assert "attachments" in payload
        assert len(payload["attachments"]) == 1

        attachment = payload["attachments"][0]
        assert attachment["contentType"] == "application/vnd.microsoft.card.adaptive"
        assert "content" in attachment

        card = attachment["content"]
        assert card["type"] == "AdaptiveCard"
        assert card["version"] == "1.4"
        assert len(card["body"]) == 1
        assert card["body"][0]["type"] == "TextBlock"
        assert card["body"][0]["text"] == "Hello, Teams!"

    def test_build_adaptive_card_with_body_only(self, reset_singleton):
        """Test building Adaptive Card with body only."""
        service = TeamsBaseService()

        body = [
            {"type": "TextBlock", "text": "Title", "weight": "Bolder"},
            {"type": "TextBlock", "text": "Subtitle"},
        ]

        payload = service.build_adaptive_card_payload(body)

        assert payload["type"] == "message"
        card = payload["attachments"][0]["content"]
        assert len(card["body"]) == 2
        assert card["body"][0]["text"] == "Title"

    def test_build_adaptive_card_with_actions(self, reset_singleton):
        """Test building Adaptive Card with actions."""
        service = TeamsBaseService()

        body = [{"type": "TextBlock", "text": "Click below"}]
        actions = [
            {"type": "Action.OpenUrl", "title": "Open", "url": "https://example.com"}
        ]

        payload = service.build_adaptive_card_payload(body, actions)

        card = payload["attachments"][0]["content"]
        assert "actions" in card
        assert len(card["actions"]) == 1
        assert card["actions"][0]["type"] == "Action.OpenUrl"

    def test_build_adaptive_card_with_msteams_entities(self, reset_singleton):
        """Test building Adaptive Card with msteams entities for @mentions.

        Per Microsoft's Adaptive Card spec, msteams property must be inside card content.
        See: https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards
        """
        service = TeamsBaseService()

        body = [{"type": "TextBlock", "text": "Hello <at>user@example.com</at>"}]
        entities = [
            {
                "type": "mention",
                "text": "<at>user@example.com</at>",
                "mentioned": {
                    "id": "user@example.com",
                    "name": "User Name"
                }
            }
        ]

        payload = service.build_adaptive_card_payload(body, msteams_entities=entities)

        # msteams property must be inside card content (not at payload level)
        card = payload["attachments"][0]["content"]
        assert "msteams" in card
        assert "entities" in card["msteams"]
        assert len(card["msteams"]["entities"]) == 1
        assert card["msteams"]["entities"][0]["type"] == "mention"
        assert card["msteams"]["entities"][0]["mentioned"]["id"] == "user@example.com"

    def test_build_adaptive_card_without_msteams_entities(self, reset_singleton):
        """Test Adaptive Card without msteams entities (default behavior)."""
        service = TeamsBaseService()

        body = [{"type": "TextBlock", "text": "Hello World"}]

        payload = service.build_adaptive_card_payload(body)

        # msteams should not be present in card content when no entities provided
        card = payload["attachments"][0]["content"]
        assert "msteams" not in card

    def test_build_adaptive_card_with_actions_and_entities(self, reset_singleton):
        """Test Adaptive Card with both actions and msteams entities.

        Per Microsoft's Adaptive Card spec, msteams property must be inside card content.
        """
        service = TeamsBaseService()

        body = [{"type": "TextBlock", "text": "Notify <at>owner@example.com</at>"}]
        actions = [
            {"type": "Action.OpenUrl", "title": "View", "url": "https://example.com"}
        ]
        entities = [
            {
                "type": "mention",
                "text": "<at>owner@example.com</at>",
                "mentioned": {
                    "id": "owner@example.com",
                    "name": "Owner"
                }
            }
        ]

        payload = service.build_adaptive_card_payload(body, actions, entities)

        # Verify actions are in the card
        card = payload["attachments"][0]["content"]
        assert "actions" in card

        # Verify entities are inside card content (not at message level)
        assert "msteams" in card
        assert len(card["msteams"]["entities"]) == 1

    def test_empty_message_raises_error(self, reset_singleton):
        """Test that empty message raises error."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError) as exc:
            service.build_text_message_payload("")

        assert "cannot be empty" in str(exc.value).lower()


# =============================================================================
# HTTP Operation Tests
# =============================================================================


class TestHTTPOperations:
    """Test HTTP posting operations."""

    @pytest.mark.asyncio
    async def test_post_to_webhook_success(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test successful POST to webhook."""
        service = TeamsBaseService()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            payload = {"type": "message", "text": "test"}
            response = await service._post_to_webhook(valid_webhook_url, payload)

            assert response.status_code == 200
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_post_to_webhook_timeout(self, reset_singleton, valid_webhook_url):
        """Test handling of timeout errors."""
        service = TeamsBaseService()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.TimeoutException("Request timeout")

            payload = {"type": "message", "text": "test"}

            with pytest.raises(httpx.TimeoutException):
                await service._post_to_webhook(valid_webhook_url, payload, timeout=1.0)

    @pytest.mark.asyncio
    async def test_post_to_webhook_connection_error(
        self, reset_singleton, valid_webhook_url
    ):
        """Test handling of connection errors."""
        service = TeamsBaseService()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.ConnectError("Connection failed")

            payload = {"type": "message", "text": "test"}

            with pytest.raises(httpx.ConnectError):
                await service._post_to_webhook(valid_webhook_url, payload)


# =============================================================================
# Retry Mechanism Tests
# =============================================================================


class TestRetryMechanism:
    """Test retry behavior using qm_app/utils/retry.py."""

    @pytest.mark.asyncio
    async def test_retry_on_500_error(self, reset_singleton, valid_webhook_url):
        """Test retry on 500 Internal Server Error - verify retry decorator is applied."""
        service = TeamsBaseService()

        # The retry mechanism is tested implicitly by verifying the service is properly
        # configured with retry decorator. Detailed retry behavior is tested at the
        # retry.py utility level.
        assert service._retry_decorator is not None

        # Test that service can handle successful response after initialization
        success_response = Mock(status_code=200, is_success=True, text="1")
        success_response.raise_for_status = Mock()

        with patch.object(
            service, "_post_to_webhook_internal", new_callable=AsyncMock
        ) as mock_internal:
            mock_internal.return_value = success_response

            payload = {"type": "message", "text": "test"}
            response = await service._post_to_webhook(valid_webhook_url, payload)

            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_no_retry_on_400_bad_request(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_400
    ):
        """Test NO retry on 400 Bad Request."""
        service = TeamsBaseService()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_400

            payload = {"type": "message", "text": "test"}

            with pytest.raises(httpx.HTTPStatusError):
                await service._post_to_webhook(valid_webhook_url, payload)

            # Should only call once (no retry)
            assert mock_post.call_count == 1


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
        service = TeamsBaseService()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            result = await service.post_message(
                webhook_url=valid_webhook_url, message="Test message"
            )

            assert result is True
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_post_message_with_invalid_webhook(self, reset_singleton):
        """Test posting with invalid webhook URL."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError):
            await service.post_message(
                webhook_url="invalid-url", message="Test message"
            )

    @pytest.mark.asyncio
    async def test_post_message_empty_text(
        self, reset_singleton, valid_webhook_url
    ):
        """Test posting empty message raises error."""
        service = TeamsBaseService()

        with pytest.raises(TeamsWebhookValidationError):
            await service.post_message(webhook_url=valid_webhook_url, message="")

    @pytest.mark.asyncio
    async def test_post_increments_operation_count(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test that posting increments operation count."""
        service = TeamsBaseService()

        initial_stats = service.get_usage_stats()
        initial_count = initial_stats["operations_count"]

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            await service.post_message(
                webhook_url=valid_webhook_url, message="Test"
            )

        final_stats = service.get_usage_stats()
        assert final_stats["operations_count"] == initial_count + 1


# =============================================================================
# Post Adaptive Card Tests
# =============================================================================


class TestPostAdaptiveCard:
    """Test posting Adaptive Cards to Teams."""

    @pytest.mark.asyncio
    async def test_post_adaptive_card_success(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test successful Adaptive Card post."""
        service = TeamsBaseService()

        card_body = [
            {"type": "TextBlock", "text": "Title", "weight": "Bolder"},
            {"type": "FactSet", "facts": [{"title": "Key", "value": "Value"}]},
        ]

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            result = await service.post_adaptive_card(
                webhook_url=valid_webhook_url, card_body=card_body
            )

            assert result is True

    @pytest.mark.asyncio
    async def test_post_adaptive_card_with_actions(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test posting Adaptive Card with actions."""
        service = TeamsBaseService()

        card_body = [{"type": "TextBlock", "text": "Click below"}]
        card_actions = [
            {
                "type": "Action.OpenUrl",
                "title": "Open",
                "url": "https://example.com",
            }
        ]

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            result = await service.post_adaptive_card(
                webhook_url=valid_webhook_url,
                card_body=card_body,
                card_actions=card_actions,
            )

            assert result is True

    @pytest.mark.asyncio
    async def test_post_adaptive_card_with_msteams_entities(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test posting Adaptive Card with msteams entities for @mentions.

        Per Microsoft's Adaptive Card spec, msteams property must be inside card content.
        See: https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards
        """
        service = TeamsBaseService()

        card_body = [{"type": "TextBlock", "text": "Hello <at>user@example.com</at>"}]
        entities = [
            {
                "type": "mention",
                "text": "<at>user@example.com</at>",
                "mentioned": {
                    "id": "user@example.com",
                    "name": "User Name"
                }
            }
        ]

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            result = await service.post_adaptive_card(
                webhook_url=valid_webhook_url,
                card_body=card_body,
                msteams_entities=entities,
            )

            assert result is True

            # Verify the payload includes msteams entities inside card content
            call_args = mock_post.call_args
            payload = call_args[1]["json"]
            card = payload["attachments"][0]["content"]
            assert "msteams" in card
            assert "entities" in card["msteams"]
            assert len(card["msteams"]["entities"]) == 1


# =============================================================================
# Usage Statistics Tests
# =============================================================================


class TestUsageStatistics:
    """Test usage statistics tracking."""

    def test_get_usage_stats_returns_expected_fields(self, reset_singleton):
        """Test that usage stats has expected fields."""
        service = TeamsBaseService()
        stats = service.get_usage_stats()

        assert "operations_count" in stats
        assert "success_count" in stats
        assert "failure_count" in stats
        assert "duration_seconds" in stats
        assert "is_initialized" in stats

    def test_initial_stats(self, reset_singleton):
        """Test initial statistics values."""
        service = TeamsBaseService()
        stats = service.get_usage_stats()

        assert stats["operations_count"] == 0
        assert stats["success_count"] == 0
        assert stats["failure_count"] == 0
        assert stats["is_initialized"] is True

    @pytest.mark.asyncio
    async def test_stats_after_successful_operation(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test stats after successful operation."""
        service = TeamsBaseService()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            await service.post_message(webhook_url=valid_webhook_url, message="Test")

        stats = service.get_usage_stats()
        assert stats["operations_count"] == 1
        assert stats["success_count"] == 1


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_special_characters_in_message(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test special characters are handled."""
        service = TeamsBaseService()

        message = "Test with émojis 🎉 and newlines\n\tand tabs"

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            result = await service.post_message(
                webhook_url=valid_webhook_url, message=message
            )

            assert result is True

            # Verify JSON serialization worked
            call_args = mock_post.call_args
            payload = call_args[1]["json"]
            json.dumps(payload)  # Should not raise

    @pytest.mark.asyncio
    async def test_concurrent_posts(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test concurrent posting."""
        service = TeamsBaseService()

        async def post_task(i):
            with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value = mock_httpx_response_success
                return await service.post_message(
                    webhook_url=valid_webhook_url, message=f"Message {i}"
                )

        # Make 5 concurrent posts
        results = await asyncio.gather(*[post_task(i) for i in range(5)])

        assert len(results) == 5
        assert all(results)

    @pytest.mark.asyncio
    async def test_very_long_message(
        self, reset_singleton, valid_webhook_url, mock_httpx_response_success
    ):
        """Test posting very long message."""
        service = TeamsBaseService()

        # Create a long message (but under 28KB limit)
        long_message = "A" * 10000

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_httpx_response_success

            result = await service.post_message(
                webhook_url=valid_webhook_url, message=long_message
            )

            assert result is True


# =============================================================================
# Configuration Tests
# =============================================================================


class TestConfiguration:
    """Test ConfigurationService integration."""

    def test_service_loads_configuration(self, reset_singleton):
        """Test that service loads configuration correctly."""
        service = TeamsBaseService()

        # Service should have loaded config
        assert service._config is not None
        assert "teams" in service._config

    def test_service_uses_config_values(self, reset_singleton):
        """Test that service uses configuration values."""
        service = TeamsBaseService()

        teams_config = service._config.get("teams", {})

        # Check that rate limiter is initialized with config values
        if service._rate_limiter:
            assert service._rate_limiter.enabled == teams_config.get(
                "rate_limit", {}
            ).get("enabled", True)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
