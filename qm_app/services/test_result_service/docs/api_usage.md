# Test Result Service API Usage

## Installation & Setup

```python
from qm_app.services.test_result_service.android_service import AndroidService
from qm_app.services.test_result_service.ios_service import iOSService
```

## Basic Usage

### Android Test Results

#### Async API (Recommended)

```python
import asyncio
from qm_app.services.test_result_service.android_service import AndroidService

async def get_android_results():
    service = AndroidService(
        host="10.197.34.228",
        username="func",
        password="1qaz"
    )
    
    try:
        # Get all suites
        results = await service.get_android_test_results_async()
        
        for result in results:
            print(f"Suite: {result.suite}")
            print(f"Platform: {result.platform}")
            print(f"Total Tests: {result.total_cnt}")
            print(f"Mismatches: {result.mismatch_cnt}")
            print(f"Crashes: {result.crash_cnt}")
            print(f"Timestamp: {result.test_timestamp}")
            if result.errors:
                print(f"Errors: {', '.join(result.errors)}")
            print("---")
    
    finally:
        service.close()

# Run
asyncio.run(get_android_results())
```

#### Sync API (Legacy)

```python
service = AndroidService()
try:
    results = service.get_android_test_results()  # Blocks until complete
    # Process results...
finally:
    service.close()
```

### iOS Test Results

```python
async def get_ios_results():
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

asyncio.run(get_ios_results())
```

### Specific Suites

```python
# Get results for specific suites only
suite_names = ["Library_Dossier_Transaction", "Library_Phone_AcceptanceTest"]

results = await service.get_android_test_results_async(suite_names)
```

## Image Replacement

### Replace Baseline Images

```python
async def replace_baselines():
    service = AndroidService()
    
    try:
        suites = ["Library_Dossier_Transaction"]
        device_name = "TabS8"  # Target device
        
        results = await service.replace_images(suites, device_name)
        
        for result in results:
            if result.result == 0:
                print(f"✓ {result.suite}: Baseline images replaced successfully")
            elif result.result == 2:
                print(f"✗ {result.suite}: Source directory not found")
            else:
                print(f"✗ {result.suite}: Error - {result.error_message}")
    
    finally:
        service.close()

asyncio.run(replace_baselines())
```

### Batch Replacement

```python
# Replace baselines for multiple suites
suites = [
    "Library_Dossier_Transaction",
    "Library_Phone_AcceptanceTest",
    "Library_Grid_Formatting"
]

results = await service.replace_images(suites, device_name="TabS8")

# Check results
successful = [r for r in results if r.result == 0]
failed = [r for r in results if r.result != 0]

print(f"Successful: {len(successful)}/{len(results)}")
```

## Context Manager Usage

```python
# Automatic cleanup with context manager
async def process_results():
    service = AndroidService()
    
    async with service:  # If implemented
        results = await service.get_android_test_results_async()
        # Process results...
    # Connection automatically closed
```

## Error Handling

### Connection Errors

```python
from asyncssh import Error as SSHError

async def safe_get_results():
    service = AndroidService()
    
    try:
        results = await service.get_android_test_results_async()
        return results
    except (OSError, SSHError) as e:
        print(f"Connection failed: {e}")
        return []
    except Exception as e:
        print(f"Unexpected error: {e}")
        return []
    finally:
        service.close()
```

### Handling Empty Results

```python
results = await service.get_android_test_results_async()

if not results:
    print("No test results found")
else:
    for result in results:
        if result.total_cnt == 0:
            print(f"Suite {result.suite} has no tests")
        elif result.mismatch_cnt > 0:
            print(f"Suite {result.suite} has {result.mismatch_cnt} mismatches")
```

## Database Integration

### Store Results

```python
from qm_app.services.test_result_service.db_utils import store_suite_results

async def fetch_and_store():
    service = AndroidService()
    
    try:
        results = await service.get_android_test_results_async()
        
        # Store in database
        count = store_suite_results(results)
        print(f"Stored {count} suite results in database")
    
    finally:
        service.close()
```

### Retrieve from Database

```python
from qm_app.services.test_result_service.db_utils import get_latest_results

# Get latest Android results
latest = get_latest_results(platform="android", limit=10)

for result in latest:
    print(f"{result.suite}: {result.mismatch_cnt} mismatches")
```

## Advanced Usage

### Custom Configuration

```python
# Custom host and credentials
service = AndroidService(
    host="custom.host.com",
    username="custom_user",
    password="custom_pass",
    suites_base_dir="/custom/path/to/suites"
)
```

