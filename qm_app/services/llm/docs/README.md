# LLM Service - Architecture & Design

## Overview

This document describes the architecture and implementation plan for the LLM service, which provides AI-powered vision analysis using OpenRouter API.

## Architecture

### Layered Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    ImageProcessor                        │
│              (Business Logic / Orchestration)            │
│  • Manages test case processing                         │
│  • Handles caching and database operations              │
│  • Coordinates image analysis workflow                  │
└────────────────────┬────────────────────────────────────┘
                     │ uses
                     ↓
┌─────────────────────────────────────────────────────────┐
│                  VisionAPIService                        │
│              (High-Level Vision Operations)              │
│  • analyze_images() - Main entry point                  │
│  • Handles image format preparation                     │
│  • Parses vision analysis results                       │
└────────────────────┬────────────────────────────────────┘
                     │ uses
                     ↓
┌─────────────────────────────────────────────────────────┐
│                 OpenRouterService                        │
│              (Low-Level API Operations)                  │
│  • call_api_sync() - Synchronous API calls             │
│  • call_api_async() - Asynchronous API calls            │
│  • prepare_payload() - Request formatting               │
│  • retry_with_backoff() - Error handling                │
│  • parse_response() - Response parsing                  │
└─────────────────────────────────────────────────────────┘
                     │
                     ↓
               OpenRouter API
```

### Component Details

#### 1. OpenRouterService (Foundation Layer)

**Purpose**: Low-level API communication with OpenRouter

**Core Functions**:
- `call_api_sync(payload, use_cache)` - Synchronous API calls with retry and caching
- `call_api_async(payload, use_cache)` - Asynchronous API calls with retry and caching
- `prepare_payload(messages, temperature, max_tokens, ...)` - Creates OpenRouterPayload object
- `retry_with_backoff(payload, use_cache)` - Async wrapper with retry logic and caching
- `parse_response(response)` - Extracts content from API response
- `_generate_cache_key(payload)` - Generates cache key from OpenRouterPayload object

**Responsibilities**:
- HTTP client management
- Request/response formatting
- Error handling (429, 500, timeouts)
- Retry logic with exponential backoff
- API authentication
- Redis caching with graceful fallback (when `use_cache=True`)

#### 2. VisionAPIService (Vision Layer)

**Purpose**: Vision-specific operations inheriting from OpenRouterService

**Core Functions**:
- `analyze_images(prompt, images, temperature, max_tokens, prepare_payload_fn)` - Analyzes images with LLM
- `_default_prepare_payload(prompt, images, temperature, max_tokens)` - Default payload preparation function
- `_parse_vision_response(response)` - Extracts vision analysis results
- Inherits all methods from `OpenRouterService` (including `retry_with_backoff`, `prepare_payload`, etc.)

**Responsibilities**:
- Vision prompt construction
- Multi-image analysis
- Vision-specific response parsing
- Functional programming pattern for flexible payload preparation

#### 3. ImageProcessor (Business Logic Layer)

**Purpose**: Orchestrates visual diff analysis workflow

**Core Functions**:
- `process_test_case()` - Processes single test case
- `process_batch()` - Processes multiple test cases with concurrency
- `process_image_model()` - Processes single image set

**Responsibilities**:
- Test case orchestration
- Database caching
- Result aggregation
- Prompt template management
- Concurrency control

---

## Service Design

### 1. OpenRouterService

```python
import os
import django
from django.conf import settings
from pathlib import Path
import sys
from typing import Optional, Dict, Any, List
import logging
import json
import hashlib

# Django setup (if not already configured)
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
if not settings.configured:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

from openai import OpenAI, AsyncOpenAI
from qm_app.services.retry_service.retry_service import (
    retry_with_backoff,
    retry_with_backoff_async
)
from qm_app.services.llm.models.open_router_model import (
    OpenRouterPayload,
    Message,
    TextContent,
    ImageContent,
    OpenRouterExtraHeaders
)
from qm_app.utils.logger import openrouter_logger as logger

