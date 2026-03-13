# Visual Diff Service

AI-powered visual regression testing using Vision LLMs to detect UI changes, with Jenkins integration and comprehensive reporting.

## Overview

The Visual Diff Service automates visual regression testing by:

- **Automated Screenshot Comparison**: Captures and compares web page screenshots
- **AI-Powered Analysis**: Uses Claude Vision to identify visual changes
- **Baseline Management**: Maintains reference images for comparison
- **Detailed Reporting**: Generates comprehensive visual diff reports
- **Jenkins Integration**: Integrates with Jenkins for CI/CD pipelines
- **Debug Mode**: Enhanced analysis mode for complex scenarios

## Quick Start

### Installation

Configured as part of QAnalyst. Ensure vision LLM credentials are set:

```bash
# In your .env file
ANTHROPIC_API_KEY=your-claude-api-key
# Or for OpenAI
OPENAI_API_KEY=your-openai-api-key
```

### Basic Usage

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

# Initialize the analyzer
analyzer = VisualDiffAnalyzer()

# Analyze visual differences
result = await analyzer.analyze(
    baseline_image_path="/path/to/baseline.png",
    current_image_path="/path/to/current.png",
    test_name="Login Page"
)

print(f"Differences found: {len(result['differences'])}")
print(f"Report: {result['report_path']}")
```

## Core Components

### 1. VisualDiffAnalyzer (Main Orchestrator)
**File**: `main.py`

The primary entry point for visual regression testing:

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

analyzer = VisualDiffAnalyzer(
    debug_mode=False,  # Enable detailed analysis
    verbose=True       # Detailed logging
)

# Full analysis workflow
result = await analyzer.analyze(
    baseline_image_path="baseline.png",
    current_image_path="current.png",
    test_name="Dashboard",
    threshold=0.95  # Similarity threshold (0-1)
)
```

### 2. Page Scraper
**Directory**: `page_scraper/`

Captures and analyzes web pages from Jenkins:

```python
from qm_app.services.visual_diff.page_scraper.web_scraper import WebScraper

scraper = WebScraper()

# Capture page screenshots
screenshot = await scraper.capture_jenkins_build_page(
    job_url="https://jenkins.example.com/job/my-job/123",
    page_element="#main-content"
)

# Analyze page content
analysis = await scraper.analyze_page_content(screenshot)
```

### 3. Image Analyzer
**Directory**: `image_analyzer/`

Processes and analyzes images:

```python
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor

processor = ImageProcessor()

# Convert image URLs to local paths
local_path = await processor.convert_image_url(
    "https://jenkins.example.com/images/screenshot.png"
)

# Analyze image differences
differences = await processor.analyze_differences(
    baseline_path="baseline.png",
    current_path="current.png"
)
```

### 4. Report Generator
**Directory**: `report_generator/`

Creates comprehensive visual diff reports:

```python
from qm_app.services.visual_diff.report_generator.report_generator import ReportGenerator

generator = ReportGenerator()

# Generate visual diff report
report = await generator.generate_report(
    baseline_image="baseline.png",
    current_image="current.png",
    differences=[...],  # Detected differences
    test_name="Button Styles",
    environment="Production"
)

print(f"Report saved to: {report['path']}")
```

### 5. Reference Image Service
**File**: `reference_image_service.py`

Manages baseline/reference images:

```python
from qm_app.services.visual_diff.reference_image_service import ReferenceImageService

ref_service = ReferenceImageService()

# Save baseline image
await ref_service.save_reference_image(
    image_path="current.png",
    test_name="Dashboard",
    environment="Production"
)

# Retrieve baseline image
baseline = await ref_service.get_reference_image(
    test_name="Dashboard",
    environment="Production"
)

# List all baselines for a test
baselines = await ref_service.list_baselines("Dashboard")
```

## Workflow

### Standard Visual Diff Workflow

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

analyzer = VisualDiffAnalyzer()

