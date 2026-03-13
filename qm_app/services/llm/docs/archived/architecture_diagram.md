# OpenRouter Service - Architecture Diagrams

## Current Architecture (Before Refactoring)

```
┌─────────────────────────────────────────────────────────────────┐
│                         ImageProcessor                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  __init__(api_key, vision_model, ...)                           │
│    └── self.api_key = api_key                                   │
│    └── self.api_url = "https://openrouter.ai/api/v1/..."       │
│                                                                   │
│  process_image_model(test_id, scenario, image_model)            │
│    └── prepare_image_prompt()  ← Helper module                  │
│    └── prepare_image_api_payload()  ← Helper module             │
│    └── _retry_with_backoff_image()                              │
│         └── _call_vision_api()                                  │
│              ├── httpx.AsyncClient()                             │
│              ├── POST to OpenRouter API                          │
│              ├── Handle 429 rate limits                          │
│              ├── Exponential backoff                             │
│              └── Parse response                                  │
│                                                                   │
│  process_test_case()  → Orchestrates multiple images            │
│  process_batch()  → Handles concurrency                         │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
         │
         ├── Directly calls OpenRouter API
         ├── Manages HTTP client
         ├── Handles retries
         └── Parses responses
         
❌ Issues:
   • Tight coupling with OpenRouter
   • OpenRouter logic mixed with orchestration
   • Hard to test independently
   • Cannot reuse OpenRouter functionality
   • Large class (784 lines)
```

---

## Proposed Architecture (After Refactoring)

```
┌────────────────────────────────────────────────────────────────────┐
│                         ImageProcessor                              │
│                    (Orchestration Layer)                            │
├────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  __init__(api_key, vision_model, convert_url_to_base64, ...)       │
│    └── self.openrouter_service = OpenRouterService(...)  ← NEW     │
│                                                                      │
│  process_image_model(test_id, scenario, image_model)               │
│    └── prepare_image_prompt()  ← Helper (unchanged)                │
│    └── prepare_image_api_payload()  ← Helper (unchanged)           │
│    └── _retry_with_backoff_image()                                 │
│         └── _call_vision_api()  ← REFACTORED                       │
│              └── openrouter_service.analyze_images()  ← NEW        │
│                                                                      │
│  process_test_case()  → Orchestrates multiple images (unchanged)   │
│  process_batch()  → Handles concurrency (unchanged)                │
│                                                                      │
└──────────────────────────────────────────────────────────────────┬─┘
                                                                    │
                                                                    │ Uses
                                                                    ↓
┌────────────────────────────────────────────────────────────────────┐
│                      OpenRouterService                              │
│                    (Vision API Layer)  ← NEW                        │
├────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  __init__(api_key, model, timeout, max_retries,                    │
│           convert_url_to_base64)  ← NEW FLAG                        │
│    └── self.convert_url_to_base64 = convert_url_to_base64          │
│    └── self.api_url = "https://openrouter.ai/api/v1/..."          │
│                                                                      │
│  analyze_images(prompt, images, temperature, ...)  ← Main Entry    │
│    └── _prepare_images(images)  ← Handle format conversion         │
│    └── _prepare_payload(prompt, images, ...)                       │
│    └── _retry_with_backoff(payload)  ← Retry logic                 │
│         └── _call_api(payload)  ← Calls peer method               │
│    └── _parse_response(response)  ← Parse & validate               │
│                                                                      │
│  _call_api(payload)  ← Peer method (reusable by other methods)     │
│    └── httpx.AsyncClient()                                         │
│    └── POST to OpenRouter API                                       │
│    └── Handle HTTP errors                                           │
│    └── Return raw response                                          │
│                                                                      │
│  _convert_url_to_base64(url)  ← NEW                                │
│    └── Fetch image from URL                                         │
│    └── Encode to base64                                             │
│    └── Return data URI                                              │
│                                                                      │
│  [Future methods can also call _call_api directly]                 │
│                                                                      │
└────────────────────────────────────────────────────────────────────┘
         │
         └── Calls OpenRouter API directly

✅ Benefits:
   • Separation of concerns
   • OpenRouter logic isolated
   • Easy to test independently
   • Can be reused by other services
   • Reduced ImageProcessor complexity
• _call_api as peer method enables reuse by other methods
```

