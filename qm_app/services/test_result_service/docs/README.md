# Test Result Service Documentation

## Overview

The Test Result Service provides a unified interface for connecting to remote test environments via SSH and retrieving visual test results from Android and iOS platforms. It uses an abstract base class pattern to support multiple platforms with platform-specific implementations.

## Key Features

- **SSH-Based Remote Access**: Secure SSH connections to test servers
- **Multi-Platform Support**: Android and iOS implementations
- **Async/Sync API**: Both asynchronous and synchronous interfaces
- **Baseline Image Management**: Replace baseline images remotely
- **Retry Logic**: Automatic retry with exponential backoff
- **Lazy Connection**: SSH connections created only when needed

## Architecture

```
TestResultService (Abstract Base Class)
├── AndroidService (Android Implementation)
└── iOSService (iOS Implementation)
```

## Directory Structure

- `test_result_service.py`: Abstract base class
- `android_service.py`: Android-specific implementation
- `ios_service.py`: iOS-specific implementation
- `models.py`: Data models (`SuiteResult`, `ReplaceImageResult`)
- `db_utils.py`: Database utilities for storing results
- `suites.json`: Suite configuration file

## Quick Start

### Android Test Results

```python
from qm_app.services.test_result_service.android_service import AndroidService

# Initialize service
service = AndroidService(
    host="10.197.34.228",
    username="func",
    password="1qaz"
)

try:
    # Get test results
    results = await service.get_android_test_results_async()
    
    for result in results:
        print(f"Suite: {result.suite}")
        print(f"Total: {result.total_cnt}, Mismatches: {result.mismatch_cnt}")
finally:
    service.close()
```

### iOS Test Results

```python
from qm_app.services.test_result_service.ios_service import iOSService

service = iOSService(
    host="10.197.34.228",
    username="func",
    password="1qaz"
)

try:
    results = await service.get_ios_test_results_async()
    # Process results...
finally:
    service.close()
```

## Documentation

- [Architecture](architecture.md) - System design and patterns
- [Components](components.md) - Detailed component documentation
- [API Usage](api_usage.md) - API reference and examples
- [Future Enhancements](future_enhancements.md) - Improvement suggestions
