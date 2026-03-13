"""
Unit tests for OpenRouterService.

Tests cover:
- API initialization
- Payload preparation
- Synchronous API calls
- Asynchronous API calls
- Caching functionality
- Error handling
"""

import sys
import os
from pathlib import Path
from unittest.mock import Mock, patch
import pytest

# Add project root to path and configure Django
project_root = Path(__file__).resolve().parents[4]
sys.path.append(str(project_root))

# Django setup for tests
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
import django
django.setup()

from qm_app.services.llm.openrouter_service import OpenRouterService
from qm_app.services.llm.models.open_router_model import (
    OpenRouterPayload,
    Message
)


@pytest.fixture
def mock_settings():
    """Mock Django settings"""
    with patch('qm_app.services.llm.openrouter_service.settings') as mock_settings:
        mock_settings.configured = True
        mock_settings.OPENROUTER_API_KEY = "test-api-key"
        yield mock_settings


@pytest.fixture
def mock_config_service():
    """Mock ConfigurationService"""
    with patch('qm_app.services.llm.openrouter_service.ConfigurationService') as mock_service:
        mock_instance = Mock()
        mock_instance.get_config.return_value = {
            'analyzer': {
                'openrouter': {
                    'model': 'test-model',
                    'base_url': 'https://test.openrouter.ai/api/v1',
                    'timeout': 60,
                    'retry_times': 3,
                    'http_referer': 'https://test.com',
                    'site_title': 'Test'
                },
                'cache': {
                    'enabled': True,
                    'ttl': 3600
                }
            }
        }
        mock_service.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def openrouter_service(mock_settings, mock_config_service):
    """Create OpenRouterService instance for testing"""
    with patch('qm_app.services.llm.openrouter_service.OpenAI'), \
            patch('qm_app.services.llm.openrouter_service.AsyncOpenAI'):
        service = OpenRouterService(model="test-model")
        return service


class TestOpenRouterServiceInit:
    """Test OpenRouterService initialization"""

    def test_init_loads_config(self, mock_settings, mock_config_service):
        """Test that initialization loads configuration correctly"""
        with patch('qm_app.services.llm.openrouter_service.OpenAI'), \
                patch('qm_app.services.llm.openrouter_service.AsyncOpenAI'):
            service = OpenRouterService(model="test-model")
            assert service.model == "test-model"
            assert service.api_key == "test-api-key"
            assert service.timeout == 60
            assert service.max_retries == 3

    def test_init_raises_error_no_api_key(self, mock_config_service):
        """Test that initialization raises error when API key is missing"""
        with patch('qm_app.services.llm.openrouter_service.settings') as mock_settings:
            mock_settings.configured = True
            mock_settings.OPENROUTER_API_KEY = None
            with patch('qm_app.services.llm.openrouter_service.OpenAI'), \
                    patch('qm_app.services.llm.openrouter_service.AsyncOpenAI'):
                with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
                    OpenRouterService()

    def test_init_raises_error_no_config(self, mock_settings):
        """Test that initialization raises error when config is missing"""
        with patch('qm_app.services.llm.openrouter_service.ConfigurationService') as mock_service:
            mock_instance = Mock()
            mock_instance.get_config.return_value = None
            mock_service.return_value = mock_instance
            with patch('qm_app.services.llm.openrouter_service.OpenAI'), \
                    patch('qm_app.services.llm.openrouter_service.AsyncOpenAI'):
                with pytest.raises(ValueError, match="Failed to load"):
                    OpenRouterService()


class TestOpenRouterServicePayload:
    """Test payload preparation"""

    def test_prepare_payload(self, openrouter_service):
        """Test payload preparation"""
        message = Message(role="user")
        message.add_text("Hello, world!")

        payload = openrouter_service.prepare_payload(
            messages=[message],
            temperature=0.7,
            max_tokens=1000
        )

        assert isinstance(payload, OpenRouterPayload)
        assert payload.model == "test-model"
        assert len(payload.messages) == 1
        assert payload.temperature == 0.7
        assert payload.max_tokens == 1000

    def test_generate_cache_key(self, openrouter_service):
        """Test cache key generation"""
        message = Message(role="user")
        message.add_text("Test message")
        payload = openrouter_service.prepare_payload(messages=[message])

        cache_key = openrouter_service._generate_cache_key(payload)

        # New format uses llm:api: prefix from generate_llm_cache_key
        assert cache_key.startswith("llm:api:")
        assert len(cache_key) > 20  # Should have hash

    def test_generate_cache_key_deterministic(self, openrouter_service):
        """Test that same payload generates same cache key"""
        message = Message(role="user")
        message.add_text("Test message")
        payload = openrouter_service.prepare_payload(messages=[message])

        key1 = openrouter_service._generate_cache_key(payload)
        key2 = openrouter_service._generate_cache_key(payload)

        assert key1 == key2


