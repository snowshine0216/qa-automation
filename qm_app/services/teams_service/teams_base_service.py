"""
Teams Base Service

Singleton base service for posting messages and Adaptive Cards to Microsoft Teams
channels using Power Automate webhook triggers.

Features:
    - Singleton pattern for connection reuse
    - Async HTTP operations using httpx
    - Retry with exponential backoff using qm_app/utils/retry.py
    - Circuit breaker integration for fail-fast behavior
    - Token bucket rate limiting
    - Adaptive Card builder helpers
    - Automatic message splitting for oversized payloads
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
import json
import time
from typing import Any, Dict, List, Optional, Union

import httpx

from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import (
    create_retry_decorator,
    create_circuit_breaker,
    async_circuit_breaker,
    register_circuit_breaker,
    NON_RETRIABLE_STATUS_CODES,
    RETRIABLE_STATUS_CODES,
)
from qm_app.services.configuration_service.configuration_service import get_config_service
from qm_app.services.teams_service.rate_limiter import RateLimiter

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
# Default Configuration
# =============================================================================

DEFAULT_CONFIG = {
    "teams": {
        "default_webhook_url": "",
        "http": {
            "timeout": 30.0,
            "connect_timeout": 10.0,
        },
        "retry": {
            "max_attempts": 5,
            "min_wait": 0.5,
            "max_wait": 60.0,
            "jitter": 2.0,
        },
        "circuit_breaker": {
            "enabled": True,
            "failure_threshold": 5,
            "recovery_timeout": 30,
            "half_open_max_calls": 3,
        },
        "rate_limit": {
            "enabled": True,
            "requests_per_second": 10,
            "burst_size": 20,
        },
        "max_message_size": 28000,
        "auth": {
            "enabled": False,
        },
    }
}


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
        _config: Configuration dictionary loaded from teams_service.yaml

    Example:
        service = TeamsBaseService()
        await service.post_message(
            webhook_url="https://...",
            message="Hello, Teams!"
        )
    """

    _instances: Dict[type, "TeamsBaseService"] = {}
    _initialized_flags: Dict[type, bool] = {}
    _locks: Dict[type, asyncio.Lock] = {}

    # -------------------------------------------------------------------------
    # Singleton Pattern
    # -------------------------------------------------------------------------

    def __new__(cls) -> "TeamsBaseService":
        """
        Implement singleton pattern to ensure single instance per class.

        Returns:
            The singleton instance of this class.
        """
        if cls not in cls._instances:
            cls._instances[cls] = super().__new__(cls)
            cls._locks[cls] = asyncio.Lock()
            cls._initialized_flags[cls] = False
        return cls._instances[cls]

    def __init__(self) -> None:
        """
        Initialize the Teams service.

        Sets up:
            - Configuration from teams_service.yaml
            - Created timestamp for usage stats
            - Operation counters
            - Rate limiter
            - Circuit breaker
            - Retry decorator
        """
        if self._initialized_flags.get(self.__class__, False):
            return

        try:
            # Load configuration
            self._load_configuration()

            # Initialize statistics
            self._created_at = time.time()
            self._operation_count = 0
            self._success_count = 0
            self._failure_count = 0

            # Initialize rate limiter
            rate_config = self._config.get("teams", {}).get("rate_limit", {})
            self._rate_limiter = RateLimiter(
                requests_per_second=rate_config.get("requests_per_second", 10),
                burst_size=rate_config.get("burst_size", 20),
                enabled=rate_config.get("enabled", True),
            )

            # Initialize circuit breaker
            cb_config = self._config.get("teams", {}).get("circuit_breaker", {})
            if cb_config.get("enabled", True):
                self._circuit_breaker = create_circuit_breaker(
                    name="teams_webhook",
                    fail_max=cb_config.get("failure_threshold", 5),
                    reset_timeout=cb_config.get("recovery_timeout", 30),
                )
                register_circuit_breaker(self._circuit_breaker)
            else:
                self._circuit_breaker = None

            # Create retry decorator with configured settings
            retry_config = self._config.get("teams", {}).get("retry", {})
            self._retry_decorator = create_retry_decorator(
                max_attempts=retry_config.get("max_attempts", 5),
                min_wait=retry_config.get("min_wait", 0.5),
                max_wait=retry_config.get("max_wait", 60.0),
                jitter=retry_config.get("jitter", 2.0),
            )

            # Mark as initialized
            self._initialized_flags[self.__class__] = True
            logger.info("TeamsBaseService initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize TeamsBaseService: {e}")
            raise

    def _load_configuration(self) -> None:
        """Load configuration from teams_service.yaml."""
        try:
            config_service = get_config_service()
            config = config_service.get_config("teams_service")
            if config:
                self._config = config
                logger.debug("Loaded configuration from teams_service.yaml")
            else:
                logger.warning(
                    "teams_service.yaml not found, using default configuration"
                )
                self._config = DEFAULT_CONFIG
        except Exception as e:
            logger.warning(
                f"Failed to load configuration: {e}, using defaults"
            )
            self._config = DEFAULT_CONFIG

    # -------------------------------------------------------------------------
    # Lifecycle Management
    # -------------------------------------------------------------------------

    def close(self) -> None:
        """
        Close the service and log usage statistics.

        Resets singleton state for this specific class.
        """
        try:
            # Log usage statistics before closing
            if hasattr(self, "_created_at"):
                duration = time.time() - self._created_at
                logger.info(
                    f"TeamsBaseService usage: {self._operation_count} operations "
                    f"({self._success_count} success, {self._failure_count} failed) "
                    f"over {duration:.2f} seconds"
                )

            # Reset singleton state for this specific class
            self._initialized_flags[self.__class__] = False
            if self.__class__ in self._instances:
                del self._instances[self.__class__]
            if self.__class__ in self._locks:
                del self._locks[self.__class__]

            logger.info("TeamsBaseService closed successfully")

        except Exception as e:
            logger.error(f"Error closing TeamsBaseService: {e}")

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
                - rate_limiter: Rate limiter stats
        """
        if not hasattr(self, "_created_at"):
            return {"error": "Statistics not available"}

        duration = time.time() - self._created_at
        stats = {
            "operations_count": self._operation_count,
            "success_count": self._success_count,
            "failure_count": self._failure_count,
            "duration_seconds": round(duration, 2),
            "operations_per_second": (
                round(self._operation_count / duration, 2) if duration > 0 else 0
            ),
            "is_initialized": self._initialized_flags.get(self.__class__, False),
        }

        if hasattr(self, "_rate_limiter"):
            stats["rate_limiter"] = self._rate_limiter.get_stats()

        return stats

    def reload_config(self) -> None:
        """Reload configuration from YAML file."""
        self._load_configuration()
        logger.info("TeamsBaseService configuration reloaded")

    # -------------------------------------------------------------------------
    # URL Validation
    # -------------------------------------------------------------------------

    def validate_webhook_url(self, webhook_url: Optional[str]) -> bool:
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
        if webhook_url is None:
            raise TeamsWebhookValidationError("Webhook URL cannot be None")

        if not webhook_url or not isinstance(webhook_url, str):
            raise TeamsWebhookValidationError("Webhook URL cannot be empty")

        webhook_url = webhook_url.strip()

        if not webhook_url.startswith("https://"):
            raise TeamsWebhookValidationError(
                f"Webhook URL must start with https://, got: {webhook_url[:50]}..."
            )

        # Warn if not a Power Platform URL (but still allow it)
        if "powerplatform.com" not in webhook_url and "logic.azure.com" not in webhook_url:
            logger.warning(
                "Webhook URL is not from powerplatform.com or logic.azure.com. "
                "This may not be a valid Power Automate webhook."
            )

        return True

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
        if not text or not isinstance(text, str):
            raise TeamsWebhookValidationError("Message text cannot be empty")

        text = text.strip()
        if not text:
            raise TeamsWebhookValidationError("Message text cannot be empty after trimming")

        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",  # Use 1.4 for ColumnSet support with mentions
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": text,
                                "wrap": True,
                            }
                        ],
                    },
                }
            ],
        }

    def build_adaptive_card_payload(
        self,
        body: List[Dict[str, Any]],
        actions: Optional[List[Dict[str, Any]]] = None,
        msteams_entities: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Build an Adaptive Card payload with custom body and actions.

        Args:
            body: List of Adaptive Card body elements.
            actions: Optional list of Adaptive Card actions.
            msteams_entities: Optional list of msteams mention entities for @mentions.
                Each entity should have format:
                {
                    "type": "mention",
                    "text": "<at>email@domain.com</at>",
                    "mentioned": {
                        "id": "email@domain.com",
                        "name": "Display Name"
                    }
                }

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
                ],
                msteams_entities=[
                    {
                        "type": "mention",
                        "text": "<at>user@example.com</at>",
                        "mentioned": {"id": "user@example.com", "name": "User"}
                    }
                ]
            )
        """
        if not body:
            body = []

        card_content: Dict[str, Any] = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.4",  # Use 1.4 for ColumnSet support with mentions
            "body": body,
        }

        if actions:
            card_content["actions"] = actions

        # Add msteams entities for @mentions if provided
        # IMPORTANT: msteams property MUST be inside card_content (not at message level)
        # per Microsoft's Adaptive Card specification for Teams
        # See: https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format#mention-support-in-adaptive-cards
        if msteams_entities:
            card_content["msteams"] = {"entities": msteams_entities}

        payload: Dict[str, Any] = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": card_content,
                }
            ],
        }

        return payload

    # -------------------------------------------------------------------------
    # Message Splitting
    # -------------------------------------------------------------------------

    def _split_message(self, message: str, max_chunk_size: int) -> List[str]:
        """
        Split a long message into chunks that fit within size limits.

        Args:
            message: The message to split.
            max_chunk_size: Maximum size per chunk in bytes.

        Returns:
            List of message chunks.
        """
        # Calculate overhead from the payload structure
        # We need to leave room for the JSON structure and chunk prefix
        overhead = 500  # Conservative estimate for JSON structure overhead
        effective_max = max_chunk_size - overhead

        # Split by paragraphs first, then by sentences if needed
        chunks: List[str] = []
        current_chunk = ""

        # Split by double newlines (paragraphs)
        paragraphs = message.split("\n\n")

        for para in paragraphs:
            para_size = len(para.encode("utf-8"))

            # If paragraph alone exceeds limit, split by sentences
            if para_size > effective_max:
                sentences = para.replace(". ", ".\n").split("\n")
                for sentence in sentences:
                    sentence_size = len(sentence.encode("utf-8"))
                    current_size = len(current_chunk.encode("utf-8"))

                    if current_size + sentence_size + 1 > effective_max:
                        if current_chunk:
                            chunks.append(current_chunk.strip())
                        current_chunk = sentence
                    else:
                        current_chunk = (
                            f"{current_chunk} {sentence}" if current_chunk else sentence
                        )
            else:
                current_size = len(current_chunk.encode("utf-8"))
                if current_size + para_size + 2 > effective_max:
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                    current_chunk = para
                else:
                    current_chunk = (
                        f"{current_chunk}\n\n{para}" if current_chunk else para
                    )

        # Don't forget the last chunk
        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks if chunks else [message]

    # -------------------------------------------------------------------------
    # HTTP Operations
    # -------------------------------------------------------------------------

    async def _post_to_webhook_internal(
        self,
        webhook_url: str,
        payload: Dict[str, Any],
        timeout: float,
    ) -> httpx.Response:
        """
        Internal method to POST payload to webhook.

        Args:
            webhook_url: The webhook URL.
            payload: The JSON payload to send.
            timeout: Request timeout in seconds.

        Returns:
            httpx.Response object.

        Raises:
            httpx.HTTPStatusError: If response has non-2xx status.
            httpx.RequestError: If request fails.
        """
        http_config = self._config.get("teams", {}).get("http", {})
        connect_timeout = http_config.get("connect_timeout", 10.0)

        timeout_config = httpx.Timeout(
            timeout=timeout,
            connect=connect_timeout,
        )

        async with httpx.AsyncClient(timeout=timeout_config) as client:
            response = await client.post(
                webhook_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                },
            )
            response.raise_for_status()
            return response

    async def _post_to_webhook(
        self,
        webhook_url: str,
        payload: Dict[str, Any],
        timeout: float = 30.0,
    ) -> httpx.Response:
        """
        POST payload to webhook with retry and rate limiting.

        Uses the retry decorator for automatic retry on transient failures.
        Applies rate limiting before making the request.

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
        # Apply rate limiting
        await self._rate_limiter.acquire()

        # Create a wrapper function for retry
        @self._retry_decorator
        async def _make_request():
            return await self._post_to_webhook_internal(webhook_url, payload, timeout)

        # Apply circuit breaker if enabled
        if self._circuit_breaker:
            @async_circuit_breaker(self._circuit_breaker)
            async def _make_request_with_breaker():
                return await _make_request()

            return await _make_request_with_breaker()
        else:
            return await _make_request()

    async def _post_single(
        self,
        webhook_url: str,
        payload: Dict[str, Any],
        timeout: float = 30.0,
    ) -> bool:
        """
        Post a single payload to webhook.

        Args:
            webhook_url: The webhook URL.
            payload: The JSON payload to send.
            timeout: Request timeout in seconds.

        Returns:
            True if posted successfully.

        Raises:
            TeamsWebhookPostError: If posting fails.
        """
        try:
            response = await self._post_to_webhook(webhook_url, payload, timeout)
            logger.debug(
                f"Successfully posted to webhook: status={response.status_code}"
            )
            return True
        except httpx.HTTPStatusError as e:
            logger.error(
                f"HTTP error posting to webhook: {e.response.status_code} - {e}"
            )
            raise TeamsWebhookPostError(
                f"Failed to post to Teams webhook: {e.response.status_code}"
            ) from e
        except httpx.RequestError as e:
            logger.error(f"Request error posting to webhook: {e}")
            raise TeamsWebhookPostError(
                f"Failed to post to Teams webhook: {e}"
            ) from e

    # -------------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------------

    async def post_message(
        self,
        webhook_url: str,
        message: str,
        timeout: float = 30.0,
    ) -> Union[bool, List[bool]]:
        """
        Post a simple text message to Teams channel.

        If the message exceeds the size limit, it will be automatically
        split into multiple messages with [1/N] prefix.

        Args:
            webhook_url: Power Automate webhook URL.
            message: Text message to post.
            timeout: Request timeout in seconds.

        Returns:
            True if message posted successfully, or List[bool] if split.

        Raises:
            TeamsWebhookValidationError: If URL or message is invalid.
            TeamsWebhookPostError: If posting fails after all retries.

        Example:
            success = await service.post_message(
                webhook_url="https://...",
                message="Build completed successfully!"
            )
        """
        self._operation_count += 1

        try:
            # Validate inputs
            self.validate_webhook_url(webhook_url)

            if not message or not isinstance(message, str):
                raise TeamsWebhookValidationError("Message cannot be empty")

            # Build payload and check size
            payload = self.build_text_message_payload(message)
            payload_size = len(json.dumps(payload).encode("utf-8"))

            max_message_size = self._config.get("teams", {}).get(
                "max_message_size", 28000
            )

            if payload_size <= max_message_size:
                # Single message
                result = await self._post_single(webhook_url, payload, timeout)
                if result:
                    self._success_count += 1
                else:
                    self._failure_count += 1
                return result

            # Split into multiple messages
            logger.info(
                f"Message size ({payload_size} bytes) exceeds limit "
                f"({max_message_size} bytes), splitting..."
            )
            chunks = self._split_message(message, max_message_size)

            results: List[bool] = []
            for i, chunk in enumerate(chunks, 1):
                chunk_with_prefix = f"[{i}/{len(chunks)}] {chunk}"
                chunk_payload = self.build_text_message_payload(chunk_with_prefix)

                try:
                    result = await self._post_single(webhook_url, chunk_payload, timeout)
                    results.append(result)
                    if result:
                        self._success_count += 1
                    else:
                        self._failure_count += 1
                except Exception as e:
                    logger.error(f"Failed to post chunk {i}/{len(chunks)}: {e}")
                    results.append(False)
                    self._failure_count += 1

            return results

        except TeamsWebhookValidationError:
            self._failure_count += 1
            raise
        except Exception as e:
            self._failure_count += 1
            logger.error(f"Unexpected error posting message: {e}")
            raise TeamsWebhookPostError(f"Failed to post message: {e}") from e

    async def post_adaptive_card(
        self,
        webhook_url: str,
        card_body: List[Dict[str, Any]],
        card_actions: Optional[List[Dict[str, Any]]] = None,
        timeout: float = 30.0,
        msteams_entities: Optional[List[Dict[str, Any]]] = None,
    ) -> bool:
        """
        Post an Adaptive Card to Teams channel.

        Args:
            webhook_url: Power Automate webhook URL.
            card_body: List of Adaptive Card body elements.
            card_actions: Optional list of Adaptive Card actions.
            timeout: Request timeout in seconds.
            msteams_entities: Optional list of msteams mention entities for @mentions.
                Each entity should have format:
                {
                    "type": "mention",
                    "text": "<at>email@domain.com</at>",
                    "mentioned": {
                        "id": "email@domain.com",
                        "name": "Display Name"
                    }
                }

        Returns:
            True if card posted successfully.

        Raises:
            TeamsWebhookValidationError: If URL or card is invalid.
            TeamsWebhookPostError: If posting fails after all retries.

        Example:
            from qm_app.services.teams_service.adaptive_card_elements import (
                TextBlock, FactSet, ActionOpenUrl
            )

            success = await service.post_adaptive_card(
                webhook_url="https://...",
                card_body=[
                    TextBlock("Report").bold().large().build(),
                    FactSet.from_dict({"Total": "15", "Critical": "3"}).build(),
                ],
                card_actions=[
                    ActionOpenUrl("View in JIRA", "https://jira...").build()
                ],
                msteams_entities=[
                    {
                        "type": "mention",
                        "text": "<at>user@example.com</at>",
                        "mentioned": {"id": "user@example.com", "name": "User"}
                    }
                ]
            )
        """
        self._operation_count += 1

        try:
            # Validate inputs
            self.validate_webhook_url(webhook_url)

            # Build payload (including msteams_entities if provided)
            payload = self.build_adaptive_card_payload(
                card_body, card_actions, msteams_entities
            )

            # Post
            result = await self._post_single(webhook_url, payload, timeout)
            if result:
                self._success_count += 1
            else:
                self._failure_count += 1
            return result

        except TeamsWebhookValidationError:
            self._failure_count += 1
            raise
        except Exception as e:
            self._failure_count += 1
            logger.error(f"Unexpected error posting Adaptive Card: {e}")
            raise TeamsWebhookPostError(f"Failed to post Adaptive Card: {e}") from e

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
        self._operation_count += 1

        try:
            # Validate URL
            self.validate_webhook_url(webhook_url)

            # Post
            result = await self._post_single(webhook_url, payload, timeout)
            if result:
                self._success_count += 1
            else:
                self._failure_count += 1
            return result

        except TeamsWebhookValidationError:
            self._failure_count += 1
            raise
        except Exception as e:
            self._failure_count += 1
            logger.error(f"Unexpected error posting payload: {e}")
            raise TeamsWebhookPostError(f"Failed to post payload: {e}") from e


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "TeamsBaseService",
    "TeamsWebhookError",
    "TeamsWebhookValidationError",
    "TeamsWebhookPostError",
]
