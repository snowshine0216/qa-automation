# Image Analyzer Module

This module provides image processing and AI-powered visual difference analysis for the Visual Diff Analyzer.

## Components

### 1. ImageURLConverter

Converts internal image URLs to LLM-accessible format (data URIs with base64 encoding).

**Features:**
- Async parallel image processing
- Redis caching for converted URLs
- Supports multiple image types (baseline, current, mismatch)
- Authentication support for internal URLs
- Configurable concurrency and size limits

**Usage:**
```python
from qm_app.services.visual_diff.image_analyzer import ImageURLConverter

# Initialize converter
converter = ImageURLConverter(
    credentials={'username': 'user', 'password': 'pass'},
    concurrency_limit=10
)

# Convert images for a test case
converted_case = await converter.convert_test_case_images(test_case)

# Batch conversion
converted_cases = await converter.convert_batch_images(test_cases)
```

### 2. ImageProcessor

AI-powered visual difference analysis using Nemotron Vision model.

**Features:**
- Async parallel processing with controlled concurrency
- Redis caching for analysis results
- Dual analysis modes: 
  - Baseline + Current comparison
  - Mismatch image analysis (faster)
- Structured JSON output with 10 difference categories
- Confidence scoring for each difference
- Automatic retry logic with exponential backoff
- Integration with PromptTemplateService

**Difference Categories:**
1. `TEXT_CHANGE` - Text content modifications
2. `NUMBER_FORMAT` - Number formatting differences
3. `DATE_FORMAT` - Date/time formatting differences
4. `COLOR_DEVIATION` - Color scheme differences
5. `LAYOUT_SHIFT` - Element position/alignment changes
6. `CHART_VALUE_ANOMALY` - Chart data value differences
7. `INTERACTIVE_CONTROL_STATE` - Button/checkbox state changes
8. `MISSING_ELEMENT` - Missing elements
9. `EXTRA_ELEMENT` - New elements
10. `RENDERING_ISSUE` - Font rendering/image quality issues

**Usage:**
```python
from qm_app.services.visual_diff.image_analyzer import ImageProcessor

# Initialize processor
processor = ImageProcessor(
    concurrency_limit=5,
    cache_ttl=3600 * 24 * 7  # 7 days
)

# Process single test case
result = await processor.process_test_case(
    test_case,
    use_mismatch=True,  # Use mismatch image if available
    force_refresh=False  # Use cache if available
)

# Access results
print(f"Total differences: {result.total_differences}")
print(f"Severity: {result.severity.value}")
print(f"Test likely passed: {result.test_likely_passed}")

for diff in result.differences:
    print(f"{diff.category.value}: {diff.summary}")
    print(f"  Confidence: {diff.confidence}")
    print(f"  Location: {diff.location_description}")

# Batch processing
results = await processor.process_batch(
    test_cases,
    progress_callback=lambda cur, tot, res: print(f"{cur}/{tot}")
)
```

## Complete Workflow

```python
from qm_app.services.visual_diff.image_analyzer import ImageURLConverter, ImageProcessor

# Step 1: Convert image URLs (from page scraper output)
converter = ImageURLConverter(credentials=jenkins_creds)
test_cases_with_images = await converter.convert_batch_images(test_cases)

# Step 2: Analyze visual differences
processor = ImageProcessor()
analysis_results = await processor.process_batch(test_cases_with_images)

# Step 3: Process results
for result in analysis_results:
    if not result.test_likely_passed:
        print(f"FAILED: {result.test_case.test_id}")
        print(f"  Severity: {result.severity.value}")
        print(f"  Differences: {result.total_differences}")
        
        # Group by category
        categories = {}
        for diff in result.differences:
            cat = diff.category.value
            categories[cat] = categories.get(cat, 0) + 1
        
        print(f"  Category breakdown: {categories}")
```

## Configuration

### Environment Variables

