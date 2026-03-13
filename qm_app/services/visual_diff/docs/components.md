# Visual Diff Service Components

## Backend Components

### 1. VisualDiffAnalyzer (Main Orchestrator)

**Location**: `main.py`

The central orchestrator that manages the entire visual diff analysis workflow.

#### Class Structure

```python
class VisualDiffAnalyzer:
    def __init__(
        self,
        jenkins_url: str,
        credentials: Optional[JenkinsCredentials] = None,
        use_db: bool = True,
        force_refresh: bool = False,
        concurrency_limit: int = 10,
        vision_model: str = "qwen/qwen3-vl-8b-instruct",
        task_id: Optional[str] = None
    ):
        """
        Initialize the analyzer with configuration.
        
        Args:
            jenkins_url: Jenkins view or job URL to analyze
            credentials: Jenkins authentication (username + API token)
            use_db: Enable database caching for results
            force_refresh: Force re-analysis, ignore cache
            concurrency_limit: Max concurrent operations
            vision_model: Vision LLM model identifier
            task_id: Unique task ID for progress tracking
        """
```

#### Main Workflow

```python
async def analyze(self, max_jobs: Optional[int] = None) -> Dict:
    """
    Execute the complete 4-step analysis workflow.
    
    Returns:
        {
            'status': 'success',
            'summary_report': SummaryReport,
            'group_analysis_results': List[GroupAnalysisResult],
            'test_groups': int,
            'total_tests': int,
            'db_cache_hits': int,
            'new_analyses': int,
            'failed_tests': int,
            'passed_tests': int
        }
    """
```

**Workflow Steps:**

1. **Scrape Jenkins** (10-25% progress)
   ```python
   test_groups = await self.scraper.scrape_test_report_grouped(
       view_url=self.jenkins_url,
       max_jobs=max_jobs
   )
   ```

2. **Convert Images** (30-50% progress)
   ```python
   converted_groups_with_flags = await self.converter.convert_batch_group_images(
       test_groups=test_groups
   )
   ```

3. **AI Analysis** (55-80% progress)
   ```python
   group_analysis_results = await self.processor.process_test_groups(
       test_groups=converted_groups,
       force_refresh=self.force_refresh,
       skip_flags_by_group=skip_flags_by_group
   )
   ```

4. **Generate Report** (85-100% progress)
   ```python
   summary_report = await self.report_generator.summarize_and_classify_grouped_results(
       group_analysis_results=group_analysis_results,
       report_url=self.jenkins_url
   )
   ```

#### Context Manager Support

```python
async def __aenter__(self):
    """Initialize scraper with async context"""
    self.scraper = VisualDiffWebScraper(
        base_url=self.jenkins_url,
        credentials=self.credentials
    )
    await self.scraper.__aenter__()
    return self

async def __aexit__(self, exc_type, exc_val, exc_tb):
    """Cleanup resources"""
    if self.scraper:
        await self.scraper.__aexit__(exc_type, exc_val, exc_tb)
    await self.report_generator.close()
```

### 2. ProgressReporter

**Location**: `main.py`

Manages progress updates for real-time UI feedback.

```python
class ProgressReporter:
    def __init__(self, task_id: str, user_id: str = None):
        self.task_id = task_id
        self.user_id = user_id
    
    async def send_progress(self, message: str, progress: int = None, status: str = "running"):
        """
        Store progress update for polling retrieval.
        
        Updates both in-memory storage and Django cache.
        """
        _store_task_status(
            task_id=self.task_id,
            status=status,
            progress=progress if progress is not None else 0,
            message=message,
            error=None
        )
    
    async def send_completion(self, message: str, result: dict = None):
        """Mark task as completed"""
        _store_task_status(
            task_id=self.task_id,
            status='completed',
            progress=100,
            message=message,
            error=None
        )
    
    async def send_error(self, message: str, error: str = None):
        """Report task error"""
        _store_task_status(
            task_id=self.task_id,
            status='failed',
            progress=0,
            message=message,
            error=error
        )
```

