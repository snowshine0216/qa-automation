# Jira Copy Test Set - Celery Integration & ADF Description Copy TDD Plan

## 1. Requirement Analysis

### 1.1 Functional Requirements

1. **Celery Task Integration**
   - Convert the synchronous `copy_test_sets_with_job_tracking` workflow to use Celery tasks
   - Enable asynchronous, distributed processing of test set copy operations
   - Maintain existing job tracking and progress reporting functionality

2. **ADF Description Copying**
   - Copy test set descriptions in Atlassian Document Format (ADF) to preserve formatting
   - Follow the design patterns established in `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`
   - Preserve rich text formatting (bold, italic, colors, links, lists, etc.)

3. **Backward Compatibility**
   - Maintain existing API interfaces for non-Celery usage
   - Preserve current job tracking and status update mechanisms

### 1.2 Non-Functional Requirements

1. **Performance**
   - Batch processing with configurable concurrency
   - Efficient queue management for large copy operations
   - Minimize API calls through caching

2. **Scalability**
   - Support horizontal scaling via Celery workers
   - Handle large batches (100+ test sets) efficiently

3. **Resilience**
   - Retry mechanisms for transient failures
   - Circuit breaker pattern for API protection
   - Graceful degradation on partial failures

4. **Observability**
   - Comprehensive logging at each stage
   - Progress tracking via Celery task states
   - Detailed error reporting

### 1.3 Critical Performance Optimization: Single API Call for ADF Description

**⚠️ IMPORTANT - N+1 Query Problem Identified and Resolved**

**Problem**: The initial design attempted to fetch test set fields with ADF descriptions using TWO separate API calls per test set:

1. **First call**: `get_jira_test_set_fields_async_cached()` - to fetch base fields
2. **Second call**: `get_issue_data_by_key()` - to fetch the same issue again just for the ADF description

**Why This Was Wrong**:
- **Redundant API calls**: Both calls fetch the same Jira issue, making the second call completely unnecessary
- **N+1 Query Problem**: For N test sets, we make 2N API calls instead of N
- **Performance degradation**: Processing 100 test sets = 200 API calls (100 base + 100 descriptions)
- **Higher latency**: Sequential API calls increase total processing time
- **API rate limit risk**: Unnecessary calls increase risk of hitting Jira API rate limits

**Solution**: Enhance the existing `_raw_issue_to_jira_test_set_fields()` method in `jira_service.py` to extract and include ADF description:

```python
# ✅ CORRECT: Existing method enhanced to extract ADF description
def _raw_issue_to_jira_test_set_fields(self, raw_issue: Issue) -> JiraTestSetFields:
    """Convert raw Jira issue to JiraTestSetFields model with ADF description"""
    # Extract all base fields as before
    jira_test_set_fields = JiraTestSetFields(
        assignee=...,
        summary=...,
        # ... other fields
    )
    
    # NEW: Extract ADF description from the SAME raw_issue
    description_field = self._safe_get_field(raw_issue.fields, 'description')
    if description_field:
        jira_test_set_fields.description_adf = self._property_holder_to_dict(description_field)
        jira_test_set_fields.description_text = self._extract_text_from_struct(description_field)
    
    return jira_test_set_fields
```

**Why This Is Better**:
- **No new methods needed**: We enhance existing code rather than adding new APIs
- **Single API call**: `get_jira_test_set_fields_async_cached()` already makes ONE call and internally uses `_raw_issue_to_jira_test_set_fields()`
- **Automatic propagation**: All callers of `get_jira_test_set_fields_async_cached()` automatically get ADF description support

**Performance Impact**:
- **Before optimization**: 100 test sets = 200 API calls
- **After optimization**: 100 test sets = 100 API calls  
- **Result**: **50% reduction in API calls**, lower latency, better scalability

**Implementation Note**: See Section 3.2 for the detailed implementation of enhanced `_raw_issue_to_jira_test_set_fields()`.

---

## 2. Architecture Overview

### 2.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    API Layer (Views)                         │
│  - Trigger copy operation                                    │
│  - Return task_id for polling                                │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              Celery Task Layer                               │
│  - copy_test_sets_task (main orchestrator)                   │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│           Service Layer (JiraCopyTestSet)                    │
│  - Search test sets                                          │
│  - Coordinate batch operations                               │
│  - Job tracking integration                                  │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│        Operation Layer (JiraOperationService)                │
│  - Copy individual test sets                                 │
│  - ADF description extraction & copying                      │
│  - Retry & circuit breaker logic                             │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              Jira API (via JiraService)                      │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow

```
1. User Request → API View
2. API View → create_job_record() → Database
3. API View → copy_test_sets_task.delay() → Celery Queue
4. Celery Worker → Execute Task
5. Task → JiraCopyTestSet.copy_test_sets_with_job_tracking()
6. Service → Search Test Sets → JiraSearchService
7. Service → For each test set → copy_data_async_with_job_tracking()
8. Service → Update Job Status → Database
9. Task → Aggregate Results → Final Status Update
```

---

## 3. Detailed Design

### 3.1 Celery Task Registration

**File**: `qm_app/tasks/jira_copy_tasks.py` (NEW)

Following the established patterns from `qm_app/tasks/jira_activity_tasks.py`:

