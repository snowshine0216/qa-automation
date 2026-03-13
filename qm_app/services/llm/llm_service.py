from typing import List, Optional, Dict, Any
import asyncio
import json
import tiktoken
from langchain_openai import AzureChatOpenAI
from langchain_openai import AzureOpenAIEmbeddings
from django.conf import settings
from asgiref.sync import sync_to_async
from qm_app.utils.retry import (
    async_circuit_breaker,
    openai_breaker,
    create_retry_decorator,
)
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_llm_cache_key,
    generate_cache_key
)


# Headers for Azure OpenAI API
headers = {
    "mstr-customer-dsi": "999990",
    "mstr-ai-question-id": "a8t0",
    "mstr-ai-question-type": "4",
    "mstr-user-id": "mstr",
    "mstr-ai-assistant-id": "2",
}


# Custom exception for rate limiting
class RateLimitError(Exception):
    """Raised when API rate limit is exceeded (429)."""
    pass


# Custom retry for LLM rate limit handling
llm_rate_limit_retry = create_retry_decorator(
    max_attempts=3,
    min_wait=1.0,
    max_wait=10.0,
    jitter=1.0,
    exception_types=(RateLimitError,),
)


class LLMService:
    def __init__(self, cache_enabled: bool = True):
        """
        Initialize LLM Service.

        Args:
            cache_enabled: Whether to enable caching for LLM operations (default: True)
        """
        logger.debug("Begin LLMHelper init")
        self.cache_enabled = cache_enabled
        self._llm = AzureChatOpenAI(
            azure_endpoint=settings.AZURE_4O_BASE_URL,
            azure_deployment=settings.AZURE_4O_MODEL,
            api_version=settings.AZURE_4O_API_VERSION,
            api_key=settings.AZURE_4O_OPENAI_KEY,
            temperature=0,
            timeout=None,
            max_tokens=None,
            max_retries=2,
            default_headers=headers,
        )
        self._embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=settings.AZURE_4O_BASE_URL,
            azure_deployment=settings.AZURE_EMBEDDING_MODEL,
            openai_api_version=settings.AZURE_4O_API_VERSION,
            api_key=settings.AZURE_4O_OPENAI_KEY,
            default_headers=headers
        )

        # Add tokenizer for token counting (cl100k_base for GPT-4/Claude compatibility)
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
        self.use_cl100k_base = True

        logger.debug("End LLMHelper init")

    def get_llm(self):
        return self._llm

    def get_embeddings(self):
        return self._embeddings

    def generate_embeddings(self, text: Optional[str]) -> Optional[List[float]]:
        """
        Generate embeddings for the given text with caching support.

        Args:
            text: Text to generate embeddings for

        Returns:
            List of embedding floats, or None on error
        """
        if not text:
            raise ValueError("A non-empty string is required")

        logger.debug(f"Processing string: {text}")

        try:
            if not self.cache_enabled:
                # Cache disabled, generate embeddings directly
                embeddings = self._embeddings.embed_query(text)
                logger.info(f"Generated embeddings for: {len(text)} characters (cache disabled)")
                return embeddings

            # Use centralized cache key generation
            key = generate_llm_cache_key("embedding", text)

            # Try to get cached embeddings first
            value = safe_cache_get(key)
            if value:
                value = [float(i) for i in value.split(",")]
                logger.info(f"Retrieved data from Redis with key length: {len(value)}")
                return value

            # Generate new embeddings if not in cache
            embeddings = self._embeddings.embed_query(text)
            safe_cache_set(key, ",".join(map(str, embeddings)))
            logger.info(f"Generated and cached new embeddings for: {len(text)} characters")
            logger.debug(f"Generated and cached new embeddings for: {text}")
            return embeddings
        except ValueError as ve:
            logger.error(f"ValueError occurred: {ve}")
            raise
        except Exception as e:
            logger.error(f"Error processing embeddings for text: {text}, error: {e}")
            return None

    async def agenerate_embeddings(self, text: Optional[str]) -> Optional[List[float]]:
        """
        Async generate embeddings for the given text with caching support.

        Args:
            text: Text to generate embeddings for

        Returns:
            List of embedding floats, or None on error
        """
        if not text:
            raise ValueError("A non-empty string is required")

        logger.debug(f"Processing string: {text}")

        try:
            if not self.cache_enabled:
                # Cache disabled, generate embeddings directly
                embeddings = await self._embeddings.aembed_query(text)
                logger.info(f"Generated embeddings for: {len(text)} characters (cache disabled)")
                return embeddings

            # Use centralized cache key generation
            key = generate_llm_cache_key("embedding", text)

            # Try to get cached embeddings first
            value = await sync_to_async(safe_cache_get)(key)
            if value:
                value_floats = [float(i) for i in value.split(",")]
                logger.info(f"Retrieved data from Redis with key length: {len(value_floats)}")
                return value_floats

            # Generate new embeddings if not in cache
            embeddings = await self._embeddings.aembed_query(text)

            # Cache the embeddings
            await sync_to_async(safe_cache_set)(key, ",".join(map(str, embeddings)))
            logger.info(f"Generated and cached new embeddings for: {len(text)} characters")
            logger.debug(f"Generated and cached new embeddings for: {text}")

            return embeddings
        except ValueError as ve:
            logger.error(f"ValueError occurred: {ve}")
            raise
        except Exception as e:
            logger.error(f"Error processing embeddings for text: {text}, error: {e}")
            return None

    async def ainvoke_with_cache(
        self,
        prompt: str,
        cache_key_prefix: str = "llm",
        ttl: int = 3600,
        use_cache: Optional[bool] = None
    ) -> str:
        """
        Async invoke LLM with automatic caching and retry logic.

        Args:
            prompt: Prompt to send to LLM
            cache_key_prefix: Prefix for cache key (default: 'llm')
            ttl: Cache TTL in seconds (default: None)
            use_cache: Override cache_enabled setting (default: None, uses self.cache_enabled)

        Returns:
            LLM response content
        """
        cache_enabled = use_cache if use_cache is not None else self.cache_enabled
        return await self._async_cached_llm_invoke(
            prompt,
            cache_key_prefix,
            cache_enabled=cache_enabled,
            ttl=ttl
        )

    async def _async_cached_llm_invoke(
        self,
        prompt: str,
        cache_prefix: str,
        cache_enabled: bool = True,
        ttl: Optional[int] = None,
        **kwargs
    ) -> str:
        """
        Async wrapper for LLM invocations with automatic caching and retry logic.

        Uses tenacity for retry with exponential backoff for rate limits (429).
        Does not retry for client errors (400).

        Args:
            prompt: Prompt to send to LLM
            cache_prefix: Prefix for cache key
            cache_enabled: Whether to use caching (default: True)
            ttl: Cache TTL in seconds (default: None)
            **kwargs: Additional arguments to pass to LLM ainvoke()

        Returns:
            str: LLM response content
        """
        if not cache_enabled:
            # Cache disabled, invoke directly with retry
            return await self._invoke_with_retry(prompt, **kwargs)

        # Generate cache key
        cache_key = generate_llm_cache_key(cache_prefix, prompt, **kwargs)

        # Try to get cached result (async)
        cached_result = await sync_to_async(safe_cache_get)(cache_key)
        if cached_result is not None:
            logger.debug(f"Cache hit for key: {cache_key[:50]}...")
            return cached_result

        # Cache miss - invoke LLM with retry
        logger.debug(f"Cache miss for key: {cache_key[:50]}...")
        result = await self._invoke_with_retry(prompt, **kwargs)

        # Cache the result (async)
        await sync_to_async(safe_cache_set)(cache_key, result, timeout=ttl)

        return result

    @async_circuit_breaker(openai_breaker)
    @llm_rate_limit_retry
    async def _invoke_with_retry(self, prompt: str, **kwargs) -> str:
        """
        Invoke LLM with retry logic for rate limits.

        Retries only on RateLimitError (429), not on client errors (400).
        Uses exponential backoff: 1s, 2s, 4s, up to max 10s.

        Args:
            prompt: Prompt to send to LLM
            **kwargs: Additional arguments to pass to LLM ainvoke()

        Returns:
            str: LLM response content

        Raises:
            RateLimitError: If rate limit exceeded after retries
            Exception: For other errors (no retry)
        """
        try:
            response = await self._llm.ainvoke(prompt, **kwargs)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            # Check if it's a rate limit error (429)
            error_str = str(e).lower()
            if '429' in error_str or 'rate limit' in error_str:
                logger.warning(f"Rate limit encountered, will retry: {e}")
                raise RateLimitError(f"Rate limit exceeded: {e}") from e
            # For other errors (including 400), don't retry
            logger.error(f"LLM invocation error (no retry): {e}")
            raise

    async def async_cached_chain_invoke(
        self,
        chain: Any,
        input_data: Dict[str, Any],
        cache_prefix: str,
        cache_enabled: Optional[bool] = None,
        ttl: Optional[int] = None
    ) -> Any:
        """
        Async wrapper for LangChain chain invocations with automatic caching and retry logic.

        This function wraps LangChain chain invocations to provide transparent caching.
        It handles complex input data structures by serializing them for cache key generation.
        Uses tenacity for retry with exponential backoff for rate limits (429).

        Args:
            chain: LangChain chain instance with ainvoke() method
            input_data: Input dictionary for the chain
            cache_prefix: Prefix for cache key (e.g., 'note_analysis', 'categorization')
            cache_enabled: Whether to use caching (default: None, uses self.cache_enabled)
            ttl: Cache TTL in seconds (default: None, uses Django cache default)

        Returns:
            Any: Chain invocation result (typically dict or list)

        Example:
            >>> chain = prompt_template | llm | JsonOutputParser()
            >>> result = await llm_service.async_cached_chain_invoke(
            ...     chain, {"notes": notes_json}, "note_analysis"
            ... )
        """
        use_cache = cache_enabled if cache_enabled is not None else self.cache_enabled

        if not use_cache:
            # Cache disabled, invoke directly with retry
            return await self._invoke_chain_with_retry(chain, input_data)

        # Generate cache key from input data
        # Serialize input_data to JSON for consistent hashing
        input_json = json.dumps(input_data, sort_keys=True)
        cache_key = generate_cache_key(f"chain:{cache_prefix}", input_json)

        # Try to get cached result (async)
        cached_result = await sync_to_async(safe_cache_get)(cache_key)
        if cached_result is not None:
            logger.debug(f"Cache hit for chain key: {cache_key[:50]}...")
            return cached_result

        # Cache miss - invoke chain with retry
        logger.debug(f"Cache miss for chain key: {cache_key[:50]}...")
        result = await self._invoke_chain_with_retry(chain, input_data)

        # Cache the result (async)
        await sync_to_async(safe_cache_set)(cache_key, result, timeout=ttl)

        return result

    @async_circuit_breaker(openai_breaker)
    @llm_rate_limit_retry
    async def _invoke_chain_with_retry(self, chain: Any, input_data: Dict[str, Any]) -> Any:
        """
        Invoke LangChain chain with retry logic for rate limits.

        Retries only on RateLimitError (429), not on client errors (400).
        Uses exponential backoff: 1s, 2s, 4s, up to max 10s.

        Args:
            chain: LangChain chain instance
            input_data: Input dictionary for the chain

        Returns:
            Any: Chain invocation result

        Raises:
            RateLimitError: If rate limit exceeded after retries
            Exception: For other errors (no retry)
        """
        try:
            result = await chain.ainvoke(input_data)
            return result
        except Exception as e:
            # Check if it's a rate limit error (429)
            error_str = str(e).lower()
            if '429' in error_str or 'rate limit' in error_str:
                logger.warning(f"Rate limit encountered in chain invocation, will retry: {e}")
                raise RateLimitError(f"Rate limit exceeded: {e}") from e
            # For other errors (including 400), don't retry
            logger.error(f"Chain invocation error (no retry): {e}")
            raise

    def num_tokens_from_messages(self, messages):
        """
        Calculate the number of tokens in a list of chat messages.

        Follows OpenAI's token counting formula for chat completions.
        Token overhead: ~3 tokens per message key for role/formatting.

        Args:
            messages: List of message dicts with 'role' and 'content' keys
                      or strings for direct message content

        Returns:
            Total token count for all messages including overhead

        Example:
            >>> llm_service = LLMService()
            >>> messages = [
            ...     {"role": "system", "content": "You are a helpful assistant."},
            ...     {"role": "user", "content": "What is Python?"}
            ... ]
            >>> llm_service.num_tokens_from_messages(messages)
            15  # approximate
        """
        # Check cache if enabled
        if self.cache_enabled:
            # Generate cache key from messages
            # Convert messages to a deterministic string for caching
            cache_key = generate_cache_key("token_count:messages", json.dumps(messages, sort_keys=True))
            cached_count = safe_cache_get(cache_key)
            if cached_count is not None:
                logger.debug(f"Token count cache hit for messages (key: {cache_key[:50]}...)")
                return int(cached_count)

        total_tokens = 0
        for message in messages:
            if isinstance(message, dict):
                # For dict types, assume 'role' and 'content' keys
                for key, value in message.items():
                    total_tokens += 3  # overhead for keys/role
                    if isinstance(value, str):
                        tokens = self.tokenizer.encode(value, disallowed_special=())
                        total_tokens += len(tokens)
            elif isinstance(message, str):
                # For direct string messages
                tokens = self.tokenizer.encode(message, disallowed_special=())
                total_tokens += len(tokens)
            else:
                raise ValueError(f"Unsupported message type: {type(message)}")

        # Apply safety margin
        if self.use_cl100k_base:
            total_tokens *= 1.2
        else:
            total_tokens *= 1.1  # margin for metadata overhead

        result = int(total_tokens)

        # Cache the result if enabled
        if self.cache_enabled:
            safe_cache_set(cache_key, result, timeout=3600)  # 1 hour TTL
            logger.debug(f"Cached token count for messages: {result}")

        return result

    def num_tokens_from_docs(self, docs):
        """
        Calculate the total number of tokens in a list of documents.

        Useful for estimating context window usage before sending to LLM.

        Args:
            docs: List of document objects with page_content attribute

        Returns:
            Total token count across all documents

        Example:
            >>> llm_service = LLMService()
            >>> docs = [doc1, doc2]  # Documents with page_content
            >>> llm_service.num_tokens_from_docs(docs)
            150  # approximate
        """
        # Check cache if enabled
        if self.cache_enabled:
            # Generate cache key from all document content
            combined_text = "".join([doc.page_content for doc in docs])
            cache_key = generate_cache_key("token_count:docs", combined_text)

            cached_count = safe_cache_get(cache_key)
            if cached_count is not None:
                logger.debug(f"Token count cache hit for docs (key: {cache_key[:50]}...)")
                return int(cached_count)

        total_tokens = 0
        for doc in docs:
            # Tokenize individual document content
            tokens = self.tokenizer.encode(doc.page_content, disallowed_special=())
            total_tokens += len(tokens)

        # Apply safety margin
        if self.use_cl100k_base:
            total_tokens *= 1.2
        else:
            total_tokens *= 1.1  # margin for metadata overhead

        result = int(total_tokens)

        # Cache the result if enabled
        if self.cache_enabled:
            safe_cache_set(cache_key, result, timeout=3600)  # 1 hour TTL
            logger.debug(f"Cached token count for docs: {result}")

        return result

    def count_tokens(self, text: str) -> int:
        """
        Count the number of tokens in the given text string.

        This is a simple utility for counting tokens from plain text,
        with automatic caching support when cache is enabled.

        Args:
            text: The text string to count tokens for

        Returns:
            Total token count with safety margin applied

        Example:
            >>> llm_service = LLMService()
            >>> llm_service.count_tokens("Hello, world!")
            5  # approximate

        Note:
            Results are cached when cache_enabled=True to improve performance
            for repeated token counting operations.
        """
        if not text:
            return 0

        # Check cache if enabled
        if self.cache_enabled:
            cache_key = generate_cache_key("token_count:text", text)
            cached_count = safe_cache_get(cache_key)
            if cached_count is not None:
                logger.debug(f"Token count cache hit for text (key: {cache_key[:50]}...)")
                return int(cached_count)

        # Tokenize the text
        tokens = self.tokenizer.encode(text, disallowed_special=())
        total_tokens = len(tokens)

        # Apply safety margin
        if self.use_cl100k_base:
            total_tokens *= 1.2
        else:
            total_tokens *= 1.1

        result = int(total_tokens)

        # Cache the result if enabled
        if self.cache_enabled:
            safe_cache_set(cache_key, result, timeout=3600)  # 1 hour TTL
            logger.debug(f"Cached token count for text: {result}")

        return result


# =============================================================================
# Singleton Factory
# =============================================================================

_llm_service_instance: Optional[LLMService] = None


def get_llm_service(cache_enabled: bool = True) -> LLMService:
    """
    Get singleton instance of LLMService.

    Thread-safe singleton pattern for sharing LLM service across services.

    Args:
        cache_enabled: Whether to enable caching (only used on first call)

    Returns:
        LLMService singleton instance
    """
    global _llm_service_instance
    if _llm_service_instance is None:
        _llm_service_instance = LLMService(cache_enabled=cache_enabled)
    return _llm_service_instance


if __name__ == "__main__":
    async def test_embeddings():
        llm_helper = LLMService()
        embeddings = await llm_helper.agenerate_embeddings("test-text")
        print(embeddings)

    asyncio.run(test_embeddings())
