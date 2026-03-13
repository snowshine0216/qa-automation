# ConfluenceContentService Quick Reference

## Quick Start

```python
from qm_app.services.confluence_service.confluence_content_service import (
    ConfluenceContentService
)

# Initialize service
service = ConfluenceContentService()

# Analyze a single page
result = await service.extract_and_analyze_page_async(
    url="https://confluence.example.com/wiki/spaces/TEAM/pages/123456"
)
```

## Common Use Cases

### 1. Extract Page with Full Analysis
```python
enriched = await service.extract_and_analyze_page_async(
    url=page_url,
    analyze_content=True,   # LLM content analysis
    analyze_images=True,    # Vision API image analysis
    use_cache=True          # Use caching
)

# Access results
print(enriched.title)
print(enriched.content_analysis.summary)
print(enriched.content_analysis.key_points)
for img in enriched.images:
    print(f"Image: {img.url} - {img.description}")
```

### 2. Extract Content Only (No Analysis)
```python
enriched = await service.extract_and_analyze_page_async(
    url=page_url,
    analyze_content=False,  # Skip LLM analysis
    analyze_images=False    # Skip image analysis
)

# Get text content with image descriptions
print(enriched.text_content)
```

### 3. Batch Processing
```python
urls = [
    "https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/789012",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/345678"
]

results = await service.batch_extract_and_analyze_pages_async(
    urls=urls,
    max_concurrent=5,  # Process 5 pages at a time
    batch_size=50      # Process in batches of 50
)

print(f"Processed {len(results)}/{len(urls)} pages")
```

### 4. Batch Processing with Progress Tracking
```python
async def track_progress(completed: int, total: int, current_url: str):
    """Progress callback for real-time updates."""
    percentage = (completed / total) * 100
    print(f"[{completed}/{total}] {percentage:.1f}% - {current_url}")
    
    # Optional: Update database, send websocket notification, etc.
    # await update_job_progress(job_id, completed, total)

results = await service.batch_extract_and_analyze_pages_async(
    urls=urls,
    progress_callback=track_progress
)
```

## Data Models

### EnrichedConfluenceContent
```python
@dataclass
class EnrichedConfluenceContent:
    # Page metadata
    id: str
    title: str
    space_key: str
    version: int
    url: str
    parent_id: Optional[str]
    
    # Content
    original_content: str      # Original HTML
    text_content: str          # With image descriptions
    
    # Analysis
    images: List[ImageAnalysis]
    content_analysis: Optional[ContentAnalysis]
    
    # Metadata
    processing_timestamp: str
    cache_hit: bool
```

### ImageAnalysis
```python
@dataclass
class ImageAnalysis:
    url: str
    description: str
    analysis_metadata: Dict[str, Any]
```

### ContentAnalysis
```python
@dataclass
class ContentAnalysis:
    summary: str
    key_points: List[str]
    analysis_metadata: Dict[str, Any]
```

## Configuration

### File Location
`config/confluence_content_service.yaml`

### Key Settings
```yaml
performance:
  max_concurrent_pages: 10    # Concurrent page processing
  max_concurrent_images: 5    # Concurrent image processing
  batch_size: 50              # Batch size

cache:
  enriched_content_ttl: 3600   # 1 hour
  image_analysis_ttl: 86400    # 24 hours
  content_analysis_ttl: 3600   # 1 hour
```

## Prompt Templates

### File Location
`qm_app/services/prompt_templates/prompt_template_files/confluence_content_analysis.yaml`

### Available Templates
1. **page-content-analysis**: For page content analysis
2. **image-description**: For image descriptions

### Custom Prompts
```python
# Load custom template
custom_prompt = service.prompt_service.load_prompt_template(
    prompt_file='confluence_content_analysis.yaml',
    template_name='your-custom-template'
)

# Use with LLM
result = await service.llm_service.async_cached_chain_invoke(
    chain=custom_chain,
    input_data={"content": content},
    cache_prefix="custom_analysis"
)
```

## Error Handling

