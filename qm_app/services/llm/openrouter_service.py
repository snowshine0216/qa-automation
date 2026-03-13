"""
OpenRouter Service - Low-level API client for OpenRouter API.

This service provides synchronous and asynchronous API communication with OpenRouter
using the OpenAI SDK. It handles authentication, request formatting, error handling,
retry logic, and Redis caching with graceful fallback.
"""

import os
import asyncio
from pathlib import Path
import sys
from typing import Optional, Dict, Any, List, TYPE_CHECKING
import json
from django.conf import settings

if TYPE_CHECKING:
    from qm_app.services.llm.models.open_router_model import OpenRouterUsageMetrics

# Add project root to path
project_root = Path(__file__).resolve().parents[3]
sys.path.append(str(project_root))

from openai import OpenAI, AsyncOpenAI
from qm_app.utils.retry import (
    sync_circuit_breaker,
    async_circuit_breaker,
    openai_breaker,
    create_retry_decorator,
)
from qm_app.services.llm.models.open_router_model import (
    OpenRouterPayload,
    Message,
    TextContent
)
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.utils.logger import app_logger as logger
# Import cache utilities
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_llm_cache_key
)
from qm_app.services.llm.exceptions import (
    OpenRouterAPIError,
    OpenRouterRateLimitError,
    OpenRouterProviderError,
)

# Custom retry for OpenRouter rate limit handling
openrouter_rate_limit_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=4.0,
    max_wait=15.0,
    jitter=1.0,
    exception_types=(OpenRouterRateLimitError,),
)


