# OpenRouter Vision Service - Design Document

## Document Information
- **Author**: QAnalyst Development Team
- **Date**: November 15, 2025
- **Status**: Draft
- **Version**: 1.0

## Table of Contents
1. [Executive Summary](#executive-summary)
2. [Background and Motivation](#background-and-motivation)
3. [Current Architecture Analysis](#current-architecture-analysis)
4. [Proposed Architecture](#proposed-architecture)
5. [Detailed Design](#detailed-design)
6. [Implementation Plan](#implementation-plan)
7. [Testing Strategy](#testing-strategy)
8. [Migration and Rollout](#migration-and-rollout)
9. [Future Considerations](#future-considerations)

---

## Executive Summary

This design document outlines the refactoring of OpenRouter vision API integration from the `ImageProcessor` class into a dedicated `OpenRouterService`. This change will improve code modularity, reusability, and maintainability while adding support for flexible image format handling (URL vs. base64).

### Key Changes
- Extract OpenRouter API logic from `ImageProcessor` to new `OpenRouterService`
- Add support for both URL and base64 image formats
- Implement proper error handling and retry mechanisms
- Enable configuration-driven behavior
- Maintain backward compatibility with existing workflows

---

## Background and Motivation

### Current Issues

1. **Tight Coupling**: OpenRouter API logic is tightly coupled with `ImageProcessor`, making it difficult to:
   - Reuse OpenRouter functionality in other services
   - Test OpenRouter integration independently
   - Switch between vision API providers

2. **Limited Flexibility**: Current implementation assumes images are always in base64 format, but:
   - Some vision models accept URL references
   - Base64 encoding increases payload size
   - Different use cases may require different formats

3. **Code Organization**: Business logic for vision API calls mixed with image processing orchestration:
   - Violates Single Responsibility Principle
   - Makes the `ImageProcessor` class too large (784 lines)
   - Difficult to maintain and extend

### Business Requirements

1. **Modularity**: Separate concerns to enable independent testing and reuse
2. **Flexibility**: Support multiple image format options
3. **Maintainability**: Reduce complexity and improve code organization
4. **Extensibility**: Easy to add new vision providers in the future

---

## Current Architecture Analysis

### Current Flow

```
ImageProcessor
    ├── __init__() - Initializes OpenRouter API key and endpoint
    ├── _call_vision_api() - Makes HTTP calls to OpenRouter
    ├── _retry_with_backoff_image() - Retry logic with caching
    └── process_image_model() - Orchestrates image analysis

ImageProcessorHelper (Module)
    ├── prepare_image_api_payload() - Creates API payload
    └── parse_analysis_response() - Parses API response
```

### Problems Identified

1. **OpenRouter API logic scattered across multiple methods**:
   - API endpoint and authentication in `__init__()`
   - HTTP client logic in `_call_vision_api()`
   - Retry logic in `_retry_with_backoff_image()`
   - Payload preparation in helper module

2. **No abstraction for vision API providers**:
   - Hard-coded OpenRouter endpoint
   - Cannot easily switch to alternative providers
   - Testing requires mocking HTTP calls

3. **Image format assumptions**:
   - Assumes images are always base64-encoded
   - No mechanism to use URL references
   - Cannot optimize payload size

---

## Proposed Architecture

### New Service Structure

```
qm_app/services/llm/
    ├── llm_service.py              # Existing Azure OpenAI service
    ├── openrouter_service.py       # New OpenRouter service
    ├── vision_api_interface.py     # Abstract interface for vision APIs
    ├── docs/
    │   └── openrouter_service_design.md
    └── tests/
        └── test_openrouter_service.py
```

### New Flow

```
ImageProcessor
    └── process_image_model()
            ↓
    OpenRouterService
        ├── analyze_images() - Main entry point
        ├── _prepare_payload() - Payload construction
        ├── _call_api() - HTTP client logic
        ├── _retry_with_backoff() - Retry mechanism
        └── _handle_response() - Response parsing

VisionAPIInterface (Abstract)
    └── Define common interface for vision APIs
```

### Component Responsibilities

#### OpenRouterService
- Encapsulate all OpenRouter API interactions
- Handle authentication and HTTP communication
- Implement retry logic with exponential backoff
- Support both URL and base64 image formats
- Parse and validate API responses
- Manage rate limiting

#### ImageProcessor (Refactored)
- Orchestrate image analysis workflow
- Manage concurrency and batch processing
- Handle caching at the business logic level
- Coordinate with database persistence
- Aggregate results across multiple images

#### VisionAPIInterface
- Define abstract interface for vision APIs
- Enable future provider implementations (e.g., Google Vision, AWS Rekognition)
- Standardize request/response formats

---

## Detailed Design

### 1. OpenRouterService Class

```python
class OpenRouterService:
    """
    Service for interacting with OpenRouter Vision API
    
    Features:
    - Async/sync support for vision analysis
    - Automatic retry with exponential backoff
    - Support for URL and base64 image formats
    - Rate limiting and error handling
    - Response parsing and validation
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = 'qwen/qwen3-vl-8b-instruct',
        timeout: int = 60,
        max_retries: int = 3,
        convert_url_to_base64: bool = False
    ):
        """
        Initialize OpenRouter service
        
        Args:
            api_key: OpenRouter API key (defaults to settings.OPENROUTER_API_KEY)
            model: Vision model identifier
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts
            convert_url_to_base64: If True, convert image URLs to base64 before sending
        """
```

#### Key Methods

##### analyze_images()
```python
async def analyze_images(
    self,
    prompt: str,
    images: List[Union[str, bytes]],
    temperature: float = 0.1,
    max_tokens: int = 5000,
    response_format: Optional[Dict] = None
) -> Dict[str, Any]:
    """
    Analyze images using OpenRouter Vision API
    
    Args:
        prompt: Analysis prompt
        images: List of image URLs or base64 strings
        temperature: Model temperature (0-1)
        max_tokens: Maximum tokens in response
        response_format: Optional response format specification
        
    Returns:
        Parsed API response
        
    Raises:
        OpenRouterAPIError: On API errors
        ValueError: On invalid inputs
    """
```

##### _prepare_payload()
```python
def _prepare_payload(
    self,
    prompt: str,
    images: List[str],
    temperature: float,
    max_tokens: int,
    response_format: Optional[Dict]
) -> Dict[str, Any]:
    """
    Prepare API request payload
    
    Handles image format conversion based on convert_url_to_base64 flag
    """
```

##### _convert_url_to_base64()
```python
async def _convert_url_to_base64(
    self,
    image_url: str
) -> str:
    """
    Convert image URL to base64 data URI
    
    Args:
        image_url: HTTP(S) URL to image
        
    Returns:
        Base64 encoded data URI (data:image/[type];base64,...)
    """
```

### 2. Configuration Support

Add configuration in `config/visual_diff.yaml`:

```yaml
openrouter:
  api_key: ${OPENROUTER_API_KEY}  # From environment
  default_model: 'qwen/qwen3-vl-8b-instruct'
  timeout: 60
  max_retries: 3
  convert_url_to_base64: false  # Flag for image format handling
  
  # Model-specific settings
  models:
    qwen:
      temperature: 0.1
      max_tokens: 5000
      response_format: 'json_object'
```

### 3. Error Handling

```python
class OpenRouterError(Exception):
    """Base exception for OpenRouter errors"""
    pass

class OpenRouterAPIError(OpenRouterError):
    """API request/response errors"""
    def __init__(self, message: str, status_code: Optional[int] = None):
        self.status_code = status_code
        super().__init__(message)

class OpenRouterRateLimitError(OpenRouterError):
    """Rate limit exceeded"""
    pass

class OpenRouterAuthError(OpenRouterError):
    """Authentication failed"""
    pass
```

### 4. ImageProcessor Integration

#### Refactored ImageProcessor.__init__()

```python
def __init__(
    self,
    api_key: Optional[str] = None,
    vision_model: str = 'qwen/qwen3-vl-8b-instruct',
    cache_ttl: int = 3600 * 24 * 7,
    concurrency_limit: int = 5,
    timeout: int = 60,
    max_retries: int = 3,
    use_db: bool = True,
    use_mismatch_image: bool = False,
    convert_url_to_base64: bool = False  # NEW FLAG
):
    """Initialize Image Processor"""
    # ... existing validation ...
    
    # Initialize OpenRouter service
    self.openrouter_service = OpenRouterService(
        api_key=api_key,
        model=vision_model,
        timeout=timeout,
        max_retries=max_retries,
        convert_url_to_base64=convert_url_to_base64
    )
```

#### Refactored _call_vision_api()

```python
async def _call_vision_api(
    self,
    payload: Dict[str, Any],
    retry_count: int = 0
) -> Dict[str, Any]:
    """
    Call vision API using OpenRouterService
    
    Args:
        payload: API request payload
        retry_count: Current retry attempt (kept for backward compatibility)
        
    Returns:
        API response data
    """
    # Extract components from payload
    messages = payload.get('messages', [])
    user_message = messages[0] if messages else {}
    content = user_message.get('content', [])
    
    # Separate prompt and images
    prompt = next((c['text'] for c in content if c.get('type') == 'text'), '')
    images = [
        c['image_url']['url'] 
        for c in content 
        if c.get('type') == 'image_url'
    ]
    
    # Call OpenRouter service
    try:
        response_data = await self.openrouter_service.analyze_images(
            prompt=prompt,
            images=images,
            temperature=payload.get('temperature', 0.1),
            max_tokens=payload.get('max_tokens', 5000),
            response_format=payload.get('response_format')
        )
        return response_data
    except OpenRouterRateLimitError as e:
        # Re-raise as RuntimeError for backward compatibility
        raise RuntimeError(f"Rate limit exceeded: {e}")
    except OpenRouterAPIError as e:
        raise RuntimeError(f"API error: {e}")
```

### 5. URL to Base64 Conversion Logic

```python
async def _convert_url_to_base64(
    self,
    image_url: str
) -> str:
    """
    Convert image URL to base64 data URI
    
    Supports:
    - HTTP/HTTPS URLs
    - Automatic MIME type detection
    - Error handling for failed downloads
    """
    import base64
    import httpx
    
    # Skip if already base64
    if image_url.startswith('data:'):
        return image_url
    
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(image_url)
            response.raise_for_status()
            
            # Detect MIME type from response
            content_type = response.headers.get('content-type', 'image/png')
            
            # Encode to base64
            base64_data = base64.b64encode(response.content).decode('utf-8')
            
            return f"data:{content_type};base64,{base64_data}"
            
    except Exception as e:
        logger.error(f"Failed to convert URL to base64: {image_url}, error: {e}")
        raise ValueError(f"Cannot convert URL to base64: {e}")
```

---

## Implementation Plan

### Phase 1: Service Creation (Week 1)

1. **Create OpenRouterService class**
   - Implement basic API call functionality
   - Add retry logic with exponential backoff
   - Implement error handling

2. **Add URL to base64 conversion**
   - Implement `_convert_url_to_base64()` method
   - Add MIME type detection
   - Handle edge cases (already base64, invalid URLs)

3. **Add configuration support**
   - Create `config/openrouter.yaml` configuration file
   - Integrate with ConfigurationService
   - Add environment variable support

### Phase 2: Integration (Week 2)

1. **Refactor ImageProcessor**
   - Update `__init__()` to use OpenRouterService
   - Modify `_call_vision_api()` to delegate to service
   - Add `convert_url_to_base64` flag handling

2. **Update ImageProcessorHelper**
   - Keep payload preparation logic
   - Ensure compatibility with new service

3. **Update tests**
   - Add unit tests for OpenRouterService
   - Update ImageProcessor tests
   - Add integration tests

### Phase 3: Testing and Validation (Week 3)

1. **Unit Testing**
   - Test OpenRouterService methods
   - Test URL to base64 conversion
   - Test error handling

2. **Integration Testing**
   - Test ImageProcessor with OpenRouterService
   - Test with real OpenRouter API
   - Test both URL and base64 modes

3. **Performance Testing**
   - Compare performance with/without base64 conversion
   - Test concurrent request handling
   - Validate caching behavior

### Phase 4: Documentation and Rollout (Week 4)

1. **Documentation**
   - Update API documentation
   - Create usage examples
   - Document configuration options

2. **Gradual Rollout**
   - Deploy to staging environment
   - Monitor logs and metrics
   - Deploy to production with feature flag

---

## Testing Strategy

### Unit Tests

```python
# tests/test_openrouter_service.py

class TestOpenRouterService:
    """Unit tests for OpenRouterService"""
    
    async def test_analyze_images_success(self):
        """Test successful image analysis"""
        service = OpenRouterService(api_key="test_key")
        # Mock HTTP response
        # Assert correct behavior
        
    async def test_analyze_images_with_base64_conversion(self):
        """Test image analysis with URL to base64 conversion"""
        service = OpenRouterService(
            api_key="test_key",
            convert_url_to_base64=True
        )
        # Test conversion logic
        
    async def test_retry_on_rate_limit(self):
        """Test retry logic on rate limit errors"""
        # Mock 429 responses
        # Assert exponential backoff
        
    async def test_error_handling(self):
        """Test error handling for various error types"""
        # Test authentication errors
        # Test API errors
        # Test timeout errors
```

### Integration Tests

```python
# tests/test_image_processor_integration.py

class TestImageProcessorIntegration:
    """Integration tests for ImageProcessor with OpenRouterService"""
    
    async def test_process_with_openrouter_service(self):
        """Test ImageProcessor using OpenRouterService"""
        processor = ImageProcessor(
            convert_url_to_base64=False
        )
        # Test with real test case
        
    async def test_process_with_base64_conversion(self):
        """Test ImageProcessor with base64 conversion enabled"""
        processor = ImageProcessor(
            convert_url_to_base64=True
        )
        # Test with real test case
```

### Performance Tests

- **Baseline Performance**: Measure current implementation performance
- **Service Performance**: Measure new service performance
- **Conversion Overhead**: Measure URL to base64 conversion impact
- **Concurrency**: Test with high concurrency (50+ concurrent requests)

---

## Migration and Rollout

### Backward Compatibility

1. **Maintain existing interface**: ImageProcessor API remains unchanged
2. **Default behavior**: `convert_url_to_base64=False` by default
3. **Gradual migration**: Use feature flag to control rollout

### Feature Flag

```python
# settings.py
USE_OPENROUTER_SERVICE = env.bool('USE_OPENROUTER_SERVICE', default=True)
CONVERT_URL_TO_BASE64 = env.bool('CONVERT_URL_TO_BASE64', default=False)
```

### Monitoring

1. **Metrics to track**:
   - API response times
   - Error rates
   - Retry counts
   - Cache hit rates
   - Conversion overhead (when enabled)

2. **Logging**:
   - Log all API calls with duration
   - Log conversion events
   - Log error details

### Rollback Plan

1. **Quick rollback**: Set `USE_OPENROUTER_SERVICE=False`
2. **Code rollback**: Revert to previous version if needed
3. **Database**: No database changes, no migration required

---

## Future Considerations

### 1. Multi-Provider Support

Create abstract `VisionAPIInterface`:

```python
class VisionAPIInterface(ABC):
    """Abstract interface for vision API providers"""
    
    @abstractmethod
    async def analyze_images(
        self,
        prompt: str,
        images: List[str],
        **kwargs
    ) -> Dict[str, Any]:
        """Analyze images with AI vision model"""
        pass
```

Implementations:
- `OpenRouterService` (current)
- `GoogleVisionService` (future)
- `AWSRekognitionService` (future)
- `AzureComputerVisionService` (future)

### 2. Caching Strategy

Consider moving caching into OpenRouterService:
- Cache at service level for reusability
- Support different caching backends
- Implement cache warming for common prompts

### 3. Batch Processing Optimization

Add batch API support:
- Group multiple images into single request
- Reduce API call overhead
- Optimize for quota limits

### 4. Cost Optimization

- Track token usage per request
- Implement cost allocation by feature
- Add budget alerts and limits

### 5. Image Preprocessing

Add preprocessing capabilities:
- Image compression before encoding
- Resolution optimization
- Format conversion (WebP, AVIF)

---

## Appendix

### A. Configuration Examples

#### Development Configuration
```yaml
# config/openrouter_dev.yaml
openrouter:
  api_key: ${OPENROUTER_API_KEY}
  default_model: 'qwen/qwen3-vl-8b-instruct'
  timeout: 30
  max_retries: 2
  convert_url_to_base64: false
```

#### Production Configuration
```yaml
# config/openrouter_prod.yaml
openrouter:
  api_key: ${OPENROUTER_API_KEY}
  default_model: 'qwen/qwen3-vl-8b-instruct'
  timeout: 60
  max_retries: 3
  convert_url_to_base64: false
  rate_limit:
    max_requests_per_minute: 60
    max_concurrent: 10
```

### B. API Response Format

```json
{
  "id": "gen-1234567890",
  "model": "qwen/qwen3-vl-8b-instruct",
  "choices": [
    {
      "message": {
        "role": "assistant",
        "content": "{\"differences\": [...], \"severity\": \"LOW\", ...}"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 1250,
    "completion_tokens": 450,
    "total_tokens": 1700
  }
}
```

### C. Error Response Format

```json
{
  "error": {
    "message": "Rate limit exceeded",
    "type": "rate_limit_error",
    "code": 429
  }
}
```

---

## Conclusion

This design document outlines a comprehensive plan to extract OpenRouter functionality into a dedicated service, improving code modularity and adding support for flexible image format handling. The implementation maintains backward compatibility while enabling future extensibility for multiple vision API providers.

### Success Criteria

1. ✅ OpenRouterService successfully handles all vision API interactions
2. ✅ ImageProcessor complexity reduced (target: < 500 lines)
3. ✅ URL to base64 conversion working correctly
4. ✅ No performance degradation
5. ✅ 90%+ test coverage for new service
6. ✅ Zero production incidents during rollout

### Timeline

- **Week 1**: Service creation
- **Week 2**: Integration
- **Week 3**: Testing
- **Week 4**: Documentation and rollout

**Total Duration**: 4 weeks

