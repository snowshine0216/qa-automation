# Test Result Service Components

## TestResultService (Abstract Base Class)

**Location**: `test_result_service.py`

The foundation class that defines the contract and common functionality for all platform implementations.

### Key Methods

#### Connection Management

```python
async def _ensure_connection_async(self) -> None:
    """
    Establish SSH connection if not already connected.
    
    Features:
    - Lazy initialization
    - 30-second connection timeout
    - Disables host key checking (internal network)
    """
```

#### Test Result Retrieval

```python
async def get_test_results_async(
    self,
    suite_names: List[str] | None = None,
    json_key: str | None = None
) -> List[SuiteResult]:
    """
    Fetch test results for specified suites.
    
    Args:
        suite_names: List of suite names (None = all suites)
        json_key: Key in suites.json for suite list
    
    Returns:
        List of SuiteResult objects
    """
```

#### Image Replacement

```python
async def replace_images(
    self,
    suites: List[str],
    device_name: str = "TabS8"
) -> List[ReplaceImageResult]:
    """
    Replace baseline images for multiple suites.
    
    Copies output images to baseline folder for future comparisons.
    """
```

### Abstract Methods (Must Implement)

```python
@abstractmethod
def _get_suite_names(self, json_key: str | None = None) -> List[str]:
    """Get platform-specific suite names from configuration."""

@abstractmethod
def _get_result_paths(self, suite: str) -> Dict[str, PurePosixPath]:
    """Get platform-specific file paths for test results."""

@abstractmethod
def _get_remote_script(self, result_path: PurePosixPath) -> str:
    """Generate platform-specific remote script for data collection."""

@abstractmethod
def _get_image_replace_paths(self, suite: str, device_name: str) -> Dict[str, PurePosixPath]:
    """Get platform-specific paths for image replacement."""

@abstractmethod
def _get_image_replace_script(self, src_path: PurePosixPath, dest_path: PurePosixPath) -> str:
    """Generate platform-specific script for image replacement."""
```

## AndroidService

**Location**: `android_service.py`

Android platform implementation with specific path structures and XML parsing.

### Implementation Details

#### Suite Names

```python
def _get_suite_names(self, json_key: str | None = None) -> List[str]:
    if json_key is None:
        json_key = "snow_suites_android"
    return suites.get(json_key, [])
```

Loads from `suites.json`:
```json
{
  "snow_suites_android": [
    "Library_Dossier_Transaction",
    "Library_Phone_AcceptanceTest"
  ]
}
```

#### Result Paths

```python
def _get_result_paths(self, suite: str) -> Dict[str, PurePosixPath]:
    base_path = self._suites_base_dir / suite / "outputs" / "NewOutput"
    xml_path = base_path / "xml"
    result_path = xml_path / "result.xml"
    
    return {
        "base_path": base_path,
        "xml_path": xml_path,
        "result_path": result_path,
    }
```

**Path Structure:**
```
/home/func/hub/auto/library/suites/
  └── {suite_name}/
      ├── outputs/
      │   └── NewOutput/
      │       ├── xml/
      │       │   └── result.xml  ← Test results
      │       └── output/         ← Screenshots
      └── baselines/
          └── {device_name}/      ← Baseline images
```

#### Remote Script

Generates a bash script that:
1. Checks if `result.xml` exists
2. Parses XML using `grep` and `wc -l`
3. Extracts test counts and error messages
4. Formats output as JSON using Python

```bash
total=$(grep -o '<testcase ' "$xml_file" | wc -l)
mismatch=$(grep -o 'Image Comparison Failed\|BaselineNotFound' "$xml_file" | wc -l)
crash=$(grep -o '<error>' "$xml_file" | wc -l)
ts=$(stat -c %w "$xml_file")
errors=$(grep -i '<error>' "$xml_file" | awk -F'<error>|</error>' '{print $2}' | sort -u | tr '\n' '|')
```

Then formats with Python:
```python
print(json.dumps({
    'total': safe_int(os.environ.get('total', 0)),
    'mismatch': safe_int(os.environ.get('mismatch', 0)),
    'crash': safe_int(os.environ.get('crash', 0)),
    'ts': os.environ.get('ts'),
    'errors': os.environ.get('errors', '')
}))
```

#### Image Replacement Script

```bash
SRC='/path/to/outputs/NewOutput/output'
DEST='/path/to/baselines/TabS8'

if [ ! -d "$SRC" ]; then
  echo "source_missing"
  exit 2
fi

mkdir -p "$DEST"
cp -rf "$SRC"/. "$DEST"/
```

### Android-Specific API

