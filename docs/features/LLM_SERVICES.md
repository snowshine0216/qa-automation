# LLM Services

## Overview

The LLM Services module provides a comprehensive framework for interacting with Large Language Models (LLMs) through multiple providers:

- **Azure OpenAI** via `LLMService` - High-level LangChain integration for chat completions and embeddings
- **OpenRouter API** via `OpenRouterService` and `VisionAPIService` - Direct API access for text and vision models

All services offer a layered architecture with robust error handling, caching, and retry mechanisms optimized for production use.

---
## Architecture

### Service Hierarchy

```mermaid
graph TD
    A[LLMService] --> H[Azure OpenAI]
    A --> I[LangChain]
    A --> E[Cache Utils]
    A --> F[Tenacity Retry]
    
    B[OpenRouterService] --> D[OpenAI SDK]
    B --> E[Cache Utils]
    B --> F[Tenacity Retry]
    
    C[VisionAPIService] --> B
    
    style A fill:#e1f5ff
    style B fill:#fff3e0
    style C fill:#f3e5f5
    style H fill:#c8e6c9
    style I fill:#ffccbc
```

**Service Layers:**

1. **[LLMService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/llm/llm_service.py)** - High-level Azure OpenAI + LangChain integration
   - Azure OpenAI integration via LangChain
   - Embedding generation (Azure OpenAI Embeddings)
   - LLM invocation with prompt templates
   - Chain execution with caching
   - Retry logic with tenacity (429 errors only)
   - Redis caching with graceful fallback

2. **[OpenRouterService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/llm/openrouter_service.py)** - Low-level API client for OpenRouter
   - Direct API communication using OpenAI SDK
   - Retry logic with tenacity (429 errors only)
   - Redis caching with graceful fallback
   - Sync and async methods

3. **[VisionAPIService](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/llm/vision_api_service.py)** - Vision-specific operations
   - Inherits from OpenRouterService
   - Image analysis with vision models
   - Flexible payload preparation

---

## Configuration

### YAML Configuration

Configuration is loaded from `config/analyzer_config.yaml`:

```yaml
analyzer:
  openrouter:
    model: "qwen/qwen3-vl-8b-instruct"
    base_url: "https://openrouter.ai/api/v1"
    timeout: 60
    retry_times: 3
    http_referer: "https://qanalyst.microstrategy.com"
    site_title: "Visual Analysis"
  
  cache:
    enabled: true
    ttl: 604800  # 7 days
```

### Environment Variables

**OpenRouter API (for OpenRouterService and VisionAPIService):**

Set in `quality_management/settings.py`:

```python
OPENROUTER_API_KEY = "sk-or-v1-..."  # Required for OpenRouter services
```

**Azure OpenAI API (for LLMService):**

Set in `quality_management/settings.py`:

```python
# Azure OpenAI Configuration
AZURE_4O_OPENAI_KEY = "your-azure-api-key"
AZURE_4O_BASE_URL = "https://your-resource.openai.azure.com/"
AZURE_4O_API_VERSION = "2024-02-01"
AZURE_4O_MODEL = "gpt-4"  # Deployment name for chat
AZURE_EMBEDDING_MODEL = "text-embedding-ada-002"  # Deployment name for embeddings
```

---

## Usage Examples

### Basic API Call (Sync)

```python
from qm_app.services.llm.openrouter_service import OpenRouterService
from qm_app.services.llm.models.open_router_model import Message

# Initialize service
service = OpenRouterService(model="qwen/qwen3-vl-8b-instruct")

# Prepare message
message = Message(role="user")
message.add_text("Explain quantum computing in simple terms")

# Prepare payload
payload = service.prepare_payload(
    messages=[message],
    temperature=0.1,
    max_tokens=1000
)

# Make API call (with caching and retry)
response = service.call_api_sync(payload)

# Parse response
content = service.parse_response(response)
print(content)
```

### Async API Call

```python
import asyncio
from qm_app.services.llm.openrouter_service import OpenRouterService
from qm_app.services.llm.models.open_router_model import Message

async def analyze_text():
    service = OpenRouterService()
    
    message = Message(role="user")
    message.add_text("Summarize this text: ...")
    
    payload = service.prepare_payload(messages=[message])
    response = await service.call_api_async(payload)
    
    return service.parse_response(response)

# Run async function
result = asyncio.run(analyze_text())
```

### Vision Analysis

```python
from qm_app.services.llm.vision_api_service import VisionAPIService

async def analyze_image():
    vision_service = VisionAPIService()
    
    result = await vision_service.analyze_images(
        prompt="Describe what you see in this image",
        images=["https://example.com/image.jpg"],
        temperature=0.1,
        max_tokens=1000
    )
    
    return result["content"]
```

