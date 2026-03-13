# Jira Activity Summary Service - Integration Design Document

## Overview

This document provides a comprehensive TDD-based design for the **Jira Activity Summary Service** integration layer, which orchestrates data fetching via `JiraFetchService` and generates LLM-powered summaries of user activity.

### Document Structure

| Document                               | Focus                                              |
| -------------------------------------- | -------------------------------------------------- |
| **01_Jira_Fetch_Service_DESIGN.md**    | Data fetching, configuration, JQL queries          |
| **02_JIRA_Fetch_Integration_DESIGN.md**| Integration with JiraFetchService (this document)  |
| **03_LLM_SUMMARY_ANALYSIS_DESIGN.md**  | LLM integration, prompts, cost metrics             |

### Key Features

1. **Async-First Architecture**: All operations use async methods from `JiraFetchService`
2. **JiraFetchService Integration**: Leverages existing fetch service with concurrency control
3. **Team Owner Integration**: Fetch users from existing `TeamOwnerService`
4. **Configurable Time Range**: Support start/end time with timezone awareness
5. **LLM Summarization**: Generate activity summaries with cost tracking
6. **Callback Support**: Progress and completion callbacks for Celery task integration

---

## 1. Design Review Log
    
| Date       | Reviewer | Findings & Updates                                                                        |
| ---------- | -------- | ----------------------------------------------------------------------------------------- |
| 2026-01-12 | AI Agent | 1. **Safety**: Added concurrency control (Semaphore) requirement for user processing.     |
|            |          | 2. **Memory**: Noted potential memory pressure with large user lists; suggested batching. |
|            |          | 3. **Correction**: Fixed Implementation Checklist to focus on Integration tasks.          |
| 2026-01-13 | AI Agent | 4. **Refactor**: Updated to use existing `JiraFetchService` with async-first patterns.    |
|            |          | 5. **Async**: Ensured all fetch operations use async methods with proper semaphore.       |
|            |          | 6. **Callback**: Added callback function support for Celery task integration.             |
|            |          | 7. **Progress**: Added progress tracking with ProgressUpdate dataclass.                   |

---

## 2. Architecture Overview

### 2.1 Service Dependencies

```
JiraActivitySummaryService
       │
       ├── uses → JiraFetchService (fetch user activity - async)
       │              ├── fetch_user_activity_async()
       │              └── fetch_multiple_users_activity_async()
       │
       ├── uses → TeamOwnerService (load default users)
       ├── uses → LLMService (generate summaries - Part 3)
       ├── uses → Jinja2PromptTemplateService (render prompts - Part 3)
       └── uses → ConfigurationService (load configuration)
```

### 2.2 Data Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          JiraActivitySummaryService                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. Resolve Request Parameters                                               │
│     ├── Apply timezone defaults (from config)                                │
│     ├── Resolve time range (start_time, end_time)                            │
│     ├── Resolve user list (from TeamOwnerService if not provided)            │
│     └── → on_progress(STARTED, 0%)                                           │
│                                                                              │
│  2. Fetch Activity (via JiraFetchService - ALL ASYNC)                        │
│     ├── Option A: Single User                                                │
│     │   └── await fetch_service.fetch_user_activity_async()                  │
│     │                                                                        │
│     └── Option B: Multiple Users (with Semaphore)                            │
│         └── await fetch_service.fetch_multiple_users_activity_async()        │
│             ├── Uses asyncio.Semaphore for concurrency control               │
│             ├── Concurrent JQL queries per user                              │
│             ├── → on_progress(FETCHING, N/Total%) per user                   │
│             └── Returns List[UserJiraActivity]                               │
│                                                                              │
│  3. Generate Summaries (Part 3: LLM Integration)                             │
│     ├── For each UserJiraActivity → LLM summarization                        │
│     └── → on_progress(SUMMARIZING, N/Total%)                                 │
│                                                                              │
│  4. Aggregate Response                                                       │
│     ├── Combine user summaries                                               │
│     ├── Calculate cost metrics                                               │
│     ├── → on_progress(COMPLETED, 100%)                                       │
│     └── Return JiraActivitySummaryResponse                                   │
│                                                                              │
│  5. Error Handling                                                           │
│     └── → on_progress(FAILED, error_message) if error occurs                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.3 Callback Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          Callback Flow                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Caller (Celery Task / View / CLI)                                           │
│       │                                                                      │
│       │  def progress_callback(update: ProgressUpdate) -> None:              │
│       │      task.update_state(state=update.stage, meta=update.to_dict())    │
│       │                                                                      │
│       ├── summarize_activity_async(request, on_progress=progress_callback)   │
│       │                                                                      │
│  JiraActivitySummaryService                                                  │
│       │                                                                      │
│       ├── [STARTED]     → on_progress(ProgressUpdate(stage='STARTED'))       │
│       ├── [FETCHING]    → on_progress(ProgressUpdate(stage='FETCHING'))      │
│       ├── [SUMMARIZING] → on_progress(ProgressUpdate(stage='SUMMARIZING'))   │
│       ├── [COMPLETED]   → on_progress(ProgressUpdate(stage='COMPLETED'))     │
│       └── [FAILED]      → on_progress(ProgressUpdate(stage='FAILED'))        │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Callback Types and Progress Models

### 3.1 Progress Stage Enum

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

from enum import Enum
from typing import Callable, Optional, Any, Protocol


class ProgressStage(str, Enum):
    """Stages of activity summary processing for progress tracking."""
    
    STARTED = "STARTED"           # Initial stage, parameters resolved
    FETCHING = "FETCHING"         # Fetching user activity from Jira
    SUMMARIZING = "SUMMARIZING"   # Generating LLM summaries (Part 3)
    COMPLETED = "COMPLETED"       # All processing completed successfully
    FAILED = "FAILED"             # Processing failed with error
```

### 3.2 Progress Update Model

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

@dataclass
class ProgressUpdate:
    """
    Progress update for callback reporting.
    
    Designed for Celery task state updates and real-time progress tracking.
    
    Attributes:
        stage: Current processing stage (ProgressStage enum)
        progress_percent: Progress percentage (0-100)
        current_item: Index of current item being processed (1-based)
        total_items: Total number of items to process
        current_user: Email of user currently being processed
        message: Human-readable status message
        error: Error message if stage is FAILED
        metadata: Additional context data (e.g., partial results)
    """
    stage: ProgressStage
    progress_percent: float = 0.0
    current_item: int = 0
    total_items: int = 0
    current_user: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery task state meta."""
        return {
            'stage': self.stage.value,
            'progress_percent': self.progress_percent,
            'current_item': self.current_item,
            'total_items': self.total_items,
            'current_user': self.current_user,
            'message': self.message,
            'error': self.error,
            'metadata': self.metadata,
        }
    
    @classmethod
    def started(cls, total_items: int, message: str = "Starting activity summary") -> 'ProgressUpdate':
        """Factory for STARTED stage."""
        return cls(
            stage=ProgressStage.STARTED,
            progress_percent=0.0,
            total_items=total_items,
            message=message
        )
    
    @classmethod
    def fetching(
        cls,
        current_item: int,
        total_items: int,
        current_user: str
    ) -> 'ProgressUpdate':
        """Factory for FETCHING stage."""
        progress = (current_item / total_items * 50) if total_items > 0 else 0
        return cls(
            stage=ProgressStage.FETCHING,
            progress_percent=progress,
            current_item=current_item,
            total_items=total_items,
            current_user=current_user,
            message=f"Fetching activity for {current_user} ({current_item}/{total_items})"
        )
    
    @classmethod
    def summarizing(
        cls,
        current_item: int,
        total_items: int,
        current_user: str
    ) -> 'ProgressUpdate':
        """Factory for SUMMARIZING stage."""
        # Summarizing is 50-100% progress (after fetching)
        progress = 50 + (current_item / total_items * 50) if total_items > 0 else 50
        return cls(
            stage=ProgressStage.SUMMARIZING,
            progress_percent=progress,
            current_item=current_item,
            total_items=total_items,
            current_user=current_user,
            message=f"Summarizing activity for {current_user} ({current_item}/{total_items})"
        )
    
    @classmethod
    def completed(
        cls,
        total_items: int,
        metadata: Optional[Dict[str, Any]] = None
    ) -> 'ProgressUpdate':
        """Factory for COMPLETED stage."""
        return cls(
            stage=ProgressStage.COMPLETED,
            progress_percent=100.0,
            current_item=total_items,
            total_items=total_items,
            message=f"Completed summary for {total_items} users",
            metadata=metadata
        )
    
    @classmethod
    def failed(cls, error: str, current_user: Optional[str] = None) -> 'ProgressUpdate':
        """Factory for FAILED stage."""
        return cls(
            stage=ProgressStage.FAILED,
            error=error,
            current_user=current_user,
            message=f"Failed: {error}"
        )
```

