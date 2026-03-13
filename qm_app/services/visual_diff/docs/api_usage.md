# Visual Diff Service API Usage

## REST API Endpoints

### 1. Dashboard (GET)

```http
GET /visual-diff/
```

**Description**: Renders the main Visual Diff Analysis dashboard UI.

**Response**: HTML page with analysis interface

**Usage**:
```bash
# Open in browser
http://your-server.com/visual-diff/
```

---

### 2. Start Analysis (POST)

```http
POST /visual-diff/analyze/
Content-Type: application/json
```

**Description**: Initiates a new visual diff analysis task.

**Request Body**:
```json
{
    "jenkins_url": "http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/",
    "username": "optional_jenkins_username",
    "api_token": "optional_jenkins_api_token",
    "max_jobs": 10,
    "use_db": true,
    "force_refresh": false,
    "vision_model": "qwen/qwen3-vl-8b-instruct"
}
```

**Parameters**:
- `jenkins_url` (required): Jenkins view or job URL
- `username` (optional): Jenkins username for authentication
- `api_token` (optional): Jenkins API token
- `max_jobs` (optional): Limit number of jobs to analyze
- `use_db` (optional, default: true): Enable database caching
- `force_refresh` (optional, default: false): Force re-analysis
- `vision_model` (optional): Vision LLM model to use

**Response**:
```json
{
    "status": "started",
    "task_id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "Visual diff analysis started"
}
```

**Example**:
```python
import requests

response = requests.post('http://your-server.com/visual-diff/analyze/', json={
    'jenkins_url': 'http://jenkins.example.com/view/MY_VIEW/',
    'max_jobs': 5,
    'use_db': True,
    'vision_model': 'qwen/qwen3-vl-8b-instruct'
})

task_id = response.json()['task_id']
print(f"Analysis started: {task_id}")
```

---

### 3. Poll Task Status (GET)

```http
GET /visual-diff/task-status/{task_id}/
```

**Description**: Retrieve current status and results of an analysis task.

**Response (Running)**:
```json
{
    "status": "running",
    "progress": 45,
    "message": "Step 2: Converting images to base64 format..."
}
```

**Response (Completed)**:
```json
{
    "status": "completed",
    "progress": 100,
    "message": "Analysis complete: 25 tests analyzed",
    "report": {
        "task_id": "550e8400-e29b-41d4-a716-446655440000",
        "jenkins_url": "http://jenkins.example.com/view/MY_VIEW/",
        "total_groups": 5,
        "total_tests": 25,
        "failed_tests": 8,
        "passed_tests": 15,
        "db_cache_hits": 10,
        "new_analyses": 15,
        "total_differences": 42,
        "category_counts": {
            "TEXT_CHANGE": 15,
            "LAYOUT_SHIFT": 10,
            "COLOR_DEVIATION": 8,
            "NUMBER_FORMAT": 5,
            "RENDERING_ISSUE": 4
        },
        "likely_passed_groups": [...],
        "likely_failed_groups": [...],
        "needs_human_review_groups": [...]
    }
}
```

**Response (Failed)**:
```json
{
    "status": "failed",
    "progress": 0,
    "message": "Analysis failed",
    "error": "Connection to Jenkins failed: timeout"
}
```

**Example**:
```python
import time

def wait_for_completion(task_id):
    while True:
        response = requests.get(f'http://your-server.com/visual-diff/task-status/{task_id}/')
        data = response.json()
        
        print(f"Progress: {data['progress']}% - {data['message']}")
        
        if data['status'] == 'completed':
            return data['report']
        elif data['status'] == 'failed':
            raise Exception(f"Analysis failed: {data.get('error')}")
        
        time.sleep(2)  # Poll every 2 seconds

report = wait_for_completion(task_id)
print(f"Analysis complete! Failed: {report['failed_tests']}, Passed: {report['passed_tests']}")
```

---

### 4. Image Proxy (GET)

```http
GET /visual-diff/image-proxy/?url={encoded_url}&username={user}&token={token}
```

**Description**: Proxy Jenkins images to bypass CORS restrictions.

**Parameters**:
- `url` (required): URL-encoded image URL
- `username` (optional): Jenkins username
- `token` (optional): Jenkins API token

**Response**: Image binary data with appropriate Content-Type

**Example**:
```javascript
// Frontend usage
const imageUrl = 'http://jenkins.example.com/job/MyJob/123/artifact/screenshot.png';
const encodedUrl = encodeURIComponent(imageUrl);
const proxyUrl = `/visual-diff/image-proxy/?url=${encodedUrl}`;

// Use in <img> tag
<img src={proxyUrl} alt="Test screenshot" />
```

---

## Programmatic Usage

### Basic Example