# 1. Capture baseline (first run)
baseline_result = await analyzer.capture_baseline(
    url="https://app.example.com/dashboard",
    test_name="Dashboard Layout"
)

# 2. Run UI test and capture current state
current_result = await analyzer.capture_current(
    url="https://app.example.com/dashboard",
    test_name="Dashboard Layout"
)

# 3. Compare images
comparison = await analyzer.compare(
    baseline_path=baseline_result['path'],
    current_path=current_result['path'],
    threshold=0.95
)

# 4. Generate report
if comparison['differences_found']:
    report = await analyzer.generate_report(
        baseline_image=baseline_result['path'],
        current_image=current_result['path'],
        differences=comparison['differences'],
        test_name="Dashboard Layout"
    )
    print(f"Visual changes detected! Report: {report['url']}")
else:
    print("No visual changes detected")
```

### Jenkins Integration

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

analyzer = VisualDiffAnalyzer()

# Analyze Jenkins build artifacts
result = await analyzer.analyze_jenkins_build(
    job_name="MyApp-UI-Tests",
    build_number=123,
    test_pattern="**/screenshots/*.png"
)

# Get results
for test_result in result['tests']:
    if test_result['has_changes']:
        print(f"UI changes in {test_result['test_name']}")
        print(f"Report: {test_result['report_url']}")
```

### Debug Mode

For complex visual comparisons:

```python
analyzer = VisualDiffAnalyzer(debug_mode=True)

# Enhanced analysis with more details
result = await analyzer.analyze(
    baseline_image_path="baseline.png",
    current_image_path="current.png",
    test_name="Complex Layout",
    debug=True  # Extra detailed output
)

# Access debug information
print(f"Detailed analysis: {result['debug_info']}")
print(f"Pixel-by-pixel comparison: {result['pixel_analysis']}")
```

## Running Tests

### Run All Visual Diff Tests

```bash
# Run all tests
pytest qm_app/services/visual_diff/tests/ -v

# Run specific test file
pytest qm_app/services/visual_diff/tests/test_visual_diff_analyzer.py -v

# Run with coverage
pytest qm_app/services/visual_diff/tests/ --cov=qm_app.services.visual_diff
```

### Run Component-Specific Tests

```bash
# Image processor tests
pytest qm_app/services/visual_diff/image_analyzer/tests/ -v

# Report generator tests
pytest qm_app/services/visual_diff/report_generator/tests/ -v

# Page scraper tests
pytest qm_app/services/visual_diff/page_scraper/tests/ -v
```

### Test with Different Thresholds

```bash
# Test with strict similarity threshold
pytest qm_app/services/visual_diff/tests/ -v -k "threshold" --threshold=0.98

# Test with lenient threshold
pytest qm_app/services/visual_diff/tests/ -v --threshold=0.90
```

## Configuration

### Service Configuration

Configure in your settings or environment:

```python
# settings.py or .env
VISUAL_DIFF_CONFIG = {
    'enabled': True,
    'similarity_threshold': 0.95,
    'debug_mode': False,
    'max_image_size': (1920, 1080),
    'image_quality': 95,
    'report_format': 'html',
}
```

### Image Processing Settings

```python
# Image processing configuration
IMAGE_PROCESSOR_CONFIG = {
    'resize_images': True,
    'target_width': 1920,
    'target_height': 1080,
    'compression': 0.95,
    'dpi': 96,
}
```

## API Reference

### VisualDiffAnalyzer Methods

| Method | Description |
|--------|-------------|
| `analyze()` | Compare baseline and current images |
| `capture_baseline()` | Capture reference image |
| `capture_current()` | Capture current UI state |
| `compare()` | Compare two images |
| `generate_report()` | Create visual diff report |
| `analyze_jenkins_build()` | Process Jenkins artifacts |

### ImageProcessor Methods

| Method | Description |
|--------|-------------|
| `convert_image_url()` | Download and convert image |
| `analyze_differences()` | Detect differences between images |
| `crop_region()` | Extract specific region |
| `resize_image()` | Resize to standard dimensions |

