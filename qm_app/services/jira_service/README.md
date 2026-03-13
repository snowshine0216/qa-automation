# JIRA Service

A comprehensive Django service for seamless integration with JIRA, providing issue management, customer defect tracking, and test readiness assessment.

## Overview

The JIRA Service provides a complete integration layer between QAnalyst and Atlassian JIRA, handling:

- **Issue Management**: Create, read, update, and search JIRA issues
- **Customer Defect Tracking**: Manage customer-reported defects with ownership and status tracking
- **Test Readiness Assessment**: Evaluate and track test readiness for issues
- **Advanced Search**: JQL-based search with caching
- **Batch Operations**: Efficient bulk processing of multiple issues
- **Field Mapping**: Flexible custom field configuration via YAML

## Quick Start

### Installation

The service is included in the QAnalyst package. Ensure JIRA credentials are configured:

```bash
# In your .env file
JIRA_SERVER=https://your-jira-instance.com
JIRA_EMAIL=your-email@company.com
JIRA_API_TOKEN=your-api-token-or-password
```

### Basic Usage

```python
from qm_app.services.jira_service import JiraService

# Initialize the service
jira_service = JiraService()

# Fetch a single issue
issue = await jira_service.get_issue('PROJ-123')
print(issue.fields.summary)

# Update issue status
await jira_service.update_issue_status('PROJ-123', 'In Progress')

# Add a comment
await jira_service.add_comment('PROJ-123', 'Working on this issue')
```

## Core Components

### 1. JiraService (Main Facade)
**File**: `jira_service.py`

The primary entry point providing high-level operations:

```python
# Fetch issue data
issue_data = await jira_service.get_issue_data('PROJ-123')

# Search issues
issues = await jira_service.search_issues('project = PROJ AND status = Open')

# Batch update
await jira_service.batch_update_issues(
    issue_keys=['PROJ-1', 'PROJ-2', 'PROJ-3'],
    status='In Progress'
)
```

### 2. JiraContentService
**File**: `jira_content_service.py`

Handles issue content fetching with intelligent caching:

```python
# Get issue with caching
content = await jira_service.content_service.get_issue_content('PROJ-123')

# Get issue comments
comments = await jira_service.content_service.get_issue_comments('PROJ-123')
```

### 3. JiraUpdateService
**File**: `jira_update_service.py`

Manages issue updates with support for custom fields:

```python
# Update multiple fields
await jira_service.update_issue(
    issue_key='PROJ-123',
    fields={
        'status': 'Done',
        'assignee': 'username',
        'customfield_10000': 'value'
    }
)
```

### 4. JiraSearchService
**File**: `jira_search_service.py`

Advanced search capabilities with JQL:

```python
# Complex search with pagination
issues = await jira_service.search_service.search(
    jql='project = PROJ AND status IN (Open, In Progress)',
    max_results=50,
    start_at=0
)
```

### 5. Customer Defect Service
**Directory**: `customer_defect_service/`

Specialized service for customer defect tracking:

```python
from qm_app.services.jira_service.customer_defect_service import (
    CustomerDefectProcessingService
)

defect_service = CustomerDefectProcessingService()

# Process customer defect
defect = await defect_service.process_defect(
    issue_key='DEFECT-456',
    customer_name='ACME Corp',
    severity='High'
)

# Get defect report
report = await defect_service.generate_report()
```

### 6. Ready-for-Test Service
**Directory**: `ready_for_test_service/`

Assesses test readiness for issues:

```python
from qm_app.services.jira_service.ready_for_test_service import (
    ReadyForTestService
)

rft_service = ReadyForTestService()

# Check readiness
is_ready = await rft_service.is_ready_for_test('PROJ-123')

# Get readiness details
details = await rft_service.get_readiness_details('PROJ-123')
```

## Configuration

### Custom Field Mapping

Configure custom JIRA fields in `config/jira_custom_field.yaml`:

```yaml
field_mappings:
  severity:
    name: "Severity"
    type: "select"
  impact:
    name: "Business Impact"
    type: "select"
  affected_customers:
    name: "Affected Customers"
    type: "multiselect"
```

### Auto-Approval Rules

Configure auto-approval in `config/auto_approve.yaml`:

```yaml
auto_approve_rules:
  - condition: "status = 'Ready for Testing'"
    action: "approve"
    notification: "slack"
```

## Running Tests

### Run All JIRA Service Tests

```bash
# Run all tests
pytest qm_app/services/jira_service/tests/ -v

# Run specific test file
pytest qm_app/services/jira_service/tests/test_jira_content_service.py -v

# Run with coverage
pytest qm_app/services/jira_service/tests/ --cov=qm_app.services.jira_service
```

