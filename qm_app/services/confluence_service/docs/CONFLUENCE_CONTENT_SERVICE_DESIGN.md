# Confluence Content Service Design

## Overview

The `ConfluenceContentService` is a specialized service that extends `ConfluenceService` to provide advanced content extraction and analysis capabilities. It orchestrates the retrieval of Confluence content, extraction of embedded images, and LLM-powered analysis to produce enriched, text-based representations suitable for downstream processing.

**Location**: `qm_app/services/confluence_service/confluence_content_service.py`

## Design Philosophy

This service follows the project's architectural principles:
- **Service Layer Pattern**: Business logic encapsulated in service classes
- **Async/Await**: Asynchronous operations for I/O-bound tasks
- **Caching**: Redis-based caching using `cache_utils.py`
- **Retry Logic**: Tenacity-based retry for resilience
- **Functional Programming**: Composable transformation pipelines
- **Batch Operations**: Support for both single and batch processing

## Responsibilities

1. **Content Retrieval**: Fetch Confluence page content using inherited `ConfluenceService` methods
2. **Image Extraction**: Parse content to identify and extract image URLs
3. **Image Processing**: Download and convert images to base64 format
4. **Visual Analysis**: Use `VisionAPIService` to generate text descriptions for images
5. **Text Analysis**: Use `LLMService` with `async_cached_chain_invoke` for content analysis
6. **Content Composition**: Replace image tags with descriptions and enrich content with analysis
7. **Batch Processing**: Support concurrent processing of multiple pages

## Architecture

### Class Hierarchy

```
ConfluenceBaseService (Base singleton + connection management)
    ↓
ConfluenceService (Page operations, batch operations)
    ↓
ConfluenceContentService (Content extraction + analysis)
```

### Dependencies

- **ConfluenceService**: Parent class for page operations
- **ConfigurationService**: For loading service configuration from YAML files
- **LLMService**: For text-based content analysis using `async_cached_chain_invoke`
- **VisionAPIService**: For image analysis
- **ImageConvertService**: For image download and encoding
- **PromptTemplateService**: For loading and managing prompt templates from YAML files
- **CacheUtils**: For caching via `safe_cache_get`, `safe_cache_set`, `generate_cache_key`
- **Tenacity**: For retry logic on transient failures

## Data Models

### Input Models

```python
# Single page input
url: str  # Confluence page URL

# Batch input
urls: List[str]  # List of Confluence page URLs
```

### Output Models

```python
from dataclasses import dataclass
from typing import Optional, List, Dict, Any

@dataclass
class ImageAnalysis:
    """Analysis result for a single image."""
    url: str
    description: str
    analysis_metadata: Dict[str, Any]  # Model info, tokens, etc.

@dataclass
class ContentAnalysis:
    """LLM analysis result for page content."""
    summary: str
    key_points: List[str]
    analysis_metadata: Dict[str, Any]

@dataclass
class EnrichedConfluenceContent:
    """Enriched Confluence page content with analysis."""
    # Page metadata
    id: str
    title: str
    space_key: str
    version: int
    url: str
    parent_id: Optional[str]
    
    # Original content
    original_content: str  # Original HTML/storage format
    
    # Processed content
    text_content: str  # Content with images replaced by descriptions
    
    # Analysis results
    images: List[ImageAnalysis]  # Image analysis results
    content_analysis: Optional[ContentAnalysis]  # LLM content analysis
    
    # Processing metadata
    processing_timestamp: str
    cache_hit: bool
```

## Implementation Design

### Core Methods

#### 1. Single Page Processing

```python
async def extract_and_analyze_page_async(
    self,
    url: str,
    analyze_content: bool = True,
    analyze_images: bool = True,
    use_cache: bool = True
) -> Optional[EnrichedConfluenceContent]:
    """
    Extract and analyze a single Confluence page.
    
    Args:
        url: Confluence page URL
        analyze_content: Whether to perform LLM analysis on text content
        analyze_images: Whether to perform vision analysis on images
        use_cache: Whether to use caching
        
    Returns:
        EnrichedConfluenceContent object or None if page not found
    """
```