### 3. VisualDiffWebScraper (Page Scraper)

**Location**: `page_scraper/web_scraper.py`

Scrapes Jenkins views and jobs to extract test report information.

#### Key Methods

```python
class VisualDiffWebScraper:
    async def scrape_test_report_grouped(
        self,
        view_url: str,
        max_jobs: Optional[int] = None
    ) -> List[TestGroup]:
        """
        Scrape Jenkins view/job and group test cases by job.
        
        Workflow:
        1. Determine if URL is a view or job
        2. If view: Get list of jobs
        3. For each job: Get latest failed build
        4. Extract test report from build
        5. Parse test cases and image URLs
        6. Group by job name
        
        Returns:
            List of TestGroup objects, each containing:
            - group_name: Job name
            - group_url: Job URL
            - test_cases: List of TestCase objects
        """
```

#### Test Report Parsing

```python
async def _parse_test_report(self, report_url: str) -> List[TestCase]:
    """
    Parse Jenkins test report HTML.
    
    Extracts:
    - Test scenario names
    - Test IDs (build numbers)
    - Image URLs (baseline, current, mismatch)
    - Test status
    
    Returns list of TestCase objects with image information.
    """
```

**HTML Parsing Logic:**
- Looks for test result tables
- Extracts image URLs from `<img>` tags
- Identifies baseline/current/mismatch images by URL patterns
- Groups images by test scenario

### 4. ImageURLConverter

**Location**: `image_analyzer/image_url_converter.py`

Converts Jenkins image URLs to base64-encoded data for LLM consumption.

#### Caching Strategy

```python
class ImageURLConverter:
    def __init__(
        self,
        credentials: dict,
        concurrency_limit: int = 10,
        use_db: bool = True
    ):
        self.use_db = use_db
        self.semaphore = asyncio.Semaphore(concurrency_limit)
```

#### Conversion Workflow

```python
async def convert_batch_group_images(
    self,
    test_groups: List[TestGroup]
) -> List[Tuple[TestGroup, Dict[str, bool]]]:
    """
    Convert all images in test groups to base64.
    
    Returns:
        List of (TestGroup, skip_flags) tuples where:
        - TestGroup: Updated with base64 image data
        - skip_flags: Dict mapping test_id -> should_skip_analysis
                     (True if result was cached in DB)
    """
```

**Cache Check:**
```python
async def _check_db_cache(self, image_url: str) -> Optional[str]:
    """
    Check if image base64 data exists in database.
    
    Returns base64 string if cached, None otherwise.
    """
    if not self.use_db:
        return None
    
    try:
        analysis = await VisualDiffAnalysis.objects.aget(image_url=image_url)
        return analysis.base64_data
    except VisualDiffAnalysis.DoesNotExist:
        return None
```

**Image Fetching:**
```python
async def _fetch_and_encode_image(self, url: str, credentials: dict) -> str:
    """
    Fetch image from URL and encode to base64.
    
    Handles:
    - Authentication (if credentials provided)
    - Retry on failure
    - Timeout handling
    - Base64 encoding
    """
```

### 5. ImageProcessor

**Location**: `image_analyzer/image_processor.py`

Processes images using Vision LLMs to identify visual differences.

#### Processing Pipeline

```python
class ImageProcessor:
    def __init__(
        self,
        concurrency_limit: int = 10,
        vision_model: str = "qwen/qwen3-vl-8b-instruct",
        use_db: bool = True
    ):
        self.vision_llm_service = VisionLLMService(model=vision_model)
        self.use_db = use_db
        self.semaphore = asyncio.Semaphore(concurrency_limit)
```

#### Main Processing Method