### Run Customer Defect Service Tests

```bash
# Customer defect tests
pytest qm_app/services/jira_service/customer_defect_service/test_customer_defect_service.py -v

# Test defect processing
pytest qm_app/services/jira_service/customer_defect_service/ -v -k "processing"
```

### Run Ready-for-Test Service Tests

```bash
# Ready-for-test tests
pytest qm_app/services/jira_service/ready_for_test_service/tests/test_ready_for_test_service.py -v
```

### Run Jira Activity Summary Tests

```bash
# All Jira Activity Summary tests
pytest qm_app/services/jira_service/tests/test_jira_activity_summary_models.py \
       qm_app/services/jira_service/tests/test_timezone_utils.py \
       qm_app/services/jira_service/tests/test_issue_accessor.py \
       qm_app/services/jira_service/tests/test_jira_fetch_service.py -v

# Real-world integration tests for Fetch Service (skipped by default)
pytest qm_app/services/jira_service/tests/test_jira_fetch_service_real_world.py -v

# Real-world integration tests for Summary Service and Celery (skipped by default)
ENABLE_REAL_JIRA_TESTS=1 pytest qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py -v -s

# Or run directly for IDE debugging
python qm_app/services/jira_service/tests/test_jira_activity_summary_service_real_world.py
```

### Run ADF Parser Tests (NEW)

```bash
# All ADF Parser tests
pytest qm_app/services/jira_service/utils/tests/test_adf_parser.py -v

# Run specific test class
pytest qm_app/services/jira_service/utils/tests/test_adf_parser.py::TestSafeGetField -v
pytest qm_app/services/jira_service/utils/tests/test_adf_parser.py::TestExtractTextFromAdf -v
pytest qm_app/services/jira_service/utils/tests/test_adf_parser.py::TestParseAdfDescription -v
```

### Test Coverage

Run tests with coverage reporting:

```bash
pytest qm_app/services/jira_service/ --cov=qm_app.services.jira_service --cov-report=html
```

## Advanced Usage

### Batch Operations

Process multiple issues efficiently:

```python
# Batch fetch
issues = await jira_service.batch_get_issues(['PROJ-1', 'PROJ-2', 'PROJ-3'])

# Batch update with error handling
results = await jira_service.batch_update_issues(
    issue_keys=['PROJ-1', 'PROJ-2'],
    fields={'status': 'In Progress'},
    continue_on_error=True
)

for result in results:
    if result['success']:
        print(f"Updated {result['key']}")
    else:
        print(f"Failed {result['key']}: {result['error']}")
```

### Handling Custom Fields

Work with JIRA custom fields:

```python
# Update custom field
await jira_service.update_issue(
    issue_key='PROJ-123',
    fields={
        'customfield_10000': 'value',
        'customfield_10001': ['multi', 'select', 'values']
    }
)

# Get custom field value
issue = await jira_service.get_issue('PROJ-123')
custom_value = issue.fields.customfield_10000
```

### Error Handling

```python
from qm_app.services.jira_service.exceptions import (
    JiraConnectionError,
    JiraAuthenticationError,
    JiraIssueNotFound
)

try:
    issue = await jira_service.get_issue('INVALID-999')
except JiraIssueNotFound:
    print("Issue not found")
except JiraConnectionError:
    print("Connection error - retrying...")
except JiraAuthenticationError:
    print("Invalid credentials")
```

## API Reference

### JiraService Methods

| Method | Description |
|--------|-------------|
| `get_issue(key)` | Fetch a single issue |
| `get_issue_data(key)` | Get issue with all metadata |
| `update_issue(key, fields)` | Update issue fields |
| `update_issue_status(key, status)` | Change issue status |
| `add_comment(key, comment)` | Add comment to issue |
| `search_issues(jql)` | Search by JQL query |
| `batch_get_issues(keys)` | Fetch multiple issues |
| `batch_update_issues(keys, fields)` | Update multiple issues |
| `create_issue(fields)` | Create new issue |
| `delete_issue(key)` | Delete issue |

## Troubleshooting

### Connection Issues

```python
# Test connection
try:
    await jira_service.test_connection()
    print("Connection successful")
except Exception as e:
    print(f"Connection failed: {e}")
```

### Authentication Errors

Verify your credentials:

```bash
# Check JIRA_SERVER, JIRA_EMAIL, and JIRA_API_TOKEN in .env
echo $JIRA_SERVER
echo $JIRA_EMAIL
```