#### Main Copy Task

```python
"""
Celery Tasks for Jira Test Set Copy

Background tasks for copying Jira test sets with progress tracking.
Integrates JiraCopyTestSet service with Celery task state management.

Task States:
    - STARTED: Task has started, parameters resolved
    - SEARCHING: Searching for test sets matching criteria
    - COPYING: Copying test sets in batches
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed with error

Usage:
    # Start task
    result = copy_test_sets_task.delay({
        'job_id': 'uuid-string',
        'target_version': {'id': 123, 'name': '26.01'},
        'sprint_mapping': {'Sprint 1': 456},
        'criteria': {'project': 'BL'}
    })

    # Check progress
    from celery.result import AsyncResult
    task_info = AsyncResult(result.id)
    print(task_info.state)  # 'COPYING'
    print(task_info.info)   # {'progress_percent': 50, 'copied_count': 5, 'total_count': 10}
"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional, List

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='jira.copy_test_sets')
def copy_test_sets_task(
    self,
    request_dict: dict
) -> dict:
    """
    Celery task for copying test sets with progress tracking.

    Uses callback function to update Celery task state with progress.

    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary with request parameters:
            - job_id: UUID of the job to track
            - target_version: Dict with 'id' and 'name' keys
            - sprint_mapping: Dict mapping sprint names to IDs
            - criteria: Optional search criteria dict

    Returns:
        Dictionary with copy results including:
        - total_processed: int
        - successful_copies: int
        - failed_copies: int
        - test_set_keys: List[str]
        - test_set_links: Dict[str, str]

    Task States:
        - STARTED: Task has started, parameters resolved
        - SEARCHING: Searching for test sets matching criteria
        - COPYING: Copying test sets in batches
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error
    """
    from qm_app.services.jira_service.jira_copy_ts import JiraCopyTestSet
    from qm_app.services.jira_service.jira_status_update_service import get_status_update_service

    def update_progress(
        stage: str,
        progress_percent: float,
        message: str,
        **extra_meta
    ) -> None:
        """
        Callback to update Celery task state with progress.

        Only updates state if task has a valid request ID.
        """
        if not self.request.id:
            logger.debug(
                f"Skipping state update (no task_id): {stage} - "
                f"{progress_percent:.1f}% - {message}"
            )
            return

        # Map stage to Celery state
        state_mapping = {
            'started': 'STARTED',
            'searching': 'SEARCHING',
            'copying': 'COPYING',
            'completed': 'PROGRESS',  # Don't use SUCCESS - let return value set it
            'failed': 'FAILURE',
        }

        state = state_mapping.get(stage.lower(), 'PROGRESS')

        meta = {
            'stage': stage,
            'progress_percent': progress_percent,
            'message': message,
            **extra_meta
        }

        self.update_state(state=state, meta=meta)
        logger.debug(
            f"Task {self.request.id}: {stage} - {progress_percent:.1f}% - {message}"
        )

    try:
        # Parse request
        job_id = request_dict.get('job_id')
        target_version = request_dict.get('target_version', {})
        sprint_mapping = request_dict.get('sprint_mapping', {})
        criteria = request_dict.get('criteria')

        if not job_id:
            raise ValueError("job_id is required")

        update_progress('started', 0, f"Starting test set copy for job {job_id}")

        # Initialize service
        copy_service = JiraCopyTestSet()
        status_service = get_status_update_service()

        # Execute copy operation using asyncio
        async def run_copy():
            return await copy_service.copy_test_sets_with_job_tracking(
                job_id=job_id,
                target_version=target_version,
                sprint_mapping=sprint_mapping,
                criteria=criteria
            )

        # Run async operation
        formatted_results, batch_result = asyncio.run(run_copy())

        # Prepare result dict
        result_dict = {
            'job_id': job_id,
            'total_processed': batch_result.total_processed,
            'successful_copies': batch_result.successful_copies,
            'failed_copies': batch_result.failed_copies,
            'test_set_keys': batch_result.test_set_keys,
            'test_set_links': batch_result.test_set_links,
            'formatted_results': formatted_results
        }

        update_progress(
            'completed', 100,
            f"Completed: {batch_result.successful_copies}/{batch_result.total_processed} copied",
            **result_dict
        )

        return result_dict

    except Exception as e:
        logger.error(f"Task failed: {e}", exc_info=True)
        if self.request.id:
            self.update_state(
                state='FAILURE',
                meta={
                    'stage': 'failed',
                    'progress_percent': 0,
                    'message': str(e),
                    'error_type': type(e).__name__
                }
            )
        raise
```



**Celery Configuration** (`quality_management/celery.py`):

```python
# Add to autodiscover_tasks
app.autodiscover_tasks([
    # ... existing tasks ...
    'qm_app.tasks.jira_copy_tasks',
])
```

**Settings Configuration** (`quality_management/settings.py`):

```python
CELERY_TASK_ROUTES = {
    # ... existing routes ...
    # Jira copy tasks - use existing jira queue (same as jira.summarize_activity)
    'jira.copy_test_sets': {'queue': 'default'},
}

```

### 3.2 ADF Description Extraction & Copying