```python
async def process_test_groups(
    self,
    test_groups: List[TestGroup],
    force_refresh: bool = False,
    skip_flags_by_group: List[Dict[str, bool]] = None
) -> List[GroupAnalysisResult]:
    """
    Process all test groups with Vision LLM.
    
    For each test:
    1. Check if should skip (based on skip_flags)
    2. If skip: Load from database
    3. If not skip: Call Vision LLM
    4. Parse LLM response
    5. Extract differences and categories
    6. Store in database
    
    Returns list of GroupAnalysisResult objects.
    """
```

#### LLM Integration

```python
async def _analyze_with_llm(
    self,
    test_case: TestCase,
    force_refresh: bool = False
) -> AnalysisResult:
    """
    Analyze test case images using Vision LLM.
    
    Workflow:
    1. Check database cache (if not force_refresh)
    2. If cached: Return stored result
    3. If not: Call LLM API
    4. Parse JSON response
    5. Extract:
       - test_likely_passed (bool)
       - needs_human_review (bool)
       - differences (list of Difference objects)
       - raw_response (string)
    6. Store in database
    7. Return AnalysisResult
    """
```

**LLM Prompt Structure:**
```python
prompt = f"""
Analyze these visual test screenshots and identify differences:

Baseline Image: [base64_data]
Current Image: [base64_data]
Mismatch Highlight: [base64_data]

Return JSON:
{{
    "test_likely_passed": boolean,
    "needs_human_review": boolean,
    "differences": [
        {{
            "category": "TEXT_CHANGE|NUMBER_FORMAT|LAYOUT_SHIFT|...",
            "location_description": "Description of where the difference is",
            "severity": "high|medium|low"
        }}
    ],
    "summary": "Overall analysis"
}}
"""
```

### 6. VisionModelService

**Location**: `vision_model_service.py`

Manages available vision models and their configurations.

```python
class VisionModelService:
    @staticmethod
    def get_vision_models() -> List[Dict]:
        """
        Get list of available vision models.
        
        Returns:
            [
                {
                    'name': 'qwen/qwen3-vl-8b-instruct',
                    'price': '$0.05/1M tokens',
                    'provider': 'OpenRouter'
                },
                ...
            ]
        """
    
    @staticmethod
    def get_default_model() -> str:
        """Get default vision model name"""
        return "qwen/qwen3-vl-8b-instruct"
    
    @staticmethod
    def is_valid_model(model_name: str) -> bool:
        """Check if model name is valid"""
        valid_models = [m['name'] for m in VisionModelService.get_vision_models()]
        return model_name in valid_models
```

### 7. ReportGeneratorService

**Location**: `report_generator/report_generator.py`

Generates summary reports from analysis results.

```python
class ReportGeneratorService:
    async def summarize_and_classify_grouped_results(
        self,
        group_analysis_results: List[GroupAnalysisResult],
        report_url: str,
        progress_callback: Optional[Callable] = None
    ) -> SummaryReport:
        """
        Generate summary report with statistics and classifications.
        
        Steps:
        1. Classify each test (passed/failed/needs_review)
        2. Count total differences
        3. Aggregate categories
        4. Calculate statistics
        5. Create SummaryReport object
        
        Returns:
            SummaryReport with:
            - total_tests
            - failed_tests
            - passed_tests
            - total_differences
            - category_counts (dict)
            - report_url
        """
```

**Classification Logic:**
```python
def _classify_test(self, analysis_result: AnalysisResult) -> str:
    """
    Classify test as 'passed', 'failed', or 'needs_review'.
    
    Logic:
    - If test_likely_passed == True and needs_human_review == False: 'passed'
    - If test_likely_passed == False: 'failed'
    - If needs_human_review == True: 'needs_review'
    """
```

## Django Views Layer

### 1. Dashboard View

**Location**: `views/visual_diff_views/views.py`

```python
def visual_diff_dashboard(request):
    """
    Render main Visual Diff Analysis dashboard.
    
    Context:
    - vision_models: List of available models
    - default_vision_model: Default model selection
    
    Template: visual_diff_ui/analysis.html
    """
    vision_models = VisionModelService.get_vision_models()
    default_model = VisionModelService.get_default_model()
    
    return render(request, 'visual_diff_ui/analysis.html', {
        'current_section': 'visual_diff',
        'vision_models': vision_models,
        'default_vision_model': default_model,
    })
```