class OpenRouterService:
    """Low-level OpenRouter API client using OpenAI SDK"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://openrouter.ai/api/v1",
        model: str = "qwen/qwen3-vl-8b-instruct",
        timeout: int = 60,
        max_retries: int = 3,
        use_cache: bool = True,
        cache_ttl: int = 3600 * 24 * 7,  # 7 days default
        http_referer: str = "https://qanalyst.microstrategy.com",
        site_title: str = "Visual Analysis"
    ):
        # Read API key from Django settings if not provided
        self.api_key = api_key or getattr(settings, 'OPENROUTER_API_KEY', None)
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY is not configured in settings")
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.use_cache = use_cache
        self.cache_ttl = cache_ttl
        self.http_referer = http_referer
        self.site_title = site_title
        
        # Initialize OpenAI clients
        self.sync_client = OpenAI(
            base_url=base_url,
            api_key=self.api_key,
            timeout=timeout
        )
        self.async_client = AsyncOpenAI(
            base_url=base_url,
            api_key=self.api_key,
            timeout=timeout
        )
        
        # Import cache utilities
        from qm_app.services.cache_service.cache_utils import (
            safe_cache_get,
            safe_cache_set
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
        """Generate cache key from request parameters"""
        # Create deterministic key from request parameters
        cache_payload = payload.to_dict()
        payload_str = json.dumps(cache_payload, sort_keys=True)
        payload_hash = hashlib.sha256(payload_str.encode()).hexdigest()
        return f"openrouter:api:{payload_hash}"
    
    def _convert_response_to_dict(self, completion) -> Dict[str, Any]:
        """Convert OpenAI completion object to dictionary"""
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
    
    def call_api_sync(
        self,
        payload: OpenRouterPayload,
        use_cache: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Synchronous API call with retry logic and caching"""
        should_cache = (use_cache if use_cache is not None else self.use_cache)
        cache_key = None
        # Check cache first (if enabled)
        if should_cache:
            cache_key = self._generate_cache_key(payload=payload)
            cached_response = self.cache_get(cache_key)
            if cached_response is not None:
                logger.debug(f"Cache hit for key: {cache_key}")
                return cached_response
        
        def _make_api_request() -> Dict[str, Any]:
            """Core API request logic (without retry handling)"""
            try:
                payload_dict = payload.to_dict()
                completion = self.sync_client.chat.completions.create(
                    extra_headers=self._get_extra_headers(payload),
                    extra_body=payload.extra_body,
                    model=payload.model,
                    messages=payload_dict["messages"],
                    temperature=payload.temperature,
                    max_tokens=payload.max_tokens,
                    response_format=payload.response_format
                )
                return self._convert_response_to_dict(completion)
            except Exception as e:
                # Re-raise for retry service to handle
                error_msg = str(e)
                if "rate limit" in error_msg.lower() or "429" in error_msg:
                    raise RuntimeError(f"Rate limited: {error_msg}")
                raise RuntimeError(f"API request failed: {error_msg}")
        
        # Use retry service for automatic retry with exponential backoff
        response = retry_with_backoff(
            func=_make_api_request,
            logger_func=logger,
            max_retries=self.max_retries,
            initial_delay=1.0,
            backoff_factor=2.0
        )
        
        # Store in cache (if enabled)
        if should_cache and cache_key:
            self.cache_set(cache_key, response, timeout=self.cache_ttl)
            logger.debug(f"Cached response for key: {cache_key} (TTL: {self.cache_ttl}s)")
        
        return response
    
    async def call_api_async(
        self,
        payload: OpenRouterPayload,
        use_cache: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Asynchronous API call with retry logic and caching"""
        should_cache = (use_cache if use_cache is not None else self.use_cache)
        cache_key = None
        
        # Check cache first (if enabled)
        if should_cache:
            cache_key = self._generate_cache_key(payload=payload)
            cached_response = self.cache_get(cache_key)
            if cached_response is not None:
                logger.debug(f"Cache hit for key: {cache_key}")
                return cached_response
        
        async def _make_api_request() -> Dict[str, Any]:
            """Core API request logic (without retry handling)"""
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
                return self._convert_response_to_dict(completion)
            except Exception as e:
                # Re-raise for retry service to handle
                error_msg = str(e)
                if "rate limit" in error_msg.lower() or "429" in error_msg:
                    raise RuntimeError(f"Rate limited: {error_msg}")
                raise RuntimeError(f"API request failed: {error_msg}")
        
        # Use retry service for automatic retry with exponential backoff
        response = await retry_with_backoff_async(
            func=_make_api_request,
            logger_func=logger,
            max_retries=self.max_retries,
            initial_delay=1.0,
            backoff_factor=2.0
        )
        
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
        extra_headers: Optional[OpenRouterExtraHeaders] = None,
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
            response_format=response_format
        )
        
    def parse_response(self, response: Dict[str, Any]) -> str:
        """Extract content from API response"""
        if isinstance(response, dict):
            choices = response.get("choices", [])
            if choices and len(choices) > 0:
                message = choices[0].get("message", {})
                return message.get("content", "")
        return ""
```

**Key Features**:
- ✅ Uses OpenAI SDK (OpenAI and AsyncOpenAI clients) for OpenRouter API
- ✅ Both synchronous and asynchronous API methods
- ✅ Reusable across different AI operations
- ✅ No vision-specific logic
- ✅ Pure API communication layer
- ✅ Easy to test and mock
- ✅ Redis caching with graceful fallback (uses cache utils)
- ✅ Configurable cache TTL and enable/disable
- ✅ Retry service integration with exponential backoff

### 2. VisionAPIService

```python
from typing import Callable, Optional, List, Dict, Any
from qm_app.services.llm.models.open_router_model import (
    OpenRouterPayload,
    Message
)

class VisionAPIService(OpenRouterService):
    """Vision-specific operations inherits OpenRouterService"""
    
    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout: int = 60,
        max_retries: int = 3,
        use_cache: bool = True,
        cache_ttl: int = 3600 * 24 * 7  # 7 days default
    ):
        # Initialize parent class
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout=timeout,
            max_retries=max_retries,
            use_cache=use_cache,
            cache_ttl=cache_ttl
        )
        self.model = model
    
    def _default_prepare_payload(
        self,
        prompt: str,
        images: List[str],
        temperature: float = 0.7,
        max_tokens: int = 1000
    ) -> OpenRouterPayload:
        """Default payload preparation function for vision API"""
        # Create message with text + images using Message objects
        user_message = Message(role="user")
        user_message.add_text(prompt)
        for img_url in images:
            user_message.add_image(img_url)
        
        # Create payload using parent's prepare_payload method
        return self.prepare_payload(
            messages=[user_message],
            temperature=temperature,
            max_tokens=max_tokens
        )
    
    async def analyze_images(
        self,
        prompt: str,
        images: List[str],  # URLs or base64
        temperature: float = 0.7,
        max_tokens: int = 1000,
        prepare_payload_fn: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """Analyze images with vision model"""
        # Use provided payload preparation function or default
        if prepare_payload_fn is None:
            prepare_payload_fn = self._default_prepare_payload
        
        # Prepare payload using the function (handle both sync and async)
        import asyncio
        if asyncio.iscoroutinefunction(prepare_payload_fn):
            payload = await prepare_payload_fn(prompt, images, temperature, max_tokens)
        else:
            payload = prepare_payload_fn(prompt, images, temperature, max_tokens)
        
        # Ensure payload is OpenRouterPayload object
        if not isinstance(payload, OpenRouterPayload):
            raise ValueError("prepare_payload_fn must return OpenRouterPayload object")
        
        # Call inherited async API method with retry and caching
        response = await self.call_api_async(payload=payload)
        
        # Parse vision response
        return self._parse_vision_response(response)
    
    def _parse_vision_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Extract vision analysis results from API response"""
        # Parse response.choices[0].message.content
        return self.parse_response(response)
```

**Key Features**:
- ✅ Inherits from OpenRouterService (inheritance pattern)
- ✅ Vision-specific operations
- ✅ Functional programming pattern for payload preparation
- ✅ Custom payload preparation functions supported
- ✅ Default payload preparation function included
- ✅ Parses vision analysis results

---

## Integration with ImageProcessor

### Current Architecture (Before Refactoring)

```
ImageProcessor
├── __init__(api_key, vision_model, ...)
├── _call_vision_api()  ← Direct OpenRouter API calls
├── _retry_with_backoff_image()
└── process_image_model()
```

**Issues**:
- ❌ Tight coupling with OpenRouter API
- ❌ Mixed concerns (orchestration + API logic)
- ❌ Hard to test
- ❌ Not reusable

### Proposed Architecture (After Refactoring)

```
ImageProcessor
├── __init__(api_key, vision_model, ...)
│   └── self.vision_service = VisionAPIService(
│           model=vision_model,
│           api_key=api_key,  # Optional: falls back to settings
│           use_cache=True,
│           cache_ttl=cache_ttl
│       )
├── _call_vision_api()  ← Delegates to vision_service
└── process_image_model()
```

**Benefits**:
- ✅ Separation of concerns
- ✅ Easy to test with mocks
- ✅ Reusable services
- ✅ Cleaner code

---

## Configuration

### Priority Order

1. **Constructor parameters** (highest priority)
2. **Environment variables**
3. **YAML configuration files**
4. **Default values** (lowest priority)

### Configuration Files

**config/openrouter.yaml**:
```yaml
openrouter:
  api_key: ${OPENROUTER_API_KEY}
  base_url: https://openrouter.ai/api/v1
  timeout: 60
  max_retries: 3
  default_model: qwen/qwen3-vl-8b-instruct
  convert_url_to_base64: false  # Use URLs by default
  use_cache: true  # Enable Redis caching
  cache_ttl: 604800  # 7 days in seconds
```

### Environment Variables

```bash
OPENROUTER_API_KEY=sk-xxx
USE_OPENROUTER_SERVICE=true
CONVERT_URL_TO_BASE64=false
OPENROUTER_USE_CACHE=true
OPENROUTER_CACHE_TTL=604800  # 7 days
```

---

## File Structure

```
qm_app/services/llm/
├── __init__.py
├── openrouter_service.py           # ← NEW: Low-level API client
├── vision_api_service.py           # ← NEW: Vision operations
├── llm_service.py                  # Existing Azure OpenAI service
├── exceptions.py                   # ← NEW: Custom exceptions
├── docs/
│   ├── README.md                   # ← This file
│   └── implementation_checklist.md # Implementation guide
├── tests/
│   ├── test_openrouter_service.py  # ← NEW
│   └── test_vision_api_service.py  # ← NEW
└── examples/
    └── test_vision_api.py          # ← NEW: Usage examples
```

---

## Refactoring Plan

### Phase 1: Create Foundation Services
1. Create `openrouter_service.py` with basic API functions
2. Create `vision_api_service.py` with analyze_images
3. Add unit tests for both services
4. Create exceptions.py for error handling

### Phase 2: Integrate with ImageProcessor
1. Update ImageProcessor to use VisionAPIService
2. Refactor `_call_vision_api()` to delegate to vision service
3. Remove direct OpenRouter API calls from ImageProcessor
4. Update integration tests

### Phase 3: Testing & Deployment
1. Run comprehensive tests
2. Deploy with feature flag
3. Monitor performance and errors
4. Remove old code after validation

---

## Caching Strategy

### Cache Implementation

OpenRouterService uses Redis caching with graceful fallback via `cache_utils`:

- **Cache Key Generation**: SHA-256 hash of deterministic payload fields (model, messages, temperature, max_tokens)
- **Cache Storage**: Redis with configurable TTL (default: 7 days)
- **Graceful Fallback**: If Redis is unavailable, cache operations silently fail and API calls proceed normally
- **Cache Utilities**: Uses `safe_cache_get()` and `safe_cache_set()` from `qm_app.services.cache_service.cache_utils`

### Cache Behavior

**When `use_cache=True` (default)**:
1. Before API call: Check cache for existing response
2. If cache hit: Return cached response immediately (no API call)
3. If cache miss: Make API call, then store response in cache
4. Cache key format: `openrouter:api:{sha256_hash}`

**When `use_cache=False`**:
- All requests bypass cache and go directly to API
- No cache reads or writes


### Cache Configuration

```python
from qm_app.services.llm.openrouter_service import OpenRouterService

# Enable caching (default)
service = OpenRouterService(
    use_cache=True,
    cache_ttl=3600 * 24 * 7  # 7 days
)

# Disable caching
service = OpenRouterService(use_cache=False)

# Override cache setting per request
response = await service.retry_with_backoff(
    payload=payload,
    use_cache=True,  # Override instance setting
)
```

### Cache Key Generation

Cache keys are deterministic based on:
- Model name
- Messages content (prompt + images)
- Temperature
- Max tokens

**Note**: Non-deterministic fields (like timestamps) are excluded from cache key generation to ensure consistent caching.

### Cache Utilities Integration

The service uses safe cache utilities that handle Redis failures gracefully:

```python
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set
)

