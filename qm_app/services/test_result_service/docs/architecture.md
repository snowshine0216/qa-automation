# Test Result Service Architecture

## Design Philosophy

The Test Result Service follows the **Template Method Pattern** and **Strategy Pattern** to provide a unified interface for retrieving test results from different mobile platforms while allowing platform-specific customizations.

## Core Design Patterns

### 1. Template Method Pattern

The abstract base class `TestResultService` defines the workflow template, while subclasses implement platform-specific details:

```python
class TestResultService(ABC):
    # Template method - defines the workflow
    async def get_test_results_async(self, suite_names):
        await self._ensure_connection_async()
        results = []
        for suite in suite_names:
            results.append(await self._fetch_suite_data_async(suite))
        return results
    
    # Abstract methods - implemented by subclasses
    @abstractmethod
    def _get_suite_names(self, json_key):
        pass
    
    @abstractmethod
    def _get_remote_script(self, result_path):
        pass
```

### 2. Lazy Initialization Pattern

SSH connections are created lazily to avoid event loop issues:

```python
def __init__(self, host, username, password):
    self._conn = None  # Not created yet
    # Connection created in first async call

async def _ensure_connection_async(self):
    if self._conn is not None:
        return
    self._conn = await asyncssh.connect(...)
```

**Why?** Prevents cross-event-loop issues when the service is instantiated in sync code but used in async context.

## Architecture Layers

```mermaid
graph TD
    A[Client Code] --> B[TestResultService API]
    B --> C[SSH Connection Layer]
    C --> D[Remote Script Execution]
    D --> E[Result Parsing]
    E --> F[Data Models]
    
    B --> G[AndroidService]
    B --> H[iOSService]
    
    G --> I[Android Scripts]
    H --> J[iOS Scripts]
```

## Component Interaction

### 1. Connection Management

```
Client
  ├─> get_test_results_async()
  │     ├─> _ensure_connection_async()  # Lazy SSH connect
  │     ├─> _fetch_suite_data_async()   # For each suite
  │     │     ├─> _get_result_paths()   # Platform-specific
  │     │     ├─> _get_remote_script()  # Platform-specific
  │     │     └─> conn.run(script)      # Execute remotely
  │     └─> Parse JSON results
  └─> close()                            # Cleanup
```

### 2. Data Flow

```
1. Client Request
   ↓
2. SSH Connection (lazy)
   ↓
3. Remote Script Generation (platform-specific)
   ↓
4. Script Execution on Remote Host
   ↓
5. JSON Result Parsing
   ↓
6. SuiteResult Model Creation
   ↓
7. Return to Client
```

## Platform-Specific Implementations

### Android Implementation

**Path Structure:**
```
/home/func/hub/auto/library/suites/
  └── {suite_name}/
      └── outputs/
          └── NewOutput/
              └── xml/
                  └── result.xml
```

**Remote Script:**
- Bash script with Python JSON formatting
- Parses XML using `grep` and `awk`
- Returns: `{total, mismatch, crash, ts, errors}`

### iOS Implementation

Similar structure but with iOS-specific paths and parsing logic.

## Async/Sync Bridge

Uses `asgiref.sync.async_to_sync` to provide synchronous wrappers:

```python
def get_test_results(self, suite_names):
    """Sync wrapper for legacy code"""
    return async_to_sync(self.get_test_results_async)(suite_names)
```

## Error Handling Strategy

### 1. Connection Errors
- Logged with context
- Raised to caller for handling

### 2. Script Execution Errors
- Returns empty `SuiteResult` with zero counts
- Logs stderr for debugging

### 3. JSON Parsing Errors
- Falls back to default values
- Logs warning with raw output

## Retry Strategy

Uses `tenacity` for automatic retry:

```python
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=15))
async def _fetch_suite_data_async(self, suite):
    # Retries up to 3 times with exponential backoff
    # Wait: 4s, 8s, 15s (capped)
```

## Resource Management

### Connection Lifecycle

```python
# Creation (lazy)
async def _ensure_connection_async(self):
    if self._conn is None:
        self._conn = await asyncssh.connect(...)

# Cleanup
def close(self):
    if self._conn is not None:
        self._conn.close()
        async_to_sync(self._conn.wait_closed)()

# Auto-cleanup
def __del__(self):
    self.close()
```

## Performance Considerations

### 1. Connection Reuse
- Single SSH connection per service instance
- Reused across multiple suite fetches

### 2. Concurrent Execution (Commented Out)
```python
# Future optimization: Process suites concurrently
# tasks = [self._fetch_suite_data_async(suite) for suite in suite_names]
# results = await asyncio.gather(*tasks)
```

Currently sequential to avoid overwhelming remote host.

### 3. Lazy Connection
- Avoids unnecessary connections
- Prevents event loop conflicts

## Security Considerations

### 1. SSH Authentication
- Password-based (consider key-based for production)
- `known_hosts=None` (internal network only)

### 2. Credential Management
- Credentials passed at initialization
- Not stored in configuration files

## Extensibility

### Adding New Platforms

1. Create subclass of `TestResultService`
2. Implement abstract methods:
   - `_get_suite_names()`
   - `_get_result_paths()`
   - `_get_remote_script()`
   - `_get_image_replace_paths()`
   - `_get_image_replace_script()`

3. Example:
```python
class WebService(TestResultService):
    def __init__(self, host, username, password):
        super().__init__(
            host=host,
            username=username,
            password=password,
            suites_base_dir="/var/www/test_suites",
            platform="web"
        )
    
    def _get_suite_names(self, json_key=None):
        return ["web_suite_1", "web_suite_2"]
    
    # Implement other abstract methods...
```

## Configuration Management

### Suite Configuration (`suites.json`)

```json
{
  "snow_suites_android": [
    "Library_Dossier_Transaction",
    "Library_Phone_AcceptanceTest"
  ],
  "snow_suites_ios": [
    "iOS_Suite_1",
    "iOS_Suite_2"
  ]
}
```

Loaded at module import time for performance.