### Custom Payload Preparation

```python
from qm_app.services.llm.vision_api_service import VisionAPIService
from qm_app.services.llm.models.open_router_model import Message, OpenRouterPayload

def custom_prepare_payload(prompt, images, temperature, max_tokens):
    """Custom payload with system message"""
    system_msg = Message(role="system")
    system_msg.add_text("You are an expert image analyst")
    
    user_msg = Message(role="user")
    user_msg.add_text(prompt)
    for img in images:
        user_msg.add_image(img)
    
    return OpenRouterPayload(
        model="qwen/qwen3-vl-8b-instruct",
        messages=[system_msg, user_msg],
        temperature=temperature,
        max_tokens=max_tokens
    )

# Use custom payload function
vision_service = VisionAPIService()
result = await vision_service.analyze_images(
    prompt="Analyze this UI screenshot",
    images=["https://example.com/ui.png"],
    prepare_payload_fn=custom_prepare_payload
)
```

### LLMService - LangChain Integration

The `LLMService` provides high-level integration with Azure OpenAI through LangChain, offering embedding generation and LLM invocation with automatic caching and retry logic.

#### Initialize LLMService

```python
from qm_app.services.llm.llm_service import LLMService

# Initialize with caching enabled (default)
llm_service = LLMService(cache_enabled=True)

# Initialize with caching disabled
llm_service = LLMService(cache_enabled=False)
```

#### Generate Embeddings (Sync)

```python
from qm_app.services.llm.llm_service import LLMService

# Initialize service
llm_service = LLMService()

# Generate embeddings for text
text = "This is a sample text for embedding generation"
embeddings = llm_service.generate_embeddings(text)

# embeddings is a List[float] with the vector representation
print(f"Generated {len(embeddings)} dimensional embedding")
```

#### Generate Embeddings (Async)

```python
import asyncio
from qm_app.services.llm.llm_service import LLMService

async def generate_embeddings_async():
    llm_service = LLMService()
    
    # Generate embeddings asynchronously
    text = "This is a sample text for embedding generation"
    embeddings = await llm_service.agenerate_embeddings(text)
    
    return embeddings

# Run async function
embeddings = asyncio.run(generate_embeddings_async())
```

#### LLM Invocation with Caching

```python
import asyncio
from qm_app.services.llm.llm_service import LLMService

async def invoke_llm():
    llm_service = LLMService()
    
    # Invoke LLM with automatic caching
    prompt = "Explain the concept of dependency injection in software engineering"
    response = await llm_service.ainvoke_with_cache(
        prompt=prompt,
        cache_key_prefix="llm",  # Cache key prefix (default: "llm")
        ttl=3600,                # Cache TTL in seconds (optional)
        use_cache=True           # Override cache_enabled (optional)
    )
    
    print(response)
    return response

# Run async function
result = asyncio.run(invoke_llm())
```

#### LangChain Chain Integration

```python
import asyncio
from qm_app.services.llm.llm_service import LLMService
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

async def analyze_with_chain():
    llm_service = LLMService()
    
    # Get LLM instance
    llm = llm_service.get_llm()
    
    # Create a LangChain chain
    prompt_template = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant that analyzes text and returns JSON."),
        ("user", "Analyze the following notes and categorize them: {notes}")
    ])
    
    chain = prompt_template | llm | JsonOutputParser()
    
    # Invoke chain with automatic caching and retry
    input_data = {
        "notes": "Bug in login page. Feature request for dark mode. Performance issue in dashboard."
    }
    
    result = await llm_service.async_cached_chain_invoke(
        chain=chain,
        input_data=input_data,
        cache_prefix="note_analysis",  # Cache key prefix
        cache_enabled=True,             # Override cache_enabled (optional)
        ttl=7200                        # Cache TTL in seconds (optional)
    )
    
    print(result)
    return result

# Run async function
result = asyncio.run(analyze_with_chain())
```

#### Batch Processing with Embeddings

```python
import asyncio
from qm_app.services.llm.llm_service import LLMService

async def batch_generate_embeddings():
    llm_service = LLMService()
    
    texts = [
        "First document about machine learning",
        "Second document about natural language processing",
        "Third document about computer vision"
    ]
    
    # Generate embeddings for all texts concurrently
    tasks = [llm_service.agenerate_embeddings(text) for text in texts]
    embeddings_list = await asyncio.gather(*tasks)
    
    return embeddings_list

# Run async function
all_embeddings = asyncio.run(batch_generate_embeddings())
```

#### Disable Caching for Real-Time Responses