### Exception Types
- `ConfluenceContentError`: Base exception
- `ImageProcessingError`: Image processing failures
- `ContentAnalysisError`: Content analysis failures

### Graceful Degradation
```python
try:
    enriched = await service.extract_and_analyze_page_async(url)
except ImageProcessingError:
    # Images failed but content may still be available
    pass
except ContentAnalysisError:
    # Analysis failed but raw content is available
    pass
except ConfluenceContentError as e:
    # Handle general errors
    logger.error(f"Failed to process page: {e}")
```

## Performance Tips

### 1. Use Caching
```python
# First call - cache miss
result1 = await service.extract_and_analyze_page_async(url, use_cache=True)

# Second call - cache hit (much faster)
result2 = await service.extract_and_analyze_page_async(url, use_cache=True)
```

### 2. Adjust Concurrency
```python
# For faster processing (if resources allow)
results = await service.batch_extract_and_analyze_pages_async(
    urls=urls,
    max_concurrent=20  # Increase from default 10
)

# For resource-constrained environments
results = await service.batch_extract_and_analyze_pages_async(
    urls=urls,
    max_concurrent=3   # Reduce to save resources
)
```

### 3. Skip Unnecessary Analysis
```python
# If you only need text content
enriched = await service.extract_and_analyze_page_async(
    url=url,
    analyze_content=False,  # Skip LLM analysis
    analyze_images=False    # Skip image analysis
)
```

## Caching Details

### Cache Levels
1. **Enriched Content**: Full page analysis (1 hour TTL)
2. **Image Analysis**: Individual images (24 hour TTL)
3. **Content Analysis**: LLM results (1 hour TTL)

### Cache Keys
- Enriched: `confluence_content:enriched:{page_id}:analyze_content_{bool}:analyze_images_{bool}`
- Images: `confluence_content:image_analysis:{url_hash}`
- Content: `chain:confluence_content_analysis:{input_hash}`

### Clear Cache
```python
from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern

# Clear all confluence content cache
await invalidate_cache_pattern("confluence_content:*")

# Clear specific page cache
await invalidate_cache_pattern(f"confluence_content:enriched:{page_id}:*")
```

## Monitoring

### Check Service Status
```python
# Service is initialized via singleton pattern
service = ConfluenceContentService()

# Check configuration
print(f"Max concurrent pages: {service.max_concurrent_pages}")
print(f"Cache TTL: {service.enriched_content_ttl}s")
```

### Logging
All operations are logged to `logs/confluence_service.log`

```python
# Enable debug logging
import logging
logging.getLogger('confluence_service').setLevel(logging.DEBUG)
```

## Testing

### Run Basic Tests
```bash
# Activate environment
source /opt/miniconda3/etc/profile.d/conda.sh
source .venv/bin/activate

# Run tests
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
PYTHONPATH=$PWD python qm_app/services/confluence_service/tests/test_confluence_content_service_basic.py
```

### Expected Output
```
✓ Service initialized successfully
✓ Configuration loaded successfully
✓ Prompt templates loaded successfully
Passed: 3/3
```

## Troubleshooting

### Issue: Page not found
```python
result = await service.extract_and_analyze_page_async(url)
if result is None:
    print("Page not found or inaccessible")
```

### Issue: Image processing fails
- Check image URLs are accessible
- Verify `ImageConvertService` configuration
- Check network connectivity

### Issue: LLM analysis fails
- Verify OpenRouter API key is configured
- Check LLM service configuration
- Review prompt templates

### Issue: Slow performance
- Enable caching: `use_cache=True`
- Reduce concurrency if resource-constrained
- Skip unnecessary analysis (images/content)

## Related Documentation

- [Design Document](./CONFLUENCE_CONTENT_SERVICE_DESIGN.md)
- [Implementation Summary](./IMPLEMENTATION_SUMMARY.md)
- [Confluence Service](./CONFLUENCE_SERVICE_DESIGN.md)
- [LLM Services](../../llm/docs/LLM_SERVICES.md)