---

## Component Interaction Flow

### Flow 1: Image Analysis with URL Mode (Default)

```
┌──────────┐
│  Client  │
└─────┬────┘
      │
      │ process_test_case(test_case, convert_url_to_base64=False)
      ↓
┌─────────────────────────────────────────────────────────┐
│              ImageProcessor                              │
│                                                          │
│  1. Load prompt templates                               │
│  2. Prepare payload with image URLs                     │
│  3. Call OpenRouterService                              │
│     ↓                                                    │
│  _call_vision_api(payload)                              │
│     └─ Extract: prompt, images[], params                │
└──────────────────────┬──────────────────────────────────┘
                       │
                       │ openrouter_service.analyze_images(
                       │   prompt, images, temperature, ...
                       │ )
                       ↓
┌──────────────────────────────────────────────────────────┐
│           OpenRouterService                               │
│                                                           │
│  1. _prepare_images(images)                              │
│     └─ convert_url_to_base64 = False                     │
│     └─ Keep images as input URLs (no conversion) ✓        │
│                                                           │
│  2. _prepare_payload(prompt, images_as_urls, ...)        │
│     └─ Build JSON payload with image URLs                │
│                                                           │
│  3. _retry_with_backoff(payload)                         │
│     └─ for attempt in range(max_retries):                │
│          └─ _call_api(payload)                           │
│               └─ POST to OpenRouter API                  │
│                                                           │
│  4. _parse_response(response)                            │
│     └─ Extract differences, severity, etc.               │
│                                                           │
└────────────────────┬─────────────────────────────────────┘
                     │
                     │ Return: Dict[str, Any]
                     ↓
┌──────────────────────────────────────────────────────────┐
│              ImageProcessor                               │
│                                                           │
│  4. Parse response                                        │
│  5. Create ImageAnalysisResult                           │
│  6. Cache result                                          │
│  7. Save to database                                      │
│                                                           │
└─────────────────────┬─────────────────────────────────────┘
                      │
                      │ Return: ImageAnalysisResult
                      ↓
                  ┌──────────┐
                  │  Client  │
                  └──────────┘
```

### Flow 2: Image Analysis with Base64 Mode

```
┌──────────┐
│  Client  │
└─────┬────┘
      │
      │ process_test_case(test_case, convert_url_to_base64=True)
      ↓
┌─────────────────────────────────────────────────────────┐
│              ImageProcessor                              │
│                                                          │
│  1. Load prompt templates                               │
│  2. Prepare payload with image URLs                     │
│  3. Call OpenRouterService with flag=True               │
│                                                          │
└──────────────────────┬──────────────────────────────────┘
                       │
                       │ openrouter_service.analyze_images(
                       │   prompt, images_as_urls, ...
                       │ )
                       ↓
┌──────────────────────────────────────────────────────────┐
│           OpenRouterService                               │
│           (convert_url_to_base64 = True)                 │
│                                                           │
│  1. _prepare_images(images)                              │
│     ├─ For each image URL:                               │
│     │   ├─ Check if already base64 → Skip                │
│     │   └─ _convert_url_to_base64(url) ← NEW             │
│     │        ├─ httpx.get(url)                            │
│     │        ├─ Detect MIME type                          │
│     │        ├─ base64.b64encode(content)                 │
│     │        └─ Return: data:image/png;base64,...         │
│     └─ Return: [base64_img1, base64_img2, ...]           │
│                                                           │
│  2. _prepare_payload(prompt, images_as_base64, ...)      │
│     └─ Build JSON payload with base64 images             │
│                                                           │
│  3. _retry_with_backoff(payload)                         │
│     └─ _call_api(payload)                                │
│          └─ POST to OpenRouter API (larger payload)      │
│                                                           │
│  4. _parse_response(response)                            │
│                                                           │
└────────────────────┬─────────────────────────────────────┘
                     │
                     │ Return: Dict[str, Any]
                     ↓
┌──────────────────────────────────────────────────────────┐
│              ImageProcessor                               │
│                                                           │
│  4. Parse response (same as URL mode)                    │
│  5. Create ImageAnalysisResult                           │
│  6. Cache result                                          │
│  7. Save to database                                      │
│                                                           │
└─────────────────────┬─────────────────────────────────────┘
                      │
                      │ Return: ImageAnalysisResult
                      ↓
                  ┌──────────┐
                  │  Client  │
                  └──────────┘

📊 Performance Impact:
   URL Mode:      ~500ms (network only)
   Base64 Mode:   ~800ms (fetch + encode + network)
                  ↑ ~60% overhead from conversion
```