# These methods:
# - Return default/False on Redis connection errors
# - Log warnings but don't raise exceptions
# - Prevent application crashes if Redis is down
```

### Performance Benefits

- **Reduced API Calls**: Identical requests return cached responses instantly
- **Cost Savings**: Fewer API calls = lower costs
- **Faster Response Times**: Cache hits are ~100x faster than API calls
- **Rate Limit Protection**: Caching reduces risk of hitting rate limits

---

## URL vs Base64 Mode

### URL Mode (Default)
- **When**: Images are publicly accessible
- **Pros**: Fast, low bandwidth (~3 KB payload)
- **Cons**: Requires public URLs

### Base64 Mode
- **When**: Images need authentication or aren't publicly accessible
- **Pros**: Always works, no external dependencies
- **Cons**: Slower (~60% overhead), high bandwidth (~42 KB payload)

**Configuration**:
```python
# URL mode (default) - uses default payload preparation function
vision_service = VisionAPIService(
    model="qwen/qwen3-vl-8b-instruct"
)
response = await vision_service.analyze_images(
    prompt="Analyze this image",
    images=["https://example.com/image.jpg"]  # URLs
)

# Base64 mode - provide custom payload preparation function
async def prepare_base64_payload(prompt: str, images: List[str], temp: float, max_tok: int) -> OpenRouterPayload:
    """Custom function to convert URLs to base64 before creating messages"""
    import base64
    import httpx
    from qm_app.services.llm.models.open_router_model import Message
    
    # Download and convert images to base64
    base64_images = []
    for img_url in images:
        async with httpx.AsyncClient() as client:
            response = await client.get(img_url)
            img_base64 = base64.b64encode(response.content).decode('utf-8')
            base64_images.append(f"data:image/jpeg;base64,{img_base64}")
    
    # Create message with text + base64 images using Message objects
    user_message = Message(role="user")
    user_message.add_text(prompt)
    for img_base64 in base64_images:
        user_message.add_image(img_base64)
    
    # Create payload (assuming service instance is available in scope)
    # In practice, you'd get the service instance or model name from context
    return OpenRouterPayload(
        model="qwen/qwen3-vl-8b-instruct",  # Or get from service instance
        messages=[user_message],
        temperature=temp,
        max_tokens=max_tok
    )

