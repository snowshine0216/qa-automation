# LLM Service

Unified interface for Large Language Models (Claude, OpenAI, OpenRouter) with token counting, vision capabilities, and intelligent caching.

## Overview

The LLM Service provides a unified abstraction layer for multiple LLM providers:

- **Multi-Provider Support**: Claude (Anthropic), OpenAI, OpenRouter
- **Token Counting**: Accurate token counting for context window management
- **Vision Capabilities**: Image analysis and vision model integration
- **Caching Layer**: Automatic response caching to reduce API costs
- **Error Handling**: Retry logic and graceful error handling
- **Async Support**: Full async/await support for performance
- **Streaming**: Support for streaming responses

## Quick Start

### Installation

The service is included in QAnalyst. Configure your LLM provider credentials:

```bash
# In your .env file - Choose one or more providers
ANTHROPIC_API_KEY=your-claude-api-key
OPENAI_API_KEY=your-openai-api-key
OPENROUTER_API_KEY=your-openrouter-api-key

# Set default provider
LLM_DEFAULT_PROVIDER=anthropic  # or openai, openrouter
```

### Basic Usage

```python
from qm_app.services.llm.llm_service import LLMService

# Initialize the service
llm_service = LLMService()

# Simple text completion
response = await llm_service.invoke(
    prompt="Analyze these test results and identify root causes",
    provider="claude"  # optional, uses default if not specified
)

print(response)
```

## Core Components

### 1. LLMService (Main Facade)
**File**: `llm_service.py`

The primary entry point for LLM operations:

```python
from qm_app.services.llm.llm_service import LLMService

llm = LLMService(cache_enabled=True)

# Chat-style completion with messages
messages = [
    {"role": "system", "content": "You are a test analysis expert."},
    {"role": "user", "content": "Analyze these failures: ..."}
]

response = await llm.invoke_with_messages(
    messages=messages,
    model="claude-opus-4-5",
    temperature=0.7,
    max_tokens=2000
)

# Access token count before invoking
token_count = await llm.num_tokens_from_messages(messages)
print(f"Request will use ~{token_count} tokens")
```

### 2. OpenRouter Service
**File**: `openrouter_service.py`

Access models via OpenRouter API:

```python
from qm_app.services.llm.openrouter_service import OpenRouterService

openrouter = OpenRouterService()

# List available models
models = await openrouter.list_models()

# Use specific model
response = await openrouter.invoke(
    prompt="Summarize this test report",
    model="openai/gpt-4-turbo-preview"
)
```

### 3. Vision API Service
**File**: `vision_api_service.py`

Process images with vision models:

```python
from qm_app.services.llm.vision_api_service import VisionAPIService

vision = VisionAPIService()

# Analyze image
analysis = await vision.analyze_image(
    image_path="/path/to/screenshot.png",
    prompt="Describe any UI changes in this screenshot",
    model="gpt-4-vision"
)

print(f"Analysis: {analysis['description']}")
```

## Token Counting

### Count Tokens from Text

```python
# Simple text token counting
text = "This is a sample text to count tokens"
token_count = llm_service.count_tokens(text)
print(f"Text uses {token_count} tokens")
```

### Count Tokens from Messages

```python
# Messages format (chat completions)
messages = [
    {"role": "system", "content": "You are helpful assistant"},
    {"role": "user", "content": "What is Python?"},
    {"role": "assistant", "content": "Python is a programming language..."},
]

token_count = llm_service.num_tokens_from_messages(messages)
print(f"Messages use {token_count} tokens")
```

### Count Tokens from Documents

```python
from llama_index.core import Document

# Document objects with page_content
docs = [
    Document(page_content="First document..."),
    Document(page_content="Second document..."),
]

token_count = llm_service.num_tokens_from_docs(docs)
print(f"Documents use {token_count} tokens")
```

### Token Counting with Caching

```python
# Token counts are cached for performance
llm_service = LLMService(cache_enabled=True)

# First call - calculates tokens
count1 = llm_service.count_tokens("test text")

# Second call - returns cached value instantly
count2 = llm_service.count_tokens("test text")

print(f"Same text uses {count1} tokens (same result: {count1 == count2})")
```

## Advanced Usage

### Streaming Responses

```python
# Stream response for long outputs
stream = await llm_service.invoke_streaming(
    prompt="Generate a detailed test report",
    model="claude-opus-4-5"
)

async for chunk in stream:
    print(chunk, end="", flush=True)
```

### Vision Analysis

```python
# Analyze UI changes in images
visual_analysis = await llm_service.analyze_visual_diff(
    baseline_image="/path/to/baseline.png",
    current_image="/path/to/current.png",
    prompt="List all CSS changes"
)

print(f"Changes: {visual_analysis}")
```

### RAG (Retrieval Augmented Generation)

```python
from qm_app.services.chroma import ChromaService

# Retrieve relevant documents
chroma = ChromaService()
relevant_docs = await chroma.search(
    query="test failures",
    limit=5
)

# Combine with LLM
context = "\n".join([doc.content for doc in relevant_docs])
response = await llm_service.invoke(
    prompt=f"Based on this context: {context}\n\nAnswer: How to fix these failures?"
)
```

### Batch Processing

```python
# Process multiple prompts efficiently
prompts = [
    "Analyze test result 1",
    "Analyze test result 2",
    "Analyze test result 3",
]

responses = await llm_service.batch_invoke(
    prompts=prompts,
    model="claude-opus-4-5"
)

for prompt, response in zip(prompts, responses):
    print(f"{prompt}: {response}")
```

## Running Tests

### Run All LLM Service Tests

```bash
# Run all tests
pytest qm_app/services/llm/tests/ -v

# Run specific test file
pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py -v

# Run with coverage
pytest qm_app/services/llm/tests/ --cov=qm_app.services.llm
```

