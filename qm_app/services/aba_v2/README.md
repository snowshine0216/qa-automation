# ABA Service (Application Behavior Analysis V2)

Comprehensive automated analysis service for build results, test trends, and performance metrics with intelligent caching and incremental synchronization.

## Overview

The ABA V2 Service provides deep analysis of application behavior through:

- **Build Analysis**: Automated build result analysis and trend detection
- **Test Analysis**: Comprehensive test execution analysis with pattern recognition
- **Performance Tracking**: Historical trend analysis and anomaly detection
- **ETL Pipeline**: Extract, Transform, Load processes for data synchronization
- **Incremental Sync**: Efficient delta-based data synchronization
- **Caching Layer**: Intelligent caching for frequently accessed data
- **Async Job Tracking**: Reliable tracking of long-running analysis tasks
- **Review Workflows**: Approval and review workflows for analysis results

## Quick Start

### Installation

The service is included in QAnalyst. Configure data sources:

```bash
# In your .env file
DATABASE_URL=postgresql://user:password@localhost/qanalyst
REDIS_URL=redis://localhost:6379/0
ABA_CACHE_TTL=86400  # 24 hours
```

### Basic Usage

```python
from qm_app.services.aba_v2 import ABAService

# Initialize the service
aba_service = ABAService()

# Analyze a build
analysis_result = await aba_service.analyze_build(
    job_name='MyApp-Tests',
    build_number=123
)

print(f"Total tests: {analysis_result['total_tests']}")
print(f"Passed: {analysis_result['passed']}")
print(f"Failed: {analysis_result['failed']}")
print(f"Trends: {analysis_result['trends']}")
```

## Core Components

### 1. ABA Analysis Engine
**Directory**: `aba_analysis/`

Core analysis logic for builds and tests:

```python
from qm_app.services.aba_v2.aba_analysis.analyze_build import BuildAnalyzer

analyzer = BuildAnalyzer()

# Detailed build analysis
analysis = await analyzer.analyze(
    job_name='MyApp-Tests',
    build_number=123,
    include_trends=True,
    include_history=True
)

# Access analysis results
print(f"Build status: {analysis['status']}")
print(f"Root causes: {analysis['root_causes']}")
print(f"Recommendations: {analysis['recommendations']}")
```

### 2. ABA ETL Pipeline
**Directory**: `aba_etl/`

Extract, Transform, and Load operations:

```python
from qm_app.services.aba_v2.aba_etl.analysis_etl_generator import AnalysisETLGenerator

etl = AnalysisETLGenerator()

# Extract and load analysis data
result = await etl.process(
    source='jenkins',
    job_name='MyApp-Tests',
    build_number=123
)

print(f"Records loaded: {result['loaded_count']}")
print(f"Processing time: {result['duration_ms']}ms")
```

### 3. ABA Migration and Sync
**Directory**: `aba_migration/`

Incremental data synchronization:

```python
from qm_app.services.aba_v2.aba_migration.inc_sync import IncrementalSync

sync_service = IncrementalSync()

# Sync only new/changed builds
result = await sync_service.sync_builds(
    job_name='MyApp-Tests',
    since_timestamp='2024-01-01T00:00:00Z'
)

print(f"Synced {result['synced_count']} builds")
print(f"Updated {result['updated_count']} records")
```

### 4. ABA Review and Approval
**Directory**: `aba_review/`

Review and approval workflows:

```python
from qm_app.services.aba_v2.aba_review.review_service import ReviewService

review_service = ReviewService()

# Create review for analysis
review = await review_service.create_review(
    analysis_id='analysis-123',
    reviewer_email='reviewer@company.com',
    notes='Please review this analysis'
)

# Approve/reject analysis
await review_service.approve_review(
    review_id=review['id'],
    approved=True,
    comments='Looks good!'
)
```

### 5. Test Pattern Analysis
**Directory**: `aba_tests_pattern/`

Analyze test patterns and anomalies:

```python
from qm_app.services.aba_v2.aba_tests_pattern.pattern_analyzer import PatternAnalyzer

analyzer = PatternAnalyzer()

# Detect test patterns
patterns = await analyzer.analyze_patterns(
    job_name='MyApp-Tests',
    lookback_days=30
)

# Identify flaky tests
flaky_tests = [p for p in patterns if p['flakiness_score'] > 0.3]
print(f"Flaky tests: {flaky_tests}")
```

### 6. Task Manager
**Directory**: `task_manager/`

Manage long-running async jobs:

```python
from qm_app.services.aba_v2.task_manager.job_tracker import JobTracker

tracker = JobTracker()

# Submit long-running analysis
job = await tracker.submit_job(
    job_type='build_analysis',
    parameters={
        'job_name': 'MyApp-Tests',
        'build_number': 123
    }
)

# Poll for results
while True:
    status = await tracker.get_job_status(job['id'])
    if status['completed']:
        print(f"Analysis complete: {status['result']}")
        break
    await asyncio.sleep(5)  # Check every 5 seconds
```

## Workflow

### Complete Analysis Workflow

```python
from qm_app.services.aba_v2 import ABAService
import asyncio

async def complete_aba_analysis():
    aba_service = ABAService()

    # 1. Extract build data
    build_data = await aba_service.extract_build_data(
        job_name='MyApp-Tests',
        build_number=123
    )

    # 2. Analyze build
    analysis = await aba_service.analyze_build(
        job_name='MyApp-Tests',
        build_number=123
    )

    # 3. Detect patterns
    patterns = await aba_service.detect_patterns(
        job_name='MyApp-Tests',
        analysis_results=analysis
    )

    # 4. Generate report
    report = await aba_service.generate_report(
        analysis=analysis,
        patterns=patterns,
        include_recommendations=True
    )

    # 5. Create review
    review = await aba_service.create_review(
        report_id=report['id'],
        reviewer='manager@company.com'
    )

    print(f"Analysis complete: {report['summary']}")
    return report

# Run analysis
report = asyncio.run(complete_aba_analysis())
```

