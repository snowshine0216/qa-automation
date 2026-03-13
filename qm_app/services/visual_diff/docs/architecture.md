# Visual Diff Service Architecture

## System Overview

The Visual Diff Service is a full-stack AI-powered visual regression testing platform that automatically analyzes Jenkins CI test failures using Vision Language Models (VLMs). It combines web scraping, image processing, AI analysis, and interactive reporting.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (Web UI)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Configuration│  │   Console    │  │    Report    │      │
│  │     Form     │  │   Monitor    │  │    Viewer    │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                            ↓ HTTP/Polling
┌─────────────────────────────────────────────────────────────┐
│                    Django Views Layer                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   Dashboard  │  │  Analysis    │  │    Status    │      │
│  │     View     │  │     API      │  │   Polling    │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Visual Diff Analyzer (Orchestrator)             │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              4-Step Analysis Workflow                │   │
│  │  1. Scrape → 2. Convert → 3. Analyze → 4. Report   │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
         ↓              ↓              ↓              ↓
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│    Page      │ │    Image     │ │    Image     │ │    Report    │
│   Scraper    │ │  Converter   │ │  Processor   │ │  Generator   │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
         ↓              ↓              ↓              ↓
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Jenkins    │ │   Database   │ │  Vision LLM  │ │   Database   │
│     API      │ │    Cache     │ │   Service    │ │   Storage    │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
```

## Core Design Patterns

### 1. Orchestrator Pattern

`VisualDiffAnalyzer` orchestrates the entire workflow:

```python
class VisualDiffAnalyzer:
    async def analyze(self):
        # Step 1: Scrape Jenkins
        test_groups = await self.scraper.scrape_test_report_grouped(...)
        
        # Step 2: Convert images
        converted_groups = await self.converter.convert_batch_group_images(...)
        
        # Step 3: Analyze with AI
        analysis_results = await self.processor.process_test_groups(...)
        
        # Step 4: Generate report
        summary = await self.report_generator.summarize_and_classify_grouped_results(...)
        
        return summary
```

### 2. Progress Reporter Pattern

Real-time progress updates using polling:

```python
class ProgressReporter:
    async def send_progress(self, message, progress):
        # Store in cache/memory for polling retrieval
        _store_task_status(
            task_id=self.task_id,
            status='running',
            progress=progress,
            message=message
        )
```

### 3. Multi-Level Caching Strategy

```
Request
  ↓
L1: In-Memory Cache (Django cache framework)
  ↓ (miss)
L2: Database Cache (VisualDiffAnalysis model)
  ↓ (miss)
L3: Fetch from Source (Jenkins + LLM)
```

### 4. Async Context Manager Pattern

```python
async with VisualDiffAnalyzer(...) as analyzer:
    result = await analyzer.analyze()
# Automatic cleanup on exit
```

## Data Flow

### Complete Analysis Workflow

```
1. USER INITIATES ANALYSIS
   ├─> POST /visual-diff/analyze/
   ├─> Generate task_id
   └─> Start background thread

2. BACKGROUND PROCESSING
   ├─> Step 1: Scrape Jenkins View/Job
   │   ├─> Fetch job list from view
   │   ├─> For each job: Get latest failed build
   │   ├─> Extract test report URLs
   │   └─> Parse HTML for image URLs
   │
   ├─> Step 2: Convert Image URLs
   │   ├─> Check database cache
   │   ├─> If cached: Skip conversion
   │   ├─> If not: Fetch image → Base64 encode
   │   └─> Store in database
   │
   ├─> Step 3: AI Analysis
   │   ├─> Check database for existing analysis
   │   ├─> If cached: Use existing result
   │   ├─> If not: Send to Vision LLM
   │   │   ├─> Format prompt with images
   │   │   ├─> Call LLM API
   │   │   └─> Parse JSON response
   │   └─> Store analysis in database
   │
   └─> Step 4: Generate Report
       ├─> Classify tests (passed/failed/needs review)
       ├─> Categorize differences
       ├─> Calculate statistics
       └─> Store final report