### 3.3 Callback Type Definitions

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

from typing import Callable, Union

# Type alias for progress callback function
# Accepts ProgressUpdate and returns None (fire-and-forget)
ProgressCallback = Callable[[ProgressUpdate], None]

# Optional callback type for method signatures
OptionalProgressCallback = Optional[ProgressCallback]


class ProgressCallbackProtocol(Protocol):
    """
    Protocol defining the callback interface for progress updates.
    
    Implementations should handle updates without raising exceptions
    to avoid interrupting the main processing flow.
    
    Example Celery implementation:
        def celery_progress_callback(update: ProgressUpdate) -> None:
            self.update_state(
                state=update.stage.value,
                meta=update.to_dict()
            )
    """
    
    def __call__(self, update: ProgressUpdate) -> None:
        """
        Handle a progress update.
        
        Args:
            update: ProgressUpdate with current processing state
            
        Note:
            Should not raise exceptions. Log errors internally.
        """
        ...
```

---

## 4. JiraFetchService Integration

### 4.1 Existing JiraFetchService API

The `JiraFetchService` provides the following async methods for fetching user activity:

```python
# qm_app/services/jira_service/jira_fetch_service.py

class JiraFetchService(JiraBaseService):
    """Service for fetching Jira activity within a time period."""

    async def fetch_user_activity_async(
        self,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        timezone: str = 'UTC'
    ) -> UserJiraActivity:
        """
        Fetch all Jira activity for a single user (async).
        
        Executes both non-customer and customer JQL queries concurrently.
        
        Returns:
            UserJiraActivity with both issue categories
        """
        ...

    async def fetch_multiple_users_activity_async(
        self,
        request: JiraActivitySummaryRequest
    ) -> List[UserJiraActivity]:
        """
        Fetch Jira activity for multiple users with concurrency control.
        
        Uses asyncio.Semaphore to limit concurrent requests.
        
        Returns:
            List of UserJiraActivity for each user
        """
        ...
```

### 4.2 Integration Pattern with Callback Support

The `JiraActivitySummaryService` should delegate all fetching to `JiraFetchService` and support optional callback functions for Celery integration:

```python
# qm_app/services/jira_service/jira_activity_summary_service.py

import logging
from typing import Optional, List
from datetime import datetime

from qm_app.services.jira_service.jira_fetch_service import (
    JiraFetchService,
    get_jira_fetch_service
)
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    JiraActivitySummaryResponse,
    UserJiraActivity,
    UserActivitySummary,
    ActivitySummaryCostMetrics,
    ProgressUpdate,
    ProgressStage,
    OptionalProgressCallback
)

logger = logging.getLogger(__name__)