Add to `.env` file:
```bash
# OpenRouter API Key for Nemotron Vision model (FREE)
OPENROUTER_API_KEY=your_openrouter_api_key

# Optional: Adjust cache TTL (default: 7 days)
# VISUAL_DIFF_CACHE_TTL=604800
```

### Settings

The `OPENROUTER_API_KEY` is required in `quality_management/settings.py`:

```python
OPENROUTER_API_KEY = os.environ.get('OPENROUTER_API_KEY', None)
if OPENROUTER_API_KEY is None:
    raise ValueError('OPENROUTER_API_KEY is not set')
```

## Data Models

### AnalysisResult
```python
@dataclass
class AnalysisResult:
    test_case: TestCase
    differences: List[DifferenceDetail]
    total_differences: int
    severity: SeverityLevel  # HIGH, MEDIUM, LOW
    test_likely_passed: bool
    vision_model: str
    vision_analysis_time: int  # milliseconds
    raw_response: str
    error_message: Optional[str]
```

### DifferenceDetail
```python
@dataclass
class DifferenceDetail:
    category: DifferenceCategory
    confidence: float  # 0.0 to 1.0
    location_description: str
    location_bounds: Optional[str]  # "x:100,y:200,w:50,h:30"
    baseline_value: Optional[str]
    current_value: Optional[str]
    summary: str
```

## Performance Considerations

- **Concurrency**: Default 5 parallel API calls (adjustable)
- **Caching**: 7-day cache TTL for analysis results
- **Analysis Time**: ~2-4 seconds per test case
- **Batch Processing**: 10-15 seconds for 12 test cases (with 5 concurrency)
- **Cost**: FREE (using Nemotron Nano 12B Vision free tier)

## Error Handling

The processor handles:
- API timeouts with retry logic (3 attempts)
- Rate limiting with exponential backoff
- JSON parsing errors
- Missing or invalid images
- Network failures

Errors are captured in `AnalysisResult.error_message` field.

## Logging

Logs are written using the scraping logger:
```python
from qm_app.utils.logger import scraping_logger as logger
```

Log levels:
- `INFO`: Progress updates, cache hits
- `WARNING`: Rate limits, large images
- `ERROR`: API failures, parsing errors
- `DEBUG`: URL accessibility checks

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│              Image URL Converter                         │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  Input: TestCase with internal image URLs                │
│                                                           │
│  ┌──────────────────────────────────────────────────┐  │
│  │ 1. Check Redis Cache                              │  │
│  │    • Cache key: MD5 hash of URL                   │  │
│  │    • TTL: 24 hours (configurable)                 │  │
│  └──────────────────────────────────────────────────┘  │
│                     │                                     │
│                     ▼                                     │
│  ┌──────────────────────────────────────────────────┐  │
│  │ 2. Check URL Accessibility                        │  │
│  │    • Public URL → Use directly                    │  │
│  │    • Private URL → Continue to step 3             │  │
│  └──────────────────────────────────────────────────┘  │
│                     │                                     │
│                     ▼                                     │
│  ┌──────────────────────────────────────────────────┐  │
│  │ 3. Download Image with Authentication             │  │
│  │    • Use Basic Auth headers                       │  │
│  │    • Max size: 5MB (configurable)                 │  │
│  │    • Timeout: 30s                                  │  │
│  └──────────────────────────────────────────────────┘  │
│                     │                                     │
│                     ▼                                     │
│  ┌──────────────────────────────────────────────────┐  │
│  │ 4. Convert to Data URI                            │  │
│  │    • Detect MIME type                             │  │
│  │    • Base64 encode                                │  │
│  │    • Format: data:image/png;base64,<data>        │  │
│  └──────────────────────────────────────────────────┘  │
│                     │                                     │
│                     ▼                                     │
│  Output: TestCase with LLM-accessible image URLs         │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

## Usage

### Basic Usage