---

## Class Diagram

```
┌────────────────────────────────────────────────┐
│         <<interface>>                          │
│        VisionAPIInterface                      │
│                                                │
│  + analyze_images(prompt, images): Dict       │
│  + _prepare_payload(...): Dict                │
│  + - convert_url_to_base64: bool  ← NEW 
│  + _parse_response(response): Dict            │
└────────────────────┬───────────────────────────┘
                     │
                     │ implements
                     │
┌────────────────────┴───────────────────────────┐
│          OpenRouterService                     │
├────────────────────────────────────────────────┤
│  - api_key: str                                │
│  - model: str                                  │
│  - api_url: str                                │
│  - timeout: int                                │
│  - max_retries: int  
   - call_api(payload): Dict  ← Peer method                           │
│           │
├────────────────────────────────────────────────┤
│  + __init__(...)                               │
│  + analyze_images(...): Dict                   │
│     └── Uses: _call_api()                      │
│  + _call_api(payload): Dict  ← Peer method    │
│     └── httpx.AsyncClient()                    │
│     └── POST to OpenRouter API                 │
│     └── Handle HTTP errors                     │
│     └── Return raw response                    │
│     └── [Reusable by other methods]           │
│  + close(): None                               │
│  - _prepare_images(images): List[str]          │
│  - _prepare_payload(...): Dict                 │
│  - _retry_with_backoff(...): Dict              │
│     └── Uses: _call_api()                      │
│  - _parse_response(response): Dict             │
│  - _convert_url_to_base64(url): str  ← NEW     │
│                                                │
│  [Future methods can call _call_api directly]  │
└────────────────────┬───────────────────────────┘
                     │
                     │ used by
                     │
┌────────────────────┴───────────────────────────┐
│            ImageProcessor                      │
├────────────────────────────────────────────────┤
│  - openrouter_service: OpenRouterService       │
│  - vision_model: str                           │
│  - cache_ttl: int                              │
│  - semaphore: asyncio.Semaphore                │
│  - use_mismatch_image: bool                    │
├────────────────────────────────────────────────┤
│  + __init__(...)                               │
│  + process_image_model(...): ImageAnalysisResult │
│  + process_test_case(...): AnalysisResult      │
│  + process_batch(...): List[AnalysisResult]    │
│  - _call_vision_api(payload): Dict             │
│  - _retry_with_backoff_image(...): ImageAnalysisResult │
└────────────────────────────────────────────────┘
```

---

## Sequence Diagram: Error Handling & Retry

