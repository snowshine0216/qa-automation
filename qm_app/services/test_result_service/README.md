# Test Result Service

Processing and aggregation of test results from Android, iOS, and other platforms.

## Overview

Provides:
- Test result parsing and storage
- Platform-specific handling (Android, iOS)
- Result aggregation and reporting
- Database operations

## Quick Start

```python
from qm_app.services.test_result_service import TestResultService

service = TestResultService()

# Get test results
results = await service.get_test_results(
    platform='android',
    limit=50
)

# Get failed tests
failed = await service.get_failed_tests()

# Get test statistics
stats = await service.get_test_statistics(days=30)
```

## Core Components

### Android Service
**File**: `android_service.py`

```python
from qm_app.services.test_result_service.android_service import AndroidService

android = AndroidService()

# Parse Android test results
results = await android.parse_test_results(xml_file)

# Get Android-specific metrics
metrics = await android.get_metrics()
```

### iOS Service
**File**: `ios_service.py`

```python
from qm_app.services.test_result_service.ios_service import IOSService

ios = IOSService()

# Parse iOS test results
results = await ios.parse_test_results(json_file)

# Get iOS-specific metrics
metrics = await ios.get_metrics()
```

## Running Tests

```bash
pytest qm_app/services/test_result_service/tests/ -v
```

## Common Operations

```python
service = TestResultService()

# Store results
await service.store_results(
    platform='android',
    results=[...],
    build_id='123'
)

# Get summary
summary = await service.get_summary(
    platform='android',
    days=7
)

# Get trends
trends = await service.get_trends(platform='ios', days=30)
```

## Support

For issues, check test files or open an issue.