```python
import asyncio
from qm_app.services.llm.llm_service import LLMService

async def get_realtime_response():
    llm_service = LLMService()
    
    # Disable caching for this specific call
    prompt = "What is the current time?"
    response = await llm_service.ainvoke_with_cache(
        prompt=prompt,
        use_cache=False  # Force disable caching
    )
    
    return response

# Run async function
result = asyncio.run(get_realtime_response())
```

---

## Error Handling

### Custom Exceptions

**OpenRouter Services:**

```python
from qm_app.services.llm.exceptions import (
    OpenRouterAPIError,        # General API errors
    OpenRouterRateLimitError,  # HTTP 429 rate limit
    VisionAPIError             # Vision-specific errors
)

try:
    response = service.call_api_sync(payload)
except OpenRouterRateLimitError as e:
    # Rate limit hit - retry handled automatically
    logger.warning(f"Rate limited: {e}")
except OpenRouterAPIError as e:
    # Other API errors - no retry
    logger.error(f"API error: {e}")
```

**LLMService:**

```python
from qm_app.services.llm.llm_service import RateLimitError

try:
    response = await llm_service.ainvoke_with_cache(prompt)
except RateLimitError as e:
    # Rate limit hit - retry handled automatically
    logger.warning(f"Rate limited: {e}")
except Exception as e:
    # Other errors - no retry
    logger.error(f"LLM error: {e}")
```

### Retry Logic

**OpenRouter Services - Automatic Retry (HTTP 429 Only):**

```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=15),
    retry=retry_if_exception_type(OpenRouterRateLimitError)
)
def call_api_sync(self, payload, use_cache=None):
    # Only retries on OpenRouterRateLimitError (HTTP 429)
    # Other errors fail immediately
```

**OpenRouter Retry Behavior:**
- **Retries**: Only HTTP 429 (rate limit) errors
- **Max Attempts**: 3 attempts total
- **Backoff**: Exponential (4s, 8s, 15s)
- **No Retry**: HTTP 400, 500, network errors

**LLMService - Automatic Retry (HTTP 429 Only):**

```python
@retry(
    retry=retry_if_exception_type(RateLimitError),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True
)
async def _invoke_with_retry(self, prompt: str, **kwargs) -> str:
    # Only retries on RateLimitError (HTTP 429)
    # Other errors fail immediately
```

**LLMService Retry Behavior:**
- **Retries**: Only HTTP 429 (rate limit) errors
- **Max Attempts**: 3 attempts total
- **Backoff**: Exponential (1s, 2s, 4s, up to max 10s)
- **No Retry**: HTTP 400, 500, network errors
- **Applies to**: Both `ainvoke_with_cache()` and `async_cached_chain_invoke()`

---

## Caching Strategy

### Cache Key Generation

Uses standardized `generate_llm_cache_key()` from [cache_utils.py](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/cache_service/cache_utils.py):

```python
from qm_app.services.cache_service.cache_utils import generate_llm_cache_key

# Cache key format: llm:api:{sha256_hash}
cache_key = generate_llm_cache_key(
    operation="api",
    content=json.dumps(payload.to_dict(), sort_keys=True),
    model=self.model
)
```

**Cache Key Components:**
- `operation`: "api" for API calls
- `content`: JSON payload (sorted for consistency)
- `model`: Model name (e.g., "qwen/qwen3-vl-8b-instruct")

### Cache Configuration

```python
# Enable/disable caching
service = OpenRouterService()
response = service.call_api_sync(payload, use_cache=True)  # Use cache
response = service.call_api_sync(payload, use_cache=False) # Skip cache

# Default TTL: 7 days (configurable in YAML)
self.cache_ttl = 604800  # seconds
```

### Cache Fallback

Cache operations use safe wrappers that gracefully handle Redis failures:

```python
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

# Returns None if Redis is down (no application crash)
cached = safe_cache_get(cache_key)

# Returns False if Redis is down (continues without caching)
safe_cache_set(cache_key, response, timeout=ttl)
```

---

## Best Practices

### 1. Use Async Methods for I/O Operations

```python
# ✅ Good - Non-blocking
async def process_multiple():
    tasks = [service.call_api_async(p) for p in payloads]
    results = await asyncio.gather(*tasks)

# ❌ Bad - Blocking
def process_multiple():
    results = [service.call_api_sync(p) for p in payloads]
```

### 2. Enable Caching for Repeated Queries

```python
# ✅ Good - Cache enabled (default)
response = await service.call_api_async(payload)

# ⚠️ Use case - Disable for real-time data
response = await service.call_api_async(payload, use_cache=False)
```

### 3. Handle Rate Limits Gracefully

```python
# ✅ Good - Let retry decorator handle it
try:
    response = await service.call_api_async(payload)
except OpenRouterRateLimitError:
    # This should rarely happen (retry exhausted)
    logger.error("Rate limit exceeded after retries")
except OpenRouterAPIError as e:
    # Handle other errors
    logger.error(f"API error: {e}")
```

