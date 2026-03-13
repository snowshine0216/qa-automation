# OpenRouter Service - Quick Reference Guide

## Overview
Extract OpenRouter vision API logic from `ImageProcessor` into a dedicated `OpenRouterService` to improve modularity and add support for flexible image format handling.

---

## Key Changes at a Glance

### 1. New Service: OpenRouterService

**Location**: `qm_app/services/llm/openrouter_service.py`

**Purpose**: Handle all OpenRouter Vision API interactions

**Key Features**:
- Async/sync support
- Automatic retry with exponential backoff
- Support for URL and base64 image formats
- Rate limiting and error handling
- Response parsing and validation

### 2. New Flag: convert_url_to_base64

**Purpose**: Control whether image URLs should be converted to base64 before sending to API

**Default**: `False` (use URLs directly)

**When to use `True`**:
- When vision model doesn't support URL references
- When images are behind authentication
- When you want to reduce external dependencies

**When to use `False`**:
- When vision model supports URLs (OpenRouter models do)
- To reduce payload size
- To improve performance

---

## Quick Start

### Basic Usage

```python
from qm_app.services.llm.openrouter_service import OpenRouterService

# Initialize service
service = OpenRouterService(
    api_key="your_api_key",  # Optional, defaults to settings.OPENROUTER_API_KEY
    model='qwen/qwen3-vl-8b-instruct',
    convert_url_to_base64=False  # Use URLs directly
)

# Analyze images
result = await service.analyze_images(
    prompt="Compare these two images and identify differences",
    images=[
        "https://example.com/image1.png",
        "https://example.com/image2.png"
    ],
    temperature=0.1,
    max_tokens=5000
)

print(result)
```

### With Base64 Conversion

```python
# Initialize with base64 conversion
service = OpenRouterService(
    convert_url_to_base64=True  # Convert URLs to base64
)

# URLs will be automatically converted to base64
result = await service.analyze_images(
    prompt="Analyze this image",
    images=["https://example.com/image.png"]
)
```

### Using in ImageProcessor

```python
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor

# Create processor with base64 conversion enabled
processor = ImageProcessor(
    concurrency_limit=5,
    convert_url_to_base64=True  # NEW FLAG
)

# Process test case (internally uses OpenRouterService)
result = await processor.process_test_case(test_case)
```

---

## Configuration

### Environment Variables

```bash
# .env
OPENROUTER_API_KEY=sk-or-v1-xxxxx
USE_OPENROUTER_SERVICE=True  # Enable new service
CONVERT_URL_TO_BASE64=False  # Default: use URLs
```

### YAML Configuration

```yaml
# config/openrouter.yaml
openrouter:
  api_key: ${OPENROUTER_API_KEY}
  default_model: 'qwen/qwen3-vl-8b-instruct'
  timeout: 60
  max_retries: 3
  convert_url_to_base64: false
  
  models:
    qwen:
      temperature: 0.1
      max_tokens: 5000
```

---

## API Reference

### OpenRouterService Class

#### Constructor

```python
OpenRouterService(
    api_key: Optional[str] = None,
    model: str = 'qwen/qwen3-vl-8b-instruct',
    timeout: int = 60,
    max_retries: int = 3,
    convert_url_to_base64: bool = False
)
```

**Parameters**:
- `api_key`: OpenRouter API key (defaults to `settings.OPENROUTER_API_KEY`)
- `model`: Vision model identifier
- `timeout`: Request timeout in seconds
- `max_retries`: Maximum retry attempts on failure
- `convert_url_to_base64`: If `True`, convert image URLs to base64

#### analyze_images()

```python
async def analyze_images(
    prompt: str,
    images: List[str],
    temperature: float = 0.1,
    max_tokens: int = 5000,
    response_format: Optional[Dict] = None
) -> Dict[str, Any]
```

**Parameters**:
- `prompt`: Analysis instruction/prompt
- `images`: List of image URLs or base64 data URIs
- `temperature`: Model temperature (0.0-1.0)
- `max_tokens`: Maximum tokens in response
- `response_format`: Optional format specification (e.g., `{"type": "json_object"}`)

**Returns**: API response dictionary

**Raises**:
- `OpenRouterAPIError`: On API errors
- `OpenRouterRateLimitError`: On rate limit
- `ValueError`: On invalid inputs

---

## Error Handling

### Exception Hierarchy

```python
OpenRouterError                 # Base exception
├── OpenRouterAPIError          # API request/response errors
├── OpenRouterRateLimitError    # Rate limit exceeded
└── OpenRouterAuthError         # Authentication failed
```

### Example Error Handling

```python
from qm_app.services.llm.openrouter_service import (
    OpenRouterService,
    OpenRouterAPIError,
    OpenRouterRateLimitError
)

try:
    result = await service.analyze_images(prompt, images)
except OpenRouterRateLimitError as e:
    logger.warning(f"Rate limited, will retry: {e}")
    await asyncio.sleep(60)  # Wait before retry
except OpenRouterAPIError as e:
    logger.error(f"API error: {e.status_code} - {e}")
    # Handle error
```

---

## Performance Considerations

### URL vs Base64 Mode

| Aspect | URL Mode | Base64 Mode |
|--------|----------|-------------|
| **Payload Size** | Small (~100 bytes per image) | Large (~1.3x original size) |
| **Network Calls** | 1 call to API | 1 call per image + 1 call to API |
| **Latency** | Low | Higher (conversion overhead) |
| **Reliability** | Requires accessible URLs | Works with any image |
| **Use Case** | Public images, good network | Private images, restricted access |

