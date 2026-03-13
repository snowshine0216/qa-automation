"""
Unit tests for VisionAPIService.

Tests cover:
- Service initialization
- Default payload preparation
- Image analysis with vision models
- Custom payload preparation functions
- Error handling
"""

import sys
import os
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
import pytest

# Add project root to path and configure Django
project_root = Path(__file__).resolve().parents[4]
sys.path.append(str(project_root))

# Django setup for tests
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
import django
django.setup()

from qm_app.services.llm.vision_api_service import VisionAPIService
from qm_app.services.llm.models.open_router_model import (
    OpenRouterPayload,
    Message
)
from qm_app.services.llm.exceptions import VisionAPIError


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
def vision_service(mock_settings, mock_config_service):
    """Create VisionAPIService instance for testing"""
    with patch('qm_app.services.llm.openrouter_service.OpenAI'), \
            patch('qm_app.services.llm.openrouter_service.AsyncOpenAI'):
        service = VisionAPIService(model="test-model")
        return service


class TestVisionAPIServiceInit:
    """Test VisionAPIService initialization"""

    def test_init_inherits_from_openrouter(self, mock_settings, mock_config_service):
        """Test that VisionAPIService inherits from OpenRouterService"""
        with patch('qm_app.services.llm.openrouter_service.OpenAI'), \
                patch('qm_app.services.llm.openrouter_service.AsyncOpenAI'):
            service = VisionAPIService(model="test-model")
            assert isinstance(service, VisionAPIService)
            # Check that parent methods are available
            assert hasattr(service, 'call_api_async')
            assert hasattr(service, 'prepare_payload')
            assert hasattr(service, 'parse_response')


class TestVisionAPIServiceDefaultPayload:
    """Test default payload preparation"""

    def test_default_prepare_payload_text_only(self, vision_service):
        """Test default payload preparation with text prompt"""
        prompt = "What is in this image?"
        images = []

        payload = vision_service._default_prepare_payload(
            prompt=prompt,
            images=images,
            temperature=0.7,
            max_tokens=1000
        )

        assert isinstance(payload, OpenRouterPayload)
        assert len(payload.messages) == 1
        assert payload.messages[0].role == "user"
        assert len(payload.messages[0].content) == 1
        assert payload.messages[0].content[0].type == "text"
        assert payload.messages[0].content[0].text == prompt

    def test_default_prepare_payload_with_images(self, vision_service):
        """Test default payload preparation with images"""
        prompt = "What is in these images?"
        images = ["https://example.com/image1.jpg", "https://example.com/image2.jpg"]

        payload = vision_service._default_prepare_payload(
            prompt=prompt,
            images=images,
            temperature=0.7,
            max_tokens=1000
        )

        assert isinstance(payload, OpenRouterPayload)
        assert len(payload.messages) == 1
        message = payload.messages[0]
        assert message.role == "user"
        # Should have 1 text + 2 images = 3 content items
        assert len(message.content) == 3
        assert message.content[0].type == "text"
        assert message.content[1].type == "image_url"
        assert message.content[2].type == "image_url"
        assert message.content[1].image_url.url == images[0]
        assert message.content[2].image_url.url == images[1]


class TestVisionAPIServiceAnalyzeImages:
    """Test image analysis"""

    @pytest.mark.asyncio
    async def test_analyze_images_default_payload(self, vision_service):
        """Test image analysis with default payload preparation"""
        prompt = "What is in this image?"
        images = ["https://example.com/image.jpg"]

        # Mock API response
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": "This image contains a cat."
                    }
                }
            ]
        }

        vision_service.call_api_async = AsyncMock(return_value=mock_response)

        result = await vision_service.analyze_images(
            prompt=prompt,
            images=images,
            temperature=0.7,
            max_tokens=1000
        )

        assert result is not None
        assert "content" in result
        assert result["content"] == "This image contains a cat."
        assert "raw_response" in result
        vision_service.call_api_async.assert_called_once()

    @pytest.mark.asyncio
    async def test_analyze_images_custom_payload_function(self, vision_service):
        """Test image analysis with custom payload preparation function"""
        prompt = "Test prompt"
        images = ["https://example.com/image.jpg"]

        def custom_prepare_payload(prompt, images, temperature, max_tokens):
            message = Message(role="user")
            message.add_text(f"Custom: {prompt}")
            for img in images:
                message.add_image(img)
            return vision_service.prepare_payload(
                messages=[message],
                temperature=temperature,
                max_tokens=max_tokens
            )

        # Mock API response
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": "Custom response"
                    }
                }
            ]
        }

        vision_service.call_api_async = AsyncMock(return_value=mock_response)

        result = await vision_service.analyze_images(
            prompt=prompt,
            images=images,
            prepare_payload_fn=custom_prepare_payload
        )

        assert result is not None
        assert result["content"] == "Custom response"
        # Verify custom payload was used
        call_args = vision_service.call_api_async.call_args
        payload = call_args[1]["payload"]
        assert payload.messages[0].content[0].text.startswith("Custom:")

    @pytest.mark.asyncio
    async def test_analyze_images_async_payload_function(self, vision_service):
        """Test image analysis with async payload preparation function"""
        prompt = "Test prompt"
        images = ["https://example.com/image.jpg"]

        async def async_prepare_payload(prompt, images, temperature, max_tokens):
            await asyncio.sleep(0.01)  # Simulate async operation
            message = Message(role="user")
            message.add_text(f"Async: {prompt}")
            for img in images:
                message.add_image(img)
            return vision_service.prepare_payload(
                messages=[message],
                temperature=temperature,
                max_tokens=max_tokens
            )

        # Mock API response
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": "Async response"
                    }
                }
            ]
        }

        vision_service.call_api_async = AsyncMock(return_value=mock_response)

        result = await vision_service.analyze_images(
            prompt=prompt,
            images=images,
            prepare_payload_fn=async_prepare_payload
        )

        assert result is not None
        assert result["content"] == "Async response"

    @pytest.mark.asyncio
    async def test_analyze_images_invalid_payload_function(self, vision_service):
        """Test that invalid payload function raises error"""
        prompt = "Test prompt"
        images = ["https://example.com/image.jpg"]

        def invalid_payload_fn(prompt, images, temperature, max_tokens):
            return "not a payload"  # Invalid return type

        vision_service.call_api_async = AsyncMock()

        with pytest.raises(VisionAPIError):
            await vision_service.analyze_images(
                prompt=prompt,
                images=images,
                prepare_payload_fn=invalid_payload_fn
            )

    @pytest.mark.asyncio
    async def test_analyze_images_api_error(self, vision_service):
        """Test that API errors are properly wrapped"""
        prompt = "Test prompt"
        images = ["https://example.com/image.jpg"]

        vision_service.call_api_async = AsyncMock(
            side_effect=Exception("API error")
        )

        with pytest.raises(VisionAPIError, match="Vision API analysis failed"):
            await vision_service.analyze_images(
                prompt=prompt,
                images=images
            )


class TestVisionAPIServiceParseResponse:
    """Test vision response parsing"""

    def test_parse_vision_response_success(self, vision_service):
        """Test successful vision response parsing"""
        response = {
            "choices": [
                {
                    "message": {
                        "content": "Vision analysis result"
                    }
                }
            ],
            "model": "test-model"
        }

        result = vision_service._parse_vision_response(response)

        assert result["content"] == "Vision analysis result"
        assert result["raw_response"] == response

    def test_parse_vision_response_empty(self, vision_service):
        """Test parsing empty vision response"""
        response = {}

        result = vision_service._parse_vision_response(response)

        assert result["content"] == ""
        assert result["raw_response"] == response