class JiraActivitySummaryService:
    """
    Service for summarizing Jira activity within a time period.
    
    Integrates JiraFetchService for data fetching and LLMService for summarization.
    All fetching operations are async-first.
    
    Supports optional callback functions for progress tracking and Celery integration.
    """

    def __init__(
        self,
        fetch_service: Optional[JiraFetchService] = None,
        llm_service: Optional[LLMService] = None,
        team_owner_service: Optional[TeamOwnerService] = None,
        config_service: Optional[ConfigurationService] = None
    ) -> None:
        """
        Initialize Jira Activity Summary Service.

        Args:
            fetch_service: JiraFetchService instance (default: singleton)
            llm_service: LLMService instance (default: creates new one)
            team_owner_service: TeamOwnerService instance
            config_service: ConfigurationService instance
        """
        self._config_service = config_service or get_config_service()
        self._config = JiraActivitySummaryConfig.from_config(self._config_service)
        
        # Use existing fetch service (singleton pattern)
        self._fetch_service = fetch_service or get_jira_fetch_service()
        self._llm_service = llm_service
        self._team_owner_service = team_owner_service

    # ========== Callback Helper ==========

    def _notify_progress(
        self,
        on_progress: OptionalProgressCallback,
        update: ProgressUpdate
    ) -> None:
        """
        Safely invoke progress callback if provided.
        
        Catches and logs any exceptions from the callback to prevent
        interrupting the main processing flow.
        
        Args:
            on_progress: Optional callback function
            update: Progress update to send
        """
        if on_progress is None:
            return
        
        try:
            on_progress(update)
        except Exception as e:
            logger.warning(f"Progress callback failed: {e}", exc_info=True)

    # ========== Public Methods (Async-First with Callback) ==========

    async def summarize_activity_async(
        self,
        request: JiraActivitySummaryRequest,
        on_progress: OptionalProgressCallback = None
    ) -> JiraActivitySummaryResponse:
        """
        Generate activity summaries for all users in the request.

        Main entry point for async activity summarization.
        Delegates fetching to JiraFetchService.
        
        Supports optional callback for progress tracking (Celery integration).

        Args:
            request: JiraActivitySummaryRequest with time range, users, timezone
            on_progress: Optional callback function for progress updates.
                         Signature: (update: ProgressUpdate) -> None
                         Used for Celery task state updates.

        Returns:
            JiraActivitySummaryResponse with per-user summaries and cost metrics

        Flow:
            1. Notify STARTED → on_progress
            2. Fetch activity for all users via JiraFetchService (async)
               → on_progress(FETCHING) per user
            3. Generate LLM summaries for each user's activity
               → on_progress(SUMMARIZING) per user
            4. Aggregate cost metrics
            5. Notify COMPLETED → on_progress
            6. Return JiraActivitySummaryResponse
            
        Example:
            # Celery task integration
            @shared_task(bind=True)
            def summarize_jira_activity_task(self, request_dict):
                def progress_callback(update: ProgressUpdate):
                    self.update_state(
                        state=update.stage.value,
                        meta=update.to_dict()
                    )
                
                service = JiraActivitySummaryService()
                request = JiraActivitySummaryRequest.from_dict(request_dict)
                return service.summarize_activity(request, on_progress=progress_callback)
        """
        total_users = len(request.user_list) if request.user_list else 0
        
        try:
            # Step 0: Notify start
            self._notify_progress(
                on_progress,
                ProgressUpdate.started(total_users, "Starting Jira activity summary")
            )
            
        # Step 1: Fetch all user activity (delegated to JiraFetchService)
            user_activities = await self._fetch_all_user_activity_async(
                request,
                on_progress=on_progress
            )
        
        # Step 2: Generate summaries (Part 3: LLM Integration)
            user_summaries = await self._generate_summaries_async(
                user_activities,
                on_progress=on_progress
            )
            
            # Step 3: Build response
            response = self._build_response(request, user_summaries)
            
            # Step 4: Notify completion
            self._notify_progress(
                on_progress,
                ProgressUpdate.completed(
                    total_items=len(user_summaries),
                    metadata={
                        'total_non_customer': response.total_non_customer_issues,
                        'total_customer': response.total_customer_issues,
                    }
                )
            )
            
            return response
            
        except Exception as e:
            # Notify failure
            self._notify_progress(
                on_progress,
                ProgressUpdate.failed(str(e))
            )
            raise

    def summarize_activity(
        self,
        request: JiraActivitySummaryRequest,
        on_progress: OptionalProgressCallback = None
    ) -> JiraActivitySummaryResponse:
        """
        Synchronous wrapper for summarize_activity_async.
        
        Uses async_to_sync for sync context compatibility.
        Supports optional callback for progress tracking.
        
        Args:
            request: JiraActivitySummaryRequest with time range, users, timezone
            on_progress: Optional callback function for progress updates.
        
        Returns:
            JiraActivitySummaryResponse with per-user summaries and cost metrics
        """
        from asgiref.sync import async_to_sync
        return async_to_sync(self.summarize_activity_async)(request, on_progress)

    # ========== Fetching Methods (Delegated to JiraFetchService) ==========

    async def _fetch_all_user_activity_async(
        self,
        request: JiraActivitySummaryRequest,
        on_progress: OptionalProgressCallback = None
    ) -> List[UserJiraActivity]:
        """
        Fetch activity for all users via JiraFetchService.
        
        Delegates to fetch_multiple_users_activity_async which handles:
        - Concurrency control via asyncio.Semaphore
        - Parallel JQL queries per user
        - Error handling per user
        
        Args:
            request: Request with time range and user list
            on_progress: Optional callback for progress updates
            
        Returns:
            List of UserJiraActivity for each user
        """
        total_users = len(request.user_list) if request.user_list else 0
        
        # Create fetch callback that wraps the progress callback
        def fetch_progress_wrapper(user_email: str, index: int) -> None:
            """Wrapper to convert fetch progress to ProgressUpdate."""
            self._notify_progress(
                on_progress,
                ProgressUpdate.fetching(
                    current_item=index,
                    total_items=total_users,
                    current_user=user_email
                )
            )
        
        # Pass callback to fetch service if provided
        return await self._fetch_service.fetch_multiple_users_activity_async(
            request,
            on_user_fetched=fetch_progress_wrapper if on_progress else None
        )

    async def _fetch_single_user_activity_async(
        self,
        user_email: str,
        start_time: datetime,
        end_time: datetime,
        timezone: str = 'UTC'
    ) -> UserJiraActivity:
        """
        Fetch activity for a single user via JiraFetchService.
        
        Args:
            user_email: User's email address
            start_time: Start of time range
            end_time: End of time range
            timezone: Timezone for date formatting
            
        Returns:
            UserJiraActivity with issue details
        """
        return await self._fetch_service.fetch_user_activity_async(
            user_email=user_email,
            start_time=start_time,
            end_time=end_time,
            timezone=timezone
        )

    # ========== Summary Generation (Part 3 Stub) ==========

    async def _generate_summaries_async(
        self,
        user_activities: List[UserJiraActivity],
        on_progress: OptionalProgressCallback = None
    ) -> List[UserActivitySummary]:
        """
        Generate LLM summaries for each user's activity.
        
        Part 3 implementation - currently returns stub summaries.
        
        Args:
            user_activities: List of fetched user activity
            on_progress: Optional callback for progress updates
            
        Returns:
            List of UserActivitySummary with LLM-generated content
        """
        # Stub: Create basic summaries without LLM
        # Part 3 will implement actual LLM integration with progress callbacks
        summaries = []
        total = len(user_activities)
        
        for idx, activity in enumerate(user_activities, 1):
            # Notify summarizing progress
            self._notify_progress(
                on_progress,
                ProgressUpdate.summarizing(
                    current_item=idx,
                    total_items=total,
                    current_user=activity.user_email
                )
            )
            
            summary = UserActivitySummary(
                user_email=activity.user_email,
                user_name=activity.user_name,
                time_range=activity.time_range,
                non_customer_count=activity.non_customer_count,
                customer_count=activity.customer_count,
                rca_customer_count=activity.rca_customer_count,
                rca_non_customer_count=activity.rca_non_customer_count,
                processed_customer_count=activity.processed_customer_count,
                reported_issue_count=activity.reported_issue_count,
                closed_issue_count=activity.closed_issue_count,
                success=True,
                issues=[activity]
            )
            summaries.append(summary)
        
        return summaries

    def _build_response(
        self,
        request: JiraActivitySummaryRequest,
        user_summaries: List[UserActivitySummary]
    ) -> JiraActivitySummaryResponse:
        """
        Build final response from user summaries.
        
        Args:
            request: Original request
            user_summaries: List of generated summaries
            
        Returns:
            JiraActivitySummaryResponse with aggregated data
        """
        return JiraActivitySummaryResponse.from_summaries(
            request=request,
            user_summaries=user_summaries,
            cost_metrics=ActivitySummaryCostMetrics()  # Part 3 will populate
        )
```

---

## 5. Celery Task Integration

### 5.1 Celery Task Example

```python
# qm_app/tasks/jira_activity_tasks.py

from celery import shared_task
from celery.exceptions import Ignore
import logging

from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService
)
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    ProgressUpdate,
    ProgressStage
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='jira.summarize_activity')
def summarize_jira_activity_task(
    self,
    request_dict: dict,
    notify_on_complete: bool = True
) -> dict:
    """
    Celery task for generating Jira activity summaries.
    
    Uses callback function to update Celery task state with progress.
    
    Args:
        self: Celery task instance (bind=True)
        request_dict: Dictionary representation of JiraActivitySummaryRequest
        notify_on_complete: Whether to send notification on completion
        
    Returns:
        Dictionary representation of JiraActivitySummaryResponse
        
    Task States:
        - STARTED: Task has started, parameters resolved
        - FETCHING: Fetching user activity from Jira
        - SUMMARIZING: Generating LLM summaries
        - SUCCESS: Task completed successfully
        - FAILURE: Task failed with error
        
    Example Usage:
        # Start task
        result = summarize_jira_activity_task.delay({
            'start_time': '2026-01-01T00:00:00',
            'end_time': '2026-01-10T23:59:59',
            'user_list': ['user@example.com'],
            'timezone': 'UTC'
        })
        
        # Check progress
        task_info = AsyncResult(result.id)
        print(task_info.state)  # 'FETCHING'
        print(task_info.info)   # {'progress_percent': 25, 'current_user': '...'}
    """
    
    def progress_callback(update: ProgressUpdate) -> None:
        """
        Callback to update Celery task state with progress.
        
        Maps ProgressStage to Celery task states.
        """
        # Map stage to Celery state
        state_mapping = {
            ProgressStage.STARTED: 'STARTED',
            ProgressStage.FETCHING: 'FETCHING',
            ProgressStage.SUMMARIZING: 'SUMMARIZING',
            ProgressStage.COMPLETED: 'SUCCESS',
            ProgressStage.FAILED: 'FAILURE',
        }
        
        state = state_mapping.get(update.stage, 'PROGRESS')
        
        # Update task state
        self.update_state(
            state=state,
            meta=update.to_dict()
        )
        
        logger.debug(
            f"Task {self.request.id}: {update.stage.value} - "
            f"{update.progress_percent:.1f}% - {update.message}"
        )
    
    try:
        # Parse request
        request = JiraActivitySummaryRequest.from_dict(request_dict)
        
        # Initialize service
        service = JiraActivitySummaryService()
        
        # Execute with progress callback
        response = service.summarize_activity(
            request=request,
            on_progress=progress_callback
        )
        
        # Return serializable response
        return response.to_dict()
        
    except Exception as e:
        logger.error(f"Task failed: {e}", exc_info=True)
        # Update state to failed
        self.update_state(
            state='FAILURE',
            meta=ProgressUpdate.failed(str(e)).to_dict()
        )
        raise