```python
import asyncio
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.visual_diff.data_model import JenkinsCredentials

async def analyze_jenkins_view():
    # Configure credentials
    credentials = JenkinsCredentials(
        username="your_username",
        password="your_api_token"
    )
    
    # Create analyzer
    async with VisualDiffAnalyzer(
        jenkins_url="http://jenkins.example.com/view/MY_VIEW/",
        credentials=credentials,
        use_db=True,
        force_refresh=False,
        concurrency_limit=10,
        vision_model="qwen/qwen3-vl-8b-instruct"
    ) as analyzer:
        # Run analysis
        result = await analyzer.analyze(max_jobs=10)
        
        # Process results
        print(f"Status: {result['status']}")
        print(f"Total Tests: {result['total_tests']}")
        print(f"Failed: {result['failed_tests']}")
        print(f"Passed: {result['passed_tests']}")
        print(f"Cache Hits: {result['db_cache_hits']}")
        
        # Access summary report
        summary = result['summary_report']
        print(f"\nTotal Differences: {summary.total_differences}")
        print(f"Top Categories:")
        for category, count in list(summary.category_counts.items())[:5]:
            print(f"  - {category}: {count}")
        
        return result

# Run
result = asyncio.run(analyze_jenkins_view())
```

### Advanced Usage

#### Custom Progress Callback

```python
async def my_progress_callback(message: str):
    """Custom progress handler"""
    print(f"[PROGRESS] {message}")
    # Send to logging system, webhook, etc.

async with VisualDiffAnalyzer(..., task_id="custom_task_id") as analyzer:
    # Progress will be reported via ProgressReporter
    result = await analyzer.analyze()
```

#### Analyze Specific Job

```python
# Analyze a specific Jenkins job instead of a view
async with VisualDiffAnalyzer(
    jenkins_url="http://jenkins.example.com/job/MyJob/123/",
    credentials=credentials
) as analyzer:
    result = await analyzer.analyze()
```

#### Force Refresh (Ignore Cache)

```python
# Force re-analysis even if results are cached
async with VisualDiffAnalyzer(
    jenkins_url=url,
    credentials=credentials,
    force_refresh=True  # Ignore all caches
) as analyzer:
    result = await analyzer.analyze()
```

#### Custom Vision Model

```python
# Use different vision model
async with VisualDiffAnalyzer(
    jenkins_url=url,
    credentials=credentials,
    vision_model="mistralai/mistral-small-3.1-24b-instruct"
) as analyzer:
    result = await analyzer.analyze()
```

### Processing Results

#### Access Test Groups

```python
result = await analyzer.analyze()

# Get failed test groups
for group_result in result['group_analysis_results']:
    test_group = group_result.test_group
    print(f"\nJob: {test_group.group_name}")
    print(f"URL: {test_group.group_url}")
    
    # Process each test case
    for analysis_result in group_result.analysis_results:
        test_case = analysis_result.test_case
        print(f"  Test: {test_case.scenario}")
        print(f"  Likely Passed: {analysis_result.test_likely_passed}")
        print(f"  Needs Review: {analysis_result.needs_human_review}")
        
        # Process differences
        for diff in analysis_result.differences:
            print(f"    - {diff.category.value}: {diff.location_description}")
```

#### Filter by Category

```python
summary = result['summary_report']

# Get tests with specific category
layout_issues = []
for group_result in result['group_analysis_results']:
    for analysis_result in group_result.analysis_results:
        for diff in analysis_result.differences:
            if diff.category.value == 'LAYOUT_SHIFT':
                layout_issues.append({
                    'test': analysis_result.test_case.scenario,
                    'description': diff.location_description
                })

print(f"Found {len(layout_issues)} layout shift issues")
```

#### Export to JSON

```python
import json

result = await analyzer.analyze()

# Convert to JSON-serializable format
export_data = {
    'jenkins_url': result.get('jenkins_url'),
    'total_tests': result['total_tests'],
    'failed_tests': result['failed_tests'],
    'passed_tests': result['passed_tests'],
    'summary': {
        'total_differences': result['summary_report'].total_differences,
        'categories': dict(result['summary_report'].category_counts)
    }
}

# Save to file
with open('analysis_report.json', 'w') as f:
    json.dump(export_data, f, indent=2)
```

## Error Handling

### Connection Errors

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

async def safe_analyze():
    try:
        async with VisualDiffAnalyzer(...) as analyzer:
            result = await analyzer.analyze()
            return result
    except ConnectionError as e:
        print(f"Failed to connect to Jenkins: {e}")
        return None
    except TimeoutError as e:
        print(f"Analysis timed out: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error: {e}")
        return None
```

### Validation Errors

```python
from qm_app.services.visual_diff.vision_model_service import VisionModelService

# Validate vision model
vision_model = "invalid-model"
if not VisionModelService.is_valid_model(vision_model):
    print(f"Invalid model: {vision_model}")
    vision_model = VisionModelService.get_default_model()
    print(f"Using default: {vision_model}")