The key insight is that we already have a conversion method `_raw_issue_to_jira_test_set_fields()` in `jira_service.py` that is called by `get_jira_test_set_fields_async_cached()`. We simply need to enhance this existing method to also extract the ADF description from the raw issue.

**Architecture Flow**:
```
get_jira_test_set_fields_async_cached()  [in jira_operation_service.py]
    ↓
get_jira_test_set_fields_async()  [in jira_operation_service.py]
    ↓
get_data()  [in jira_service.py]
    ↓
get_issue_data_by_key()  [gets raw_issue from Jira API]  <- SINGLE API CALL
    ↓
_raw_issue_to_jira_test_set_fields(raw_issue)  [in jira_service.py]  <- ENHANCED HERE
    ↓ 
Returns JiraTestSetFields with base fields + ADF description
```

**File**: `qm_app/services/jira_service/jira_service.py`

#### Enhanced Method: `_raw_issue_to_jira_test_set_fields`

```python
def _raw_issue_to_jira_test_set_fields(self, raw_issue: Issue) -> JiraTestSetFields:
    """
    Convert raw Jira issue to JiraTestSetFields model with proper JiraTestSetFields construction.
    
    ENHANCEMENT: Now also extracts ADF description for preserving formatting in copy operations.
    """
    try:
        # Extract fields from raw issue safely
        fields = raw_issue.fields if hasattr(raw_issue, 'fields') else None

        if not fields:
            logger.warning(f"No fields found in raw issue {raw_issue.key}")
            # Create minimal JiraTestSetFields with default values
            return JiraTestSetFields()
        
        # Safely extract each field with proper error handling and convert to expected format
        jira_test_set_fields = JiraTestSetFields(
            assignee=self._convert_to_dict(self._safe_get_field(fields, 'assignee'), 'accountId', 'active'),
            sprint=self._safe_get_field(self._safe_get_field(fields, 'customfield_10020'), 'name') or "None",  # Sprint name
            customfield_10020=self._safe_get_field(self._safe_get_field(fields, 'customfield_10020'), 'id') or 0,  # Sprint
            customfield_10225=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10225'), 'value'),
            customfield_10039=self._safe_get_field(fields, 'customfield_10039') or 0,  # Story Points
            customfield_10322=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10322'), 'value'),
            customfield_10422=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10422'), 'name'),
            customfield_10423=self._convert_to_dict(self._safe_get_field(fields, 'customfield_10423'), 'value'),
            issueLinks=self._extract_issue_links(self._safe_get_field(fields, 'issuelinks')),
            subtasks=self._convert_list_to_dict(self._safe_get_field(fields, 'subtasks'), 'key'),
            project=self._convert_to_dict(self._safe_get_field(fields, 'project'), 'key'),
            description=self._extract_description(self._safe_get_field(fields, 'description')),  # Return JiraDescription model
            summary=self._safe_get_field(fields, 'summary') or ""
        )
        
        # ===== NEW: Extract ADF description for copy operations =====
        # This preserves the full ADF structure for use in Jira API create/update calls
        description_field = self._safe_get_field(fields, 'description')
        if description_field:
            # Convert PropertyHolder to dict preserving ADF structure
            # This uses the same pattern as _extract_latest_status()
            if hasattr(description_field, '__dict__'):
                # It's a PropertyHolder, convert to dict
                jira_test_set_fields.description_adf = self._property_holder_to_dict(description_field)
            elif isinstance(description_field, dict):
                # Already a dict
                jira_test_set_fields.description_adf = description_field
            else:
                logger.debug(f"Unexpected description_field type: {type(description_field)}")
                jira_test_set_fields.description_adf = None
            
            # Also extract plain text for logging/display
            jira_test_set_fields.description_text = self._extract_text_from_struct(description_field)
        else:
            jira_test_set_fields.description_adf = None
            jira_test_set_fields.description_text = ""
        
        return jira_test_set_fields

    except Exception as e:
        logger.error(f"Error converting raw issue {raw_issue.key} to JiraTestSetFields: {str(e)}")
        # Return minimal JiraData object on error
        return JiraTestSetFields()
```

**Why This Approach Works**:

1. **Single API Call**: `get_issue_data_by_key()` is called once and returns a raw_issue object
2. **Complete Extraction**: `_raw_issue_to_jira_test_set_fields()` extracts ALL needed data from that single raw_issue
3. **No Duplication**: We don't need a separate method or a second API call
4. **Leverages Existing Utilities**: Uses `_property_holder_to_dict()` and `_extract_text_from_struct()` which are already proven to work with ADF (same pattern as Latest Status extraction)

#### Method 2: Prepare Fields with ADF Description

**File**: `qm_app/services/jira_service/jira_operation_service.py`