```
Client          ImageProcessor      OpenRouterService      OpenRouter API
  │                   │                      │                     │
  │ process_test_case │                      │                     │
  ├──────────────────>│                      │                     │
  │                   │                      │                     │
  │                   │ analyze_images()     │                     │
  │                   ├─────────────────────>│                     │
  │                   │                      │                     │
  │                   │                      │ POST /chat/completions
  │                   │                      ├────────────────────>│
  │                   │                      │                     │
  │                   │                      │    429 Rate Limit   │
  │                   │                      │<────────────────────┤
  │                   │                      │                     │
  │                   │                      │ [Log: Rate limited] │
  │                   │                      │ [Wait: 2^0 = 1s]    │
  │                   │                      │                     │
  │                   │                      │ POST /chat/completions (retry 1)
  │                   │                      ├────────────────────>│
  │                   │                      │                     │
  │                   │                      │    429 Rate Limit   │
  │                   │                      │<────────────────────┤
  │                   │                      │                     │
  │                   │                      │ [Log: Rate limited] │
  │                   │                      │ [Wait: 2^1 = 2s]    │
  │                   │                      │                     │
  │                   │                      │ POST /chat/completions (retry 2)
  │                   │                      ├────────────────────>│
  │                   │                      │                     │
  │                   │                      │    200 OK + JSON    │
  │                   │                      │<────────────────────┤
  │                   │                      │                     │
  │                   │                      │ [Parse response]    │
  │                   │                      │                     │
  │                   │    Dict[str, Any]    │                     │
  │                   │<─────────────────────┤                     │
  │                   │                      │                     │
  │                   │ [Create result]      │                     │
  │                   │ [Cache result]       │                     │
  │                   │ [Save to DB]         │                     │
  │                   │                      │                     │
  │ AnalysisResult    │                      │                     │
  │<──────────────────┤                      │                     │
  │                   │                      │                     │
```

---

## Data Flow: URL vs Base64 Mode

### URL Mode (convert_url_to_base64 = False)

```
Input Images
─────────────
[
  "https://cdn.example.com/baseline.png",    (10 KB URL)
  "https://cdn.example.com/current.png",     (10 KB URL)
  "https://cdn.example.com/mismatch.png"     (10 KB URL)
]
                    │
                    │ No conversion
                    ↓
API Payload
───────────
{
  "model": "qwen/qwen3-vl-8b-instruct",
  "messages": [{
    "role": "user",
    "content": [
      {"type": "text", "text": "Compare..."},
      {"type": "image_url", "image_url": {"url": "https://..."}}  ← URL
      {"type": "image_url", "image_url": {"url": "https://..."}}  ← URL
      {"type": "image_url", "image_url": {"url": "https://..."}}  ← URL
    ]
  }]
}
                    │
                    │ Payload size: ~1 KB
                    ↓
           OpenRouter API
           ─────────────
           Fetches images from URLs
           Processes images
           Returns analysis

⏱️  Timeline:
    0ms   - Start request
    50ms  - API receives payload (small)
    100ms - API fetches images from URLs
    500ms - API processes images
    550ms - Response received
    
📦  Network Usage:
    Upload:   ~1 KB (payload)
    Download: ~2 KB (response)
    Total:    ~3 KB
```

### Base64 Mode (convert_url_to_base64 = True)

```
Input Images
─────────────
[
  "https://cdn.example.com/baseline.png",    (10 KB URL)
  "https://cdn.example.com/current.png",     (10 KB URL)
  "https://cdn.example.com/mismatch.png"     (10 KB URL)
]
                    │
                    │ _convert_url_to_base64()
                    │ • Fetch each image
                    │ • Encode to base64
                    │ • Create data URI
                    ↓
Converted Images
────────────────
[
  "data:image/png;base64,iVBOR...==",    (13 KB base64)
  "data:image/png;base64,iVBOR...==",    (13 KB base64)
  "data:image/png;base64,iVBOR...=="     (13 KB base64)
]
                    │
                    │ Build payload with base64
                    ↓
API Payload
───────────
{
  "model": "qwen/qwen3-vl-8b-instruct",
  "messages": [{
    "role": "user",
    "content": [
      {"type": "text", "text": "Compare..."},
      {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}  ← Base64
      {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}  ← Base64
      {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}  ← Base64
    ]
  }]
}
                    │
                    │ Payload size: ~40 KB (40x larger!)
                    ↓
           OpenRouter API
           ─────────────
           Decodes base64 images
           Processes images
           Returns analysis

⏱️  Timeline:
    0ms   - Start request
    150ms - Fetch & convert images to base64
    200ms - Start sending payload
    400ms - API receives payload (large)
    900ms - API processes images
    950ms - Response received
    
📦  Network Usage:
    Upload:   ~40 KB (payload with base64 images)
    Download: ~2 KB (response)
    Total:    ~42 KB (14x more than URL mode!)

⚠️  Trade-offs:
    ✅ No external image fetching by API
    ✅ Images guaranteed available
    ❌ ~60% slower (150ms conversion + 200ms upload)
    ❌ 14x more bandwidth
    ❌ Higher memory usage
```