### ReferenceImageService Methods

| Method | Description |
|--------|-------------|
| `save_reference_image()` | Store baseline image |
| `get_reference_image()` | Retrieve baseline |
| `list_baselines()` | List all baselines |
| `update_baseline()` | Update reference image |
| `delete_baseline()` | Remove baseline |

## Troubleshooting

### Common Issues

**Image not found error**
```python
# Ensure image path is correct
import os
if not os.path.exists("baseline.png"):
    print("Image not found at path")
```

**Similarity threshold too strict**
```python
# Use lower threshold for minor UI changes
result = await analyzer.analyze(
    baseline_image_path="baseline.png",
    current_image_path="current.png",
    threshold=0.90  # More lenient
)
```

**Jenkins connection failed**
```python
# Test Jenkins connection
from qm_app.services.visual_diff.page_scraper.web_scraper import WebScraper

scraper = WebScraper()
is_available = await scraper.test_jenkins_connection(
    jenkins_url="https://jenkins.example.com"
)
```

## Performance Optimization

1. **Image Caching**: Reference images are cached locally
2. **Parallel Processing**: Multiple image comparisons run concurrently
3. **Compression**: Images automatically compressed without quality loss
4. **Batch Operations**: Process multiple tests in one run

## Examples

### End-to-End Test

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
import asyncio

async def visual_regression_test():
    analyzer = VisualDiffAnalyzer()

    # Test scenarios
    tests = [
        {"name": "Login Page", "url": "/login"},
        {"name": "Dashboard", "url": "/dashboard"},
        {"name": "Settings", "url": "/settings"},
    ]

    results = []
    for test in tests:
        result = await analyzer.analyze(
            baseline_image_path=f"baselines/{test['name']}.png",
            current_image_path=f"screenshots/{test['name']}.png",
            test_name=test['name']
        )
        results.append(result)

    # Summary
    passed = sum(1 for r in results if not r['differences_found'])
    failed = len(results) - passed
    print(f"Passed: {passed}, Failed: {failed}")

asyncio.run(visual_regression_test())
```

### CI/CD Integration

```bash
# Run visual diff tests in CI pipeline
pytest qm_app/services/visual_diff/tests/ \
  --junit-xml=test-results.xml \
  --cov=qm_app.services.visual_diff \
  --cov-report=html:coverage
```

## Integration Examples

### With Test Result Service

```python
from qm_app.services.test_result_service import TestResultService
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

test_service = TestResultService()
analyzer = VisualDiffAnalyzer()

# Get test results
test_runs = await test_service.get_failed_tests()

# Run visual diff for each failed test
for test_run in test_runs:
    result = await analyzer.analyze(
        baseline_image_path=test_run['baseline'],
        current_image_path=test_run['current'],
        test_name=test_run['name']
    )
```

### With ABA Service

```python
from qm_app.services.aba_v2 import ABAService
from qm_app.services.visual_diff.main import VisualDiffAnalyzer

aba_service = ABAService()
analyzer = VisualDiffAnalyzer()

# Get build artifacts
build = await aba_service.get_latest_build()

# Analyze visual changes
visual_results = await analyzer.analyze_jenkins_build(
    job_name=build['job_name'],
    build_number=build['build_number']
)
```

## Documentation

For more details:
- `docs/VISUAL_DIFF_ARCHITECTURE.md` - System design
- `docs/IMAGE_PROCESSOR.md` - Image processing details
- `docs/JENKINS_INTEGRATION.md` - Jenkins setup
- `docs/BASELINE_MANAGEMENT.md` - Reference image management

## Contributing

When contributing to Visual Diff Service:

1. Add tests for new image processing features
2. Update baseline examples in documentation
3. Test with various image formats and sizes
4. Ensure all tests pass: `pytest qm_app/services/visual_diff/`

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review example tests in `tests/` directory
3. Check Jenkins integration docs
4. Open an issue in the project repository