### Filtering Results

```python
results = await service.get_android_test_results_async()

# Filter by mismatch count
failed_suites = [r for r in results if r.mismatch_cnt > 0]

# Filter by crash count
crashed_suites = [r for r in results if r.crash_cnt > 0]

# Filter by timestamp
from datetime import datetime, timedelta

recent_cutoff = datetime.now() - timedelta(hours=24)
recent_results = [
    r for r in results
    if r.test_timestamp and r.test_timestamp > recent_cutoff
]
```

### Concurrent Suite Processing

```python
async def process_suite(service, suite_name):
    """Process a single suite"""
    results = await service.get_android_test_results_async([suite_name])
    return results[0] if results else None

async def process_all_suites_concurrently():
    service = AndroidService()
    
    try:
        suite_names = ["Suite1", "Suite2", "Suite3"]
        
        # Process all suites concurrently
        tasks = [process_suite(service, name) for name in suite_names]
        results = await asyncio.gather(*tasks)
        
        # Filter out None results
        valid_results = [r for r in results if r is not None]
        return valid_results
    
    finally:
        service.close()
```

## Best Practices

### 1. Always Close Connections

```python
# Good: Use try/finally
service = AndroidService()
try:
    results = await service.get_android_test_results_async()
finally:
    service.close()

# Better: Use context manager (if implemented)
async with AndroidService() as service:
    results = await service.get_android_test_results_async()
```

### 2. Handle Timeouts

```python
import asyncio

async def get_results_with_timeout():
    service = AndroidService()
    
    try:
        # Set timeout for entire operation
        results = await asyncio.wait_for(
            service.get_android_test_results_async(),
            timeout=300.0  # 5 minutes
        )
        return results
    except asyncio.TimeoutError:
        print("Operation timed out")
        return []
    finally:
        service.close()
```

### 3. Log Results

```python
import logging

logger = logging.getLogger(__name__)

async def get_and_log_results():
    service = AndroidService()
    
    try:
        logger.info("Fetching Android test results...")
        results = await service.get_android_test_results_async()
        
        logger.info(f"Retrieved {len(results)} suite results")
        
        for result in results:
            logger.info(
                f"Suite: {result.suite}, "
                f"Total: {result.total_cnt}, "
                f"Mismatches: {result.mismatch_cnt}"
            )
        
        return results
    
    except Exception as e:
        logger.error(f"Failed to fetch results: {e}", exc_info=True)
        return []
    
    finally:
        service.close()
```

### 4. Retry on Failure

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10)
)
async def get_results_with_retry():
    service = AndroidService()
    try:
        return await service.get_android_test_results_async()
    finally:
        service.close()
```

## Testing

### Mock SSH Connection

```python
from unittest.mock import AsyncMock, MagicMock
import pytest

@pytest.mark.asyncio
async def test_get_results():
    service = AndroidService()
    
    # Mock SSH connection
    mock_conn = AsyncMock()
    mock_result = MagicMock()
    mock_result.exit_status = 0
    mock_result.stdout = '{"total": 10, "mismatch": 2, "crash": 0, "ts": "1234567890", "errors": ""}'
    mock_conn.run = AsyncMock(return_value=mock_result)
    
    service._conn = mock_conn
    
    results = await service.get_android_test_results_async(["TestSuite"])
    
    assert len(results) == 1
    assert results[0].total_cnt == 10
    assert results[0].mismatch_cnt == 2
```

## CLI Usage

### Command-Line Script

```python
#!/usr/bin/env python3
import asyncio
import argparse
from qm_app.services.test_result_service.android_service import AndroidService

async def main():
    parser = argparse.ArgumentParser(description='Get Android test results')
    parser.add_argument('--host', default='10.197.34.228')
    parser.add_argument('--username', default='func')
    parser.add_argument('--password', default='1qaz')
    parser.add_argument('--suites', nargs='+', help='Suite names')
    
    args = parser.parse_args()
    
    service = AndroidService(
        host=args.host,
        username=args.username,
        password=args.password
    )
    
    try:
        results = await service.get_android_test_results_async(args.suites)
        
        for result in results:
            print(f"\nSuite: {result.suite}")
            print(f"  Total: {result.total_cnt}")
            print(f"  Mismatches: {result.mismatch_cnt}")
            print(f"  Crashes: {result.crash_cnt}")
    
    finally:
        service.close()

if __name__ == "__main__":
    asyncio.run(main())
```

Usage:
```bash
python get_results.py --suites Library_Dossier_Transaction Library_Phone_AcceptanceTest
```