```python
async def get_android_test_results_async(
    self,
    suite_names: List[str] | None = None
) -> List[SuiteResult]:
    """Convenience method that uses 'snow_suites_android' key."""
    return await self.get_test_results_async(suite_names, "snow_suites_android")
```

## iOSService

**Location**: `ios_service.py`

Similar structure to AndroidService but with iOS-specific paths and parsing logic.

### Key Differences from Android

1. **Different path structure** for iOS test outputs
2. **Different XML/result format** parsing
3. **iOS-specific device names** for baselines

## Data Models

**Location**: `models.py`

### SuiteResult

```python
@dataclass
class SuiteResult:
    suite: str                          # Suite name
    total_cnt: int                      # Total test count
    mismatch_cnt: int                   # Image mismatch count
    crash_cnt: int                      # Crash count
    test_timestamp: datetime | None     # Test execution time
    errors: List[str]                   # Error messages
    platform: str                       # 'android' or 'ios'
```

### ReplaceImageResult

```python
@dataclass
class ReplaceImageResult:
    suite: str                    # Suite name
    result: int                   # 0 = success, 1 = error, 2 = source missing
    error_message: str | None     # Error details if failed
```

## Database Utilities

**Location**: `db_utils.py`

Provides functions to store test results in Django models.

### Key Functions

```python
def store_suite_results(results: List[SuiteResult]) -> int:
    """
    Store suite results in database.
    
    Returns:
        Number of records created/updated
    """

def get_latest_results(platform: str, limit: int = 10) -> List[SuiteResult]:
    """
    Retrieve latest test results from database.
    
    Args:
        platform: 'android' or 'ios'
        limit: Maximum number of results
    """
```

## Timestamp Parsing

The service handles multiple timestamp formats:

### Format 1: Epoch Seconds
```python
"1722215937" → datetime.fromtimestamp(1722215937)
```

### Format 2: ISO Format
```python
"2025-07-29T03:06:17" → datetime.fromisoformat(...)
```

### Format 3: Nanoseconds with Timezone
```python
"2025-07-29 03:06:17.903975922 +0800"
# Truncates to microseconds (first 6 digits)
→ datetime.strptime("2025-07-29 03:06:17.903975 +0800", "%Y-%m-%d %H:%M:%S.%f %z")
```

**Implementation:**
```python
def _parse_ts(value: str | int | None) -> datetime | None:
    if value in (None, "null", "None", ""):
        return None
    
    str_val = str(value).strip()
    
    # Try epoch seconds
    if str_val.isdigit():
        return datetime.fromtimestamp(int(str_val))
    
    # Try ISO format
    try:
        return datetime.fromisoformat(str_val)
    except ValueError:
        pass
    
    # Handle nanoseconds + timezone
    date_part, tz_part = str_val.rsplit(" ", 1)
    if "." in date_part:
        base, frac = date_part.split(".", 1)
        micro = frac[:6]  # Take first 6 digits
        date_part_clean = f"{base}.{micro}"
        fmt = "%Y-%m-%d %H:%M:%S.%f %z"
    else:
        date_part_clean = date_part
        fmt = "%Y-%m-%d %H:%M:%S %z"
    
    return datetime.strptime(f"{date_part_clean} {tz_part}", fmt)
```

## Error Handling

### Connection Errors
```python
try:
    self._conn = await asyncssh.connect(...)
except (OSError, asyncssh.Error) as exc:
    LOGGER.error("SSH connection failed: %s", exc)
    raise
```

### Script Execution Errors
```python
if result.exit_status != 0:
    LOGGER.error("Failed to fetch suite data: %s", result.stderr)
    return SuiteResult(
        suite=suite,
        total_cnt=0,
        mismatch_cnt=0,
        crash_cnt=0,
        test_timestamp=None,
        errors=[],
        platform=self._platform
    )
```

### JSON Parsing Errors
```python
try:
    data = json.loads(stdout.strip())
except json.JSONDecodeError:
    LOGGER.error("Failed to parse SSH output: %s", stdout)
    data = {"total": 0, "mismatch": 0, "crash": 0, "ts": None}
```

## Design Principles Applied

### 1. Template Method Pattern
Base class defines workflow, subclasses implement specifics.

### 2. Dependency Inversion
Depends on abstractions (abstract methods), not concrete implementations.

### 3. Single Responsibility
- `TestResultService`: Connection and workflow
- `AndroidService`/`iOSService`: Platform specifics
- `models.py`: Data structures
- `db_utils.py`: Persistence

### 4. Open/Closed Principle
Open for extension (new platforms), closed for modification (base class stable).