3. USER POLLS FOR STATUS
   ├─> GET /visual-diff/task-status/{task_id}/
   ├─> Retrieve from cache/memory
   └─> Return progress + result (if complete)

4. USER VIEWS REPORT
   └─> Render interactive UI with results
```

## Component Architecture

### Backend Components

#### 1. Main Orchestrator (`main.py`)

```python
VisualDiffAnalyzer
├── __init__()           # Initialize all components
├── analyze()            # Main workflow execution
├── __aenter__()         # Async context manager entry
└── __aexit__()          # Cleanup

ProgressReporter
├── send_progress()      # Update progress
├── send_completion()    # Mark complete
└── send_error()         # Report errors
```

#### 2. Page Scraper (`page_scraper/`)

```python
VisualDiffWebScraper
├── scrape_test_report_grouped()  # Main entry point
├── _fetch_jobs_from_view()       # Get job list
├── _scrape_job()                 # Process single job
└── _parse_test_report()          # Extract test data
```

#### 3. Image Analyzer (`image_analyzer/`)

```python
ImageURLConverter
├── convert_batch_group_images()  # Batch conversion
├── _convert_single_image()       # Single image
└── _check_db_cache()             # Cache lookup

ImageProcessor
├── process_test_groups()         # Process all groups
├── _process_single_test()        # Single test analysis
└── _call_vision_llm()            # LLM integration
```

#### 4. Report Generator (`report_generator/`)

```python
ReportGeneratorService
├── summarize_and_classify_grouped_results()  # Main method
├── _classify_test()                          # Pass/fail logic
├── _categorize_differences()                 # Category extraction
└── _calculate_statistics()                   # Stats aggregation
```

### Frontend Components

#### 1. Django Views (`views/visual_diff_views/`)

```python
visual_diff_dashboard(request)
  └─> Render analysis.html with config

VisualDiffAnalysisView.post(request)
  ├─> Parse request data
  ├─> Generate task_id
  ├─> Start background thread
  └─> Return task_id

VisualDiffTaskStatusView.get(request, task_id)
  ├─> Retrieve task status
  ├─> If complete: Include report data
  └─> Return JSON response
```

#### 2. Image Proxy (`image_proxy.py`)

```python
image_proxy(request)
  ├─> Extract image URL from query params
  ├─> Fetch image with auth (if provided)
  ├─> Return image with CORS headers
  └─> Handle errors (404, timeout, etc.)
```

Purpose: Bypass CORS restrictions for Jenkins images

#### 3. Templates (`templates/visual_diff_ui/`)

**analysis.html**:
- Configuration form
- Real-time console
- Progress bar
- Collapsible test results
- Image comparison viewer

#### 4. Static Assets (`static/visual_diff/`)

**JavaScript** (`js/analysis.js`):
- Form submission
- Polling for progress
- Console updates
- Report rendering
- Image viewer

**CSS** (`css/analysis.css`):
- Custom styling
- Responsive layout
- Animation effects

## Progress Tracking System

### Polling-Based Architecture

**Why Polling Instead of WebSocket?**
- Simpler deployment (no WebSocket server required)
- Better compatibility with load balancers
- Easier debugging
- Lower resource usage for infrequent updates

### Implementation

```python
# Backend: Store status
def _store_task_status(task_id, status, progress, message, error):
    status_data = {
        'status': status,      # 'running', 'completed', 'failed'
        'progress': progress,  # 0-100
        'message': message,    # Current step
        'error': error         # Error details (if any)
    }
    
    # Store in both cache and memory
    _task_status[task_id] = status_data
    cache.set(f'task_status_{task_id}', status_data, 3600)