response = await vision_service.analyze_images(
    prompt="Analyze this image",
    images=["https://example.com/image.jpg"],
    prepare_payload_fn=prepare_base64_payload
)
```

---

## Error Handling

### Exception Hierarchy

```python
class OpenRouterError(Exception):
    """Base exception for OpenRouter errors"""

class OpenRouterAPIError(OpenRouterError):
    """API-level errors (4xx, 5xx)"""

class OpenRouterRateLimitError(OpenRouterAPIError):
    """Rate limit exceeded (429)"""

class OpenRouterTimeoutError(OpenRouterError):
    """Request timeout"""

class VisionAPIError(Exception):
    """Vision API errors"""
```

### Retry Strategy

```
Attempt 1: Wait 1s   (2^0)
Attempt 2: Wait 2s   (2^1)
Attempt 3: Wait 4s   (2^2)
Max: 3 retries
```

---

## Performance Metrics

### URL Mode Performance
- Request size: ~1 KB
- Response size: ~2 KB
- Latency: ~550ms
- Network usage: ~3 KB total

### Base64 Mode Performance
- Request size: ~40 KB (40x larger)
- Response size: ~2 KB
- Latency: ~950ms (60% slower)
- Network usage: ~42 KB total (14x larger)

**Recommendation**: Use URL mode unless images require authentication.

---

## Testing Strategy

### Unit Tests
- Test OpenRouterService independently
- Test VisionAPIService with mocked OpenRouter
- Test error handling and retries
- **Test LLMService tokenizer functionality** (NEW)

### Integration Tests
- Test with actual OpenRouter API
- Test ImageProcessor with services
- Test end-to-end workflows

### Running Tests

#### All LLM Service Tests
```bash
# Activate virtual environment first
source .venv/bin/activate