**Processing Pipeline**:
1. **Cache Check**: Check if enriched content exists in cache
2. **Page Retrieval**: Fetch page using `get_page_by_url_async()`
3. **Image Extraction**: Extract images using `extract_images_from_page_async()`
4. **Image Analysis** (if enabled):
   - Download images concurrently
   - Convert to base64
   - Analyze with `VisionAPIService.analyze_images()`
   - Generate image descriptions
5. **Content Transformation**: Replace image tags with descriptions
6. **Content Analysis** (if enabled):
   - Prepare analysis prompt
   - Invoke LLM using `LLMService.async_cached_chain_invoke()`
   - Parse analysis results
7. **Result Composition**: Build `EnrichedConfluenceContent` object
8. **Cache Storage**: Store result in cache with TTL

#### 2. Batch Page Processing

```python
from typing import Callable, Awaitable

async def batch_extract_and_analyze_pages_async(
    self,
    urls: List[str],
    analyze_content: bool = True,
    analyze_images: bool = True,
    use_cache: bool = True,
    max_concurrent: int = 10,
    batch_size: int = 50,
    progress_callback: Optional[Callable[[int, int, str], Awaitable[None]]] = None
) -> List[EnrichedConfluenceContent]:
    """
    Extract and analyze multiple Confluence pages concurrently.
    
    Args:
        urls: List of Confluence page URLs
        analyze_content: Whether to perform LLM analysis on text content
        analyze_images: Whether to perform vision analysis on images
        use_cache: Whether to use caching
        max_concurrent: Maximum concurrent operations
        batch_size: Batch size for processing
        progress_callback: Optional async callback function for progress tracking.
                          Signature: async def callback(completed: int, total: int, current_url: str)
                          Called after each page is processed (success or failure)
        
    Returns:
        List of EnrichedConfluenceContent objects (excludes failures)
    """
```

**Processing Strategy**:
1. **Semaphore Control**: Use `asyncio.Semaphore` for concurrency control
2. **Batch Processing**: Process in batches to avoid overwhelming services
3. **Error Handling**: Continue processing on individual failures
4. **Progress Tracking**: 
   - Log progress for monitoring
   - Support optional async callback for real-time progress updates
   - Callback invoked after each page completes (success or failure)
   - Callback receives: completed count, total count, current URL
   - Callback errors are logged but don't stop processing

**Callback Implementation Pattern**:
```python
async def _process_single_page_with_callback(
    self,
    url: str,
    semaphore: asyncio.Semaphore,
    progress_callback: Optional[Callable],
    completed_count: list,  # Mutable counter
    total: int,
    **kwargs
) -> Optional[EnrichedConfluenceContent]:
    """Process single page with semaphore and progress callback."""
    async with semaphore:
        try:
            result = await self.extract_and_analyze_page_async(url, **kwargs)
            completed_count[0] += 1
            
            # Invoke callback if provided
            if progress_callback:
                try:
                    await progress_callback(completed_count[0], total, url)
                except Exception as e:
                    confluence_logger.warning(f"Progress callback error: {e}")
            
            return result
        except Exception as e:
            completed_count[0] += 1
            confluence_logger.error(f"Failed to process {url}: {e}")
            
            # Still invoke callback on failure
            if progress_callback:
                try:
                    await progress_callback(completed_count[0], total, url)
                except Exception as e:
                    confluence_logger.warning(f"Progress callback error: {e}")
            
            return None
```

### Helper Methods

#### Image Processing Pipeline