```python
def _prepare_create_fields_with_adf_description(
    self,
    source_test_set_key: str,
    jira_test_set_fields: JiraTestSetFields,
    target_version: dict,
    sprint_mapping: dict,
    response: JiraCopyResponse
) -> Dict[str, Any]:
    """
    Prepare fields for test set creation including ADF description.

    Extends existing _prepare_create_fields method to:
    1. Include ADF description in returned fields (don't pop it)
    2. Preserve ADF structure for Jira API

    The Jira API accepts description in ADF format directly,
    so we pass the raw_adf structure if available.

    Args:
        source_test_set_key: Source test set key
        jira_test_set_fields: Fetched fields with ADF description
        target_version: Target version dict with 'name' key
        sprint_mapping: Sprint name to ID mapping
        response: Response object for warnings/errors

    Returns:
        Dictionary of fields ready for create_issue API call
    """
    # Start with base field preparation
    prepared_fields = JiraTestSetFields()

    # === Assignee handling ===
    if (jira_test_set_fields.assignee and
        isinstance(jira_test_set_fields.assignee, dict) and
        jira_test_set_fields.assignee.get('active', False)):
        prepared_fields.assignee = {'accountId': jira_test_set_fields.assignee.get('accountId')}
    else:
        prepared_fields.assignee = None
        if response:
            response.add_warning(
                "No active assignee found in source test set, setting to Unassigned",
                "Field Preparation"
            )

    # === Summary handling ===
    if jira_test_set_fields.summary:
        prepared_fields.summary = jira_test_set_fields.summary
    else:
        if response:
            response.add_warning(
                "No summary found in source test set, using default",
                "Field Preparation"
            )
        prepared_fields.summary = f"Copy of {source_test_set_key}"

    # === Required fields ===
    prepared_fields.customfield_10020 = (
        sprint_mapping.get(jira_test_set_fields.sprint) or
        list(sprint_mapping.values())[0]
    )
    prepared_fields.customfield_10225['value'] = jira_test_set_fields.customfield_10225.get('value')
    prepared_fields.customfield_10422['name'] = target_version.get('name')
    prepared_fields.project['key'] = jira_test_set_fields.project.get('key')

    # === Optional fields ===
    if jira_test_set_fields.customfield_10423:
        prepared_fields.customfield_10423 = jira_test_set_fields.customfield_10423
    elif response:
        response.add_warning("Custom field 10423 not found in source test set", "Field Preparation")

    # === Convert to dict ===
    returned_fields = prepared_fields.to_dict()

    # Remove fields that shouldn't be in create request
    fields_to_remove = ['customfield_10039', 'issueLinks', 'subtasks', 'sprint']
    for field in fields_to_remove:
        returned_fields.pop(field, None)

    # === ADF Description handling ===
    # KEY CHANGE: Include description if ADF is available
    if hasattr(jira_test_set_fields, 'description_adf') and jira_test_set_fields.description_adf:
        # Use raw ADF structure for Jira API
        returned_fields['description'] = jira_test_set_fields.description_adf
        logger.debug(f"Including ADF description for {source_test_set_key}")
    elif jira_test_set_fields.description:
        # Fallback to JiraDescription model conversion
        if hasattr(jira_test_set_fields.description, 'to_dict'):
            returned_fields['description'] = jira_test_set_fields.description.to_dict()
        else:
            # Pop description if we can't convert it properly
            returned_fields.pop('description', None)
            if response:
                response.add_warning(
                    "Description format not compatible, skipping",
                    "Field Preparation"
                )
    else:
        # No description - remove from fields
        returned_fields.pop('description', None)
        if response:
            response.add_warning("No description found in source test set", "Field Preparation")

    return returned_fields
```

### 3.3 Model Updates

**File**: `qm_app/services/jira_service/models/jira_data_model.py`

```python
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class JiraTestSetFields:
    """
    Represents Jira Test Set fields for copy operations.

    Extended to include ADF description support:
    - description_adf: Raw ADF structure for preserving formatting
    - description_text: Plain text for display/logging

    The existing `description` field (JiraDescription) is kept for
    backward compatibility with existing code.
    """
    issuetype: dict = field(default_factory=lambda: {'name': 'Test Set'})
    assignee: Optional[dict] = None
    customfield_10039: float = 0.75  # Story Points
    subtasks: List[dict] = field(default_factory=lambda: [])
    sprint: str = "None"  # Sprint name
    customfield_10020: int = 175  # Sprint ID
    customfield_10225: dict = field(default_factory=lambda: {'value': "Functional"})
    customfield_10322: dict = field(default_factory=lambda: {'value': "Unexecuted"})
    customfield_10422: dict = field(default_factory=lambda: {'name': '25.11'})
    customfield_10423: dict = field(default_factory=lambda: {'value': "Release Validation"})
    issueLinks: List[dict] = field(default_factory=lambda: [])
    project: dict = field(default_factory=lambda: {'key': 'QAC'})
    description: JiraDescription = field(default_factory=lambda: JiraDescription())
    summary: str = "Test Copy"

    # NEW: ADF Description fields for preserving formatting
    description_adf: Optional[Dict[str, Any]] = None
    description_text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for serialization.

        If description_adf exists, it takes precedence for the 'description'
        field in the output (for Jira API compatibility).
        """
        result = {}
        for key, value in self.__dict__.items():
            # Skip internal ADF fields in basic serialization
            if key in ('description_adf', 'description_text'):
                # Include them separately
                result[key] = value
                continue

            if hasattr(value, 'to_dict'):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result

    def to_dict_for_jira_api(self) -> Dict[str, Any]:
        """
        Convert to dictionary for Jira API create/update calls.

        Uses description_adf if available, otherwise falls back to
        the JiraDescription model's to_dict().
        """
        result = self.to_dict()

        # Remove internal tracking fields
        result.pop('description_adf', None)
        result.pop('description_text', None)

        # Use ADF description if available
        if self.description_adf:
            result['description'] = self.description_adf
        elif self.description and hasattr(self.description, 'to_dict'):
            result['description'] = self.description.to_dict()

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraTestSetFields':
        """
        Convert dictionary to JiraTestSetFields model.

        Handles both standard dict format and Jira API response format.
        """
        # Handle description_adf if present
        description_adf = data.pop('description_adf', None)
        description_text = data.pop('description_text', '')

        # Handle JiraDescription conversion
        if 'description' in data:
            desc_data = data['description']
            if isinstance(desc_data, dict) and 'type' in desc_data:
                # It's an ADF structure - store as description_adf
                if description_adf is None:
                    description_adf = desc_data
                # Also create JiraDescription for compatibility
                data['description'] = JiraDescription(
                    type=desc_data.get('type', 'doc'),
                    version=desc_data.get('version', 1),
                    content=[]  # Content parsing handled separately
                )
            elif isinstance(desc_data, JiraDescription):
                pass  # Already a JiraDescription object
            else:
                data['description'] = JiraDescription()

        instance = cls(**data)
        instance.description_adf = description_adf
        instance.description_text = description_text
        return instance
```