# Run all LLM service tests
python -m pytest qm_app/services/llm/tests/ -v

# Run specific test files
python -m pytest qm_app/services/llm/tests/test_llm_service_cache.py -v
python -m pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py -v
python -m pytest qm_app/services/llm/tests/test_openrouter_service.py -v
python -m pytest qm_app/services/llm/tests/test_vision_api_service.py -v
```

#### Tokenizer Tests (NEW)
```bash
# Run tokenizer tests only
python -m pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py -v

# Run with detailed output
python -m pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py -v --tb=short

# Run specific test class
python -m pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py::TestNumTokensFromMessages -v
python -m pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py::TestNumTokensFromDocs -v
python -m pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py::TestTokenizerIntegration -v
```

### Tokenizer Test Coverage

The tokenizer tests (`test_llm_service_tokenizer.py`) follow TDD principles and include:

**Test Classes:**
1. `TestNumTokensFromMessages` - Tests for message token counting
   - `test_basic_dict_messages` - Standard chat message format
   - `test_string_message` - Direct string messages
   - `test_empty_messages` - Empty message list
   - `test_unsupported_message_type` - Invalid message types (edge case)
   - `test_mixed_message_types` - Mixed dict and string messages

2. `TestNumTokensFromDocs` - Tests for document token counting
   - `test_basic_docs` - List of document objects
   - `test_cl100k_margin` - Verify 1.2x margin for cl100k_base
   - `test_non_cl100k_margin` - Verify 1.1x margin for other encodings
   - `test_empty_docs` - Empty document list

3. `TestCountTokens` - Tests for simple text token counting (NEW)
   - `test_count_tokens_basic` - Basic token counting from text string
   - `test_count_tokens_empty_string` - Empty string returns 0
   - `test_count_tokens_long_text` - Counting tokens for long text
   - `test_count_tokens_unicode` - Unicode and emoji support

4. `TestTokenCountCaching` - Tests for caching behavior (NEW)
   - `test_count_tokens_cache_enabled` - Cache is used when enabled
   - `test_count_tokens_cache_hit` - Cached value returned on cache hit
   - `test_count_tokens_cache_disabled` - Cache bypassed when disabled
   - `test_num_tokens_from_messages_cache_enabled` - Messages caching
   - `test_num_tokens_from_docs_cache_enabled` - Documents caching

5. `TestTokenizerIntegration` - Integration tests
   - `test_tokenizer_initialization` - Verify tokenizer setup
   - `test_disallowed_special_tokens` - Verify encode parameters

**Edge Cases Covered:**
- Empty inputs (messages, docs, text)
- Invalid message types (raises ValueError)
- Mixed message formats
- Safety margin calculations (1.1x vs 1.2x)
- disallowed_special=() parameter usage
- Cache enabled vs disabled behavior
- Cache hits vs cache misses
- Unicode and emoji text

**Mocking Strategy:**
- Uses minimal mocking (2-3 mocks):
  1. `tiktoken.get_encoding` - Returns mock tokenizer
  2. `tokenizer.encode` - Returns predictable token lists
  3. `safe_cache_get` / `safe_cache_set` - For caching tests

## Tokenizer Enhancement - Token Counting Methods

### Overview

LLMService provides three token counting methods with automatic caching support:

1. **`count_tokens(text: str)`** - Count tokens from plain text
2. **`num_tokens_from_messages(messages)`** - Count tokens from chat messages
3. **`num_tokens_from_docs(docs)`** - Count tokens from document objects

All methods support:
- ✅ Automatic caching when `cache_enabled=True` (default)
- ✅ Safety margin (1.2x for cl100k_base, 1.1x for others)
- ✅ tiktoken encoding (`cl100k_base` for GPT-4/Claude compatibility)

### Method: `count_tokens(text: str) -> int`

**Purpose**: Count tokens from a simple text string.

**Usage:**
```python
from qm_app.services.llm.llm_service import LLMService