```python
async def _process_images_async(
    self,
    images: List[ConfluenceImage],
    max_concurrent: int = 5
) -> List[ImageAnalysis]:
    """
    Process images: download, convert, and analyze.
    
    Functional pipeline: Image URL -> Bytes -> Base64 -> Analysis
    
    Args:
        images: List of ConfluenceImage objects
        max_concurrent: Maximum concurrent image processing
        
    Returns:
        List of ImageAnalysis objects
    """
```

**Implementation**:
- Use `asyncio.gather()` with semaphore for concurrent processing
- Apply retry logic using `@retry` decorator from tenacity
- Cache image analysis results separately
- Handle download/conversion failures gracefully

#### Content Analysis

```python
async def _analyze_content_async(
    self,
    content: str,
    page_title: str,
    use_cache: bool = True
) -> Optional[ContentAnalysis]:
    """
    Analyze page content using LLM.
    
    Uses LLMService.async_cached_chain_invoke for analysis.
    
    Args:
        content: Page content (text with image descriptions)
        page_title: Page title for context
        use_cache: Whether to use caching
        
    Returns:
        ContentAnalysis object or None on failure
    """
```

**Implementation**:
- Load analysis prompt template from `PromptTemplateService` using YAML file
- Prompt template file: `prompt_template_files/confluence_content_analysis.yaml`
- Prepare LangChain chain for structured output
- Invoke using `LLMService.async_cached_chain_invoke()`
- Parse and validate response
- Cache results with appropriate TTL

#### Batch Processing Implementation

```python
async def batch_extract_and_analyze_pages_async(
    self,
    urls: List[str],
    analyze_content: bool = True,
    analyze_images: bool = True,
    use_cache: bool = True,
    max_concurrent: int = 10,
    batch_size: int = 50,
    progress_callback: Optional[Callable[[int, int, str], Awaitable[None]]] = None
) -> List[EnrichedConfluenceContent]:
    """
    Extract and analyze multiple Confluence pages concurrently.
    
    Implementation uses semaphore for concurrency control and supports
    progress callbacks for real-time monitoring.
    """
    if not urls:
        return []
    
    confluence_logger.info(f"Starting batch processing of {len(urls)} pages")
    
    # Create semaphore for concurrency control
    semaphore = asyncio.Semaphore(max_concurrent)
    
    # Shared counter for progress tracking (using list for mutability)
    completed_count = [0]
    total = len(urls)
    
    # Process in batches
    results = []
    for i in range(0, len(urls), batch_size):
        batch_urls = urls[i:i + batch_size]
        confluence_logger.info(f"Processing batch {i // batch_size + 1}: {len(batch_urls)} pages")
        
        # Create tasks for batch
        tasks = [
            self._process_single_page_with_callback(
                url=url,
                semaphore=semaphore,
                progress_callback=progress_callback,
                completed_count=completed_count,
                total=total,
                analyze_content=analyze_content,
                analyze_images=analyze_images,
                use_cache=use_cache
            )
            for url in batch_urls
        ]
        
        # Execute batch concurrently
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out None and exceptions
        for result in batch_results:
            if isinstance(result, EnrichedConfluenceContent):
                results.append(result)
            elif isinstance(result, Exception):
                confluence_logger.error(f"Batch processing error: {result}")
    
    confluence_logger.info(
        f"Batch processing complete: {len(results)}/{total} pages successful"
    )
    
    return results

async def _process_single_page_with_callback(
    self,
    url: str,
    semaphore: asyncio.Semaphore,
    progress_callback: Optional[Callable],
    completed_count: list,
    total: int,
    **kwargs
) -> Optional[EnrichedConfluenceContent]:
    """
    Process single page with semaphore control and progress callback.
    
    This helper ensures:
    - Concurrency is controlled via semaphore
    - Progress callback is invoked on both success and failure
    - Callback errors don't interrupt processing
    - Completed count is always incremented
    """
    async with semaphore:
        result = None
        try:
            result = await self.extract_and_analyze_page_async(url, **kwargs)
        except Exception as e:
            confluence_logger.error(f"Failed to process {url}: {e}")
        finally:
            # Always increment counter and invoke callback
            completed_count[0] += 1
            
            if progress_callback:
                try:
                    await progress_callback(completed_count[0], total, url)
                except Exception as e:
                    confluence_logger.warning(
                        f"Progress callback error for {url}: {e}"
                    )
        
        return result
```