### 2. Analysis API View

```python
@method_decorator(csrf_exempt, name='dispatch')
class VisualDiffAnalysisView(View):
    """Handle visual diff analysis requests"""
    
    def post(self, request):
        """
        Start new analysis task.
        
        Request Body:
        {
            "jenkins_url": "http://...",
            "username": "optional",
            "api_token": "optional",
            "max_jobs": 10,
            "use_db": true,
            "force_refresh": false,
            "vision_model": "qwen/qwen3-vl-8b-instruct"
        }
        
        Response:
        {
            "status": "started",
            "task_id": "uuid",
            "message": "Visual diff analysis started"
        }
        """
```

**Background Processing:**
```python
def run_analysis():
    """Background thread function"""
    try:
        # Create event loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Run analysis
        async def run():
            async with VisualDiffAnalyzer(...) as analyzer:
                return await analyzer.analyze(max_jobs=max_jobs)
        
        result = loop.run_until_complete(run())
        
        # Store report data
        _store_task_result(task_id, report_data)
        _store_task_status(task_id, 'completed', 100, 'Analysis completed')
    
    except Exception as e:
        _store_task_status(task_id, 'failed', 0, 'Analysis failed', str(e))
    
    finally:
        loop.close()

# Start in background
thread = threading.Thread(target=run_analysis)
thread.daemon = True
thread.start()
```

### 3. Task Status View

```python
class VisualDiffTaskStatusView(View):
    """Poll for task status and results"""
    
    def get(self, request, task_id):
        """
        Get current status of analysis task.
        
        Response:
        {
            "status": "running|completed|failed",
            "progress": 0-100,
            "message": "Current step...",
            "error": "Error details (if failed)",
            "report": {...}  // Only if completed
        }
        """
        status_data = _get_task_status(task_id)
        
        if status_data['status'] == 'completed':
            result_data = _get_task_result(task_id)
            return JsonResponse({
                'status': 'completed',
                'progress': 100,
                'message': status_data['message'],
                'report': result_data
            })
        
        return JsonResponse(status_data)
```

### 4. Image Proxy View

**Location**: `views/visual_diff_views/image_proxy.py`

```python
def image_proxy(request):
    """
    Proxy Jenkins images to bypass CORS restrictions.
    
    Query Parameters:
    - url: Image URL to fetch
    - username: Optional Jenkins username
    - token: Optional Jenkins API token
    
    Returns:
        Image data with appropriate Content-Type header
    """
    url = request.GET.get('url')
    username = request.GET.get('username')
    token = request.GET.get('token')
    
    # Validate URL
    if not url or not url.startswith(('http://', 'https://')):
        return HttpResponse('Invalid URL', status=400)
    
    # Fetch image with authentication
    auth = (username, token) if username and token else None
    response = requests.get(url, auth=auth, timeout=30)
    
    # Return with CORS headers
    http_response = HttpResponse(
        response.content,
        content_type=response.headers.get('Content-Type', 'image/png')
    )
    http_response['Access-Control-Allow-Origin'] = '*'
    return http_response
```

## Data Models

### TestGroup

```python
@dataclass
class TestGroup:
    group_name: str              # Job name
    group_url: str               # Job URL
    test_cases: List[TestCase]   # List of test cases
```

### TestCase

```python
@dataclass
class TestCase:
    test_id: str                 # Build number
    scenario: str                # Test scenario name
    test_url: str                # Test report URL
    images: List[ImageData]      # List of image sets
```

### ImageData

```python
@dataclass
class ImageData:
    screenshot_name: str         # Image identifier
    baseline_image_url: str      # Baseline image URL
    current_image_url: str       # Current test image URL
    mismatch_image_url: str      # Diff highlight image URL
    baseline_base64: str = None  # Base64 encoded baseline
    current_base64: str = None   # Base64 encoded current
    mismatch_base64: str = None  # Base64 encoded mismatch
```