class OpenRouterService:
    """Low-level OpenRouter API client using OpenAI SDK"""

    def __init__(self, model: str = "qwen/qwen3-vl-8b-instruct"):
        """
        Initialize OpenRouterService by reading configuration from YAML file.

        Configuration is loaded from config/analyzer_config.yaml under analyzer.openrouter section.
        API key is read from Django settings (OPENROUTER_API_KEY).

        Args:
            model: Model name to use (default: qwen/qwen3-vl-8b-instruct)
        """
        # Load configuration from YAML file
        config_service = ConfigurationService()
        config = config_service.get_config('analyzer_config')

        if not config:
            raise ValueError("Failed to load analyzer_config.yaml configuration file")

        # Read OpenRouter configuration from YAML
        openrouter_config = config.get('analyzer', {}).get('openrouter', {})

        # Read API key from Django settings (required)
        self.api_key = getattr(settings, 'OPENROUTER_API_KEY', None)
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY is not configured in settings")

        # Read configuration values from YAML with defaults
        self.model = model or openrouter_config.get('model', 'qwen/qwen3-vl-8b-instruct')
        self.base_url = openrouter_config.get('base_url', 'https://openrouter.ai/api/v1')
        self.timeout = openrouter_config.get('timeout', 60)
        self.max_retries = openrouter_config.get('retry_times', 3)

        # Cache configuration (read from cache section if available)
        cache_config = config.get('analyzer', {}).get('cache', {})
        self.cache_enabled = cache_config.get('enabled', True)
        self.cache_ttl = cache_config.get('ttl', 3600 * 24 * 7)  # Default 7 days

        # HTTP headers (defaults if not in config)
        self.http_referer = openrouter_config.get('http_referer', 'https://qanalyst.microstrategy.com')
        self.site_title = openrouter_config.get('site_title', 'Visual Analysis')

        # Initialize OpenAI clients
        self.sync_client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=self.timeout
        )
        self.async_client = AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=self.timeout
        )

        self.cache_get = safe_cache_get
        self.cache_set = safe_cache_set

    def _get_extra_headers(self, payload: Optional[OpenRouterPayload] = None) -> Dict[str, str]:
        """Get extra headers for OpenRouter API"""
        # Use headers from payload if available, otherwise use instance defaults
        if payload:
            payload_headers = payload.get_extra_headers_dict()
            if payload_headers:
                return payload_headers

        # Fall back to instance defaults
        return {
            "HTTP-Referer": self.http_referer,
            "X-Title": self.site_title
        }

    def _generate_cache_key(
        self,
        payload: OpenRouterPayload
    ) -> str:
        """Generate cache key from request parameters using cache_utils"""
        # Use standardized cache key generation from cache_utils
        cache_payload = payload.to_dict()
        payload_str = json.dumps(cache_payload, sort_keys=True)
        return generate_llm_cache_key(
            operation="api",
            content=payload_str,
            model=self.model
        )

    def _check_response_for_errors(self, completion) -> None:
        """Check if the completion object contains an error response

        OpenRouter sometimes returns errors in the response object instead of raising exceptions.
        This method checks for such errors and raises appropriate exceptions.

        Args:
            completion: The completion object from OpenAI SDK

        Raises:
            OpenRouterProviderError: If the response contains a provider error
            OpenRouterRateLimitError: If the error is a rate limit error
        """
        # Check if completion has an error attribute or is a dict with error key
        error_data = None

        if hasattr(completion, 'error') and completion.error:
            error_data = completion.error
        elif isinstance(completion, dict) and 'error' in completion:
            error_data = completion['error']

        if error_data:
            # Extract error details
            if isinstance(error_data, dict):
                error_message = error_data.get('message', 'Unknown error')
                error_code = error_data.get('code', 'unknown')
                error_type = error_data.get('type', 'unknown')
                error_metadata = error_data.get('metadata', {})

                # Get provider-specific error details if available
                raw_error = error_metadata.get('raw', '')
                provider_name = error_metadata.get('provider_name', 'Unknown')

                # Build detailed error message
                detailed_msg = f"Provider '{provider_name}' returned error: {error_message}"
                if raw_error:
                    detailed_msg += f" | Raw error: {raw_error}"
                detailed_msg += f" | Error type: {error_type}, Code: {error_code}"

                # Check if it's a rate limit error
                if error_code == 429 or 'rate limit' in error_message.lower():
                    raise OpenRouterRateLimitError(detailed_msg)

                # Raise provider error for other cases
                raise OpenRouterProviderError(detailed_msg)
            else:
                # Error data is not a dict, convert to string
                raise OpenRouterProviderError(f"Provider returned error: {str(error_data)}")

    def _convert_response_to_dict(self, completion) -> Dict[str, Any]:
        """Convert OpenAI completion object to dictionary

        First checks for errors in the response, then converts to dict format.
        """
        # Check for errors first
        self._check_response_for_errors(completion)

        if completion.choices is None:
            raise ValueError("Completion choices are None")
        return {
            "id": completion.id,
            "object": completion.object,
            "created": completion.created,
            "model": completion.model,
            "choices": [
                {
                    "index": choice.index,
                    "message": {
                        "role": choice.message.role,
                        "content": choice.message.content
                    },
                    "finish_reason": choice.finish_reason
                }
                for choice in completion.choices
            ],
            "usage": {
                "prompt_tokens": completion.usage.prompt_tokens,
                "completion_tokens": completion.usage.completion_tokens,
                "total_tokens": completion.usage.total_tokens
            } if completion.usage else None
        }

    def extract_usage_metrics(
        self,
        response: Dict[str, Any],
        response_time_ms: int = 0
    ) -> 'OpenRouterUsageMetrics':
        """
        Extract usage metrics from API response.

        Args:
            response: Response dict from call_api_sync or call_api_async
            response_time_ms: Time taken for the API call

        Returns:
            OpenRouterUsageMetrics instance with token counts and costs calculated
        """
        from qm_app.services.llm.models.open_router_model import OpenRouterUsageMetrics

        metrics = OpenRouterUsageMetrics.from_response(
            response=response,
            model=self.model,
            response_time_ms=response_time_ms
        )

        # Calculate cost from config
        metrics.calculate_cost_from_config()

        return metrics

    @sync_circuit_breaker(openai_breaker)
    @openrouter_rate_limit_retry
    def call_api_sync(
        self,
        payload: OpenRouterPayload,
        use_cache: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Synchronous API call with retry logic and caching

        Retries only on HTTP 429 (rate limit) errors with exponential backoff.
        Other errors fail immediately.
        """
        should_cache = (use_cache if use_cache is not None else self.use_cache)
        cache_key = None

        # Check cache first (if enabled)
        if should_cache:
            cache_key = self._generate_cache_key(payload=payload)
            cached_response = self.cache_get(cache_key)
            if cached_response is not None:
                logger.debug(f"Cache hit for key: {cache_key}")
                return cached_response

        # Make API request (retry decorator handles retries)
        try:
            payload_dict = payload.to_dict()
            completion = self.sync_client.chat.completions.create(
                extra_headers=self._get_extra_headers(payload) or {},
                extra_body=payload.extra_body,
                model=payload.model,
                messages=payload_dict["messages"],
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
                response_format=payload.response_format
            )
            response = self._convert_response_to_dict(completion)
        except (OpenRouterProviderError, OpenRouterRateLimitError):
            # Re-raise our custom exceptions as-is (they're already properly formatted)
            raise
        except Exception as e:
            # Convert other exceptions to custom types for retry logic
            error_msg = str(e)
            if "rate limit" in error_msg.lower() or "429" in error_msg:
                raise OpenRouterRateLimitError(f"Rate limited: {error_msg}")
            raise OpenRouterAPIError(f"API request failed: {error_msg}")

        # Store in cache (if enabled)
        if should_cache and cache_key:
            self.cache_set(cache_key, response, timeout=self.cache_ttl)
            logger.debug(f"Cached response for key: {cache_key} (TTL: {self.cache_ttl}s)")

        return response

    @async_circuit_breaker(openai_breaker)
    @openrouter_rate_limit_retry
    async def call_api_async(
        self,
        payload: OpenRouterPayload,
        cache_enabled: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Asynchronous API call with retry logic and caching

        Retries only on HTTP 429 (rate limit) errors with exponential backoff.
        Other errors fail immediately.
        """
        should_cache = (cache_enabled if cache_enabled is not None else self.cache_enabled)
        cache_key = None

        # Check cache first (if enabled)
        if should_cache:
            cache_key = self._generate_cache_key(payload=payload)
            cached_response = self.cache_get(cache_key)
            if cached_response is not None:
                logger.debug(f"Cache hit for key: {cache_key}")
                return cached_response

        # Make API request (retry decorator handles retries)
        try:
            payload_dict = payload.to_dict()
            completion = await self.async_client.chat.completions.create(
                extra_headers=self._get_extra_headers(payload),
                extra_body=payload.extra_body,
                model=payload.model,
                messages=payload_dict["messages"],
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
                response_format=payload.response_format
            )
            response = self._convert_response_to_dict(completion)
        except (OpenRouterProviderError, OpenRouterRateLimitError):
            # Re-raise our custom exceptions as-is (they're already properly formatted)
            raise
        except Exception as e:
            # Convert other exceptions to custom types for retry logic
            error_msg = str(e)
            if "rate limit" in error_msg.lower() or "429" in error_msg:
                raise OpenRouterRateLimitError(f"Rate limited: {error_msg}")
            raise OpenRouterAPIError(f"API request failed: {error_msg}")

        # Store in cache (if enabled)
        if should_cache and cache_key:
            self.cache_set(cache_key, response, timeout=self.cache_ttl)
            logger.debug(f"Cached response for key: {cache_key} (TTL: {self.cache_ttl}s)")

        return response

    def prepare_payload(
        self,
        messages: List[Message],
        temperature: float = 0.7,
        max_tokens: int = 5000,
        extra_headers: Optional[Dict[str, str]] = None,
        extra_body: Optional[Dict[str, Any]] = None,
        response_format: Optional[Dict[str, Any]] = None
    ) -> OpenRouterPayload:
        """Prepare API request payload using OpenRouterPayload object"""
        return OpenRouterPayload(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_headers=extra_headers,
            extra_body=extra_body or {},
            response_format=response_format or {"type": "json_object"}
        )

    def parse_response(self, response: Dict[str, Any]) -> str:
        """Extract content from API response"""
        if isinstance(response, dict):
            choices = response.get("choices", [])
            if choices and len(choices) > 0:
                message = choices[0].get("message", {})
                return message.get("content", "")
        return ""


async def main():
    # Django setup for standalone script
    import django
    if not settings.configured:
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        django.setup()

    openrouter = OpenRouterService()
    payload = OpenRouterPayload(
        model="kwaipilot/kat-coder-pro:free",
        messages=[Message(role="user", content=[TextContent(text="Hello, world!")])],
        temperature=0.7,
        max_tokens=5000
    )
    response = await openrouter.call_api_async(payload)
    print(response)

if __name__ == "__main__":
    asyncio.run(main())