### 4. Use Appropriate Temperature Settings

```python
# Factual/deterministic tasks
payload = service.prepare_payload(messages, temperature=0.1)

# Creative/varied responses
payload = service.prepare_payload(messages, temperature=0.9)

# Balanced (default)
payload = service.prepare_payload(messages, temperature=0.7)
```

### 5. Limit Token Usage

```python
# Set appropriate max_tokens to control costs
payload = service.prepare_payload(
    messages=[message],
    max_tokens=500  # Limit response length
)
```

### 6. Choose the Right Service

**Use LLMService when:**
- Working with LangChain components (chains, prompts, output parsers)
- Need Azure OpenAI integration
- Generating embeddings for semantic search
- Building complex prompt templates

**Use OpenRouterService when:**
- Need direct API control
- Using vision models for image analysis
- Want to use specific OpenRouter models
- Need custom payload preparation

```python
# ✅ Good - LLMService for LangChain
from qm_app.services.llm.llm_service import LLMService
llm_service = LLMService()
llm = llm_service.get_llm()
chain = prompt_template | llm | parser

# ✅ Good - OpenRouterService for vision
from qm_app.services.llm.vision_api_service import VisionAPIService
vision_service = VisionAPIService()
result = await vision_service.analyze_images(prompt, images)
```

### 7. Handle RateLimitError Properly

```python
from qm_app.services.llm.llm_service import LLMService, RateLimitError

async def safe_llm_invoke():
    llm_service = LLMService()
    
    try:
        response = await llm_service.ainvoke_with_cache(prompt)
        return response
    except RateLimitError as e:
        # Rate limit exceeded after retries
        logger.error(f"Rate limit exhausted: {e}")
        # Implement fallback or queue for later
        return None
    except Exception as e:
        # Other errors (no retry)
        logger.error(f"LLM error: {e}")
        raise
```

### 8. Use Batch Processing for Multiple Embeddings

```python
# ✅ Good - Concurrent processing
async def process_documents(documents):
    llm_service = LLMService()
    tasks = [llm_service.agenerate_embeddings(doc) for doc in documents]
    embeddings = await asyncio.gather(*tasks)
    return embeddings

# ❌ Bad - Sequential processing
async def process_documents_slow(documents):
    llm_service = LLMService()
    embeddings = []
    for doc in documents:
        emb = await llm_service.agenerate_embeddings(doc)
        embeddings.append(emb)
    return embeddings
```

---

## Common Pitfalls

### ❌ Don't Call Django Setup in Service Files

```python
# ❌ Bad - In service file
if not settings.configured:
    django.setup()

# ✅ Good - Only in standalone scripts
if __name__ == "__main__":
    import django
    django.setup()
```

### ❌ Don't Retry All Errors

```python
# ❌ Bad - Retries everything (wastes time on 400 errors)
@retry(stop=stop_after_attempt(3))
def call_api():
    ...

# ✅ Good - Only retry rate limits
@retry(
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type(OpenRouterRateLimitError)
)
def call_api():
    ...
```

### ❌ Don't Use Custom Cache Keys

```python
# ❌ Bad - Custom format
cache_key = f"my_cache:{hash}"

# ✅ Good - Use standardized function
cache_key = generate_llm_cache_key("api", content, model=model)
```

---

## Testing

### Unit Tests

Run tests for OpenRouter and Vision services:

```bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
python -m pytest qm_app/services/llm/tests/test_openrouter_service.py -v
python -m pytest qm_app/services/llm/tests/test_vision_api_service.py -v
```

### Integration Tests

**OpenRouter Services (requires OpenRouter API key):**

```bash
# Set API key
export OPENROUTER_API_KEY="sk-or-v1-..."

# Run integration tests
python qm_app/services/llm/openrouter_service.py
python qm_app/services/llm/vision_api_service.py
```

**LLMService (requires Azure OpenAI credentials):**

```bash
# Ensure Azure OpenAI settings are configured in settings.py
# AZURE_4O_OPENAI_KEY, AZURE_4O_BASE_URL, AZURE_4O_API_VERSION, etc.

# Run integration test
python qm_app/services/llm/llm_service.py

# This will test embedding generation
# Expected output: List of embedding floats
```

---

## Related Documentation

- [Development Workflow](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/.cursor/rules/development-workflow.mdc)
- [Django Conventions](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/.cursor/rules/django-conventions.mdc)
- [Cache Utils](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/cache_service/cache_utils.py)
- [LLM Models](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/llm/models/open_router_model.py)
- [LLM Exceptions](file:///Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst/qm_app/services/llm/exceptions.py)