### Run Provider-Specific Tests

```bash
# OpenRouter tests
pytest qm_app/services/llm/tests/test_openrouter_service.py -v

# Vision API tests
pytest qm_app/services/llm/tests/test_vision_api_service.py -v

# Cache tests
pytest qm_app/services/llm/tests/test_llm_service_cache.py -v
```

### Run Token Counting Tests

```bash
# Tokenizer tests
pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py -v

# Specific tokenizer tests
pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py::TestNumTokensFromMessages -v
pytest qm_app/services/llm/tests/test_llm_service_tokenizer.py::TestNumTokensFromDocs -v
```

## Configuration

### LLM Settings

Configure in your settings or environment:

```python
# settings.py or .env
LLM_CONFIG = {
    'default_provider': 'anthropic',
    'cache_enabled': True,
    'cache_ttl': 86400,  # 24 hours
    'temperature': 0.7,
    'max_tokens': 2000,
    'retry_attempts': 3,
}
```

### Provider-Specific Configuration

```python
# Anthropic (Claude)
ANTHROPIC_CONFIG = {
    'api_key': 'your-api-key',
    'model': 'claude-opus-4-5',
    'timeout': 60,
}

# OpenAI
OPENAI_CONFIG = {
    'api_key': 'your-api-key',
    'model': 'gpt-4',
    'organization': 'your-org',
}

# OpenRouter
OPENROUTER_CONFIG = {
    'api_key': 'your-api-key',
    'base_url': 'https://openrouter.ai/api/v1',
}
```

## API Reference

### LLMService Methods

| Method | Description |
|--------|-------------|
| `invoke()` | Simple text completion |
| `invoke_with_messages()` | Chat-style completion |
| `invoke_streaming()` | Streaming response |
| `count_tokens()` | Count tokens in text |
| `num_tokens_from_messages()` | Count tokens in messages |
| `num_tokens_from_docs()` | Count tokens in documents |
| `analyze_visual_diff()` | Analyze image differences |
| `batch_invoke()` | Process multiple prompts |

### Vision API Methods

| Method | Description |
|--------|-------------|
| `analyze_image()` | Analyze single image |
| `compare_images()` | Compare two images |
| `extract_text()` | Extract text from image |

## Error Handling

### Handle Provider Errors

```python
from qm_app.services.llm.exceptions import (
    LLMProviderError,
    LLMTokenError,
    LLMRateLimitError
)

try:
    response = await llm_service.invoke(prompt="test")
except LLMRateLimitError:
    print("Rate limited - waiting before retry")
    await asyncio.sleep(60)
except LLMProviderError as e:
    print(f"Provider error: {e}")
```

### Retry Logic

```python
# Automatic retry with exponential backoff
response = await llm_service.invoke_with_retry(
    prompt="test",
    max_retries=3,
    backoff_factor=2
)
```

## Performance Tips

1. **Token Counting**: Count tokens before invoking to check if within limits
2. **Caching**: Enable caching for frequently used prompts
3. **Streaming**: Use streaming for long responses
4. **Batch Processing**: Process multiple requests together when possible
5. **Provider Selection**: Choose provider based on model requirements

## Integration Examples

### With Visual Diff Service

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.llm.llm_service import LLMService

analyzer = VisualDiffAnalyzer()
llm = LLMService()

# Analyze visual differences
visual_result = await analyzer.analyze(
    baseline_image="baseline.png",
    current_image="current.png"
)

# Use LLM to describe changes
description = await llm.invoke(
    prompt=f"Describe these UI changes: {visual_result['differences']}"
)
```

### With Test Result Service

```python
from qm_app.services.test_result_service import TestResultService
from qm_app.services.llm.llm_service import LLMService

test_service = TestResultService()
llm = LLMService()

# Get failed tests
failures = await test_service.get_failed_tests()

# Generate analysis
analysis = await llm.invoke(
    prompt=f"Analyze these test failures and suggest fixes:\n{failures}"
)
```

### With Prompt Templates

```python
from qm_app.services.prompt_templates import PromptTemplateService
from qm_app.services.llm.llm_service import LLMService

templates = PromptTemplateService()
llm = LLMService()

# Get template
template = await templates.get_template('test_analysis')

# Render with data
prompt = template.render(
    failures=failures,
    environment='production'
)

# Invoke LLM
response = await llm.invoke(prompt)
```

## Troubleshooting

### API Key Issues

```python
# Check if API key is set
import os
if not os.getenv('ANTHROPIC_API_KEY'):
    print("ANTHROPIC_API_KEY not set")
```

### Token Limit Exceeded

```python
# Check token count before invoking
token_count = llm_service.count_tokens(prompt)
model_limit = 8000  # Example limit

if token_count > model_limit:
    print(f"Prompt too long: {token_count} > {model_limit}")
    # Reduce prompt size
```

### Slow Responses

```python
# Use streaming for large outputs
stream = await llm_service.invoke_streaming(
    prompt="generate long report",
    model="claude-opus-4-5"
)

# Or reduce max_tokens
response = await llm_service.invoke(
    prompt="test",
    max_tokens=1000  # Reduce from default
)
```

## Documentation

For more details:
- `docs/README.md` - Full service documentation
- `docs/TOKENIZER_USAGE.md` - Token counting details
- `docs/VISION_API.md` - Vision model usage
- `docs/CACHING_STRATEGY.md` - Caching configuration

## Contributing

When contributing to LLM Service:

1. Add tests for new LLM features
2. Test with multiple providers
3. Document new methods thoroughly
4. Run all tests: `pytest qm_app/services/llm/`

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review example tests
3. Check provider documentation
4. Open an issue in the project repository
