"""
Tests for LLMService tokenizer functionality.

Following TDD principles:
1. Tests are written first
2. Tests cover edge cases
3. Minimal mocking (bare minimum: 2 mocks)
"""

import pytest
from unittest.mock import patch, MagicMock
from qm_app.services.llm.llm_service import LLMService


class MockDocument:
    """Mock document object for testing num_tokens_from_docs."""

    def __init__(self, page_content: str):
        self.page_content = page_content


class TestNumTokensFromMessages:
    """Test num_tokens_from_messages functionality."""

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_basic_dict_messages(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test standard chat message token count with dict messages."""
        # Mock 1: The tokenizer object
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        # Mock 2: The encode method returning dummy tokens
        # 'Hello' -> [1, 2, 3] (length 3)
        mock_tokenizer.encode.return_value = [1, 2, 3]

        # Disable cache to test tokenizer behavior
        service = LLMService(cache_enabled=False)
        messages = [{"role": "user", "content": "Hello"}]

        # Each message: 3 tokens + (3 overhead per key * 2 keys) = 9 tokens
        # With cl100k_base margin (1.2x): 9 * 1.2 = 10.8 -> int(10.8) = 10
        result = service.num_tokens_from_messages(messages)

        assert isinstance(result, int)
        # Verify tokenizer was called
        assert mock_tokenizer.encode.called

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_string_message(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test single string input for messages."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3, 4, 5]  # 5 tokens

        service = LLMService()
        messages = ["Just a string"]

        # 5 tokens * 1.2 = 6
        result = service.num_tokens_from_messages(messages)

        assert isinstance(result, int)
        assert result > 0

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_empty_messages(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test empty message list returns 0."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        service = LLMService()
        messages = []

        result = service.num_tokens_from_messages(messages)

        assert result == 0

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_unsupported_message_type(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test invalid message type raises ValueError."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        service = LLMService()
        messages = [123, None]  # Invalid types

        with pytest.raises(ValueError, match="Unsupported message type"):
            service.num_tokens_from_messages(messages)

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_mixed_message_types(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test mixed dict and string messages."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3]  # 3 tokens each

        service = LLMService()
        messages = [
            {"role": "user", "content": "Hello"},
            "Another message"
        ]

        result = service.num_tokens_from_messages(messages)

        assert isinstance(result, int)
        assert result > 0


class TestNumTokensFromDocs:
    """Test num_tokens_from_docs functionality."""

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_basic_docs(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test list of document objects."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3, 4, 5]  # 5 tokens

        service = LLMService()
        docs = [
            MockDocument("text1"),
            MockDocument("text2")
        ]

        # 2 docs * 5 tokens * 1.2 = 12
        result = service.num_tokens_from_docs(docs)

        assert isinstance(result, int)
        assert result > 0

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_cl100k_margin(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test margin check for cl100k_base."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1] * 10  # 10 tokens

        service = LLMService()
        service.use_cl100k_base = True

        docs = [MockDocument("test content")]

        # 10 tokens * 1.2 = 12
        result = service.num_tokens_from_docs(docs)

        assert result == 12

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_non_cl100k_margin(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test margin check for non-cl100k_base."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1] * 10  # 10 tokens

        # Disable cache to test the actual calculation
        service = LLMService(cache_enabled=False)
        service.use_cl100k_base = False

        docs = [MockDocument("test content")]

        # 10 tokens * 1.1 = 11
        result = service.num_tokens_from_docs(docs)

        assert result == 11

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_empty_docs(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test empty document list."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        service = LLMService()
        docs = []

        result = service.num_tokens_from_docs(docs)

        assert result == 0


class TestTokenizerIntegration:
    """Integration tests for tokenizer functionality."""

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_tokenizer_initialization(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test that tokenizer is initialized correctly."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        service = LLMService()

        # Verify tokenizer was initialized
        mock_tiktoken.get_encoding.assert_called_once_with("cl100k_base")
        assert service.tokenizer == mock_tokenizer
        assert service.use_cl100k_base is True

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_disallowed_special_tokens(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test that encode is called with disallowed_special=()."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3]

        # Disable cache to test tokenizer behavior
        service = LLMService(cache_enabled=False)
        messages = ["Test message"]

        service.num_tokens_from_messages(messages)

        # Verify encode was called with disallowed_special=()
        mock_tokenizer.encode.assert_called_with("Test message", disallowed_special=())


class TestCountTokens:
    """Test count_tokens functionality."""

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_basic(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test basic token counting from text string."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3, 4, 5]  # 5 tokens

        # Disable cache to test tokenizer behavior
        service = LLMService(cache_enabled=False)
        text = "Hello, world!"

        # 5 tokens * 1.2 = 6
        result = service.count_tokens(text)

        assert isinstance(result, int)
        assert result > 0
        mock_tokenizer.encode.assert_called_with(text, disallowed_special=())

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_empty_string(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test empty string returns 0."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        service = LLMService()
        result = service.count_tokens("")

        assert result == 0
        # Tokenizer should not be called for empty string
        mock_tokenizer.encode.assert_not_called()

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_long_text(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test counting tokens for long text."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1] * 5000  # 5000 tokens

        service = LLMService()
        text = "Lorem ipsum " * 500

        result = service.count_tokens(text)

        # 5000 tokens * 1.2 = 6000
        assert result == 6000

    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_unicode(self, mock_embeddings, mock_llm, mock_tiktoken):
        """Test unicode text token counting."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3, 4]  # 4 tokens

        # Disable cache to test tokenizer behavior
        service = LLMService(cache_enabled=False)
        text = "中文测试 🚀 Emoji test"

        result = service.count_tokens(text)

        assert isinstance(result, int)
        assert result > 0
        mock_tokenizer.encode.assert_called_once()


class TestTokenCountCaching:
    """Test caching behavior for all token counting functions."""

    @patch('qm_app.services.llm.llm_service.safe_cache_get')
    @patch('qm_app.services.llm.llm_service.safe_cache_set')
    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_cache_enabled(
        self, mock_embeddings, mock_llm, mock_tiktoken, mock_cache_set, mock_cache_get
    ):
        """Test count_tokens uses cache when enabled."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3]  # 3 tokens

        # Mock cache miss
        mock_cache_get.return_value = None

        service = LLMService(cache_enabled=True)
        text = "Test text"
        result = service.count_tokens(text)

        # Should call cache_get
        assert mock_cache_get.called
        # Should cache the result
        assert mock_cache_set.called
        # Result should be 3 * 1.2 = 3.6 -> 3
        assert result == 3

    @patch('qm_app.services.llm.llm_service.safe_cache_get')
    @patch('qm_app.services.llm.llm_service.safe_cache_set')
    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_cache_hit(
        self, mock_embeddings, mock_llm, mock_tiktoken, mock_cache_set, mock_cache_get
    ):
        """Test count_tokens returns cached value on cache hit."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer

        # Mock cache hit
        mock_cache_get.return_value = 42

        service = LLMService(cache_enabled=True)
        text = "Test text"
        result = service.count_tokens(text)

        # Should return cached value
        assert result == 42
        # Tokenizer should not be called
        mock_tokenizer.encode.assert_not_called()
        # Should not set cache (already cached)
        mock_cache_set.assert_not_called()

    @patch('qm_app.services.llm.llm_service.safe_cache_get')
    @patch('qm_app.services.llm.llm_service.safe_cache_set')
    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_count_tokens_cache_disabled(
        self, mock_embeddings, mock_llm, mock_tiktoken, mock_cache_set, mock_cache_get
    ):
        """Test count_tokens bypasses cache when disabled."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3]

        service = LLMService(cache_enabled=False)
        text = "Test text"
        result = service.count_tokens(text)

        # Should not use cache
        mock_cache_get.assert_not_called()
        mock_cache_set.assert_not_called()
        # Should still return correct result
        assert result == 3

    @patch('qm_app.services.llm.llm_service.safe_cache_get')
    @patch('qm_app.services.llm.llm_service.safe_cache_set')
    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_num_tokens_from_messages_cache_enabled(
        self, mock_embeddings, mock_llm, mock_tiktoken, mock_cache_set, mock_cache_get
    ):
        """Test num_tokens_from_messages uses cache when enabled."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3]

        # Mock cache miss
        mock_cache_get.return_value = None

        service = LLMService(cache_enabled=True)
        messages = [{"role": "user", "content": "Hello"}]
        result = service.num_tokens_from_messages(messages)

        # Should call cache_get
        assert mock_cache_get.called
        # Should cache the result
        assert mock_cache_set.called
        assert isinstance(result, int)

    @patch('qm_app.services.llm.llm_service.safe_cache_get')
    @patch('qm_app.services.llm.llm_service.safe_cache_set')
    @patch('qm_app.services.llm.llm_service.tiktoken')
    @patch('qm_app.services.llm.llm_service.AzureChatOpenAI')
    @patch('qm_app.services.llm.llm_service.AzureOpenAIEmbeddings')
    def test_num_tokens_from_docs_cache_enabled(
        self, mock_embeddings, mock_llm, mock_tiktoken, mock_cache_set, mock_cache_get
    ):
        """Test num_tokens_from_docs uses cache when enabled."""
        # Mock the tokenizer
        mock_tokenizer = MagicMock()
        mock_tiktoken.get_encoding.return_value = mock_tokenizer
        mock_tokenizer.encode.return_value = [1, 2, 3]

        # Mock cache miss
        mock_cache_get.return_value = None

        service = LLMService(cache_enabled=True)
        docs = [MockDocument("Test content")]
        result = service.num_tokens_from_docs(docs)

        # Should call cache_get
        assert mock_cache_get.called
        # Should cache the result
        assert mock_cache_set.called
        assert isinstance(result, int)