### AnalysisResult

```python
@dataclass
class AnalysisResult:
    test_case: TestCase
    test_likely_passed: bool
    needs_human_review: bool
    differences: List[Difference]
    raw_response: str
    image_results: List[ImageAnalysisResult]
```

### Difference

```python
@dataclass
class Difference:
    category: DifferenceCategory  # Enum
    location_description: str
    severity: str  # 'high', 'medium', 'low'
```

### DifferenceCategory (Enum)

```python
class DifferenceCategory(Enum):
    TEXT_CHANGE = "TEXT_CHANGE"
    NUMBER_FORMAT = "NUMBER_FORMAT"
    DATE_FORMAT = "DATE_FORMAT"
    COLOR_DEVIATION = "COLOR_DEVIATION"
    LAYOUT_SHIFT = "LAYOUT_SHIFT"
    CHART_VALUE_ANOMALY = "CHART_VALUE_ANOMALY"
    INTERACTIVE_CONTROL_STATE = "INTERACTIVE_CONTROL_STATE"
    MISSING_ELEMENT = "MISSING_ELEMENT"
    EXTRA_ELEMENT = "EXTRA_ELEMENT"
    RENDERING_ISSUE = "RENDERING_ISSUE"
```

### SummaryReport

```python
@dataclass
class SummaryReport:
    total_tests: int
    failed_tests: int
    passed_tests: int
    total_differences: int
    category_counts: Dict[str, int]
    report_url: str
```

## Database Models

### VisualDiffAnalysis

```python
class VisualDiffAnalysis(models.Model):
    image_url = models.CharField(max_length=1000, unique=True, db_index=True)
    base64_data = models.TextField()
    analysis_result = models.JSONField(null=True)
    vision_model = models.CharField(max_length=100, default='qwen/qwen3-vl-8b-instruct')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['image_url']),
            models.Index(fields=['created_at']),
        ]
```

## Frontend Components

### JavaScript (`static/visual_diff/js/analysis.js`)

**Key Functions:**

```javascript
// Start analysis
async function startAnalysis() {
    const data = {
        jenkins_url: document.getElementById('jenkinsUrl').value,
        username: document.getElementById('username').value,
        api_token: document.getElementById('apiToken').value,
        max_jobs: document.getElementById('maxJobs').value,
        use_db: document.getElementById('useDb').checked,
        force_refresh: document.getElementById('forceRefresh').checked,
        vision_model: document.getElementById('visionModel').value
    };
    
    const response = await fetch('/visual-diff/analyze/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
    });
    
    const result = await response.json();
    pollTaskStatus(result.task_id);
}

// Poll for status
async function pollTaskStatus(taskId) {
    const response = await fetch(`/visual-diff/task-status/${taskId}/`);
    const data = await response.json();
    
    updateProgress(data.progress, data.message);
    
    if (data.status === 'completed') {
        displayReport(data.report);
    } else if (data.status === 'running') {
        setTimeout(() => pollTaskStatus(taskId), 2000);
    } else if (data.status === 'failed') {
        displayError(data.error);
    }
}

// Display report
function displayReport(report) {
    document.getElementById('totalTests').textContent = report.total_tests;
    document.getElementById('failedTests').textContent = report.failed_tests;
    document.getElementById('passedTests').textContent = report.passed_tests;
    
    renderTestGroups(report.likely_failed_groups, 'failedTestsContainer');
    renderTestGroups(report.likely_passed_groups, 'passedTestsContainer');
    renderTestGroups(report.needs_human_review_groups, 'needsReviewTestsContainer');
}
```

### CSS (`static/visual_diff/css/analysis.css`)

**Key Styles:**
- Console output styling
- Progress bar animations
- Collapsible sections
- Image comparison viewer
- Responsive layout
- Status badges