### 3.4 Service Layer Updates

**File**: `qm_app/services/jira_service/jira_copy_ts.py`

#### Method 1: Celery-based Copy

```python
from typing import Dict, Any, List, Optional, Tuple


async def copy_test_sets_with_celery(
    self,
    job_id: str,
    target_version: dict,
    sprint_mapping: dict,
    criteria: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Copy test sets using Celery for async processing.

    This method dispatches the copy operation to a Celery task
    and returns immediately with a task_id for progress polling.

    Workflow:
    1. Validate job exists in database
    2. Update job status to 'queued'
    3. Dispatch to Celery task
    4. Return task_id for polling

    Args:
        job_id: UUID of the job to track
        target_version: Target version dict with 'id' and 'name' keys
        sprint_mapping: Sprint name to ID mapping
        criteria: Optional search criteria dictionary

    Returns:
        Celery task_id for progress polling

    Example:
        task_id = await copy_service.copy_test_sets_with_celery(
            job_id='abc-123',
            target_version={'id': 1, 'name': '26.01'},
            sprint_mapping={'Sprint 1': 123}
        )

        # Poll for progress
        from celery.result import AsyncResult
        result = AsyncResult(task_id)
        print(result.state)  # 'COPYING'
        print(result.info)   # {'progress_percent': 50, ...}
    """
    from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

    # Update job status to queued
    self.update_job_status(job_id, 'queued')

    # Prepare request dict for Celery task
    request_dict = {
        'job_id': job_id,
        'target_version': target_version,
        'sprint_mapping': sprint_mapping,
        'criteria': criteria
    }

    # Dispatch to Celery
    result = copy_test_sets_task.delay(request_dict)

    logger.info(
        f"Dispatched copy_test_sets_task for job {job_id}, task_id: {result.id}"
    )

    return result.id


def get_celery_task_status(self, task_id: str) -> Dict[str, Any]:
    """
    Get the status of a Celery copy task.

    Args:
        task_id: Celery task ID returned from copy_test_sets_with_celery

    Returns:
        Dictionary with:
        - state: Current task state (STARTED, SEARCHING, COPYING, SUCCESS, FAILURE)
        - progress_percent: Progress percentage (0-100)
        - message: Current status message
        - result: Task result if completed
    """
    from celery.result import AsyncResult

    result = AsyncResult(task_id)

    response = {
        'task_id': task_id,
        'state': result.state,
        'progress_percent': 0,
        'message': '',
        'result': None
    }

    if result.state == 'PENDING':
        response['message'] = 'Task is waiting to start'
    elif result.state in ('STARTED', 'SEARCHING', 'COPYING', 'PROGRESS'):
        # Get meta info from task
        meta = result.info or {}
        response['progress_percent'] = meta.get('progress_percent', 0)
        response['message'] = meta.get('message', '')
        response['stage'] = meta.get('stage', result.state)
    elif result.state == 'SUCCESS':
        response['progress_percent'] = 100
        response['message'] = 'Task completed successfully'
        response['result'] = result.result
    elif result.state == 'FAILURE':
        response['message'] = str(result.info)
        response['error'] = str(result.info)

    return response
```

#### Method 2: Backward Compatible Sync Copy