# Initialize service (cache enabled by default)
llm_service = LLMService(cache_enabled=True)

# Count tokens from text
text = "Hello, world! This is a test."
token_count = llm_service.count_tokens(text)
print(f"Token count: {token_count}")  # e.g., 8 tokens (with margin)

# Empty string returns 0
token_count = llm_service.count_tokens("")  # Returns 0
```

**Features:**
- Returns 0 for empty strings
- Applies safety margin (1.2x for cl100k_base)
- Results cached for 1 hour when cache is enabled
- Accepts any UTF-8 text (including Unicode and emoji)

### Method: `num_tokens_from_messages(messages) -> int`

**Purpose**: Count tokens from chat messages (with role overhead).

**Usage:**
```python
# Chat messages format
messages = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "What is Python?"}
]

token_count = llm_service.num_tokens_from_messages(messages)
print(f"Total tokens: {token_count}")  # Includes ~3 token overhead per key

# Also supports string messages
messages = ["Just a string message"]
token_count = llm_service.num_tokens_from_messages(messages)
```

**Features:**
- Adds ~3 token overhead per message key (role, content, etc.)
- Supports dict messages `{"role": "...", "content": "..."}`
- Supports string messages
- Cached based on message content (JSON serialized)
- Raises `ValueError` for unsupported message types

### Method: `num_tokens_from_docs(docs) -> int`

**Purpose**: Count tokens from document objects (LlamaIndex format).

**Usage:**
```python
from llama_index.core import Document

