"""
Tests for cache_utils LLM caching functionality.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.cache_service.cache_utils import (
    generate_cache_key,
    generate_llm_cache_key,
    cached_llm_invoke,
    async_cached_llm_invoke,
    async_cached_chain_invoke
)


class TestCacheKeyGeneration:
    """Test cache key generation functions."""

    def test_generate_cache_key_basic(self):
        """Test basic cache key generation."""
        key = generate_cache_key("test", "arg1", "arg2")
        assert key.startswith("test:")
        assert len(key) > len("test:")  # Has hash

    def test_generate_cache_key_consistency(self):
        """Test that same inputs produce same keys."""
        key1 = generate_cache_key("test", "arg1", "arg2")
        key2 = generate_cache_key("test", "arg1", "arg2")
        assert key1 == key2

    def test_generate_cache_key_with_kwargs(self):
        """Test cache key generation with kwargs."""
        key1 = generate_cache_key("test", "arg1", model="gpt-4", temp=0.7)
        key2 = generate_cache_key("test", "arg1", temp=0.7, model="gpt-4")
        # Should be same despite different kwarg order
        assert key1 == key2

    def test_generate_cache_key_different_inputs(self):
        """Test that different inputs produce different keys."""
        key1 = generate_cache_key("test", "arg1")
        key2 = generate_cache_key("test", "arg2")
        assert key1 != key2

    def test_generate_llm_cache_key(self):
        """Test LLM-specific cache key generation."""
        key = generate_llm_cache_key("embedding", "test text")
        assert key.startswith("llm:embedding:")

    def test_generate_llm_cache_key_with_params(self):
        """Test LLM cache key with parameters."""
        key = generate_llm_cache_key("completion", "prompt", model="gpt-4", temperature=0.7)
        assert key.startswith("llm:completion:")


class TestCachedLLMInvoke:
    """Test cached_llm_invoke function."""

    def test_cached_llm_invoke_cache_disabled(self):
        """Test that cache is bypassed when disabled."""
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "test response"
        mock_llm.invoke.return_value = mock_response

        result = cached_llm_invoke(
            mock_llm,
            "test prompt",
            "test_prefix",
            cache_enabled=False
        )

        assert result == "test response"
        mock_llm.invoke.assert_called_once()

    @patch('qm_app.services.cache_service.cache_utils.safe_cache_get')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_set')
    def test_cached_llm_invoke_cache_miss(self, mock_cache_set, mock_cache_get):
        """Test LLM invocation on cache miss."""
        mock_cache_get.return_value = None

        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "test response"
        mock_llm.invoke.return_value = mock_response

        result = cached_llm_invoke(
            mock_llm,
            "test prompt",
            "test_prefix",
            cache_enabled=True
        )

        assert result == "test response"
        mock_llm.invoke.assert_called_once()
        mock_cache_set.assert_called_once()

    @patch('qm_app.services.cache_service.cache_utils.safe_cache_get')
    def test_cached_llm_invoke_cache_hit(self, mock_cache_get):
        """Test returning cached result on cache hit."""
        mock_cache_get.return_value = "cached response"

        mock_llm = Mock()

        result = cached_llm_invoke(
            mock_llm,
            "test prompt",
            "test_prefix",
            cache_enabled=True
        )

        assert result == "cached response"
        mock_llm.invoke.assert_not_called()


class TestAsyncCachedLLMInvoke:
    """Test async_cached_llm_invoke function."""

    @pytest.mark.asyncio
    async def test_async_cached_llm_invoke_cache_disabled(self):
        """Test that cache is bypassed when disabled."""
        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "test response"
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)

        result = await async_cached_llm_invoke(
            mock_llm,
            "test prompt",
            "test_prefix",
            cache_enabled=False
        )

        assert result == "test response"
        mock_llm.ainvoke.assert_called_once()

    @pytest.mark.asyncio
    @patch('qm_app.services.cache_service.cache_utils.sync_to_async')
    async def test_async_cached_llm_invoke_cache_miss(self, mock_sync_to_async):
        """Test async LLM invocation on cache miss."""
        # Mock cache get to return None (cache miss)
        mock_cache_get = AsyncMock(return_value=None)
        mock_cache_set = AsyncMock()

        def sync_to_async_side_effect(func):
            if func.__name__ == 'safe_cache_get':
                return mock_cache_get
            elif func.__name__ == 'safe_cache_set':
                return mock_cache_set
            return AsyncMock()

        mock_sync_to_async.side_effect = sync_to_async_side_effect

        mock_llm = Mock()
        mock_response = Mock()
        mock_response.content = "test response"
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)

        result = await async_cached_llm_invoke(
            mock_llm,
            "test prompt",
            "test_prefix",
            cache_enabled=True
        )

        assert result == "test response"
        mock_llm.ainvoke.assert_called_once()


class TestAsyncCachedChainInvoke:
    """Test async_cached_chain_invoke function."""

    @pytest.mark.asyncio
    async def test_async_cached_chain_invoke_cache_disabled(self):
        """Test that cache is bypassed when disabled."""
        mock_chain = Mock()
        mock_chain.ainvoke = AsyncMock(return_value={"result": "test"})

        result = await async_cached_chain_invoke(
            mock_chain,
            {"input": "test"},
            "test_prefix",
            cache_enabled=False
        )

        assert result == {"result": "test"}
        mock_chain.ainvoke.assert_called_once()

    @pytest.mark.asyncio
    @patch('qm_app.services.cache_service.cache_utils.sync_to_async')
    async def test_async_cached_chain_invoke_cache_miss(self, mock_sync_to_async):
        """Test async chain invocation on cache miss."""
        # Mock cache get to return None (cache miss)
        mock_cache_get = AsyncMock(return_value=None)
        mock_cache_set = AsyncMock()

        def sync_to_async_side_effect(func):
            if func.__name__ == 'safe_cache_get':
                return mock_cache_get
            elif func.__name__ == 'safe_cache_set':
                return mock_cache_set
            return AsyncMock()

        mock_sync_to_async.side_effect = sync_to_async_side_effect

        mock_chain = Mock()
        mock_chain.ainvoke = AsyncMock(return_value={"result": "test"})

        result = await async_cached_chain_invoke(
            mock_chain,
            {"input": "test"},
            "test_prefix",
            cache_enabled=True
        )

        assert result == {"result": "test"}
        mock_chain.ainvoke.assert_called_once()