```python
import asyncio
from qm_app.services.visual_diff.image_analyzer import ImageURLConverter
from qm_app.services.visual_diff.data_model import TestCase, ReportType

# Create converter with credentials
credentials = {
    'username': 'your_username',
    'password': 'your_api_token'
}

converter = ImageURLConverter(
    credentials=credentials,
    concurrency_limit=10,  # Process 10 images at a time
    cache_ttl=3600 * 24    # Cache for 24 hours
)

# Convert single image URL
async def convert_single():
    url = "http://internal-server.com/images/screenshot.png"
    converted_url = await converter.convert_image_url(url)
    print(f"Converted: {converted_url[:80]}...")

asyncio.run(convert_single())
```

### Convert Test Case Images

```python
# Convert all images in a test case
async def convert_test_case():
    test_case = TestCase(
        test_id="test_001",
        scenario="My/Test/Scenario",
        screenshot_name="comparison",
        test_url="http://example.com/test/001",
        match_result="FAIL",
        compare_result="FAIL",
        baseline_image_url=["http://internal.com/baseline.png"],
        current_image_url=["http://internal.com/current.png"],
        mismatch_image_url=["http://internal.com/diff.png"],
        report_type=ReportType.EXTENT_REPORT
    )
    
    converted_case = await converter.convert_test_case_images(test_case)
    
    # Now all image URLs are LLM-accessible
    print(f"Baseline: {converted_case.baseline_image_url[0][:80]}...")
    print(f"Current: {converted_case.current_image_url[0][:80]}...")

asyncio.run(convert_test_case())
```

### Batch Processing

```python
# Process multiple test cases with progress tracking
async def batch_convert():
    test_cases = [...]  # List of TestCase objects
    
    def progress_callback(current, total):
        print(f"Progress: {current}/{total} ({current * 100 // total}%)")
    
    converted_cases = await converter.convert_batch_images(
        test_cases,
        progress_callback=progress_callback
    )
    
    print(f"Converted {len(converted_cases)} test cases")

asyncio.run(batch_convert())
```

### Integration with Web Scraper

```python
from qm_app.services.visual_diff.page_scraper.web_scraper import VisualDiffWebScraper
from qm_app.services.visual_diff.image_analyzer import ImageURLConverter

async def full_workflow():
    # Step 1: Scrape test report
    scraper = VisualDiffWebScraper(
        base_url="http://ci-server.com",
        credentials=jenkins_credentials
    )
    
    failed_tests = await scraper.scrape_test_report(view_url)
    
    # Step 2: Convert image URLs
    converter = ImageURLConverter(credentials=jenkins_credentials)
    
    converted_tests = await converter.convert_batch_images(failed_tests)
    
    # Step 3: Now ready for LLM analysis
    for test in converted_tests:
        # Pass to LLM vision API
        pass

asyncio.run(full_workflow())
```

## Configuration

### Constructor Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `credentials` | `Dict[str, str]` | `None` | Auth credentials (username, password) |
| `cache_ttl` | `int` | `86400` | Cache TTL in seconds (24 hours) |
| `concurrency_limit` | `int` | `10` | Max concurrent downloads |
| `max_image_size` | `int` | `5242880` | Max image size in bytes (5MB) |

### Environment Variables

The converter uses Redis cache configured in Django settings:

```python
# quality_management/settings.py
REDIS_URL = os.environ.get('REDIS_URL', 'redis://redis:6379/0')
```

## Caching Strategy

### Cache Key Format

```
visual_diff:image_url:<md5_hash_of_url>
```

### Cache Behavior

1. **Public URLs**: Cached as-is (original URL)
2. **Data URIs**: NOT cached (too large, ~3-5MB per image)
3. **Failed Downloads**: NOT cached (allows retry)

### Cache TTL

- Default: 24 hours
- Configurable via constructor
- Automatically expires after TTL

### Cache Statistics

```python
from qm_app.services.cache_service.cache_utils import is_redis_available

if is_redis_available():
    print("✅ Redis cache available")
else:
    print("❌ Redis cache unavailable - will download every time")
```

## Performance

### Benchmarks