# Create documents
docs = [
    Document(page_content="First document text"),
    Document(page_content="Second document text")
]

token_count = llm_service.num_tokens_from_docs(docs)
print(f"Total tokens across all docs: {token_count}")
```

**Features:**
- Expects objects with `page_content` attribute
- Sums tokens across all documents
- Cached based on combined document content
- Returns 0 for empty document list

### Caching Behavior

**Cache Keys:**
- `token_count:text:<hash>` - For `count_tokens()`
- `token_count:messages:<hash>` - For `num_tokens_from_messages()`
- `token_count:docs:<hash>` - For `num_tokens_from_docs()`

**Cache TTL:** 1 hour (3600 seconds)

**Cache Control:**
```python
# Enable caching (default)
llm_service = LLMService(cache_enabled=True)

# Disable caching
llm_service = LLMService(cache_enabled=False)

# Check if caching is enabled
print(llm_service.cache_enabled)  # True or False
```

**Performance Benefits:**
- **Repeated Calls**: Cached results return instantly (~100x faster)
- **Large Documents**: Avoid re-tokenizing the same large texts
- **Chunking Operations**: Cache token counts during chunk analysis
- **Cost Savings**: Reduced computational overhead

**Cache Invalidation:**
- Cache entries expire after 1 hour
- Restart Redis to clear all cached token counts
- Use `cache_enabled=False` to bypass cache entirely

### Example: Chunk Manager Integration

```python
from qm_app.services.llm.llm_service import LLMService
from llama_index.core import SimpleDirectoryReader

# Initialize LLM service with caching
llm_service = LLMService(cache_enabled=True)

# Load documents
reader = SimpleDirectoryReader(input_files=["large_file.txt"])
documents = reader.load_data()