---

## File Structure After Refactoring

```
qm_app/services/
├── llm/
│   ├── __init__.py
│   ├── llm_service.py                         # Existing Azure OpenAI service
│   ├── openrouter_service.py                  # ← NEW: OpenRouter vision service
│   ├── vision_api_interface.py                # ← NEW: Abstract interface
│   ├── exceptions.py                          # ← NEW: Custom exceptions
│   ├── docs/
│   │   ├── openrouter_service_design.md       # ← This design doc
│   │   ├── openrouter_service_quick_reference.md
│   │   ├── implementation_checklist.md
│   │   └── architecture_diagram.md
│   ├── tests/
│   │   ├── test_llm_service.py                # Existing tests
│   │   └── test_openrouter_service.py         # ← NEW: OpenRouter tests
│   └── examples/
│       └── test_openrouter.py                 # ← NEW: Usage examples
│
└── visual_diff/
    └── image_analyzer/
        ├── image_processor.py                 # ← REFACTORED: Uses OpenRouterService
        ├── image_processor_helper.py          # Mostly unchanged
        └── tests/
            └── test_image_processor_integration.py  # ← UPDATED: Test with service
```

---

## Configuration Architecture

```
Environment Variables                  Configuration Files
─────────────────────                  ───────────────────
                                      
OPENROUTER_API_KEY ────────┐          config/openrouter.yaml
                           │                    │
USE_OPENROUTER_SERVICE ────┤                    │
                           ├───> Merged ────────┤
CONVERT_URL_TO_BASE64 ─────┤                    │
                           │                    │
OPENROUTER_MODEL ──────────┘                    │
                                                │
                                                ↓
                                    ┌───────────────────────┐
                                    │ ConfigurationService  │
                                    │  .load_config()       │
                                    └───────────┬───────────┘
                                                │
                                                ↓
                                    ┌───────────────────────┐
                                    │  OpenRouterService    │
                                    │  __init__(...)        │
                                    └───────────────────────┘

Priority:
1. Constructor parameters (highest)
2. Environment variables
3. YAML configuration
4. Default values (lowest)

Example:
────────
# Constructor parameter takes precedence
service = OpenRouterService(
    api_key="explicit_key",           # Overrides env/config
    convert_url_to_base64=True        # Overrides env/config
)

# Falls back to environment
OPENROUTER_API_KEY=env_key
service = OpenRouterService()         # Uses env_key

# Falls back to config file
openrouter:
  api_key: config_key
service = OpenRouterService()         # Uses config_key
```

---

## Summary

### Key Architectural Changes

1. **Separation of Concerns**
   - `OpenRouterService`: API interaction logic
   - `ImageProcessor`: Orchestration and business logic

2. **New Abstraction Layer**
   - `VisionAPIInterface`: Enables future providers
   - `OpenRouterService`: Concrete implementation

3. **Configuration Flexibility**
   - Support for multiple config sources
   - Runtime configurability
   - Environment-specific settings

4. **Error Handling Improvements**
   - Custom exception hierarchy
   - Proper error propagation
   - Better logging and monitoring

5. **Feature Addition: URL/Base64 Toggle**
   - `convert_url_to_base64` flag
   - Automatic conversion when needed
   - Optimized for performance by default

### Migration Path

**Phase 1**: Create `OpenRouterService` alongside existing code
**Phase 2**: Integrate with `ImageProcessor`, keep backward compatibility
**Phase 3**: Test thoroughly, deploy with feature flag
**Phase 4**: Monitor, optimize, remove old code

This approach ensures zero downtime and safe rollback capability.