| Operation | Time | Notes |
|-----------|------|-------|
| Single image (cached) | ~0.001s | Redis cache hit |
| Single image (public URL) | ~0.5s | HTTP HEAD request |
| Single image (private, download) | ~2-5s | Download + base64 encode |
| Batch 10 images (5 concurrency) | ~10-15s | Parallel processing |

### Optimization Tips

1. **Use batch processing** for multiple images
2. **Increase concurrency** for faster processing (up to 20)
3. **Pre-warm cache** by converting images during off-peak hours
4. **Monitor image sizes** - large images take longer to encode

## Error Handling

### Common Errors

```python
# Handle failed downloads gracefully
converted_case = await converter.convert_test_case_images(test_case)

if not converted_case.baseline_image_url:
    print("⚠️ Failed to convert baseline image")

if not converted_case.current_image_url:
    print("⚠️ Failed to convert current image")
```

### Retry Logic

The converter does NOT automatically retry failed downloads. Implement your own retry logic:

```python
async def convert_with_retry(converter, test_case, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await converter.convert_test_case_images(test_case)
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            print(f"Retry {attempt + 1}/{max_retries}: {e}")
            await asyncio.sleep(2 ** attempt)  # Exponential backoff
```

## Data URI Format

### Structure

```
data:<mime_type>;base64,<base64_encoded_data>
```

### Example

```
data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUA...
```

### MIME Type Detection

| Extension | MIME Type | Magic Bytes |
|-----------|-----------|-------------|
| `.png` | `image/png` | `\x89PNG` |
| `.jpg`, `.jpeg` | `image/jpeg` | `\xFF\xD8\xFF` |
| `.gif` | `image/gif` | `GIF87a`, `GIF89a` |
| `.webp` | `image/webp` | N/A |

## Testing

Run the test suite:

```bash
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
python test_image_url_converter.py
```

### Test Coverage

- ✅ Single image conversion
- ✅ Test case conversion (all image types)
- ✅ Batch processing with progress tracking
- ✅ Cache behavior verification
- ✅ Public URL handling
- ✅ Private URL with authentication
- ✅ Error handling

## API Reference

### `ImageURLConverter`

#### Methods

##### `convert_image_url(url: str) -> Optional[str]`

Convert a single image URL to LLM-accessible format.

**Parameters:**
- `url`: Original image URL

**Returns:**
- Converted URL (original or data URI), or `None` if failed

##### `convert_test_case_images(test_case: TestCase) -> TestCase`

Convert all image URLs in a test case.

**Parameters:**
- `test_case`: TestCase object with image URLs

**Returns:**
- TestCase with converted image URLs

##### `convert_batch_images(test_cases: List[TestCase], progress_callback: Optional[callable]) -> List[TestCase]`

Convert images for multiple test cases in parallel.

**Parameters:**
- `test_cases`: List of TestCase objects
- `progress_callback`: Optional callback function(current, total)

**Returns:**
- List of TestCase objects with converted URLs

## Troubleshooting

### Issue: Images not converting

**Check:**
1. Network connectivity to internal server
2. Authentication credentials are correct
3. Image URLs are valid
4. Images are under size limit (5MB)

### Issue: Cache not working

**Check:**
1. Redis is running: `redis-cli ping`
2. Django cache configuration
3. Cache TTL settings

### Issue: Slow performance

**Solutions:**
1. Increase `concurrency_limit`
2. Pre-warm cache
3. Use smaller images
4. Check network latency

## Future Enhancements

- [ ] CDN upload for faster LLM access
- [ ] Image compression before encoding
- [ ] Intelligent retry with exponential backoff
- [ ] Batch cache preloading
- [ ] Support for additional image formats (SVG, BMP)
- [ ] Metrics and monitoring dashboard

## Related Modules

- `web_scraper.py`: Scrapes test reports and extracts image URLs
- `data_model.py`: Defines TestCase structure
- `cache_utils.py`: Redis cache utilities

## Support

For issues or questions, contact the development team or check the main project documentation.