@shared_task(bind=True, name='jira.summarize_activity_async')
async def summarize_jira_activity_async_task(
    self,
    request_dict: dict
) -> dict:
    """
    Async Celery task for generating Jira activity summaries.
    
    Preferred for high-throughput scenarios with async workers.
    
    Args:
        self: Celery task instance
        request_dict: Dictionary representation of JiraActivitySummaryRequest
        
    Returns:
        Dictionary representation of JiraActivitySummaryResponse
    """
    
    def progress_callback(update: ProgressUpdate) -> None:
        """Update Celery task state."""
        self.update_state(
            state=update.stage.value,
            meta=update.to_dict()
        )
    
    request = JiraActivitySummaryRequest.from_dict(request_dict)
    service = JiraActivitySummaryService()
    
    response = await service.summarize_activity_async(
        request=request,
        on_progress=progress_callback
    )
    
    return response.to_dict()
```

### 5.2 Task State Monitoring

```python
# Example: Monitor task progress from API view

from celery.result import AsyncResult
from django.http import JsonResponse

def get_task_status(request, task_id: str) -> JsonResponse:
    """
    API endpoint to get Celery task status.
    
    Returns:
        JSON response with task state and progress info
    """
    result = AsyncResult(task_id)
    
    response = {
        'task_id': task_id,
        'state': result.state,
        'ready': result.ready(),
    }
    
    if result.state == 'SUCCESS':
        response['result'] = result.result
    elif result.state == 'FAILURE':
        response['error'] = str(result.info)
    elif result.info:
        # Progress info from callback
        response['progress'] = result.info
    
    return JsonResponse(response)
```

### 5.3 Frontend Progress Polling

```javascript
// static/jira_activity/js/services/task-polling.js

/**
 * Poll Celery task status and update UI.
 * 
 * @param {string} taskId - Celery task ID
 * @param {function} onProgress - Callback for progress updates
 * @param {function} onComplete - Callback for completion
 * @param {function} onError - Callback for errors
 * @param {number} interval - Polling interval in ms (default: 1000)
 */
export async function pollTaskProgress(taskId, onProgress, onComplete, onError, interval = 1000) {
    const poll = async () => {
        try {
            const response = await fetch(`/api/jira/task/${taskId}/status/`);
            const data = await response.json();
            
            if (data.ready) {
                if (data.state === 'SUCCESS') {
                    onComplete(data.result);
                } else if (data.state === 'FAILURE') {
                    onError(data.error);
                }
                return; // Stop polling
            }
            
            // Update progress
            if (data.progress) {
                onProgress({
                    stage: data.progress.stage,
                    percent: data.progress.progress_percent,
                    message: data.progress.message,
                    currentUser: data.progress.current_user,
                });
            }
            
            // Continue polling
            setTimeout(poll, interval);
            
        } catch (error) {
            onError(error.message);
        }
    };
    
    poll();
}

// Usage example:
// pollTaskProgress(
//     taskId,
//     (progress) => updateProgressBar(progress.percent, progress.message),
//     (result) => displayResults(result),
//     (error) => showError(error)
// );
```

---

## 6. Data Models

### 6.1 Response Models (New/Updated)

```python
# qm_app/services/jira_service/models/jira_activity_summary_models.py

@dataclass(frozen=True)
class UserActivitySummary:
    """
    LLM-generated summary of a user's Jira activity.

    Attributes:
        user_email: User's email address
        user_name: User's display name
        time_range: Tuple of (start_time, end_time) ISO strings
        non_customer_count: Number of non-customer issues
        customer_count: Number of customer issues
        rca_customer_count: Customer issues with RCA update
        rca_non_customer_count: Non-customer issues with RCA update
        processed_customer_count: Customer issues processed
        reported_issue_count: Issues reported by user
        closed_issue_count: Issues closed by user
        summary: LLM-generated natural language summary (Part 3)
        key_activities: Tuple of key activities identified (Part 3)
        non_customer_summary: Summary of non-customer work (Part 3)
        customer_summary: Summary of customer issue work (Part 3)
        success: Whether summarization succeeded
        error_message: Error description if failed
        issues: List of UserJiraActivity for reference
    """
    user_email: str
    user_name: Optional[str] = None
    time_range: Tuple[str, str] = field(default_factory=lambda: ("", ""))
    non_customer_count: int = 0
    customer_count: int = 0
    rca_customer_count: int = 0
    rca_non_customer_count: int = 0
    processed_customer_count: int = 0
    reported_issue_count: int = 0
    closed_issue_count: int = 0
    summary: Optional[str] = None
    key_activities: Tuple[str, ...] = field(default_factory=tuple)
    non_customer_summary: Optional[str] = None
    customer_summary: Optional[str] = None
    success: bool = False
    error_message: Optional[str] = None
    issues: List[UserJiraActivity] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'user_email': self.user_email,
            'user_name': self.user_name,
            'time_range': {
                'start_time': self.time_range[0],
                'end_time': self.time_range[1],
            },
            'non_customer_count': self.non_customer_count,
            'customer_count': self.customer_count,
            'rca_customer_count': self.rca_customer_count,
            'rca_non_customer_count': self.rca_non_customer_count,
            'processed_customer_count': self.processed_customer_count,
            'reported_issue_count': self.reported_issue_count,
            'closed_issue_count': self.closed_issue_count,
            'summary': self.summary,
            'key_activities': list(self.key_activities),
            'non_customer_summary': self.non_customer_summary,
            'customer_summary': self.customer_summary,
            'success': self.success,
            'error_message': self.error_message,
        }

    @classmethod
    def from_error(cls, user_email: str, error_message: str) -> 'UserActivitySummary':
        """Factory method to create error result."""
        return cls(
            user_email=user_email,
            success=False,
            error_message=error_message
        )

    @classmethod
    def from_activity(
        cls,
        activity: UserJiraActivity,
        summary: Optional[str] = None,
        key_activities: Optional[List[str]] = None
    ) -> 'UserActivitySummary':
        """Factory method to create from UserJiraActivity."""
        return cls(
            user_email=activity.user_email,
            user_name=activity.user_name,
            time_range=activity.time_range,
            non_customer_count=activity.non_customer_count,
            customer_count=activity.customer_count,
            rca_customer_count=activity.rca_customer_count,
            rca_non_customer_count=activity.rca_non_customer_count,
            processed_customer_count=activity.processed_customer_count,
            reported_issue_count=activity.reported_issue_count,
            closed_issue_count=activity.closed_issue_count,
            summary=summary,
            key_activities=tuple(key_activities or []),
            success=True,
            issues=[activity]
        )


