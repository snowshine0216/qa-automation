# Figma Service

A service for fetching Figma design files, exporting images, and converting them to base64 data URIs for LLM vision model processing.

## Overview

The Figma Service provides a high-level API for integrating with Figma's REST API. It supports:

- **URL Parsing**: Parse Figma URLs or raw file keys
- **File Fetching**: Retrieve complete design files or specific nodes
- **Image Export**: Export renderable nodes as PNG/SVG/JPG images
- **Base64 Conversion**: Convert images to data URIs for LLM processing
- **Rate Limiting**: Token bucket rate limiter (60 req/min)
- **Resilience**: Retry with exponential backoff and circuit breaker

### Rate Limit Optimization (NEW)

The service now includes advanced rate limit optimization features:

- **Adaptive Batching**: TCP Congestion Control-style algorithm (AIMD) that dynamically adjusts batch sizes based on API responses
- **Proactive Throttling**: Inter-batch delays that prevent 429 errors before they occur
- **Cache-First Strategy**: Redis + MinIO caching to avoid redundant API calls
- **Lazy Fetching**: On-demand image fetching for large files to save API calls

## Installation

The service uses existing project dependencies. Ensure you have:

```bash
uv add httpx pydantic tenacity pybreaker
```

## Configuration

Create or update `config/figma_config.yaml`:

```yaml
figma:
  access_token: ${FIGMA_ACCESS_TOKEN} # From environment
  base_url: https://api.figma.com
  timeout_seconds: 30
  max_depth: 3
  image_format: png
  image_scale: 2.0
  max_concurrent_downloads: 5
  max_total_image_size_mb: 50

  rate_limit:
    requests_per_minute: 60
    burst_size: 10

  retry:
    max_attempts: 5
    min_wait: 0.5
    max_wait: 60.0
    jitter: 2.0

  circuit_breaker:
    fail_max: 5
    reset_timeout: 30
```

Set the environment variable:

```bash
export FIGMA_ACCESS_TOKEN="your-figma-personal-access-token"
```

## Usage

### Basic Usage

```python
from qm_app.services.figma_service import FigmaService

# Initialize service (singleton)
service = FigmaService()

# Fetch complete design
result = await service.fetch_design_complete(
    "https://figma.com/file/abc123XYZ789012345678/MyDesign"
)

print(f"File: {result.file_name}")
print(f"Nodes: {result.total_nodes}")
print(f"Images: {len(result.images)}")

# Access base64 data URIs for LLM
for image in result.images:
    if image.base64_data_uri:
        print(f"Node {image.node_name}: {image.size_bytes} bytes")
        # Send to LLM vision model
        # vision_model.analyze(image.base64_data_uri)

# Close when done
await service.close()
```

### URL Parsing

```python
from qm_app.services.figma_service import parse_figma_url, is_valid_figma_url

# Parse URL
parsed = parse_figma_url("https://figma.com/file/abc123/Design?node-id=1-234")
print(parsed.file_key)   # "abc123"
print(parsed.node_ids)   # ["1-234"]
print(parsed.is_prototype)  # False

# Validate URL
if is_valid_figma_url(user_input):
    result = await service.fetch_design_complete(user_input)
```

### Fetching Specific Nodes

```python
# Fetch only specific nodes
result = await service.fetch_design_complete(
    "abc123XYZ789012345678",
    node_ids=["1:1", "1:2"],
)
```

### Lazy Fetching

```python
from qm_app.services.figma_service import FigmaService

service = FigmaService()

# Lazy mode (default): Returns metadata only for large files
result = await service.fetch_design_complete(url, lazy_mode=True)
print(f"Renderable nodes: {len(result.renderable_node_ids)}")
print(f"Images loaded initially: {len(result.images)}")

# Fetch specific image on demand
image = await result.get_node_image("1-234")
if image and image.base64_data_uri:
    print(f"Image size: {image.size_bytes} bytes")

# Or fetch all images at once
all_images = await result.get_all_images()

# Force eager mode (fetch all images immediately)
result = await service.fetch_design_complete(url, lazy_mode=False)
```

### Cache Statistics

```python
from qm_app.services.figma_service import FigmaService

service = FigmaService()

# After fetching, the result includes cache stats
result = await service.fetch_design_complete(url)

# Access adaptive batch controller stats
stats = service._batch_controller.get_stats()
print(f"Current batch size: {stats['current_batch_size']}")
print(f"Current delay: {stats['effective_delay_seconds']}s")
```