class TestOpenRouterServiceSync:
    """Test synchronous API calls"""

    def test_call_api_sync_success(self, openrouter_service):
        """Test successful synchronous API call"""
        # Mock the sync client
        mock_completion = Mock()
        mock_completion.id = "test-id"
        mock_completion.object = "chat.completion"
        mock_completion.created = 1234567890
        mock_completion.model = "test-model"
        mock_completion.choices = [Mock()]
        mock_completion.choices[0].index = 0
        mock_completion.choices[0].message.role = "assistant"
        mock_completion.choices[0].message.content = "Test response"
        mock_completion.choices[0].finish_reason = "stop"
        mock_completion.usage = Mock()
        mock_completion.usage.prompt_tokens = 10
        mock_completion.usage.completion_tokens = 20
        mock_completion.usage.total_tokens = 30

        openrouter_service.sync_client.chat.completions.create = Mock(
            return_value=mock_completion
        )

        # Mock cache
        openrouter_service.cache_get = Mock(return_value=None)
        openrouter_service.cache_set = Mock()

        message = Message(role="user")
        message.add_text("Test")
        payload = openrouter_service.prepare_payload(messages=[message])

        response = openrouter_service.call_api_sync(payload, use_cache=False)

        assert response is not None
        assert response["model"] == "test-model"
        assert len(response["choices"]) == 1

    def test_call_api_sync_cache_hit(self, openrouter_service):
        """Test cache hit in synchronous API call"""
        cached_response = {"cached": "response"}
        openrouter_service.cache_get = Mock(return_value=cached_response)

        message = Message(role="user")
        message.add_text("Test")
        payload = openrouter_service.prepare_payload(messages=[message])

        response = openrouter_service.call_api_sync(payload, use_cache=True)

        assert response == cached_response
        openrouter_service.cache_get.assert_called_once()


class TestOpenRouterServiceAsync:
    """Test asynchronous API calls"""

    @pytest.mark.asyncio
    async def test_call_api_async_success(self, openrouter_service):
        """Test successful asynchronous API call"""
        # Mock the async client
        mock_completion = Mock()
        mock_completion.id = "test-id"
        mock_completion.object = "chat.completion"
        mock_completion.created = 1234567890
        mock_completion.model = "test-model"
        mock_completion.choices = [Mock()]
        mock_completion.choices[0].index = 0
        mock_completion.choices[0].message.role = "assistant"
        mock_completion.choices[0].message.content = "Test response"
        mock_completion.choices[0].finish_reason = "stop"
        mock_completion.usage = Mock()
        mock_completion.usage.prompt_tokens = 10
        mock_completion.usage.completion_tokens = 20
        mock_completion.usage.total_tokens = 30

        async def mock_create(*args, **kwargs):
            return mock_completion

        openrouter_service.async_client.chat.completions.create = mock_create

        # Mock cache
        openrouter_service.cache_get = Mock(return_value=None)
        openrouter_service.cache_set = Mock()

        message = Message(role="user")
        message.add_text("Test")
        payload = openrouter_service.prepare_payload(messages=[message])

        response = await openrouter_service.call_api_async(payload, use_cache=False)

        assert response is not None
        assert response["model"] == "test-model"
        assert len(response["choices"]) == 1

    @pytest.mark.asyncio
    async def test_call_api_async_cache_hit(self, openrouter_service):
        """Test cache hit in asynchronous API call"""
        cached_response = {"cached": "response"}
        openrouter_service.cache_get = Mock(return_value=cached_response)

        message = Message(role="user")
        message.add_text("Test")
        payload = openrouter_service.prepare_payload(messages=[message])

        response = await openrouter_service.call_api_async(payload, use_cache=True)

        assert response == cached_response
        openrouter_service.cache_get.assert_called_once()


class TestOpenRouterServiceParseResponse:
    """Test response parsing"""

    def test_parse_response_success(self, openrouter_service):
        """Test successful response parsing"""
        response = {
            "choices": [
                {
                    "message": {
                        "content": "Test content"
                    }
                }
            ]
        }

        content = openrouter_service.parse_response(response)
        assert content == "Test content"

    def test_parse_response_empty(self, openrouter_service):
        """Test parsing empty response"""
        response = {}
        content = openrouter_service.parse_response(response)
        assert content == ""

    def test_parse_response_no_choices(self, openrouter_service):
        """Test parsing response with no choices"""
        response = {"choices": []}
        content = openrouter_service.parse_response(response)
        assert content == ""