**Key Implementation Details**:
1. **Semaphore Control**: Limits concurrent operations to prevent overwhelming services
2. **Batch Processing**: Processes URLs in configurable batch sizes
3. **Progress Tracking**: 
   - Uses mutable list `[0]` for shared counter across async tasks
   - Invokes callback after each page (success or failure)
   - Callback errors are caught and logged without stopping processing
4. **Error Handling**: 
   - Individual page failures don't stop batch processing
   - Uses `return_exceptions=True` in `asyncio.gather()`
   - Filters out exceptions from final results
5. **Logging**: Comprehensive logging at batch and individual page levels


### Caching Strategy

#### Cache Keys

```python
# Enriched content cache
cache_key = generate_cache_key(
    "confluence_content",
    "enriched",
    page_id,
    f"analyze_content_{analyze_content}",
    f"analyze_images_{analyze_images}"
)

# Image analysis cache
image_cache_key = generate_cache_key(
    "confluence_content",
    "image_analysis",
    image_url_hash
)

# Content analysis cache
content_cache_key = generate_cache_key(
    "confluence_content",
    "content_analysis",
    page_id,
    content_hash
)
```

#### Cache TTL

- **Enriched Content**: 3600 seconds (1 hour)
- **Image Analysis**: 86400 seconds (24 hours) - images rarely change
- **Content Analysis**: 3600 seconds (1 hour)

### Retry Strategy

Using `tenacity` for retry logic:

```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((RateLimitError, ConnectionError))
)
async def _download_and_analyze_image(self, image: ConfluenceImage) -> ImageAnalysis:
    """Download and analyze single image with retry."""
    # Implementation
```

**Retry Rules**:
- **Rate Limits (429)**: Retry with exponential backoff
- **Connection Errors**: Retry up to 3 times
- **Client Errors (400)**: Do NOT retry
- **Max Attempts**: 3
- **Backoff**: 1s, 2s, 4s (exponential, max 10s)

## Error Handling

### Exception Hierarchy

```python
class ConfluenceContentError(Exception):
    """Base exception for content service errors."""
    pass

class ImageProcessingError(ConfluenceContentError):
    """Error during image processing."""
    pass

class ContentAnalysisError(ConfluenceContentError):
    """Error during content analysis."""
    pass
```

### Error Handling Strategy

1. **Graceful Degradation**: Continue processing even if some operations fail
2. **Detailed Logging**: Log errors with context for debugging
3. **Partial Results**: Return partial results when possible
4. **User Feedback**: Provide meaningful error messages

### Example Error Handling

```python
try:
    # Process images
    image_analyses = await self._process_images_async(images)
except ImageProcessingError as e:
    confluence_logger.warning(f"Image processing failed: {e}")
    image_analyses = []  # Continue with empty image analyses

try:
    # Analyze content
    content_analysis = await self._analyze_content_async(content, title)
except ContentAnalysisError as e:
    confluence_logger.warning(f"Content analysis failed: {e}")
    content_analysis = None  # Continue without content analysis
```

## LLM Integration

### Prompt Template Management

All prompts are managed through `PromptTemplateService` and stored in YAML files:

**Prompt Template File**: `qm_app/services/prompt_templates/prompt_template_files/confluence_content_analysis.yaml`

```yaml
content:
  - name: page-content-analysis
    content: |
      Analyze the following Confluence page content.
      
      Page Title: {title}
      Content: {content}
      
      Provide:
      1. A brief summary (2-3 sentences)
      2. Key points (bullet list)
      3. Main topics covered
      
      {format_instructions}

  - name: image-description
    content: |
      Describe this image in detail for documentation purposes.
      Focus on UI elements, diagrams, charts, or any visual information.
      Be specific and technical in your description.
```