### Rate Limiting

The service automatically implements rate limiting. Adjust batch sizes:

```python
# Slower batch processing with smaller batches
issues = await jira_service.batch_get_issues(
    ['PROJ-1', 'PROJ-2', 'PROJ-3'],
    batch_size=10  # Smaller batch to avoid rate limiting
)
```

## Performance Tips

1. **Use Caching**: Content is automatically cached. Configure TTL in settings.
2. **Batch Operations**: Always use batch methods for multiple issues.
3. **Selective Fields**: Only fetch fields you need using JQL filters.
4. **Connection Reuse**: Service maintains a single connection pool.

## Integration Examples

### With ABA Service

```python
from qm_app.services.aba_v2 import ABAService
from qm_app.services.jira_service import JiraService

aba_service = ABAService()
jira_service = JiraService()

# Update JIRA based on ABA results
aba_results = await aba_service.analyze_build('BUILD-123')
for issue_key, status in aba_results.items():
    await jira_service.update_issue_status(issue_key, status)
```

### With GitHub Service

```python
from qm_app.services.github_service import GitHubService
from qm_app.services.jira_service import JiraService

github_service = GitHubService()
jira_service = JiraService()

# Link GitHub PR to JIRA issue
pr_info = await github_service.get_pr_info('org/repo', 123)
await jira_service.add_comment(
    'PROJ-456',
    f"Related PR: {pr_info['html_url']}"
)
```

### 7. Jira Fetch Service
**File**: `jira_fetch_service.py`

Fetches user activity from Jira issues for LLM-powered summarization:

```python
from qm_app.services.jira_service.jira_fetch_service import JiraFetchService

service = JiraFetchService()

# Fetch user activity within a time range
user_activity = await service.fetch_user_activity_async(
    user_email="user@example.com",
    start_time=datetime(2024, 1, 1),
    end_time=datetime(2024, 1, 7),
    timezone="Asia/Shanghai"
)

# Access categorized issues
print(f"Non-customer issues: {user_activity.non_customer_count}")
print(f"Customer issues: {user_activity.customer_count}")
```

**Features:**
- Time-range filtering with IANA timezone support
- Automatic issue categorization (customer vs non-customer)
- Comment filtering by author and time range
- Configuration-driven via `config/jira_service.yaml`

### 8. Jira Activity Summary Service (NEW)
**File**: `jira_activity_summary_service.py`

Orchestrates user activity fetching and summarization with Celery integration:

```python
from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService,
    get_jira_activity_summary_service
)
from qm_app.services.jira_service.models import (
    JiraActivitySummaryRequest,
    ProgressUpdate
)

# Get singleton service
service = get_jira_activity_summary_service()

# Create request
request = JiraActivitySummaryRequest(
    user_list=["user@example.com"],
    timezone="Asia/Shanghai"
)

# Progress callback for Celery integration
def progress_callback(update: ProgressUpdate):
    print(f"{update.stage.value}: {update.progress_percent:.1f}%")

# Generate summaries with progress tracking
response = await service.summarize_activity_async(request, on_progress=progress_callback)

print(f"Total users: {response.total_users}")
print(f"Success: {response.success}")
```

**Features:**
- Async-first architecture with sync wrapper
- Progress callback support for Celery task integration
- Aggregated response with per-user summaries
- Cost metrics tracking (for future LLM integration)

### 9. Celery Tasks for Jira Activity (NEW)
**File**: `qm_app/tasks/jira_activity_tasks.py`

Background tasks for Jira activity summarization:

```python
from qm_app.tasks.jira_activity_tasks import summarize_jira_activity_task
from celery.result import AsyncResult

# Start background task
result = summarize_jira_activity_task.delay({
    'user_list': ['user@example.com'],
    'timezone': 'Asia/Shanghai'
})

# Check progress
task_info = AsyncResult(result.id)
print(f"State: {task_info.state}")  # FETCHING, SUMMARIZING, SUCCESS, etc.
print(f"Progress: {task_info.info.get('progress_percent', 0)}%")
```

**Task States:**
- `STARTED`: Task initialized
- `FETCHING`: Fetching user activity from Jira
- `SUMMARIZING`: Generating summaries
- `SUCCESS`: Completed successfully
- `FAILURE`: Failed with error

### 10. Jira Test Set Copy with Celery Integration (NEW)
**Files**: 
- `qm_app/tasks/jira_copy_tasks.py` - Celery task for async test set copying
- `jira_operation_service.py` - Enhanced with ADF description support
- `jira_service.py` - Optimized ADF description extraction