## Running Tests

### Run All ABA Tests

```bash
# Run all tests
pytest qm_app/services/aba_v2/tests/ -v

# Run specific test file
pytest qm_app/services/aba_v2/aba_migration/tests/test_incremental_sync.py -v

# Run with coverage
pytest qm_app/services/aba_v2/ --cov=qm_app.services.aba_v2
```

### Run Component-Specific Tests

```bash
# Analysis tests
pytest qm_app/services/aba_v2/aba_analysis/tests/ -v

# ETL tests
pytest qm_app/services/aba_v2/aba_etl/tests/ -v

# Migration/Sync tests
pytest qm_app/services/aba_v2/aba_migration/tests/ -v

# Pattern analysis tests
pytest qm_app/services/aba_v2/aba_tests_pattern/tests/ -v
```

### Test Performance

```bash
# Run with performance metrics
pytest qm_app/services/aba_v2/ -v --durations=10

# Test with large datasets
pytest qm_app/services/aba_v2/tests/test_large_dataset.py -v
```

## Configuration

### ABA Settings

Configure in your settings or environment:

```python
# settings.py or .env
ABA_CONFIG = {
    'enabled': True,
    'cache_ttl': 86400,  # 24 hours
    'sync_interval': 3600,  # 1 hour
    'batch_size': 100,
    'max_lookback_days': 90,
    'analysis_timeout': 600,  # 10 minutes
}
```

### Cache Configuration

```python
# Cache settings
ABA_CACHE_CONFIG = {
    'backend': 'redis',
    'ttl': 86400,
    'prefix': 'aba:',
    'invalidation_strategy': 'time-based',
}
```

## API Reference

### ABAService Methods

| Method | Description |
|--------|-------------|
| `analyze_build()` | Analyze single build |
| `analyze_history()` | Analyze historical trends |
| `detect_patterns()` | Detect test patterns and anomalies |
| `generate_report()` | Generate comprehensive report |
| `sync_builds()` | Sync build data incrementally |
| `create_review()` | Create analysis review |

## Advanced Usage

### Batch Analysis

```python
# Analyze multiple builds
builds = [
    {'job_name': 'MyApp-Tests', 'build_number': 120},
    {'job_name': 'MyApp-Tests', 'build_number': 121},
    {'job_name': 'MyApp-Tests', 'build_number': 122},
]

results = await aba_service.batch_analyze(builds)

for result in results:
    print(f"Build {result['build_number']}: {result['status']}")
```

### Trend Analysis

```python
# Analyze trends over time
trends = await aba_service.analyze_trends(
    job_name='MyApp-Tests',
    days=30
)

print(f"Pass rate trend: {trends['pass_rate_trend']}")
print(f"Average duration: {trends['avg_duration']}")
print(f"Stability score: {trends['stability_score']}")
```

### Pattern Detection

```python
# Detect flaky and failing tests
patterns = await aba_service.detect_patterns(
    job_name='MyApp-Tests',
    lookback_days=30
)

# Identify problem areas
for pattern in patterns:
    if pattern['failure_rate'] > 0.1:
        print(f"Test {pattern['name']} fails {pattern['failure_rate']*100}% of the time")
```

## Troubleshooting

### Analysis not running

```python
# Check job status
from qm_app.services.aba_v2.task_manager import JobTracker

tracker = JobTracker()
job_status = await tracker.get_job_status('job-id')
print(f"Status: {job_status}")
```

### Slow analysis

```python
# Reduce lookback period
analysis = await aba_service.analyze_build(
    job_name='MyApp-Tests',
    build_number=123,
    lookback_days=7  # Shorter period
)
```

### Cache issues

```python
# Clear cache
from qm_app.services.cache_service import CacheService

cache = CacheService()
await cache.invalidate_pattern('aba:*')
```

## Performance Tips

1. **Use Caching**: Analysis results are cached. Configure TTL appropriately.
2. **Incremental Sync**: Use `IncrementalSync` to sync only changed data.
3. **Batch Processing**: Analyze multiple builds together when possible.
4. **Async Operations**: Always use async/await for long operations.

## Integration Examples

### With Jenkins Service

```python
from qm_app.services.jenkins import JenkinsService
from qm_app.services.aba_v2 import ABAService

jenkins = JenkinsService()
aba = ABAService()

# Get latest build from Jenkins
build_info = await jenkins.get_latest_build('MyApp-Tests')

# Analyze it
analysis = await aba.analyze_build(
    job_name=build_info['job_name'],
    build_number=build_info['number']
)
```

### With JIRA Service

```python
from qm_app.services.jira_service import JiraService
from qm_app.services.aba_v2 import ABAService

jira = JiraService()
aba = ABAService()

# Analyze and update JIRA
analysis = await aba.analyze_build('MyApp-Tests', 123)

# Create or update JIRA issue if problems found
if analysis['failed'] > 10:
    await jira.create_issue(
        project='BUG',
        summary=f"Test failures in build 123: {analysis['failed']} failures",
        description=analysis['summary']
    )
```

## Documentation

For detailed information:
- `docs/README.md` - Architecture overview
- `docs/architecture.md` - Detailed architecture
- `docs/components.md` - Component documentation
- `aba_migration/README.md` - Migration and sync details

## Contributing

When contributing to ABA Service:

1. Add tests for new analysis features
2. Document analysis algorithms
3. Ensure cache invalidation works correctly
4. Run full test suite: `pytest qm_app/services/aba_v2/`

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review test files for usage examples
3. Check the architecture documentation
4. Open an issue in the project repository