### Using async_cached_chain_invoke

The service uses `LLMService.async_cached_chain_invoke()` for content analysis:

```python
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

# Initialize prompt service
prompt_service = PromptTemplateService()

# Define output schema
class ContentAnalysisOutput(BaseModel):
    summary: str = Field(description="Brief summary of the content")
    key_points: List[str] = Field(description="Key points from the content")
    topics: List[str] = Field(description="Main topics covered")

# Load prompt template from YAML file
prompt_template = prompt_service.load_prompt_template(
    prompt_file='confluence_content_analysis.yaml',
    template_name='page-content-analysis'
)

# Prepare chain with parser
parser = PydanticOutputParser(pydantic_object=ContentAnalysisOutput)
formatted_prompt = prompt_template.format(
    title=page_title,
    content=content,
    format_instructions=parser.get_format_instructions()
)

# Create chain
llm = self.llm_service.get_llm()
chain = ChatPromptTemplate.from_template(formatted_prompt) | llm | parser

# Invoke with caching
result = await self.llm_service.async_cached_chain_invoke(
    chain=chain,
    input_data={
        "title": page_title,
        "content": content,
        "format_instructions": parser.get_format_instructions()
    },
    cache_prefix="confluence_content_analysis",
    cache_enabled=use_cache,
    ttl=3600
)
```

### Vision API Integration

For image analysis, prompts are also loaded from `PromptTemplateService`:

```python
# Load image description prompt from YAML
image_prompt = self.prompt_service.load_prompt_template(
    prompt_file='confluence_content_analysis.yaml',
    template_name='image-description'
)

# Analyze images with loaded prompt
image_descriptions = await self.vision_api_service.analyze_images(
    prompt=image_prompt.template,  # Use template from YAML
    images=[base64_image],
    temperature=0.3,  # Lower temperature for consistent descriptions
    max_tokens=500
)
```

**Benefits of Using PromptTemplateService**:
- **Centralized Management**: All prompts in one location
- **Version Control**: Easy to track prompt changes
- **Reusability**: Share prompts across services
- **Maintainability**: Update prompts without code changes
- **Testing**: Easy to test different prompt variations

## Configuration

### Configuration File

**File Location**: `config/confluence_content_service.yaml`

All service configuration is stored in a YAML file and loaded via `ConfigurationService`:

```yaml
# Confluence Content Service Configuration
# Performance settings for concurrent operations
performance:
  max_concurrent_pages: 10    # Maximum concurrent page processing
  max_concurrent_images: 5    # Maximum concurrent image processing
  batch_size: 50              # Batch size for bulk operations

# Analysis settings
analysis:
  default_analyze_content: true                      # Enable content analysis by default
  default_analyze_images: true                       # Enable image analysis by default
  prompt_file: "confluence_content_analysis.yaml"   # Prompt template file name
  content_analysis_template: "page-content-analysis" # Template name for content analysis
  image_analysis_template: "image-description"      # Template name for image analysis

# Cache settings
cache:
  enriched_content_ttl: 3600   # Enriched content cache TTL (1 hour)
  image_analysis_ttl: 86400    # Image analysis cache TTL (24 hours)
  content_analysis_ttl: 3600   # Content analysis cache TTL (1 hour)

# Retry settings
retry:
  max_attempts: 3   # Maximum retry attempts
  min_wait: 1       # Minimum wait time (seconds)
  max_wait: 10      # Maximum wait time (seconds)
```

### Loading Configuration in Service

The service loads configuration using `ConfigurationService` in the constructor:

```python
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.confluence_service.confluence_service import ConfluenceService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.llm.vision_api_service import VisionAPIService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

class ConfluenceContentService(ConfluenceService):
    """Service for extracting and analyzing Confluence content."""
    
    def __init__(self):
        """Initialize the Confluence Content Service."""
        super().__init__()
        
        # Load configuration
        self.config_service = ConfigurationService()
        self.config = self.config_service.get_config('confluence_content_service')
        
        # Initialize service dependencies
        self.llm_service = LLMService()
        self.vision_api_service = VisionAPIService()
        self.prompt_service = PromptTemplateService()
        
        # Load configuration values with defaults
        self.max_concurrent_pages = self.config_service.get_value(
            'confluence_content_service',
            'performance.max_concurrent_pages',
            default=10
        )
        self.max_concurrent_images = self.config_service.get_value(
            'confluence_content_service',
            'performance.max_concurrent_images',
            default=5
        )
        self.batch_size = self.config_service.get_value(
            'confluence_content_service',
            'performance.batch_size',
            default=50
        )
        
        # Analysis settings
        self.prompt_file = self.config_service.get_value(
            'confluence_content_service',
            'analysis.prompt_file',
            default='confluence_content_analysis.yaml'
        )
        self.content_analysis_template = self.config_service.get_value(
            'confluence_content_service',
            'analysis.content_analysis_template',
            default='page-content-analysis'
        )
        self.image_analysis_template = self.config_service.get_value(
            'confluence_content_service',
            'analysis.image_analysis_template',
            default='image-description'
        )
        
        # Cache TTL settings
        self.enriched_content_ttl = self.config_service.get_value(
            'confluence_content_service',
            'cache.enriched_content_ttl',
            default=3600
        )
        self.image_analysis_ttl = self.config_service.get_value(
            'confluence_content_service',
            'cache.image_analysis_ttl',
            default=86400
        )
        self.content_analysis_ttl = self.config_service.get_value(
            'confluence_content_service',
            'cache.content_analysis_ttl',
            default=3600
        )
        
        confluence_logger.info(
            f"ConfluenceContentService initialized with config: "
            f"max_concurrent_pages={self.max_concurrent_pages}, "
            f"batch_size={self.batch_size}"
        )
```

### Accessing Configuration Values

Configuration values can be accessed using dot notation:

```python
# Get entire config section
performance_config = self.config_service.get_value(
    'confluence_content_service',
    'performance'
)

# Get specific nested value
max_concurrent = self.config_service.get_value(
    'confluence_content_service',
    'performance.max_concurrent_pages',
    default=10
)

# Get with type safety
analyze_images = self.config_service.get_value(
    'confluence_content_service',
    'analysis.default_analyze_images',
    default=True
)
```

### Required Files

The service requires the following files to be present:

#### 1. Configuration File
- **Location**: `config/confluence_content_service.yaml`
- **Purpose**: Service configuration (performance, analysis, cache, retry settings)
- **Format**: YAML
- **Loaded by**: `ConfigurationService`

#### 2. Prompt Template File
- **Location**: `qm_app/services/prompt_templates/prompt_template_files/confluence_content_analysis.yaml`
- **Purpose**: LLM and Vision API prompt templates
- **Required Templates**:
  - `page-content-analysis`: For analyzing Confluence page content
  - `image-description`: For describing images in pages
- **Format**: YAML with `content` array
- **Loaded by**: `PromptTemplateService`

**Example prompt template structure**:
```yaml
content:
  - name: page-content-analysis
    content: |
      Analyze the following Confluence page content.
      Page Title: {title}
      Content: {content}
      {format_instructions}
  
  - name: image-description
    content: |
      Describe this image in detail for documentation purposes.
      Focus on UI elements, diagrams, charts, or any visual information.
```


## Usage Examples

### Example 1: Single Page Analysis