```

### Partial Results

```python
result = await analyzer.analyze()

if result['status'] == 'no_tests_found':
    print("No test results found in Jenkins view/job")
    print("Please check the URL and ensure there are failed builds")
elif result['status'] == 'success':
    if result['total_tests'] == 0:
        print("Analysis completed but no tests were processed")
    else:
        print(f"Successfully analyzed {result['total_tests']} tests")
```

## Rate Limiting

### Concurrency Control

```python
# Limit concurrent operations
async with VisualDiffAnalyzer(
    jenkins_url=url,
    credentials=credentials,
    concurrency_limit=5  # Max 5 concurrent LLM calls
) as analyzer:
    result = await analyzer.analyze()
```

### Batch Processing

```python
# Process jobs in batches
max_jobs_per_batch = 10

async def process_large_view(view_url):
    all_results = []
    
    for batch_num in range(5):  # Process 5 batches
        async with VisualDiffAnalyzer(
            jenkins_url=view_url,
            credentials=credentials
        ) as analyzer:
            result = await analyzer.analyze(max_jobs=max_jobs_per_batch)
            all_results.append(result)
        
        # Wait between batches
        await asyncio.sleep(10)
    
    return all_results
```

## Best Practices

### 1. Use Database Caching

```python
# Enable caching for faster repeated analyses
async with VisualDiffAnalyzer(
    jenkins_url=url,
    use_db=True,  # Enable caching
    force_refresh=False  # Use cached results
) as analyzer:
    result = await analyzer.analyze()
```

### 2. Limit Job Count for Testing

```python
# Test with limited jobs first
async with VisualDiffAnalyzer(jenkins_url=url) as analyzer:
    result = await analyzer.analyze(max_jobs=2)  # Test with 2 jobs
    
    if result['status'] == 'success':
        # Looks good, process all jobs
        result = await analyzer.analyze()  # No limit
```

### 3. Handle Long-Running Analyses

```python
import asyncio

async def analyze_with_timeout(url, timeout_seconds=1800):
    """Analyze with timeout (default: 30 minutes)"""
    try:
        async with VisualDiffAnalyzer(jenkins_url=url) as analyzer:
            result = await asyncio.wait_for(
                analyzer.analyze(),
                timeout=timeout_seconds
            )
            return result
    except asyncio.TimeoutError:
        print(f"Analysis exceeded {timeout_seconds}s timeout")
        return None
```

### 4. Monitor Progress

```python
# Use custom task_id for tracking
task_id = "my_custom_task_id"

async with VisualDiffAnalyzer(
    jenkins_url=url,
    task_id=task_id
) as analyzer:
    # Start analysis
    asyncio.create_task(analyzer.analyze())
    
    # Monitor progress in separate task
    while True:
        status = _get_task_status(task_id)
        if status and status['status'] in ['completed', 'failed']:
            break
        await asyncio.sleep(2)
```

## Integration Examples

### Django Management Command

```python
# management/commands/analyze_visual_diff.py
from django.core.management.base import BaseCommand
import asyncio

class Command(BaseCommand):
    help = 'Analyze Jenkins visual diff tests'
    
    def add_arguments(self, parser):
        parser.add_argument('jenkins_url', type=str)
        parser.add_argument('--max-jobs', type=int, default=None)
        parser.add_argument('--force-refresh', action='store_true')
    
    def handle(self, *args, **options):
        async def run():
            async with VisualDiffAnalyzer(
                jenkins_url=options['jenkins_url'],
                force_refresh=options['force_refresh']
            ) as analyzer:
                result = await analyzer.analyze(max_jobs=options['max_jobs'])
                
                self.stdout.write(self.style.SUCCESS(
                    f"Analysis complete: {result['total_tests']} tests, "
                    f"{result['failed_tests']} failed"
                ))
        
        asyncio.run(run())
```

Usage:
```bash
python manage.py analyze_visual_diff "http://jenkins.example.com/view/MY_VIEW/" --max-jobs 10
```

### Celery Task

```python
from celery import shared_task
import asyncio

@shared_task
def analyze_visual_diff_task(jenkins_url, max_jobs=None):
    """Background task for visual diff analysis"""
    async def run():
        async with VisualDiffAnalyzer(jenkins_url=jenkins_url) as analyzer:
            return await analyzer.analyze(max_jobs=max_jobs)
    
    result = asyncio.run(run())
    
    return {
        'status': result['status'],
        'total_tests': result['total_tests'],
        'failed_tests': result['failed_tests'],
        'passed_tests': result['passed_tests']
    }
```

Usage:
```python
# Trigger background task
task = analyze_visual_diff_task.delay(
    jenkins_url="http://jenkins.example.com/view/MY_VIEW/",
    max_jobs=10
)

# Check status
result = task.get(timeout=1800)  # 30 minute timeout
print(f"Analysis complete: {result}")
```