@dataclass
class JiraActivitySummaryResponse:
    """
    Complete response containing summaries for all users.

    Attributes:
        request_params: Original request parameters
        user_summaries: List of UserActivitySummary objects
        total_users: Number of users analyzed
        total_non_customer_issues: Aggregate non-customer issue count
        total_customer_issues: Aggregate customer issue count
        cost_metrics: LLM usage and cost metrics (Part 3)
        generated_at: Timestamp of response generation
        success: Overall success status
        errors: List of any errors encountered
    """
    request_params: JiraActivitySummaryRequest
    user_summaries: List[UserActivitySummary]
    total_users: int
    total_non_customer_issues: int
    total_customer_issues: int
    cost_metrics: 'ActivitySummaryCostMetrics'
    generated_at: datetime
    success: bool
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return {
            'request_params': self.request_params.to_dict(),
            'user_summaries': [s.to_dict() for s in self.user_summaries],
            'total_users': self.total_users,
            'total_non_customer_issues': self.total_non_customer_issues,
            'total_customer_issues': self.total_customer_issues,
            'cost_metrics': self.cost_metrics.to_dict() if self.cost_metrics else None,
            'generated_at': self.generated_at.isoformat(),
            'success': self.success,
            'errors': self.errors,
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        import json
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_summaries(
        cls,
        request: JiraActivitySummaryRequest,
        user_summaries: List[UserActivitySummary],
        cost_metrics: 'ActivitySummaryCostMetrics'
    ) -> 'JiraActivitySummaryResponse':
        """Factory method to create response from list of user summaries."""
        total_non_customer = sum(s.non_customer_count for s in user_summaries)
        total_customer = sum(s.customer_count for s in user_summaries)
        errors = [s.error_message for s in user_summaries if s.error_message]
        
        return cls(
            request_params=request,
            user_summaries=user_summaries,
            total_users=len(user_summaries),
            total_non_customer_issues=total_non_customer,
            total_customer_issues=total_customer,
            cost_metrics=cost_metrics,
            generated_at=datetime.now(),
            success=len(errors) == 0,
            errors=errors
        )
```

---

## 7. Test Cases

### 7.1 Integration Test: JiraFetchService Integration

```python
# qm_app/services/jira_service/tests/test_jira_activity_summary_service.py

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock

from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService
)
from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    JiraIssueActivity,
    IssueCategory
)


class TestJiraActivitySummaryServiceInit:
    """Tests for service initialization."""

    def test_default_initialization(self):
        """Verify service initializes with default dependencies."""
        with patch.object(JiraFetchService, '__init__', return_value=None):
            service = JiraActivitySummaryService()
            assert service is not None
            assert service._fetch_service is not None

    def test_custom_fetch_service_injection(self):
        """Verify custom JiraFetchService is used when provided."""
        mock_fetch_service = MagicMock(spec=JiraFetchService)
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        assert service._fetch_service is mock_fetch_service


class TestJiraActivitySummaryServiceFetching:
    """Tests for fetching integration with JiraFetchService."""

    @pytest.fixture
    def mock_fetch_service(self):
        """Create mock JiraFetchService."""
        mock = MagicMock(spec=JiraFetchService)
        mock.fetch_user_activity_async = AsyncMock()
        mock.fetch_multiple_users_activity_async = AsyncMock()
        return mock

    @pytest.fixture
    def sample_user_activity(self):
        """Create sample UserJiraActivity for testing."""
        issue = JiraIssueActivity(
            issue_key="TEST-123",
            summary="Test Issue",
            status="Open",
            category=IssueCategory.NON_CUSTOMER
        )
        return UserJiraActivity.from_issues(
            user_email="user@example.com",
            user_name="Test User",
            non_customer_issues=[issue],
            customer_issues=[],
            time_range=("2026-01-01T00:00:00", "2026-01-10T23:59:59")
        )

    @pytest.mark.asyncio
    async def test_fetch_delegates_to_fetch_service(
        self, mock_fetch_service, sample_user_activity
    ):
        """Verify fetching delegates to JiraFetchService."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = [
            sample_user_activity
        ]
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            user_list=["user@example.com"]
        )
        
        response = await service.summarize_activity_async(request)
        
        # Verify fetch service was called
        mock_fetch_service.fetch_multiple_users_activity_async.assert_called_once_with(request)
        
        # Verify response contains user summary
        assert response.total_users == 1
        assert response.user_summaries[0].user_email == "user@example.com"

    @pytest.mark.asyncio
    async def test_fetch_single_user_uses_async_method(
        self, mock_fetch_service, sample_user_activity
    ):
        """Verify single user fetch uses async method."""
        mock_fetch_service.fetch_user_activity_async.return_value = sample_user_activity
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        
        result = await service._fetch_single_user_activity_async(
            user_email="user@example.com",
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            timezone="UTC"
        )
        
        mock_fetch_service.fetch_user_activity_async.assert_called_once()
        assert result.user_email == "user@example.com"

    @pytest.mark.asyncio
    async def test_multiple_users_uses_batch_async_method(self, mock_fetch_service):
        """Verify multiple users uses batch async method with concurrency."""
        # Create multiple user activities
        activities = [
            UserJiraActivity.from_issues(
                user_email=f"user{i}@example.com",
                non_customer_issues=[],
                customer_issues=[],
                time_range=("2026-01-01", "2026-01-10")
            )
            for i in range(5)
        ]
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = activities
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(
            user_list=[f"user{i}@example.com" for i in range(5)]
        )
        
        response = await service.summarize_activity_async(request)
        
        # Verify batch method was used (not individual fetches)
        mock_fetch_service.fetch_multiple_users_activity_async.assert_called_once()
        assert response.total_users == 5


class TestJiraActivitySummaryServiceResponse:
    """Tests for response building."""

    @pytest.fixture
    def mock_fetch_service(self):
        mock = MagicMock(spec=JiraFetchService)
        mock.fetch_multiple_users_activity_async = AsyncMock()
        return mock

    @pytest.mark.asyncio
    async def test_response_aggregates_counts(self, mock_fetch_service):
        """Verify response correctly aggregates issue counts."""
        # Create activities with known counts
        activity1 = UserJiraActivity.from_issues(
            user_email="user1@example.com",
            non_customer_issues=[
                JiraIssueActivity(issue_key="T-1", summary="", category=IssueCategory.NON_CUSTOMER),
                JiraIssueActivity(issue_key="T-2", summary="", category=IssueCategory.NON_CUSTOMER),
            ],
            customer_issues=[
                JiraIssueActivity(issue_key="T-3", summary="", category=IssueCategory.CUSTOMER),
            ],
            time_range=("", "")
        )
        activity2 = UserJiraActivity.from_issues(
            user_email="user2@example.com",
            non_customer_issues=[
                JiraIssueActivity(issue_key="T-4", summary="", category=IssueCategory.NON_CUSTOMER),
            ],
            customer_issues=[
                JiraIssueActivity(issue_key="T-5", summary="", category=IssueCategory.CUSTOMER),
                JiraIssueActivity(issue_key="T-6", summary="", category=IssueCategory.CUSTOMER),
            ],
            time_range=("", "")
        )
        
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = [
            activity1, activity2
        ]
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest()
        
        response = await service.summarize_activity_async(request)
        
        # Verify aggregated counts
        assert response.total_non_customer_issues == 3  # 2 + 1
        assert response.total_customer_issues == 3  # 1 + 2
        assert response.total_users == 2

    @pytest.mark.asyncio
    async def test_response_handles_empty_results(self, mock_fetch_service):
        """Verify response handles empty user list gracefully."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = []
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(user_list=[])
        
        response = await service.summarize_activity_async(request)
        
        assert response.total_users == 0
        assert response.total_non_customer_issues == 0
        assert response.total_customer_issues == 0
        assert response.success is True