```python
async def copy_test_sets_with_job_tracking(
    self,
    job_id: str,
    target_version: dict,
    sprint_mapping: dict,
    criteria: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, str]], BatchCopyResult]:
    """
    Copy test sets with database job tracking (legacy synchronous method).

    This method is kept for backward compatibility. For new implementations,
    consider using copy_test_sets_with_celery() for better scalability.

    This implementation continues to use the direct async approach
    rather than delegating to Celery, to maintain existing behavior.

    Args:
        job_id: UUID of the job to track
        target_version: Target version for copied test sets
        sprint_mapping: Sprint mapping information
        criteria: Search criteria dictionary

    Returns:
        Tuple of:
        - List of formatted results (key/link dicts)
        - BatchCopyResult with copy operation results
    """
    try:
        # Update job status to running
        self.status_service.update_job_status(job_id, 'running')

        # 1. Search for test sets
        if criteria is None:
            criteria = self.load_criteria_from_file()

        search_result = await self._search_test_set_keys(criteria)
        test_set_keys = search_result.issue_keys

        if not test_set_keys:
            logger.warning(f"No test sets found for job {job_id}")
            self.status_service.update_job_status(
                job_id, 'completed',
                message='No test sets found matching criteria'
            )
            return [], BatchCopyResult()

        # Update job with total items count
        self.update_job_progress(
            job_id,
            processed_items_num=0,
            total_items=test_set_keys
        )

        # 2. Copy test sets in batches
        batch_result = await self._copy_test_sets_in_batches_with_tracking(
            job_id=job_id,
            test_set_keys=test_set_keys,
            target_version=target_version,
            sprint_mapping=sprint_mapping
        )

        # 3. Format results for API response
        formatted_results = self.get_formatted_results_from_batch(batch_result)

        # 4. Update final job status
        final_status = 'completed' if batch_result.failed_copies == 0 else 'completed_with_errors'
        self.status_service.update_job_status(
            job_id,
            final_status,
            message=f"Copied {batch_result.successful_copies}/{batch_result.total_processed} test sets"
        )

        return formatted_results, batch_result

    except Exception as e:
        logger.error(f"Copy operation failed for job {job_id}: {e}", exc_info=True)
        self.status_service.update_job_status(job_id, 'failed', message=str(e))
        self.status_service.add_job_error(job_id, "CopyOperationError", str(e))
        raise
```

---

## 4. Configuration Strategy

### 4.1 Celery Queue Configuration

**File**: `config/celery_config.yaml` (NEW)

```yaml
# Celery Queue Configuration for Jira Copy Operations

jira_copy:
  # Queue name
  queue: "default"
  
  # Concurrency settings
  max_concurrent_copies: 10  # Max parallel test set copies
  batch_size: 10  # Test sets per batch
  
  # Timeout settings
  task_time_limit: 300  # 5 minutes per task
  task_soft_time_limit: 240  # 4 minutes soft limit
  
  # Retry settings
  max_retries: 3
  retry_backoff: true
  retry_backoff_max: 600  # 10 minutes max backoff
```

### 4.2 Configuration Service Integration

**File**: `qm_app/services/configuration_service/models.py`

```python
@dataclass
class CeleryCopyConfig:
    """Configuration for Celery-based copy operations."""
    
    queue: str = "default"
    max_concurrent_copies: int = 10
    batch_size: int = 10
    task_time_limit: int = 300
    task_soft_time_limit: int = 240
    max_retries: int = 3
    retry_backoff: bool = True
    retry_backoff_max: int = 600
    
    @classmethod
    def from_config_service(cls) -> 'CeleryCopyConfig':
        """Load from ConfigurationService."""
        config_service = get_config_service()
        config_dict = config_service.get_config('celery_config')
        jira_copy_config = config_dict.get('jira_copy', {})
        return cls(**jira_copy_config)
```

---

## 5. Cache Strategy

### 5.1 Fetch-or-Compute Pattern

All data fetching operations use the fetch-or-compute pattern:

```python
async def get_test_set_with_adf_description(
    self,
    test_set_key: str
) -> Optional[JiraTestSetFields]:
    """
    Fetch test set fields with ADF description using cache.
    
    Cache Strategy:
    1. Check cache for test_set_fields:{test_set_key}:with_adf
    2. If hit, deserialize and return
    3. If miss, fetch from Jira API
    4. Extract ADF description
    5. Cache result with TTL
    6. Return result
    
    Cache Key: jira:operation_service:v1:test_set_fields:{key}:with_adf
    TTL: 3600 seconds (1 hour)
    """
    from qm_app.services.cache_service.cache_utils import (
        safe_cache_get, safe_cache_set
    )
    
    cache_key = self._get_cache_key(
        "test_set_fields_with_adf",
        test_set_key
    )
    
    # Try cache first
    cached = safe_cache_get(cache_key)
    if cached:
        return JiraTestSetFields.from_dict(cached)
    
    # Fetch from API
    result = await self._fetch_test_set_with_adf(test_set_key)
    
    # Cache result
    if result:
        safe_cache_set(
            cache_key,
            result.to_dict(),
            timeout=3600
        )
    
    return result
```

---

## 6. Logging Strategy

### 6.1 Structured Logging

Use the existing `qm_app/utils/logger.py`:

```python
from qm_app.utils.logger import app_logger as logger

# Task start
logger.info(
    f"[Celery Task] Starting test set copy",
    extra={
        "task_id": self.request.id,
        "job_id": job_id,
        "test_set_key": test_set_key,
        "target_version": target_version
    }
)

# Progress updates
logger.info(
    f"[Celery Task] Copied test set {test_set_key} -> {new_key}",
    extra={
        "task_id": self.request.id,
        "job_id": job_id,
        "original_key": test_set_key,
        "new_key": new_key,
        "duration_seconds": duration
    }
)

# Errors
logger.error(
    f"[Celery Task] Failed to copy test set {test_set_key}",
    extra={
        "task_id": self.request.id,
        "job_id": job_id,
        "test_set_key": test_set_key,
        "error_type": type(e).__name__,
        "error_message": str(e)
    },
    exc_info=True
)
```