# Count tokens (will be cached)
total_text = " ".join([doc.text for doc in documents])
token_count = llm_service.count_tokens(total_text)

# Second call returns cached result instantly
token_count_cached = llm_service.count_tokens(total_text)
# No tokenization occurs - returns cached value

# Check if chunking is needed
max_chunk_tokens = 80000
needs_chunking = token_count > max_chunk_tokens
print(f"Needs chunking: {needs_chunking}")
```



### Example Test Structure
```python
async def test_openrouter_service():
    """Test basic async API call"""
    # API key read from Django settings (or pass explicitly for testing)
    service = OpenRouterService(use_cache=False)  # Disable cache for testing
    # Or: service = OpenRouterService(api_key="test-key", use_cache=False)
    
    # Create payload using Message objects
    user_message = Message(role="user")
    user_message.add_text("What is in this image?")
    payload = service.prepare_payload(messages=[user_message])
    
    # Mock HTTP response
    response = await service.call_api_async(payload=payload)
    assert response is not None

def test_openrouter_service_sync():
    """Test basic sync API call"""
    service = OpenRouterService(use_cache=False)
    
    # Create payload using Message objects
    user_message = Message(role="user")
    user_message.add_text("Hello, world!")
    payload = service.prepare_payload(messages=[user_message])
    
    response = service.call_api_sync(payload=payload)
    assert response is not None

async def test_openrouter_service_caching():
    """Test caching functionality"""
    service = OpenRouterService(use_cache=True, cache_ttl=3600)
    
    # Create payload using Message objects
    user_message = Message(role="user")
    user_message.add_text("Test message")
    payload = service.prepare_payload(messages=[user_message])
    
    # First call - should hit API
    response1 = await service.call_api_async(payload=payload)
    
    # Second call - should hit cache
    response2 = await service.call_api_async(payload=payload)
    assert response1 == response2
    
    # Force refresh - should hit API again
    response3 = await service.call_api_async(payload=payload, use_cache=False)
    assert response3 is not None
```

---

## Migration Guide

### Step 1: Install Services
```python
from qm_app.services.llm.vision_api_service import VisionAPIService

# Create vision service (inherits from OpenRouterService)
# API key read from Django settings if not provided
vision_service = VisionAPIService(
    model="qwen/qwen3-vl-8b-instruct",
    api_key=None,  # Optional: falls back to settings.OPENROUTER_API_KEY
    use_cache=True,  # Enable Redis caching
    cache_ttl=3600 * 24 * 7  # 7 days
)
```

### Step 2: Update ImageProcessor
```python
class ImageProcessor:
    def __init__(self, api_key=None, vision_model, cache_ttl=3600*24*7, ...):
        # Old: Direct API calls
        # self.api_key = api_key or getattr(settings, 'OPENROUTER_API_KEY', None)
        
        # New: Use VisionAPIService (inherits from OpenRouterService)
        # Reads from Django settings if api_key not provided
        self.vision_service = VisionAPIService(
            model=vision_model,
            api_key=api_key,  # Optional: falls back to settings
            use_cache=True,  # Enable caching
            cache_ttl=cache_ttl
        )
```

### Step 3: Refactor API Calls
```python
# Old
async def _call_vision_api(self, payload):
    async with httpx.AsyncClient() as client:
        response = await client.post(...)
    return response.json()

# New
async def _call_vision_api(self, payload):
    return await self.vision_service.analyze_images(
        prompt=payload["prompt"],
        images=payload["images"],
        temperature=payload.get("temperature", 0.7)
    )
```

---

## Summary

### Key Improvements
1. **Layered Architecture**: Clear separation of concerns
2. **Reusability**: Services can be used by other components
3. **Testability**: Easy to mock and test independently
4. **Maintainability**: Smaller, focused classes
5. **Flexibility**: Easy to add new providers or features

### Next Steps
1. Review and approve architecture
2. Follow implementation_checklist.md
3. Create services with tests
4. Integrate with ImageProcessor
5. Deploy and monitor

For detailed implementation steps, see [implementation_checklist.md](./implementation_checklist.md).