class TestJiraActivitySummaryServiceSync:
    """Tests for synchronous wrapper."""

    def test_sync_wrapper_calls_async(self):
        """Verify sync wrapper correctly calls async method."""
        mock_fetch_service = MagicMock(spec=JiraFetchService)
        mock_fetch_service.fetch_multiple_users_activity_async = AsyncMock(return_value=[])
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest()
        
        # Call sync method
        response = service.summarize_activity(request)
        
        # Verify async method was called
        mock_fetch_service.fetch_multiple_users_activity_async.assert_called_once()
        assert response is not None
```

### 7.2 Callback Function Tests

```python
# qm_app/services/jira_service/tests/test_jira_activity_summary_callbacks.py

import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, call

from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService
)
from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    ProgressUpdate,
    ProgressStage
)


class TestCallbackIntegration:
    """Tests for callback function integration."""

    @pytest.fixture
    def mock_fetch_service(self):
        """Create mock JiraFetchService."""
        mock = MagicMock(spec=JiraFetchService)
        mock.fetch_multiple_users_activity_async = AsyncMock()
        return mock

    @pytest.fixture
    def sample_activities(self):
        """Create sample user activities."""
        return [
            UserJiraActivity.from_issues(
                user_email=f"user{i}@example.com",
                non_customer_issues=[],
                customer_issues=[],
                time_range=("2026-01-01", "2026-01-10")
            )
            for i in range(3)
        ]

    @pytest.mark.asyncio
    async def test_callback_receives_started_stage(
        self, mock_fetch_service, sample_activities
    ):
        """Verify callback receives STARTED stage at beginning."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = sample_activities
        mock_callback = MagicMock()
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(
            user_list=["user0@example.com", "user1@example.com", "user2@example.com"]
        )
        
        await service.summarize_activity_async(request, on_progress=mock_callback)
        
        # First call should be STARTED
        first_call = mock_callback.call_args_list[0]
        update = first_call[0][0]
        assert update.stage == ProgressStage.STARTED
        assert update.total_items == 3

    @pytest.mark.asyncio
    async def test_callback_receives_completed_stage(
        self, mock_fetch_service, sample_activities
    ):
        """Verify callback receives COMPLETED stage at end."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = sample_activities
        mock_callback = MagicMock()
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(user_list=["user@example.com"])
        
        await service.summarize_activity_async(request, on_progress=mock_callback)
        
        # Last call should be COMPLETED
        last_call = mock_callback.call_args_list[-1]
        update = last_call[0][0]
        assert update.stage == ProgressStage.COMPLETED
        assert update.progress_percent == 100.0

    @pytest.mark.asyncio
    async def test_callback_receives_summarizing_progress(
        self, mock_fetch_service, sample_activities
    ):
        """Verify callback receives SUMMARIZING updates for each user."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = sample_activities
        mock_callback = MagicMock()
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest()
        
        await service.summarize_activity_async(request, on_progress=mock_callback)
        
        # Check SUMMARIZING calls
        summarizing_calls = [
            c for c in mock_callback.call_args_list
            if c[0][0].stage == ProgressStage.SUMMARIZING
        ]
        assert len(summarizing_calls) == 3  # One per user

    @pytest.mark.asyncio
    async def test_callback_receives_failed_on_error(self, mock_fetch_service):
        """Verify callback receives FAILED stage on error."""
        mock_fetch_service.fetch_multiple_users_activity_async.side_effect = Exception(
            "Connection failed"
        )
        mock_callback = MagicMock()
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(user_list=["user@example.com"])
        
        with pytest.raises(Exception, match="Connection failed"):
            await service.summarize_activity_async(request, on_progress=mock_callback)
        
        # Check FAILED call
        failed_calls = [
            c for c in mock_callback.call_args_list
            if c[0][0].stage == ProgressStage.FAILED
        ]
        assert len(failed_calls) == 1
        assert "Connection failed" in failed_calls[0][0][0].error

    @pytest.mark.asyncio
    async def test_callback_exception_does_not_interrupt_processing(
        self, mock_fetch_service, sample_activities
    ):
        """Verify callback exceptions don't interrupt main processing."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = sample_activities
        
        # Callback that raises exception
        def failing_callback(update: ProgressUpdate):
            raise RuntimeError("Callback error")
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest()
        
        # Should complete without raising
        response = await service.summarize_activity_async(
            request, on_progress=failing_callback
        )
        
        assert response is not None
        assert response.success is True

    @pytest.mark.asyncio
    async def test_no_callback_works_correctly(
        self, mock_fetch_service, sample_activities
    ):
        """Verify service works without callback (None)."""
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = sample_activities
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest()
        
        # Should work without callback
        response = await service.summarize_activity_async(request, on_progress=None)
        
        assert response is not None
        assert response.total_users == 3

    def test_sync_wrapper_passes_callback(self, mock_fetch_service, sample_activities):
        """Verify sync wrapper correctly passes callback to async method."""
        mock_fetch_service.fetch_multiple_users_activity_async = AsyncMock(
            return_value=sample_activities
        )
        mock_callback = MagicMock()
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest()
        
        # Call sync method with callback
        response = service.summarize_activity(request, on_progress=mock_callback)
        
        # Callback should have been called
        assert mock_callback.called
        assert response is not None


class TestProgressUpdateModel:
    """Tests for ProgressUpdate dataclass."""

    def test_started_factory(self):
        """Test ProgressUpdate.started factory method."""
        update = ProgressUpdate.started(10, "Starting task")
        
        assert update.stage == ProgressStage.STARTED
        assert update.progress_percent == 0.0
        assert update.total_items == 10
        assert update.message == "Starting task"

    def test_fetching_factory_calculates_progress(self):
        """Test ProgressUpdate.fetching calculates correct progress."""
        update = ProgressUpdate.fetching(
            current_item=5,
            total_items=10,
            current_user="user@example.com"
        )
        
        assert update.stage == ProgressStage.FETCHING
        assert update.progress_percent == 25.0  # 5/10 * 50%
        assert update.current_user == "user@example.com"

    def test_summarizing_factory_calculates_progress(self):
        """Test ProgressUpdate.summarizing calculates correct progress."""
        update = ProgressUpdate.summarizing(
            current_item=5,
            total_items=10,
            current_user="user@example.com"
        )
        
        assert update.stage == ProgressStage.SUMMARIZING
        assert update.progress_percent == 75.0  # 50 + (5/10 * 50%)

    def test_completed_factory(self):
        """Test ProgressUpdate.completed factory method."""
        update = ProgressUpdate.completed(
            total_items=10,
            metadata={'extra': 'data'}
        )
        
        assert update.stage == ProgressStage.COMPLETED
        assert update.progress_percent == 100.0
        assert update.metadata == {'extra': 'data'}

    def test_failed_factory(self):
        """Test ProgressUpdate.failed factory method."""
        update = ProgressUpdate.failed("Error message", "user@example.com")
        
        assert update.stage == ProgressStage.FAILED
        assert update.error == "Error message"
        assert update.current_user == "user@example.com"

    def test_to_dict_serialization(self):
        """Test ProgressUpdate.to_dict for Celery meta."""
        update = ProgressUpdate.fetching(
            current_item=2,
            total_items=5,
            current_user="user@example.com"
        )
        
        result = update.to_dict()
        
        assert result['stage'] == 'FETCHING'
        assert result['progress_percent'] == 20.0
        assert result['current_user'] == 'user@example.com'
        assert 'error' in result
```

### 7.3 Edge Case Tests

```python
# qm_app/services/jira_service/tests/test_jira_activity_summary_edge_cases.py

import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock

from qm_app.services.jira_service.jira_activity_summary_service import (
    JiraActivitySummaryService
)
from qm_app.services.jira_service.jira_fetch_service import JiraFetchService
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity
)