---

## 7. Resilience Strategy

### 7.1 Service-Level Retry (Granular)

**All retries happen at the JiraService method level, not at the Celery task level.**

The existing `JiraService` already implements retry logic using `qm_app/utils/retry.py`:

```python
# Example: Existing retry in JiraOperationService
async def retry_operation_async(
    self,
    operation_func: Callable,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 15.0,
    operation_name: str = "Operation"
) -> Any:
    """
    Retry wrapper for Jira operations.
    
    This is the ONLY place where retries should happen.
    Celery tasks should NOT retry - they delegate to service methods.
    """
```

**Granular retry points** (already implemented in `JiraOperationService`):

1. **Test Set Creation**: `_create_test_set_copy_with_retry()`
   - Retries: 3 attempts
   - Backoff: 1s → 2s → 4s (exponential)
   - Max delay: 30s

2. **Story Points Update**: `_update_story_points()`
   - Retries: 3 attempts
   - Backoff: 1s → 2s → 4s
   - Max delay: 15s

3. **Subtask Creation**: `_create_subtasks()` (per subtask)
   - Retries: 3 attempts per subtask
   - Backoff: 1s → 2s → 4s
   - Max delay: 15s

4. **Groups Link Creation**: `_create_groups_links()` (per link)
   - Retries: 3 attempts per link
   - Backoff: 1s → 2s → 4s
   - Max delay: 15s

**Celery tasks do NOT retry** - they simply call service methods and handle results:

```python
@shared_task(bind=True, name='jira.create_test_set_copy')
def create_test_set_copy_task(self, job_id, test_set_key, ...):
    """
    NO retry configuration here.
    Service methods handle retries internally.
    """
    service = JiraOperationService()
    
    # Service method handles retries internally
    result = await service.copy_data_async(request)
    
    # Task just handles result and dispatches child tasks
    if result.status == CopyOperationStatus.SUCCESS:
        # Dispatch subtask and link creation tasks
        create_test_set_subtasks_task.delay(...)
        create_test_set_links_task.delay(...)
```

### 7.2 Circuit Breaker

Use existing `qm_app/utils/circuit_breaker.py` at service level:

```python
from qm_app.utils.circuit_breaker import circuit_breaker

@circuit_breaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=JIRAError
)
def _create_issue_with_circuit_breaker(self, fields: Dict[str, Any]) -> Issue:
    """
    Create issue with circuit breaker protection.
    
    Circuit breaker prevents cascading failures to Jira API.
    """
    return self.jira_service.create_issue(fields=fields)
```

### 7.3 Error Handling Strategy

**Celery tasks handle errors but don't retry**:

```python
@shared_task(bind=True, name='jira.create_test_set_subtasks')
def create_test_set_subtasks_task(self, job_id, original_key, new_key, subtask_keys):
    """
    Task handles errors but doesn't retry.
    Service methods handle retries internally.
    """
    try:
        service = JiraOperationService()
        results = []
        
        for subtask_key in subtask_keys:
            try:
                # Service method retries internally
                subtask = await service.create_subtask(...)
                results.append({'status': 'success', 'key': subtask.key})
            except Exception as e:
                # Log error, continue with next subtask
                logger.error(f"Failed to create subtask {subtask_key}: {e}")
                results.append({'status': 'failed', 'error': str(e)})
                # Update job status with error
                status_service.add_test_set_error(job_id, original_key, ...)
        
        return {
            'created_count': len([r for r in results if r['status'] == 'success']),
            'failed_count': len([r for r in results if r['status'] == 'failed']),
            'errors': [r['error'] for r in results if r['status'] == 'failed']
        }
    
    except Exception as e:
        # Task-level error (not retried)
        logger.error(f"Task failed: {e}", exc_info=True)
        status_service.add_job_error(job_id, "TaskError", str(e))
        raise  # Let Celery mark task as failed
```

**Key Principle**: 
- ✅ **Service methods retry** (granular, operation-specific)
- ❌ **Celery tasks don't retry** (they orchestrate and handle results)
- ✅ **Partial failures are tolerated** (e.g., 8/10 subtasks succeed = warning, not error)

---

## 8. Test Strategy

### 8.1 Unit Tests

**File**: `qm_app/tasks/tests/test_jira_copy_tasks.py`

| Test Case | Description | Assertions |
|-----------|-------------|------------|
| `test_copy_test_sets_task_success` | Happy path: successful copy of multiple test sets | - Task completes successfully<br>- All test sets copied<br>- Job status updated to 'completed'<br>- Child tasks dispatched |
| `test_copy_test_sets_task_empty_search` | No test sets found matching criteria | - Task completes<br>- Job status 'completed' with warning<br>- No copy operations executed |

**File**: `qm_app/services/jira_service/tests/test_jira_operation_service_adf.py`