```python
from qm_app.services.confluence_service.confluence_content_service import (
    ConfluenceContentService
)

# Initialize service
service = ConfluenceContentService()

# Extract and analyze page
enriched_content = await service.extract_and_analyze_page_async(
    url="https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
    analyze_content=True,
    analyze_images=True
)

if enriched_content:
    print(f"Title: {enriched_content.title}")
    print(f"Summary: {enriched_content.content_analysis.summary}")
    print(f"Images analyzed: {len(enriched_content.images)}")
    print(f"Text content: {enriched_content.text_content[:500]}...")
```

### Example 2: Batch Page Analysis

```python
# Batch process multiple pages
urls = [
    "https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/789012",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/345678"
]

enriched_pages = await service.batch_extract_and_analyze_pages_async(
    urls=urls,
    analyze_content=True,
    analyze_images=True,
    max_concurrent=5
)

for page in enriched_pages:
    print(f"Processed: {page.title} ({len(page.images)} images)")
```

### Example 2a: Batch Page Analysis with Progress Callback

```python
# Define progress callback
async def progress_handler(completed: int, total: int, current_url: str):
    """Handle progress updates during batch processing."""
    percentage = (completed / total) * 100
    print(f"Progress: {completed}/{total} ({percentage:.1f}%) - Processing: {current_url}")
    
    # Optional: Update database, send websocket notification, etc.
    # await update_job_progress(job_id, completed, total)
    # await websocket.send_json({"completed": completed, "total": total})

# Batch process with progress tracking
urls = [
    "https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/789012",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/345678",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/456789",
    "https://confluence.example.com/wiki/spaces/TEAM/pages/567890"
]

enriched_pages = await service.batch_extract_and_analyze_pages_async(
    urls=urls,
    analyze_content=True,
    analyze_images=True,
    max_concurrent=5,
    progress_callback=progress_handler
)

print(f"\nCompleted: {len(enriched_pages)}/{len(urls)} pages successfully processed")
for page in enriched_pages:
    print(f"  - {page.title} ({len(page.images)} images)")
```

### Example 3: Content Only (No Image Analysis)

```python
# Extract content without image analysis
enriched_content = await service.extract_and_analyze_page_async(
    url="https://confluence.example.com/wiki/spaces/TEAM/pages/123456",
    analyze_content=True,
    analyze_images=False  # Skip image analysis
)
```

### Example 4: Custom Analysis Chain with PromptTemplateService

```python
from langchain.prompts import ChatPromptTemplate
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService

# Initialize prompt service
prompt_service = PromptTemplateService()

# Load custom prompt from YAML file
# First, create a custom template in confluence_content_analysis.yaml:
# - name: qa-testing-analysis
#   content: |
#     Analyze this Confluence page for QA testing purposes.
#     Title: {title}
#     Content: {content}
#     Provide:
#     1. Test scenarios that should be covered
#     2. Potential edge cases
#     3. Areas requiring special attention

custom_prompt_template = prompt_service.load_prompt_template(
    prompt_file='confluence_content_analysis.yaml',
    template_name='qa-testing-analysis'
)

# Format the prompt
formatted_prompt = custom_prompt_template.format(
    title=enriched_content.title,
    content=enriched_content.text_content
)

# Create chain
chain = ChatPromptTemplate.from_template(formatted_prompt) | service.llm_service.get_llm()

# Use custom chain for analysis
result = await service.llm_service.async_cached_chain_invoke(
    chain=chain,
    input_data={
        "title": enriched_content.title,
        "content": enriched_content.text_content
    },
    cache_prefix="confluence_qa_analysis",
    ttl=3600
)
```

## Testing Strategy

### Unit Tests

```python
# tests/test_confluence_content_service.py

class TestConfluenceContentService:
    """Unit tests for ConfluenceContentService."""
    
    @pytest.mark.asyncio
    async def test_extract_and_analyze_page_async(self):
        """Test single page extraction and analysis."""
        
    @pytest.mark.asyncio
    async def test_batch_extract_and_analyze_pages_async(self):
        """Test batch page processing."""
        
    @pytest.mark.asyncio
    async def test_process_images_async(self):
        """Test image processing pipeline."""
        
    @pytest.mark.asyncio
    async def test_analyze_content_async(self):
        """Test content analysis."""
        
    @pytest.mark.asyncio
    async def test_caching_behavior(self):
        """Test caching functionality."""
        
    @pytest.mark.asyncio
    async def test_retry_logic(self):
        """Test retry behavior on failures."""
        
    @pytest.mark.asyncio
    async def test_error_handling(self):
        """Test graceful error handling."""
```