class TestEdgeCases:
    """Edge case tests for integration layer."""

    @pytest.fixture
    def mock_fetch_service(self):
        mock = MagicMock(spec=JiraFetchService)
        mock.fetch_multiple_users_activity_async = AsyncMock()
        return mock

    @pytest.mark.asyncio
    async def test_handles_fetch_service_error(self, mock_fetch_service):
        """Verify graceful handling when fetch service raises error."""
        mock_fetch_service.fetch_multiple_users_activity_async.side_effect = Exception(
            "Connection failed"
        )
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(user_list=["user@example.com"])
        
        with pytest.raises(Exception, match="Connection failed"):
            await service.summarize_activity_async(request)

    @pytest.mark.asyncio
    async def test_handles_partial_fetch_failures(self, mock_fetch_service):
        """Verify partial failures are handled (some users succeed, some fail)."""
        # JiraFetchService handles this internally and returns only successful results
        successful_activity = UserJiraActivity.from_issues(
            user_email="success@example.com",
            non_customer_issues=[],
            customer_issues=[],
            time_range=("", "")
        )
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = [
            successful_activity
        ]
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(
            user_list=["success@example.com", "fail@example.com"]
        )
        
        response = await service.summarize_activity_async(request)
        
        # Should only contain successful user
        assert response.total_users == 1
        assert response.user_summaries[0].user_email == "success@example.com"

    @pytest.mark.asyncio
    async def test_large_user_list_uses_concurrency(self, mock_fetch_service):
        """Verify large user lists leverage async concurrency."""
        # Create 100 user activities
        activities = [
            UserJiraActivity.from_issues(
                user_email=f"user{i}@example.com",
                non_customer_issues=[],
                customer_issues=[],
                time_range=("", "")
            )
            for i in range(100)
        ]
        mock_fetch_service.fetch_multiple_users_activity_async.return_value = activities
        
        service = JiraActivitySummaryService(fetch_service=mock_fetch_service)
        request = JiraActivitySummaryRequest(
            user_list=[f"user{i}@example.com" for i in range(100)]
        )
        
        response = await service.summarize_activity_async(request)
        
        # Verify all users processed
        assert response.total_users == 100
        # Verify batch method was used (concurrency handled by JiraFetchService)
        mock_fetch_service.fetch_multiple_users_activity_async.assert_called_once()
```

---

## 8. Implementation Checklist (Part 2: Integration)

### Service Orchestration
- [ ] Create `JiraActivitySummaryService` class
- [ ] Implement `__init__` with dependency injection for `JiraFetchService`
- [ ] Implement `summarize_activity_async` (main entry point with callback support)
- [ ] Implement `summarize_activity` (sync wrapper using `async_to_sync`)
- [ ] Implement `_fetch_all_user_activity_async` (delegate to `JiraFetchService`)
- [ ] Implement `_fetch_single_user_activity_async` (single user fetch)
- [ ] Implement `_generate_summaries_async` (stub for Part 3)
- [ ] Implement `_build_response` (aggregate results)
- [ ] Implement `_notify_progress` (safe callback invocation)

### Callback & Progress Models
- [ ] Add `ProgressStage` enum (STARTED, FETCHING, SUMMARIZING, COMPLETED, FAILED)
- [ ] Add `ProgressUpdate` dataclass with factory methods
- [ ] Implement `ProgressUpdate.started()` factory
- [ ] Implement `ProgressUpdate.fetching()` factory with progress calculation
- [ ] Implement `ProgressUpdate.summarizing()` factory with progress calculation
- [ ] Implement `ProgressUpdate.completed()` factory
- [ ] Implement `ProgressUpdate.failed()` factory
- [ ] Implement `ProgressUpdate.to_dict()` for Celery meta serialization
- [ ] Add `ProgressCallback` type alias
- [ ] Add `OptionalProgressCallback` type alias
- [ ] Add `ProgressCallbackProtocol` for documentation

### Data Models
- [ ] Add `UserActivitySummary` dataclass
- [ ] Add `JiraActivitySummaryResponse` dataclass
- [ ] Implement `from_error` factory method
- [ ] Implement `from_activity` factory method
- [ ] Implement `from_summaries` factory method
- [ ] Implement `to_dict` and `to_json` serialization

### Celery Integration
- [ ] Create `summarize_jira_activity_task` Celery task
- [ ] Create `summarize_jira_activity_async_task` async Celery task
- [ ] Implement progress callback in Celery tasks
- [ ] Add task status API endpoint

### Integration Testing
- [ ] Test service initialization with mock `JiraFetchService`
- [ ] Test `summarize_activity_async` delegates to fetch service
- [ ] Test response aggregation (counts, metrics)
- [ ] Test partial failure handling
- [ ] Test empty user list scenario
- [ ] Test sync wrapper calls async method

### Callback Testing
- [ ] Test callback receives STARTED stage
- [ ] Test callback receives FETCHING progress
- [ ] Test callback receives SUMMARIZING progress
- [ ] Test callback receives COMPLETED stage
- [ ] Test callback receives FAILED on error
- [ ] Test callback exception doesn't interrupt processing
- [ ] Test service works without callback (None)
- [ ] Test sync wrapper passes callback correctly
- [ ] Test ProgressUpdate factory methods
- [ ] Test ProgressUpdate.to_dict serialization

---

## 9. File Structure

```
config/
└── jira_service.yaml                             # YAML configuration

qm_app/
├── tasks/
│   └── jira_activity_tasks.py                    # Celery tasks (NEW)
├── urls/
│   └── jira_activity_urls.py                     # API URLs including task status
└── views/
    └── jira_activity_views.py                    # API views including task status

qm_app/services/jira_service/
├── jira_fetch_service.py                         # Data fetching (Part 1 - EXISTING)
├── jira_activity_summary_service.py              # Integration layer (Part 2 - NEW)
├── models/
│   ├── __init__.py                               # Model exports
│   ├── jira_activity_config_models.py            # Configuration models
│   └── jira_activity_summary_models.py           # Data models (ADD callback types)
│       # ADD: ProgressStage enum
│       # ADD: ProgressUpdate dataclass
│       # ADD: ProgressCallback type alias
│       # ADD: OptionalProgressCallback type alias
│       # ADD: ProgressCallbackProtocol
│       # ADD: UserActivitySummary dataclass
│       # ADD: JiraActivitySummaryResponse dataclass
├── utils/
│   ├── timezone_utils.py                         # Timezone utilities
│   └── issue_accessor.py                         # Issue/Comment accessors
├── tests/
│   ├── test_jira_activity_summary_models.py      # Data model tests
│   ├── test_jira_fetch_service.py                # Fetch service tests (Part 1)
│   ├── test_jira_activity_summary_service.py     # Integration tests (Part 2 - NEW)
│   ├── test_jira_activity_summary_callbacks.py   # Callback tests (Part 2 - NEW)
│   └── test_jira_activity_summary_edge_cases.py  # Edge case tests (NEW)
└── docs/
    └── jira_activity_summary/
        ├── 01_JIRA_Fetch_Service_DESIGN.md       # Part 1: Fetching
        ├── 02_JIRA_Fetch_Integration_DESIGN.md   # Part 2: Integration (this doc)
        ├── 03_LLM_SUMMARY_ANALYSIS_DESIGN.md     # Part 3: LLM
        └── JIRA_FETCH_SERVICE_README.md          # User guide

static/jira_activity/js/
├── services/
│   └── task-polling.js                           # Task status polling (NEW)
└── components/
    └── progress-tracker.js                       # Progress UI component
