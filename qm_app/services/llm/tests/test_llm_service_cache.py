"""
Tests for LLMService caching functionality.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.llm.llm_service import LLMService


class TestLLMServiceCacheEnabled:
    """Test LLMService with cache enabled."""

    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_init_cache_enabled_default(self, mock_embeddings, mock_llm):
        """Test that cache is enabled by default."""
        service = LLMService()
        assert service.cache_enabled is True

    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_init_cache_disabled(self, mock_embeddings, mock_llm):
        """Test that cache can be disabled."""
        service = LLMService(cache_enabled=False)
        assert service.cache_enabled is False

    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_get')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_set')
    def test_generate_embeddings_cache_hit(self, mock_cache_set, mock_cache_get, mock_embeddings_class, mock_llm):
        """Test generate_embeddings with cache hit."""
        # Setup cache to return cached embeddings
        mock_cache_get.return_value = "0.1,0.2,0.3"

        service = LLMService(cache_enabled=True)
        result = service.generate_embeddings("test text")

        assert result == [0.1, 0.2, 0.3]
        mock_cache_get.assert_called_once()
        # Embeddings should not be generated
        service._embeddings.embed_query.assert_not_called()

    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_get')
    @patch('qm_app.services.cache_service.cache_utils.safe_cache_set')
    def test_generate_embeddings_cache_miss(self, mock_cache_set, mock_cache_get, mock_embeddings_class, mock_llm):
        """Test generate_embeddings with cache miss."""
        # Setup cache to return None (cache miss)
        mock_cache_get.return_value = None

        service = LLMService(cache_enabled=True)
        service._embeddings.embed_query = Mock(return_value=[0.1, 0.2, 0.3])

        result = service.generate_embeddings("test text")

        assert result == [0.1, 0.2, 0.3]
        mock_cache_get.assert_called_once()
        service._embeddings.embed_query.assert_called_once_with("test text")
        mock_cache_set.assert_called_once()

    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_generate_embeddings_cache_disabled(self, mock_embeddings_class, mock_llm):
        """Test generate_embeddings with cache disabled."""
        service = LLMService(cache_enabled=False)
        service._embeddings.embed_query = Mock(return_value=[0.1, 0.2, 0.3])

        result = service.generate_embeddings("test text")

        assert result == [0.1, 0.2, 0.3]
        service._embeddings.embed_query.assert_called_once_with("test text")

    @pytest.mark.asyncio
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    @patch('qm_app.services.cache_service.cache_utils.sync_to_async')
    async def test_agenerate_embeddings_cache_hit(self, mock_sync_to_async, mock_embeddings_class, mock_llm):
        """Test async generate_embeddings with cache hit."""
        # Mock cache get to return cached embeddings
        mock_cache_get = AsyncMock(return_value="0.1,0.2,0.3")
        mock_sync_to_async.return_value = mock_cache_get

        service = LLMService(cache_enabled=True)
        result = await service.agenerate_embeddings("test text")

        assert result == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    async def test_agenerate_embeddings_cache_disabled(self, mock_embeddings_class, mock_llm):
        """Test async generate_embeddings with cache disabled."""
        service = LLMService(cache_enabled=False)
        service._embeddings.aembed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])

        result = await service.agenerate_embeddings("test text")

        assert result == [0.1, 0.2, 0.3]
        service._embeddings.aembed_query.assert_called_once_with("test text")

    @pytest.mark.asyncio
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    @patch('qm_app.services.cache_service.cache_utils.async_cached_llm_invoke')
    async def test_ainvoke_with_cache(self, mock_cached_invoke, mock_embeddings_class, mock_llm):
        """Test ainvoke_with_cache method."""
        mock_cached_invoke.return_value = "test response"

        service = LLMService(cache_enabled=True)
        result = await service.ainvoke_with_cache("test prompt", "test_prefix")

        assert result == "test response"
        mock_cached_invoke.assert_called_once()
        # Verify cache_enabled is passed correctly
        call_kwargs = mock_cached_invoke.call_args[1]
        assert call_kwargs['cache_enabled'] is True

    @pytest.mark.asyncio
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    @patch('qm_app.services.cache_service.cache_utils.async_cached_llm_invoke')
    async def test_ainvoke_with_cache_override(self, mock_cached_invoke, mock_embeddings_class, mock_llm):
        """Test ainvoke_with_cache with use_cache override."""
        mock_cached_invoke.return_value = "test response"

        service = LLMService(cache_enabled=True)
        result = await service.ainvoke_with_cache("test prompt", "test_prefix", use_cache=False)

        assert result == "test response"
        # Verify cache_enabled is overridden
        call_kwargs = mock_cached_invoke.call_args[1]
        assert call_kwargs['cache_enabled'] is False


class TestLLMServiceErrors:
    """Test LLMService error handling."""

    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_generate_embeddings_empty_text(self, mock_embeddings_class, mock_llm):
        """Test that empty text raises ValueError."""
        service = LLMService()

        with pytest.raises(ValueError, match="non-empty string"):
            service.generate_embeddings("")

    @pytest.mark.asyncio
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    async def test_agenerate_embeddings_empty_text(self, mock_embeddings_class, mock_llm):
        """Test that empty text raises ValueError in async version."""
        service = LLMService()

        with pytest.raises(ValueError, match="non-empty string"):
            await service.agenerate_embeddings("")