### Integration Tests

```python
class TestConfluenceContentServiceIntegration:
    """Integration tests with real services."""
    
    @pytest.mark.asyncio
    async def test_real_page_analysis(self):
        """Test with real Confluence page."""
        
    @pytest.mark.asyncio
    async def test_llm_integration(self):
        """Test LLM service integration."""
        
    @pytest.mark.asyncio
    async def test_vision_api_integration(self):
        """Test vision API integration."""
```

## Performance Considerations

### Optimization Strategies

1. **Concurrent Processing**: Use `asyncio.gather()` with semaphore
2. **Caching**: Multi-level caching (enriched content, images, analysis)
3. **Batch Operations**: Process multiple pages efficiently
4. **Lazy Loading**: Only analyze when needed
5. **Connection Pooling**: Reuse HTTP connections

### Performance Metrics

- **Single Page**: ~2-5 seconds (with cache miss)
- **Single Page (cached)**: ~100-200ms
- **Batch (10 pages)**: ~10-15 seconds with concurrency
- **Image Analysis**: ~1-2 seconds per image
- **Content Analysis**: ~2-3 seconds per page

## Migration from QA Service

### Changes from QA_CONFLUENCE_SERVICE_DESIGN.md

1. **Location**: Moved from `qa_service` to `confluence_service`
2. **Inheritance**: Extends `ConfluenceContentService` instead of `ConfluenceService`
3. **LLM Integration**: Uses `async_cached_chain_invoke` instead of direct invocation
4. **Batch Support**: Added batch processing methods
5. **Caching**: Integrated with `cache_utils.py`
6. **Retry Logic**: Uses tenacity for retry
7. **Data Models**: Enhanced with structured output models
8. **Error Handling**: Improved error handling and logging

### Backward Compatibility

The service maintains compatibility with existing QA service usage:

```python
# Old QA service usage
qa_service = QAConfluenceService()
qa_data = await qa_service.get_page_content_with_images_async(url)

# New content service usage (compatible)
content_service = ConfluenceContentService()
enriched_content = await content_service.extract_and_analyze_page_async(
    url=url,
    analyze_content=False  # Disable content analysis for QA compatibility
)
# Convert to QAPageData if needed
qa_data = QAPageData(
    id=enriched_content.id,
    title=enriched_content.title,
    content=enriched_content.text_content,
    space_key=enriched_content.space_key,
    version=enriched_content.version,
    url=enriched_content.url,
    parent_id=enriched_content.parent_id
)
```

## Future Enhancements

1. **Streaming Analysis**: Stream LLM responses for long content
2. **Incremental Updates**: Only re-analyze changed content
3. **Multi-Model Support**: Support different LLM models for different tasks
4. **Custom Extractors**: Pluggable content extractors for tables, code blocks, etc.
5. **Quality Metrics**: Track analysis quality and accuracy
6. **A/B Testing**: Compare different analysis prompts
7. **Export Formats**: Support multiple output formats (JSON, Markdown, etc.)

## References

- [Confluence Service Design](./CONFLUENCE_SERVICE_DESIGN.md)
- [LLM Services Documentation](../../llm/docs/LLM_SERVICES.md)
- [Vision API Service](../../llm/vision_api_service.py)
- [Cache Utils](../../../utils/cache_utils.py)
- [Development Workflow](.cursor/rules/development-workflow.mdc)
- [Project Overview](.cursor/rules/project-overview.mdc)