# Frontend: Poll for updates
async function pollTaskStatus(taskId) {
    const response = await fetch(`/visual-diff/task-status/${taskId}/`);
    const data = await response.json();
    
    updateProgress(data.progress, data.message);
    
    if (data.status === 'completed') {
        displayReport(data.report);
    } else if (data.status === 'running') {
        setTimeout(() => pollTaskStatus(taskId), 2000);  // Poll every 2s
    } else if (data.status === 'failed') {
        displayError(data.error);
    }
}
```

## Caching Strategy

### Database Schema

```python
class VisualDiffAnalysis(models.Model):
    image_url = models.CharField(max_length=1000, unique=True)
    base64_data = models.TextField()              # L2 cache
    analysis_result = models.JSONField()          # L3 cache
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
```

### Cache Hierarchy

1. **L1: In-Memory** (Fast, volatile)
   - Django cache framework
   - TTL: 1 hour
   - Use: Current session data

2. **L2: Database** (Persistent)
   - Base64 image data
   - TTL: Indefinite (until manual cleanup)
   - Use: Avoid re-fetching images

3. **L3: Database** (Persistent)
   - AI analysis results
   - TTL: Indefinite
   - Use: Avoid re-running expensive LLM calls

### Cache Invalidation

```python
# Force refresh flag
if force_refresh:
    # Skip all caches, fetch fresh data
    use_db = False

# Selective invalidation
if image_changed:
    # Invalidate only image cache
    VisualDiffAnalysis.objects.filter(image_url=url).delete()
```

## Error Handling Strategy

### Graceful Degradation

```python
try:
    # Try AI analysis
    result = await llm_service.analyze(image)
except LLMError as e:
    # Fall back to rule-based analysis
    result = fallback_analyzer.analyze(image)
    logger.warning(f"LLM failed, using fallback: {e}")
```

### Progress Preservation

```python
try:
    # Step 3: AI Analysis
    await analyzer.analyze_images()
except Exception as e:
    # Save partial results
    await save_partial_results(completed_tests)
    
    # Report error with context
    await progress_reporter.send_error(
        f"Analysis failed at test {current_test}",
        error=str(e)
    )
    raise
```

## Security Considerations

### 1. Credential Handling

```python
# Credentials never logged or exposed
credentials = JenkinsCredentials(
    username=request.POST.get('username'),
    password=request.POST.get('api_token')  # API token, not password
)

# Used only for API calls, not stored
```

### 2. Image Proxy Security

```python
def image_proxy(request):
    url = request.GET.get('url')
    
    # Validate URL
    if not url.startswith(('http://', 'https://')):
        return HttpResponse('Invalid URL', status=400)
    
    # Prevent SSRF
    if is_internal_ip(url):
        return HttpResponse('Forbidden', status=403)
    
    # Fetch with timeout
    response = requests.get(url, timeout=30)
    return HttpResponse(response.content, content_type=response.headers['Content-Type'])
```

### 3. CSRF Protection

```python
@method_decorator(csrf_exempt, name='dispatch')
class VisualDiffAnalysisView(View):
    # CSRF exempt for API endpoint
    # Alternative: Use CSRF token in frontend
```

## Scalability Considerations

### 1. Async Processing

All I/O-bound operations are async:
- Jenkins API calls
- Image fetching
- Database queries
- LLM API calls

### 2. Concurrency Limits

```python
ImageProcessor(concurrency_limit=10)  # Max 10 concurrent LLM calls
ImageURLConverter(concurrency_limit=10)  # Max 10 concurrent image fetches
```

### 3. Background Processing

Analysis runs in background thread, not blocking request:

```python
def run_analysis():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    result = loop.run_until_complete(analyzer.analyze())
    loop.close()

thread = threading.Thread(target=run_analysis)
thread.daemon = True
thread.start()
```

## Configuration Management

See `README_CONFIG.md` for detailed configuration guide.

### Environment Variables (`.env`)

```bash
OPENROUTER_API_KEY=your_key_here
VISUAL_DIFF_SITE_URL=http://your-site.com
VISUAL_DIFF_BASE_PATH=/data/visual_diff_analyzer
```

### Business Configuration (`config/analyzer_config.yaml`)

```yaml
vision_models:
  - name: "qwen/qwen3-vl-8b-instruct"
    price: "$0.05/1M tokens"
  - name: "mistralai/mistral-small-3.1-24b-instruct"
    price: "$0.10/1M tokens"

categories:
  - TEXT_CHANGE
  - NUMBER_FORMAT
  - LAYOUT_SHIFT
  # ... 10 total categories
```