| Test Case | Description | Assertions |
|-----------|-------------|------------|
| `test_extract_description_adf_success` | Extract ADF description from test set | - raw_adf contains full structure<br>- text contains plain text<br>- type and version correct |
| `test_extract_description_adf_empty` | Handle empty description field | - Returns None or empty structure<br>- No errors raised |
| `test_extract_description_adf_complex` | Complex ADF with tables, lists, links | - All formatting preserved<br>- Nested structures intact |
| `test_prepare_fields_with_adf_description` | Prepare fields including ADF description | - description field contains ADF<br>- Other fields correct |
| `test_create_test_set_with_adf_description` | Create test set with ADF description | - Test set created<br>- Description formatting matches source |

### 8.2 Integration Tests

**File**: `qm_app/services/jira_service/tests/test_jira_copy_integration.py`

| Test Case | Description | Verification |
|-----------|-------------|--------------|
| `test_end_to_end_celery_copy` | Full workflow: search → copy → verify | - Celery tasks execute<br>- Test sets copied<br>- ADF descriptions preserved<br>- Subtasks created<br>- Links created<br>- Job tracking accurate |
| `test_batch_copy_with_celery` | Copy 20 test sets in parallel | - All test sets copied<br>- Concurrency respected<br>- No race conditions<br>- Subtask/link tasks complete |
| `test_copy_with_cache_hit` | Second copy uses cached data | - Cache hit logged<br>- Faster execution<br>- Correct data returned |


### 8.3 Edge Cases

| Case Type | Scenario | Expected Behavior |
|-----------|----------|-------------------|
| **Empty Description** | Test set has no description | - Copy succeeds<br>- No description field in new test set |
| **Large Description** | Description > 10KB ADF | - Full description copied<br>- No truncation |
| **Malformed ADF** | Invalid ADF structure | - Fallback to plain text<br>- Warning logged<br>- Copy continues |
| **No Subtasks** | Test set has no subtasks | - Service skips subtask creation<br>- created_count = 0<br>- No errors |
| **No Links** | Test set has no groups links | - Service skips link creation<br>- created_count = 0<br>- No errors |
| **Subtask Creation Failure** | All subtasks fail to create | - Link creation still proceeds<br>- Test set copy marked as partial success<br>- Job status shows errors |
| **Worker Failure** | Celery worker crashes mid-task | - Task marked as failed<br>- Job status reflects failure<br>- No automatic retry (manual intervention) |
| **Concurrent Copies** | Same test set copied twice simultaneously | - Both tasks succeed<br>- Separate test sets created<br>- No data corruption |

---

## 9. Implementation Plan

### Phase 1: Foundation (Day 1-2)

1. **Create Celery Task Module**
   - File: `qm_app/tasks/jira_copy_tasks.py`
   - Implement skeleton tasks with logging
   - Register in `celery.py`
   - Add routes to `settings.py`

2. **Update Models**
   - Add `description_adf` and `description_text` to `JiraTestSetFields`
   - Implement `to_dict()` and `from_dict()` methods
   - Add unit tests for model serialization

3. **Configuration**
   - Create `config/celery_config.yaml`
   - Implement `CeleryCopyConfig` dataclass
   - Add configuration loading tests

### Phase 2: ADF Description Extraction (Day 3-4)

1. **Implement ADF Extraction**
   - Method: `_extract_description_adf` in `JiraOperationService`
   - Follow pattern from `JIRA_INCLUDE_LATEST_STATUS_DESIGN.md`
   - Unit tests for various ADF structures

2. **Update Field Preparation**
   - Method: `_prepare_create_fields_with_adf_description`
   - Include ADF description in create fields
   - Unit tests for field preparation

3. **Cache Integration**
   - Method: `get_test_set_with_adf_description`
   - Implement fetch-or-compute pattern
   - Cache key versioning for ADF data

### Phase 3: Celery Task Implementation (Day 5-7)

1. **Main Orchestrator Task**
   - Implement `copy_test_sets_task`
   - Search integration
   - Child task dispatching
   - Progress tracking

2. **Service Logic**
   - Implement ADF description copying in service
   - Job status updates within service loop
   - Error handling within service loop

3. **Service Layer Integration**
   - Method: `copy_test_sets_with_celery`
   - Backward compatible method
   - API endpoint updates

### Phase 4: Resilience & Observability (Day 8-9)

1. **Retry & Circuit Breaker**
   - Integrate retry decorators
   - Circuit breaker for API calls
   - Celery task retry configuration

2. **Logging**
   - Structured logging at all stages
   - Task state transitions
   - Performance metrics

3. **Monitoring**
   - Celery task monitoring
   - Job status dashboard updates
   - Error alerting

### Phase 5: Testing & Documentation (Day 10-12)

1. **Unit Tests**
   - All new methods
   - Model updates
   - Configuration loading

2. **Integration Tests**
   - End-to-end Celery workflow
   - ADF description preservation
   - Batch processing

3. **Documentation**
   - Update API documentation
   - Add usage examples
   - Migration guide for existing code

---



---

## 12. References

- [JIRA_INCLUDE_LATEST_STATUS_DESIGN.md](./JIRA_INCLUDE_LATEST_STATUS_DESIGN.md) - ADF extraction patterns
- [Atlassian Document Format Structure](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/)
- [Celery Best Practices](https://docs.celeryproject.org/en/stable/userguide/tasks.html)
- Existing Jira Activity Tasks: `qm_app/tasks/jira_activity_tasks.py`