```

---

## 10. Dependencies

### 10.1 Existing Services (Reuse)

| Service               | Purpose                                        | Integration Pattern            |
| --------------------- | ---------------------------------------------- | ------------------------------ |
| `JiraFetchService`    | Fetch user activity (async)                    | Dependency injection           |
| `TeamOwnerService`    | Load default users                             | Used by JiraFetchService       |
| `JiraSearchService`   | Execute JQL queries                            | Used by JiraFetchService       |
| `ConfigurationService`| Load YAML configuration                        | Shared configuration           |

### 10.2 Async Patterns

| Pattern               | Usage                                          |
| --------------------- | ---------------------------------------------- |
| `asyncio.gather`      | Parallel JQL queries (in JiraFetchService)     |
| `asyncio.Semaphore`   | Concurrency control (in JiraFetchService)      |
| `sync_to_async`       | Wrap sync Jira API calls                       |
| `async_to_sync`       | Sync wrapper for async service methods         |

### 10.3 Configuration Models

| Model                          | Source                                              |
| ------------------------------ | --------------------------------------------------- |
| `JiraActivitySummaryConfig`    | `jira_service/models/jira_activity_config_models`   |
| `JiraActivityFetchingConfig`   | Contains `max_concurrent_requests` for Semaphore    |

### 10.4 Callback Types

| Type                           | Description                                         |
| ------------------------------ | --------------------------------------------------- |
| `ProgressCallback`             | Callable[[ProgressUpdate], None]                    |
| `OptionalProgressCallback`     | Optional[ProgressCallback]                          |
| `ProgressCallbackProtocol`     | Protocol for type hinting callbacks                 |

---

## 11. Success Criteria (Part 2: Integration)

### Core Functionality
- [ ] `JiraActivitySummaryService` delegates all fetching to `JiraFetchService`
- [ ] All fetch operations use async methods (`fetch_user_activity_async`, `fetch_multiple_users_activity_async`)
- [ ] Concurrency control is handled by `JiraFetchService` via Semaphore
- [ ] Response correctly aggregates counts from all users
- [ ] Partial failures are handled gracefully
- [ ] Sync wrapper works correctly with `async_to_sync`

### Callback Integration
- [ ] Main entry point (`summarize_activity_async`) accepts optional `on_progress` callback
- [ ] Sync wrapper (`summarize_activity`) passes callback to async method
- [ ] Callback receives STARTED stage at beginning of processing
- [ ] Callback receives FETCHING progress for each user
- [ ] Callback receives SUMMARIZING progress for each user
- [ ] Callback receives COMPLETED stage at end of processing
- [ ] Callback receives FAILED stage on error with error message
- [ ] Callback exceptions are caught and logged (don't interrupt processing)
- [ ] Service works correctly without callback (None)

### Celery Integration
- [ ] Celery task correctly creates progress callback
- [ ] Task state updates reflect processing stages
- [ ] Task status API returns progress information
- [ ] Async Celery task works correctly

### Testing
- [ ] All unit tests pass
- [ ] Integration tests pass with mocked `JiraFetchService`
- [ ] Callback tests pass with various scenarios
- [ ] ProgressUpdate model tests pass

---

## Appendix A: Async Flow Diagram with Callbacks

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                  summarize_activity_async(request, on_progress)              │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │  → on_progress(STARTED, 0%, "Starting Jira activity summary")          │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │  await fetch_service.fetch_multiple_users_activity_async(request)      │ │
│  │                                                                        │ │
│  │  ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │  │  Semaphore(max_concurrent_requests)                              │ │ │
│  │  │                                                                  │ │ │
│  │  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │ │ │
│  │  │  │ User 1      │  │ User 2      │  │ User 3      │  ...         │ │ │
│  │  │  │ → FETCHING  │  │ → FETCHING  │  │ → FETCHING  │              │ │ │
│  │  │  │   10%       │  │   20%       │  │   30%       │              │ │ │
│  │  │  │             │  │             │  │             │              │ │ │
│  │  │  │ asyncio.    │  │ asyncio.    │  │ asyncio.    │              │ │ │
│  │  │  │ gather(     │  │ gather(     │  │ gather(     │              │ │ │
│  │  │  │  non_cust,  │  │  non_cust,  │  │  non_cust,  │              │ │ │
│  │  │  │  customer   │  │  customer   │  │  customer   │              │ │ │
│  │  │  │ )           │  │ )           │  │ )           │              │ │ │
│  │  │  └─────────────┘  └─────────────┘  └─────────────┘              │ │ │
│  │  │                                                                  │ │ │
│  │  └──────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                        │ │
│  │  Returns: List[UserJiraActivity]                                       │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │  await _generate_summaries_async(user_activities, on_progress)         │ │
│  │                                                                        │ │
│  │  for each user:                                                        │ │
│  │    → on_progress(SUMMARIZING, 50% + N%, user_email)                    │ │
│  │    summary = await generate_llm_summary(activity)                      │ │
│  │                                                                        │ │
│  │  (Part 3: LLM Integration)                                             │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │  → on_progress(COMPLETED, 100%, metadata={totals})                     │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
│  Returns: JiraActivitySummaryResponse                                        │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │  ON ERROR:                                                             │ │
│  │  → on_progress(FAILED, error_message)                                  │ │
│  │  raise                                                                 │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Appendix B: Celery Task State Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Celery Task State Transitions                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  PENDING ────────────────────────────────────────────────────────────────┐  │
│     │                                                                    │  │
│     ▼                                                                    │  │
│  STARTED ─── "Starting Jira activity summary"                            │  │
│     │        meta: {total_items: N, progress_percent: 0}                 │  │
│     │                                                                    │  │
│     ▼                                                                    │  │
│  FETCHING ── "Fetching activity for user@example.com (1/N)"              │  │
│     │        meta: {current_user: "...", progress_percent: 10-50}        │  │
│     │        (updates for each user)                                     │  │
│     │                                                                    │  │
│     ▼                                                                    │  │
│  SUMMARIZING "Summarizing activity for user@example.com (1/N)"           │  │
│     │         meta: {current_user: "...", progress_percent: 50-99}       │  │
│     │         (updates for each user)                                    │  │
│     │                                                                    │  │
│     ▼                                                                    │  │
│  SUCCESS ─── "Completed summary for N users"                             │  │
│              result: JiraActivitySummaryResponse.to_dict()               │  │
│                                                                          │  │
│  ─────────────────────────────────────────────────────────────────────── │  │
│                                                                          │  │
│  At any point:                                                           │  │
│     │                                                                    │  │
│     ▼                                                                    │  │
│  FAILURE ─── "Failed: {error_message}"                                   │  │
│              meta: {error: "...", current_user: "..."}                   │  │
│                                                                          │  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Appendix C: Progress Percentage Calculation

```
Progress is divided into two phases:

Phase 1: FETCHING (0% - 50%)
  progress = (current_user / total_users) * 50%
  
  Example with 4 users:
    User 1 complete: 12.5%
    User 2 complete: 25.0%
    User 3 complete: 37.5%
    User 4 complete: 50.0%

Phase 2: SUMMARIZING (50% - 100%)
  progress = 50% + (current_user / total_users) * 50%
  
  Example with 4 users:
    User 1 complete: 62.5%
    User 2 complete: 75.0%
    User 3 complete: 87.5%
    User 4 complete: 100.0%

Stages:
  STARTED     → 0%
  FETCHING    → 0% to 50%
  SUMMARIZING → 50% to 100%
  COMPLETED   → 100%
  FAILED      → (preserves last progress)
```