## API Reference

### FigmaService

Main service class for Figma API integration.

#### `fetch_design_complete(url_or_key, node_ids=None, lazy_mode=None)`

Fetches a complete Figma design with optimized image loading.

**Parameters:**

- `url_or_key`: Full Figma URL or raw file key
- `node_ids`: Optional list of specific node IDs to fetch
- `lazy_mode`: Control image fetching behavior (default: True from config)
  - `True`: Defers image fetching for large files; small files fetch eagerly
  - `False`: Fetches all images immediately with adaptive batching

**Returns:** `FigmaDesignResult`

### Models

#### `FigmaDesignResult`

- `file_key`: Figma file key
- `file_name`: Design name
- `last_modified`: Last modification timestamp
- `version`: File version
- `nodes`: List of `FigmaNode` objects
- `images`: List of `FigmaImage` objects with base64 data URIs
- `total_nodes`: Total node count
- `renderable_nodes`: Count of renderable nodes
- `total_image_size_bytes`: Total downloaded image size
- `max_total_image_size_reached`: True if size limit was hit
- `images_skipped_due_to_size_limit`: Count of skipped images

#### `FigmaImage`

- `node_id`: Node identifier
- `node_name`: Node name
- `figma_export_url`: Figma's export URL
- `base64_data_uri`: Data URI for LLM (e.g., `data:image/png;base64,...`)
- `content_type`: MIME type
- `size_bytes`: Image size in bytes

#### `ParsedFigmaUrl`

- `file_key`: Extracted file key
- `node_ids`: List of node IDs from URL
- `is_prototype`: True if prototype URL

## Testing

### Run Unit Tests

```bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate

# Run all tests
pytest qm_app/services/figma_service/tests/ -v

# Run with coverage
pytest qm_app/services/figma_service/tests/ --cov=qm_app/services/figma_service --cov-report=html
```

### Debug Playground

Test with real API calls:

```bash
export FIGMA_ACCESS_TOKEN="your-token"
export FIGMA_TEST_FILE_KEY="your-file-key"  # Optional

python -m qm_app.services.figma_service.tests.debug_playground_figma_service
```

## Architecture

```
qm_app/services/figma_service/
├── __init__.py                     # Public API exports
├── figma_service.py                # Main high-level service (refactored)
├── figma_base_service.py           # HTTP client with resilience patterns
├── url_parser.py                   # Pure URL parsing functions
├── rate_limiter.py                 # Token bucket rate limiter
├── adaptive_batch_controller.py    # NEW: AIMD batch size management
├── figma_image_cache.py            # NEW: Cache-first image handling
├── exceptions.py                   # Custom exceptions
├── models/
│   ├── figma_config_models.py      # Configuration dataclasses (extended)
│   └── figma_response_models.py    # Pydantic response models (lazy loading)
├── docs/
│   ├── FIGMA_SERVICE_TDD_DESIGN.md           # Original design document
│   ├── FIGMA_RATE_LIMIT_OPTIMIZATION_TDD_PLAN.md  # Rate limit optimization design
│   ├── RATE_LIMIT_HANDLING.md                 # Rate limit handling docs
│   └── README.md                              # This file
└── tests/
    ├── test_url_parser.py
    ├── test_rate_limiter.py
    ├── test_figma_config_models.py
    ├── test_figma_service.py
    ├── test_adaptive_batch_controller.py      # NEW: AIMD tests
    ├── test_figma_image_cache.py              # NEW: Cache tests
    ├── debug_playground_figma_service.py
    └── debug_playground_rate_limit_optimization.py  # NEW: With cold start
```

## Design Principles

1. **Functional & Pure**: URL parsing and utility functions are pure with no side effects
2. **Modular**: Each component has single responsibility
3. **Configurable**: All settings via YAML configuration
4. **Immutable**: Response models are immutable Pydantic models
5. **Resilient**: Rate limiting, retry, and circuit breaker patterns

## Dependencies

- `httpx`: Async HTTP client
- `pydantic`: Response models
- `tenacity`: Retry with exponential backoff
- `pybreaker`: Circuit breaker pattern
- `qm_app.services.storage.image_storage_service`: Image downloading and base64 conversion