Asynchronous test set copying with Atlassian Document Format (ADF) description preservation:

```python
from qm_app.tasks.jira_copy_tasks import copy_test_sets_task
from celery.result import AsyncResult

# Dispatch async copy task
result = copy_test_sets_task.delay({
    'job_id': 'uuid-string',
    'target_version': {'id': 123, 'name': '26.01'},
    'sprint_mapping': {'Sprint 1': 456},
    'criteria': {'project': 'BL'}
})

# Monitor progress
task_info = AsyncResult(result.id)
print(f"State: {task_info.state}")  # SEARCHING, COPYING, SUCCESS, etc.
print(f"Progress: {task_info.info.get('progress_percent', 0)}%")

# Get results
result_dict = task_info.get(timeout=300)
print(f"Copied: {result_dict['successful_copies']}/{result_dict['total_processed']}")
```

**Key Features:**
- **Performance Optimized**: 50% reduction in API calls via single-call ADF extraction
- **Rich Text Preservation**: Copies test set descriptions with full formatting
- **Progress Tracking**: Real-time updates via Celery states
- **Batch Processing**: Efficient parallel copying with configurable concurrency
- **Job Tracking**: Database-backed progress and status monitoring

**Task States:**
- `STARTED`: Task initialization complete
- `SEARCHING`: Searching for test sets matching criteria
- `COPYING`: Copying test sets in batches
- `SUCCESS`: Copy completed successfully
- `FAILURE`: Copy failed with error

**Manual Testing:**
```bash
# Run debug playground for real-world verification
python qm_app/services/jira_service/debug_playground.py
```

For detailed documentation, see:
- `JIRA_COPY_TS_CELERY_README.md` - Complete usage guide
- `JIRA_COPY_TS_IMPLEMENTATION_SUMMARY.md` - Implementation details
- `docs/JIRA_COPY_TS_CELERY_TDD_PLAN.md` - TDD design document

## Documentation

For detailed design documentation, see:
- `docs/JIRA_CONTENT_SERVICE_DESIGN.md` - Content service architecture
- `docs/JIRA_UPDATE_SERVICE_ENHANCE_LATEST_STATUS_DESIGN.md` - Update service design
- `docs/jira_activity_summary/JIRA_ACTIVITY_SUMMARY_README.md` - **Jira Activity Summary User Guide (NEW)**
- `docs/jira_activity_summary/JIRA_FETCH_SERVICE_README.md` - Jira Fetch Service User Guide
- `docs/jira_activity_summary/01_JIRA_Fetch_Service_DESIGN.md` - Fetch service design
- `docs/jira_activity_summary/02_JIRA_Fetch_Integration_DESIGN.md` - **Integration design (NEW)**
- `docs/jira_activity_summary/03_LLM_SUMMARY_ANALYSIS_DESIGN.md` - LLM integration design
- `docs/UNIVERSAL_ADF_EXTRACTION_ENHANCEMENT_PLAN.md` - ADF Parser Design
- `customer_defect_service/README.md` - Customer defect tracking
- `ready_for_test_service/docs/READY_FOR_TEST_SERVICE_DESIGN.md` - Test readiness

### 8. ADF Parser Utilities (NEW)
**File**: `utils/adf_parser.py`

Universal utilities for parsing Atlassian Document Format (ADF) content:

```python
from qm_app.services.jira_service.utils.adf_parser import (
    parse_adf_description,
    extract_text_flat,
    safe_get_field,
    property_holder_to_dict,
    ADFParser,
)

# Parse ADF description to structured object
description = parse_adf_description(issue.fields.description)
print(f"Type: {description.type}, Version: {description.version}")

# Get plain text from ADF
text = extract_text_flat(adf_data)

# Safely access fields from PropertyHolder objects
value = safe_get_field(obj, 'field_name', default='')

# Convert PropertyHolder to dict for serialization
adf_dict = property_holder_to_dict(property_holder_obj)

# Class-based parser (alternative API)
parser = ADFParser()
result = parser.parse_description(description_field)
```

**Features:**
- Single source of truth for all ADF parsing operations
- Handles nested/recursive ADF structures
- Works with both dict and PropertyHolder objects
- Type-safe with proper dataclass integration
- Comprehensive test coverage

## Contributing

When contributing to the JIRA Service:

1. Follow existing code patterns and naming conventions
2. Add unit tests for new methods
3. Update this README with new features
4. Ensure all tests pass: `pytest qm_app/services/jira_service/`

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review test files for usage examples
3. Check the design documentation in `docs/` directory
4. Open an issue in the project repository