### Recommendations

1. **Use URL mode (default)** when:
   - Images are publicly accessible
   - Using OpenRouter models (support URLs)
   - Performance is critical

2. **Use Base64 mode** when:
   - Images are behind authentication
   - URLs have short expiration
   - Vision model doesn't support URLs

---

## Testing

### Unit Tests

```python
# Test basic functionality
pytest qm_app/services/llm/tests/test_openrouter_service.py

# Test with coverage
pytest --cov=qm_app.services.llm.openrouter_service qm_app/services/llm/tests/
```

### Integration Tests

```python
# Test ImageProcessor integration
pytest qm_app/services/visual_diff/tests/test_image_processor_integration.py
```

### Manual Testing

```python
# Run example script
python qm_app/services/llm/examples/test_openrouter.py
```

---

## Migration Guide

### For ImageProcessor Users

**Before**:
```python
processor = ImageProcessor(concurrency_limit=5)
```

**After**:
```python
# Same interface, but can now control image format
processor = ImageProcessor(
    concurrency_limit=5,
    convert_url_to_base64=False  # Optional, defaults to False
)
```

### For Direct OpenRouter Users

**Before**:
```python
# In ImageProcessor._call_vision_api()
async with httpx.AsyncClient(timeout=self.timeout) as client:
    response = await client.post(
        self.api_url,
        json=payload,
        headers=headers
    )
```

**After**:
```python
# Use OpenRouterService
from qm_app.services.llm.openrouter_service import OpenRouterService

service = OpenRouterService()
result = await service.analyze_images(prompt, images)
```

---

## Troubleshooting

### Common Issues

#### 1. API Key Not Found

**Error**: `ValueError: OPENROUTER_API_KEY is not configured`

**Solution**: Set environment variable or pass API key explicitly
```python
service = OpenRouterService(api_key="sk-or-v1-xxxxx")
```

#### 2. Rate Limit Exceeded

**Error**: `OpenRouterRateLimitError: Rate limit exceeded`

**Solution**: Implement retry logic with exponential backoff (automatic in service)

#### 3. URL Conversion Failed

**Error**: `ValueError: Cannot convert URL to base64`

**Solution**: Check image URL accessibility and format
```python
# Test URL manually
import httpx
response = httpx.get("https://example.com/image.png")
print(response.status_code)
```

#### 4. Timeout Errors

**Error**: `httpx.TimeoutException`

**Solution**: Increase timeout or reduce image count
```python
service = OpenRouterService(timeout=120)  # Increase to 120s
```

---

## Best Practices

### 1. Resource Management

```python
# Always close resources when done
service = OpenRouterService()
try:
    result = await service.analyze_images(...)
finally:
    await service.close()  # If implemented
```

### 2. Error Handling

```python
# Always handle errors gracefully
try:
    result = await service.analyze_images(...)
except OpenRouterError as e:
    logger.error(f"Vision analysis failed: {e}")
    # Provide fallback behavior
```

### 3. Caching

```python
# Cache results to reduce API calls
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

cache_key = f"vision:{hash(prompt)}:{hash(tuple(images))}"
cached_result = safe_cache_get(cache_key)

if cached_result:
    return cached_result

result = await service.analyze_images(...)
safe_cache_set(cache_key, result, timeout=3600)
```

### 4. Concurrency Control

```python
# Limit concurrent API calls
semaphore = asyncio.Semaphore(5)  # Max 5 concurrent

async def process_with_limit(image):
    async with semaphore:
        return await service.analyze_images(prompt, [image])

results = await asyncio.gather(*[process_with_limit(img) for img in images])
```

---

## FAQ

### Q: Should I use URL or Base64 mode?

**A**: Default to URL mode for better performance. Use Base64 only when:
- Images are behind authentication
- Vision model doesn't support URLs
- You need guaranteed image availability

### Q: How do I know which mode is being used?

**A**: Check logs or the `convert_url_to_base64` flag:
```python
logger.info(f"Using {'base64' if service.convert_url_to_base64 else 'URL'} mode")
```

### Q: Can I mix URL and Base64 images?

**A**: Yes, if an image is already in base64 format (`data:image/...`), it won't be converted again.

### Q: What happens if conversion fails?

**A**: A `ValueError` is raised with details. Catch it and handle appropriately:
```python
try:
    result = await service.analyze_images(...)
except ValueError as e:
    logger.error(f"Image conversion failed: {e}")
```

### Q: How do I monitor API usage?

**A**: Check logs for API calls and tokens:
```python
# Logs include:
# - Request duration
# - Token usage
# - Retry counts
# - Error rates
```

---

## Support and Resources

- **Design Document**: [openrouter_service_design.md](./openrouter_service_design.md)
- **Source Code**: `qm_app/services/llm/openrouter_service.py`
- **Tests**: `qm_app/services/llm/tests/test_openrouter_service.py`
- **Examples**: `qm_app/services/llm/examples/`
- **Configuration**: `config/openrouter.yaml`

---

## Changelog

### Version 1.0 (November 2025)
- Initial release of OpenRouterService
- Support for URL and Base64 image formats
- Integration with ImageProcessor
- Comprehensive error handling and retry logic

