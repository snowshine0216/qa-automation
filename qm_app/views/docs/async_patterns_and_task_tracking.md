# Django Views - Async Patterns & Task Tracking Analysis

## Executive Summary

This document provides a comprehensive analysis of async view patterns, task tracking implementations, and best practices in the Django views layer. It focuses on three critical areas:

1. **Async Django Views** - Proper patterns for async/await in Django
2. **Task Tracking** - WebSocket vs Polling vs Custom implementations
3. **Future Enhancements** - Code deduplication, generalization, and best practices

---

## Part 1: Async Django View Patterns

### Current Implementation Analysis

The codebase demonstrates **three distinct patterns** for handling async operations in Django:

#### Pattern 1: Pure Async Views (✅ Best Practice)

**Location**: `async_views_example.py`

```python
async def async_api_view(request):
    """Pure async view - no sync_to_async needed for async operations"""
    url = request.GET.get('url')
    
    # Direct async call - no wrapper needed
    data = await fetch_data_from_api(url)
    
    return JsonResponse({"data": data})
```

**Characteristics**:
- Function defined with `async def`
- Uses `await` for async operations
- No `sync_to_async` wrappers for async functions
- Ideal for I/O-bound operations (API calls, database queries)

**When to Use**:
- Making external API calls
- Performing async database operations
- Handling concurrent requests
- Long-running I/O operations

---

#### Pattern 2: Hybrid Async Views (⚠️ Common but Problematic)

**Location**: `aba_analysis.py`, `user_management.py`, `android_result.py`

```python
async def aba_test_analysis(request):
    """Async view that wraps sync Django operations"""
    
    # ❌ ANTI-PATTERN: Wrapping sync ORM calls
    latest_branches = await sync_to_async(get_latest_branches_with_retry)()
    
    # ❌ ANTI-PATTERN: Wrapping render
    return await sync_to_async(render)(request, 'template.html', context)
```

**Problems**:
1. **Thread Pool Overhead**: Each `sync_to_async` call uses a thread from the pool
2. **No Real Concurrency**: Sync operations block threads anyway
3. **Memory Overhead**: More threads = more memory
4. **Complexity**: Harder to debug and maintain

**Why It Exists**:
- Django ORM is not fully async-native
- Template rendering is synchronous
- Legacy code migration

---

#### Pattern 3: Async Wrappers for Common Operations (🔧 Utility Pattern)

**Location**: `common.py`

```python
from asgiref.sync import sync_to_async

# Pre-create async versions of commonly used sync functions
async_get_object_or_404 = sync_to_async(get_object_or_404)
async_messages_success = sync_to_async(messages.success)
async_safe_cache_get = sync_to_async(safe_cache_get)

# Custom async render with datetime handling
async def async_render(request, template_name, context=None, **kwargs):
    """Async wrapper for render with context processing"""
    # Process context (handle datetime conversions)
    safe_context = process_context(context)
    
    # Wrap render call
    return await sync_to_async(render)(request, template_name, safe_context, **kwargs)
```

**Benefits**:
- Centralized async wrappers
- Consistent error handling
- Reusable across views
- Easier to optimize later

**Issues**:
- Still uses thread pool
- Doesn't solve fundamental sync/async mismatch

---

### Critical Issues in Current Async Implementation

#### Issue 1: Excessive `sync_to_async` Usage

**Example from `user_management.py`**:

```python
async def user_management(request):
    # ❌ Each call spawns a thread
    users_data = await sync_to_async(list)(
        User.objects.select_related('profile')
        .values('id', 'username', 'email', ...)[:100]
    )
    
    total_users = await sync_to_async(User.objects.count)()
    total_admins = await sync_to_async(
        User.objects.filter(profile__role='admin').count
    )()
    total_guests = await sync_to_async(
        User.objects.filter(profile__role='guest').count
    )()
```

**Problems**:
- 4 separate thread pool calls
- No concurrency benefit (sequential execution)
- High overhead for simple queries

**Better Approach**:

```python
async def user_management(request):
    # Option 1: Use Django's async ORM (Django 4.1+)
    users_data = await User.objects.select_related('profile').values(
        'id', 'username', 'email', ...
    )[:100]
    
    # Option 2: Batch sync operations in single thread
    def get_all_data():
        return {
            'users': list(User.objects.select_related('profile').values(...)[:100]),
            'total_users': User.objects.count(),
            'total_admins': User.objects.filter(profile__role='admin').count(),
            'total_guests': User.objects.filter(profile__role='guest').count(),
        }
    
    data = await sync_to_async(get_all_data)()
    users_data = data['users']
    total_users = data['total_users']
    # ...
```

---

#### Issue 2: Async Views with No Async Operations

**Example from `android_result.py`**:

```python
async def android_main(request: HttpRequest) -> HttpResponse:
    """Async view that does mostly sync work"""
    
    # All sync operations wrapped unnecessarily
    suites = await _load_suites_from_json()
    results = await _get_latest_results()
    
    # Sync render wrapped
    return await sync_to_async(render)(request, 'template.html', context)
```

**Problem**: No actual async benefit - should be a regular sync view

**Fix**:

```python
def android_main(request: HttpRequest) -> HttpResponse:
    """Regular sync view - simpler and more efficient"""
    suites = _load_suites_from_json()  # Sync call
    results = _get_latest_results()     # Sync call
    return render(request, 'template.html', context)
```

**Rule of Thumb**: Only use `async def` if you have **genuine async operations** (API calls, async DB, etc.)

---

#### Issue 3: Connection Retry Logic in Async Context

**Example from `aba_analysis.py`**:

```python
def get_latest_branches_with_retry(max_retries=3):
    """Sync function with retry logic"""
    for attempt in range(max_retries):
        try:
            connection.ensure_connection()
            result = list(ABABuildResult.objects.order_by('-branch')
                         .distinct('branch').values_list('branch', flat=True)[:3])
            return result
        except Exception as e:
            if is_connection_error and attempt < max_retries - 1:
                connection.close()
                continue
            raise

# Called from async view
latest_branches = await sync_to_async(get_latest_branches_with_retry)()
```

**Problems**:
1. Retry logic in sync function
2. Connection management in sync context
3. Wrapped in async unnecessarily

**Better Approach**:

```python
# Use tenacity for retry logic
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
async def get_latest_branches():
    """Async function with automatic retry"""
    # Use Django's async ORM (Django 4.1+)
    branches = await ABABuildResult.objects.order_by('-branch')\
        .distinct('branch').values_list('branch', flat=True)[:3]
    return list(branches)

# Or use sync view if no async operations
def aba_test_analysis(request):
    """Regular sync view"""
    latest_branches = get_latest_branches_sync()  # Sync version
    return render(request, 'template.html', context)
```

---

### Best Practices for Async Django Views

#### ✅ DO: Use Async for I/O-Bound Operations

```python
async def fetch_external_data(request):
    """Good use of async - external API calls"""
    async with httpx.AsyncClient() as client:
        # Concurrent API calls
        tasks = [
            client.get('https://api1.example.com/data'),
            client.get('https://api2.example.com/data'),
            client.get('https://api3.example.com/data'),
        ]
        responses = await asyncio.gather(*tasks)
    
    return JsonResponse({'results': [r.json() for r in responses]})
```

#### ✅ DO: Batch Sync Operations

```python
async def user_dashboard(request):
    """Batch sync operations in single thread"""
    def get_dashboard_data():
        # All sync operations in one function
        return {
            'users': User.objects.all()[:100],
            'stats': calculate_stats(),
            'recent_activity': get_recent_activity(),
        }
    
    data = await sync_to_async(get_dashboard_data)()
    return JsonResponse(data)
```

#### ✅ DO: Use Django's Async ORM (Django 4.1+)

```python
async def get_users(request):
    """Use native async ORM"""
    users = await User.objects.filter(is_active=True).values('id', 'username')
    return JsonResponse({'users': list(users)})
```

#### ❌ DON'T: Use Async for CPU-Bound Operations

```python
# ❌ BAD: Async doesn't help CPU-bound work
async def process_large_dataset(request):
    data = await sync_to_async(heavy_computation)(large_dataset)
    return JsonResponse({'result': data})

# ✅ GOOD: Use Celery for CPU-bound work
def process_large_dataset(request):
    task = heavy_computation_task.delay(large_dataset)
    return JsonResponse({'task_id': task.id})
```

#### ❌ DON'T: Wrap Every Sync Call

```python
# ❌ BAD: Unnecessary async wrapping
async def simple_view(request):
    user = await sync_to_async(get_object_or_404)(User, pk=1)
    return await sync_to_async(render)(request, 'template.html', {'user': user})

# ✅ GOOD: Just use sync view
def simple_view(request):
    user = get_object_or_404(User, pk=1)
    return render(request, 'template.html', {'user': user})
```

---

## Part 2: Task Tracking Implementations

The codebase demonstrates **three different task tracking approaches**:

### Approach 1: WebSocket-Based Tracking (🔌 Real-Time)

**Location**: `aws_views/consumers.py`

**Implementation**:

```python
from channels.generic.websocket import AsyncWebsocketConsumer

class AWSTaskConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for real-time task updates"""
    
    async def connect(self):
        self.task_id = self.scope['url_route']['kwargs']['task_id']
        self.room_group_name = f'aws_task_{self.task_id}'
        
        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()
    
    async def task_progress(self, event):
        """Receive progress updates from channel layer"""
        await self.send(text_data=json.dumps({
            'type': 'progress',
            'message': event['message'],
            'progress': event.get('progress'),
            'status': event.get('status', 'running'),
        }))
```

**Sending Updates**:

```python
from channels.layers import get_channel_layer

async def process_task(task_id):
    channel_layer = get_channel_layer()
    
    for i in range(100):
        # Do work...
        
        # Send progress update
        await channel_layer.group_send(
            f'aws_task_{task_id}',
            {
                'type': 'task_progress',
                'message': f'Processing item {i}',
                'progress': i,
                'task_id': task_id
            }
        )
```

**Pros**:
- ✅ Real-time updates (no polling)
- ✅ Bidirectional communication
- ✅ Low latency
- ✅ Efficient for frequent updates

**Cons**:
- ❌ Requires Redis/channel layer
- ❌ More complex deployment
- ❌ Connection management overhead
- ❌ Doesn't work well with load balancers (sticky sessions needed)

---

### Approach 2: Polling-Based Tracking (📊 Simple & Reliable)

**Location**: `visual_diff_views/views.py`

**Implementation**:

```python
# In-memory storage (fallback)
_task_status = {}

def _store_task_status(task_id, status, progress=0, message='', error=None):
    """Store task status in cache and memory"""
    status_data = {
        'status': status,
        'progress': progress,
        'message': message,
        'error': error
    }
    _task_status[task_id] = status_data
    
    if CACHE_AVAILABLE:
        cache.set(f'task_status_{task_id}', status_data, 3600)

# Polling endpoint
class VisualDiffTaskStatusView(View):
    def get(self, request, task_id):
        """Poll for task status"""
        status_data = _get_task_status(task_id)
        
        if status_data['status'] == 'completed':
            result_data = _get_task_result(task_id)
            return JsonResponse({
                'status': 'completed',
                'progress': 100,
                'report': result_data
            })
        
        return JsonResponse(status_data)
```

**Frontend Polling**:

```javascript
async function pollTaskStatus(taskId) {
    const response = await fetch(`/task-status/${taskId}/`);
    const data = await response.json();
    
    updateProgress(data.progress, data.message);
    
    if (data.status === 'running') {
        setTimeout(() => pollTaskStatus(taskId), 2000);  // Poll every 2s
    }
}
```

**Pros**:
- ✅ Simple implementation
- ✅ No special infrastructure needed
- ✅ Works with any load balancer
- ✅ Easy to debug
- ✅ Stateless (can use any server)

**Cons**:
- ❌ Higher latency (polling interval)
- ❌ More HTTP requests
- ❌ Wasted requests when no updates
- ❌ Not real-time

---

### Approach 3: Database-Based Tracking (💾 Persistent)

**Location**: `services/aba_v2/async_job_tracker.py`

**Implementation**:

```python
class AsyncJobTracker:
    """Context manager for tracking async job statistics"""
    
    def __init__(self, job_name: str, async_mode: bool = False):
        self.job_name = job_name
        self.async_mode = async_mode
        self.job = None
        self.created_count = 0
        self.updated_count = 0
        self.error_count = 0
    
    def __enter__(self):
        if self.async_mode:
            self._create_job()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.async_mode and self.job:
            self._finalize_job(exc_type is not None)
    
    def _create_job(self):
        """Create job record in database"""
        AsyncJob = _get_async_job_model()
        self.job = AsyncJob.objects.create(
            job_name=f"{self.job_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            status='running',
            start_time=datetime.now()
        )
    
    def increment_created(self, count=1):
        """Update created count"""
        self.created_count += count
        if self.job:
            self.job.created_cnt = self.created_count
            self.job.save(update_fields=['created_cnt'])
    
    def _finalize_job(self, has_error=False):
        """Finalize job with final statistics"""
        if self.job:
            self.job.status = 'failed' if has_error else 'completed'
            self.job.end_time = datetime.now()
            self.job.created_cnt = self.created_count
            self.job.updated_cnt = self.updated_count
            self.job.error_cnt = self.error_count
            self.job.save()
```

**Usage**:

```python
@track_async_job("sync_builds")
def sync_builds(async_mode=False):
    """Function with automatic job tracking"""
    # Job automatically created and tracked
    results = process_builds()
    return results

# Or manual usage
with AsyncJobTracker("sync_builds", async_mode=True) as tracker:
    for item in items:
        process_item(item)
        tracker.increment_created()
```

**Pros**:
- ✅ Persistent tracking (survives restarts)
- ✅ Historical data
- ✅ Queryable (can analyze past jobs)
- ✅ Automatic statistics
- ✅ Works with Celery tasks

**Cons**:
- ❌ Database overhead
- ❌ Not real-time (need to poll DB)
- ❌ Requires database writes
- ❌ Can't push updates to frontend

---

### Comparison Matrix

| Feature | WebSocket | Polling | Database |
|---------|-----------|---------|----------|
| **Real-time** | ✅ Yes | ❌ No (2-5s delay) | ❌ No |
| **Infrastructure** | ❌ Redis + Channels | ✅ None | ✅ Just DB |
| **Deployment** | ❌ Complex | ✅ Simple | ✅ Simple |
| **Load Balancer** | ⚠️ Needs sticky sessions | ✅ Any | ✅ Any |
| **Persistence** | ❌ No | ⚠️ Cache (TTL) | ✅ Yes |
| **Historical Data** | ❌ No | ❌ No | ✅ Yes |
| **Scalability** | ⚠️ Connection limits | ✅ Good | ✅ Good |
| **Debugging** | ❌ Hard | ✅ Easy | ✅ Easy |
| **Client Complexity** | ⚠️ WebSocket handling | ✅ Simple HTTP | ✅ Simple HTTP |

---

## Part 3: Code Duplication & Generalization

### Problem 1: Duplicated Task Tracking Logic

**Current State**: Each service implements its own tracking

```python
# visual_diff_views/views.py
_task_status = {}
_task_results = {}

def _store_task_status(task_id, status, progress, message, error):
    # Implementation

# aws_views/views.py  
# Similar implementation...

# aba_views/views.py
# Similar implementation...
```

**Solution**: Unified Task Tracker Service

```python
# qm_app/services/task_tracker/tracker.py

from enum import Enum
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

@dataclass
class TaskUpdate:
    """Immutable task update"""
    status: TaskStatus
    progress: int  # 0-100
    message: str
    timestamp: datetime
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class TaskTracker:
    """
    Unified task tracking service.
    
    Supports multiple backends:
    - Memory (development)
    - Redis (production)
    - Database (persistent)
    - WebSocket (real-time)
    """
    
    def __init__(self, backend='redis', ttl=3600):
        self.backend = self._init_backend(backend)
        self.ttl = ttl
    
    def _init_backend(self, backend_type):
        if backend_type == 'redis':
            return RedisBackend()
        elif backend_type == 'database':
            return DatabaseBackend()
        elif backend_type == 'websocket':
            return WebSocketBackend()
        else:
            return MemoryBackend()
    
    async def create_task(self, task_id: str, metadata: Dict = None) -> None:
        """Create a new task"""
        update = TaskUpdate(
            status=TaskStatus.PENDING,
            progress=0,
            message="Task created",
            timestamp=datetime.now(),
            metadata=metadata
        )
        await self.backend.store(task_id, update, ttl=self.ttl)
    
    async def update_progress(
        self,
        task_id: str,
        progress: int,
        message: str,
        status: TaskStatus = TaskStatus.RUNNING
    ) -> None:
        """Update task progress"""
        update = TaskUpdate(
            status=status,
            progress=progress,
            message=message,
            timestamp=datetime.now()
        )
        await self.backend.store(task_id, update, ttl=self.ttl)
        
        # Broadcast to WebSocket if enabled
        if isinstance(self.backend, WebSocketBackend):
            await self.backend.broadcast(task_id, update)
    
    async def complete_task(
        self,
        task_id: str,
        result: Any = None,
        message: str = "Task completed"
    ) -> None:
        """Mark task as completed"""
        update = TaskUpdate(
            status=TaskStatus.COMPLETED,
            progress=100,
            message=message,
            timestamp=datetime.now(),
            metadata={'result': result}
        )
        await self.backend.store(task_id, update, ttl=self.ttl)
    
    async def fail_task(
        self,
        task_id: str,
        error: str,
        message: str = "Task failed"
    ) -> None:
        """Mark task as failed"""
        update = TaskUpdate(
            status=TaskStatus.FAILED,
            progress=0,
            message=message,
            timestamp=datetime.now(),
            error=error
        )
        await self.backend.store(task_id, update, ttl=self.ttl)
    
    async def get_status(self, task_id: str) -> Optional[TaskUpdate]:
        """Get current task status"""
        return await self.backend.retrieve(task_id)
    
    async def cancel_task(self, task_id: str) -> None:
        """Cancel a running task"""
        update = TaskUpdate(
            status=TaskStatus.CANCELLED,
            progress=0,
            message="Task cancelled",
            timestamp=datetime.now()
        )
        await self.backend.store(task_id, update, ttl=self.ttl)

# Context manager for automatic tracking
class TrackedTask:
    """Context manager for automatic task tracking"""
    
    def __init__(
        self,
        task_id: str,
        tracker: TaskTracker,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ):
        self.task_id = task_id
        self.tracker = tracker
        self.progress_callback = progress_callback
    
    async def __aenter__(self):
        await self.tracker.create_task(self.task_id)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            await self.tracker.fail_task(
                self.task_id,
                error=str(exc_val),
                message=f"Task failed: {exc_type.__name__}"
            )
        else:
            await self.tracker.complete_task(self.task_id)
    
    async def update(self, progress: int, message: str):
        """Update progress"""
        await self.tracker.update_progress(self.task_id, progress, message)
        if self.progress_callback:
            self.progress_callback(progress, message)

# Usage example
async def process_data(data_items):
    tracker = TaskTracker(backend='redis')
    task_id = str(uuid.uuid4())
    
    async with TrackedTask(task_id, tracker) as task:
        total = len(data_items)
        
        for i, item in enumerate(data_items):
            # Process item
            result = await process_item(item)
            
            # Update progress
            progress = int((i + 1) / total * 100)
            await task.update(progress, f"Processed {i+1}/{total} items")
    
    return task_id
```

---

### Problem 2: Duplicated Async Wrappers

**Current State**: Each view file creates its own wrappers

```python
# user_management.py
async def user_management(request):
    users = await sync_to_async(list)(User.objects.all())
    
# android_result.py
async def android_main(request):
    results = await sync_to_async(list)(Results.objects.all())
```

**Solution**: Centralized Async ORM Wrapper

```python
# qm_app/utils/async_orm.py

from typing import TypeVar, Generic, List, Optional, Dict, Any
from django.db.models import Model, QuerySet, Manager
from asgiref.sync import sync_to_async

T = TypeVar('T', bound=Model)

class AsyncQuerySet(Generic[T]):
    """Async wrapper for Django QuerySet"""
    
    def __init__(self, queryset: QuerySet[T]):
        self._queryset = queryset
    
    async def all(self) -> List[T]:
        """Get all objects"""
        return await sync_to_async(list)(self._queryset.all())
    
    async def filter(self, **kwargs) -> 'AsyncQuerySet[T]':
        """Filter queryset"""
        filtered = self._queryset.filter(**kwargs)
        return AsyncQuerySet(filtered)
    
    async def get(self, **kwargs) -> T:
        """Get single object"""
        return await sync_to_async(self._queryset.get)(**kwargs)
    
    async def first(self) -> Optional[T]:
        """Get first object"""
        return await sync_to_async(self._queryset.first)()
    
    async def count(self) -> int:
        """Count objects"""
        return await sync_to_async(self._queryset.count)()
    
    async def exists(self) -> bool:
        """Check if any objects exist"""
        return await sync_to_async(self._queryset.exists)()
    
    async def values(self, *fields) -> List[Dict[str, Any]]:
        """Get values as dictionaries"""
        return await sync_to_async(list)(self._queryset.values(*fields))
    
    async def delete(self) -> tuple:
        """Delete objects"""
        return await sync_to_async(self._queryset.delete)()

class AsyncManager(Generic[T]):
    """Async wrapper for Django Manager"""
    
    def __init__(self, manager: Manager[T]):
        self._manager = manager
    
    def all(self) -> AsyncQuerySet[T]:
        return AsyncQuerySet(self._manager.all())
    
    def filter(self, **kwargs) -> AsyncQuerySet[T]:
        return AsyncQuerySet(self._manager.filter(**kwargs))
    
    async def get(self, **kwargs) -> T:
        return await sync_to_async(self._manager.get)(**kwargs)
    
    async def create(self, **kwargs) -> T:
        return await sync_to_async(self._manager.create)(**kwargs)
    
    async def get_or_create(self, **kwargs) -> tuple[T, bool]:
        return await sync_to_async(self._manager.get_or_create)(**kwargs)
    
    async def update_or_create(self, defaults=None, **kwargs) -> tuple[T, bool]:
        return await sync_to_async(self._manager.update_or_create)(
            defaults=defaults, **kwargs
        )
    
    async def count(self) -> int:
        return await sync_to_async(self._manager.count)()

# Usage
from qm_app.models import User
from qm_app.utils.async_orm import AsyncManager

async def get_users():
    users_async = AsyncManager(User.objects)
    
    # Clean async API
    all_users = await users_async.all().all()
    active_users = await users_async.filter(is_active=True).all()
    user_count = await users_async.count()
    
    return all_users
```

---

### Problem 3: Inconsistent Error Handling

**Current State**: Different error handling patterns

```python
# Some views
try:
    result = await process()
except Exception as e:
    logger.error(f"Error: {e}")
    return JsonResponse({'error': str(e)}, status=500)

# Other views
try:
    result = await process()
except SpecificError as e:
    return JsonResponse({'error': 'Specific error'}, status=400)
except Exception as e:
    return JsonResponse({'error': 'General error'}, status=500)
```

**Solution**: Unified Error Handler Decorator

```python
# qm_app/utils/error_handlers.py

from functools import wraps
from typing import Callable, Type, Dict
from django.http import JsonResponse
import logging

logger = logging.getLogger(__name__)

class APIError(Exception):
    """Base API error"""
    status_code = 500
    default_message = "An error occurred"
    
    def __init__(self, message=None, **kwargs):
        self.message = message or self.default_message
        self.extra = kwargs

class ValidationError(APIError):
    status_code = 400
    default_message = "Validation failed"

class NotFoundError(APIError):
    status_code = 404
    default_message = "Resource not found"

class UnauthorizedError(APIError):
    status_code = 401
    default_message = "Unauthorized"

def handle_api_errors(
    error_map: Dict[Type[Exception], Type[APIError]] = None
):
    """
    Decorator for consistent error handling in async views.
    
    Usage:
        @handle_api_errors({
            ValueError: ValidationError,
            KeyError: NotFoundError,
        })
        async def my_view(request):
            # Your code
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(request, *args, **kwargs):
            try:
                return await func(request, *args, **kwargs)
            
            except APIError as e:
                logger.warning(f"API Error in {func.__name__}: {e.message}")
                return JsonResponse({
                    'error': e.message,
                    **e.extra
                }, status=e.status_code)
            
            except Exception as e:
                # Map to API error if configured
                if error_map:
                    for exc_type, api_error_type in error_map.items():
                        if isinstance(e, exc_type):
                            api_error = api_error_type(str(e))
                            logger.warning(f"Mapped error in {func.__name__}: {str(e)}")
                            return JsonResponse({
                                'error': api_error.message
                            }, status=api_error.status_code)
                
                # Unhandled error
                logger.error(f"Unhandled error in {func.__name__}: {str(e)}", exc_info=True)
                return JsonResponse({
                    'error': 'Internal server error',
                    'detail': str(e) if settings.DEBUG else None
                }, status=500)
        
        return wrapper
    return decorator

# Usage
@handle_api_errors({
    ValueError: ValidationError,
    KeyError: NotFoundError,
})
async def my_api_view(request):
    data = request.GET.get('data')
    if not data:
        raise ValidationError("Data parameter is required")
    
    result = await process_data(data)
    return JsonResponse({'result': result})
```

---

## Part 4: Future Enhancements & Best Practices

### Enhancement 1: Migrate to Django 4.2+ Async ORM

**Current**: Heavy use of `sync_to_async`

**Future**: Use native async ORM

```python
# Before (Django 3.x)
async def get_users():
    users = await sync_to_async(list)(User.objects.all())
    count = await sync_to_async(User.objects.count)()
    return users, count

# After (Django 4.2+)
async def get_users():
    users = [user async for user in User.objects.all()]
    count = await User.objects.acount()
    return users, count
```

**Migration Strategy**:
1. Upgrade to Django 4.2+
2. Replace `sync_to_async` with native async ORM
3. Use `async for` for iteration
4. Use `a` prefix methods (`acount`, `aget`, `acreate`, etc.)

---

### Enhancement 2: Implement Celery for Long-Running Tasks

**Problem**: Background threads in views are problematic

**Current**:
```python
def run_analysis():
    loop = asyncio.new_event_loop()
    result = loop.run_until_complete(analyzer.analyze())
    loop.close()

thread = threading.Thread(target=run_analysis)
thread.daemon = True
thread.start()
```

**Better**:
```python
# tasks.py
from celery import shared_task

@shared_task(bind=True)
def analyze_visual_diff_task(self, jenkins_url, options):
    """Celery task for visual diff analysis"""
    # Update task state
    self.update_state(state='PROGRESS', meta={'progress': 0})
    
    # Run analysis
    result = asyncio.run(run_analysis(jenkins_url, options))
    
    return result

# views.py
def start_analysis(request):
    data = json.loads(request.body)
    
    # Start Celery task
    task = analyze_visual_diff_task.delay(
        jenkins_url=data['jenkins_url'],
        options=data
    )
    
    return JsonResponse({
        'task_id': task.id,
        'status': 'started'
    })

# Poll task status
def task_status(request, task_id):
    task = AsyncResult(task_id)
    
    if task.state == 'PROGRESS':
        return JsonResponse({
            'status': 'running',
            'progress': task.info.get('progress', 0)
        })
    elif task.state == 'SUCCESS':
        return JsonResponse({
            'status': 'completed',
            'result': task.result
        })
    else:
        return JsonResponse({
            'status': task.state.lower()
        })
```

**Benefits**:
- Proper task queue
- Distributed processing
- Retry logic
- Task monitoring
- Scalable

---

### Enhancement 3: Unified Task Tracking with Multiple Backends

```python
# qm_app/services/task_tracker/__init__.py

from .tracker import TaskTracker, TrackedTask
from .backends import RedisBackend, DatabaseBackend, WebSocketBackend

# Factory function
def get_task_tracker(backend='auto'):
    """Get appropriate task tracker based on configuration"""
    if backend == 'auto':
        # Auto-detect best backend
        if settings.USE_WEBSOCKETS:
            return TaskTracker(backend='websocket')
        elif settings.REDIS_AVAILABLE:
            return TaskTracker(backend='redis')
        else:
            return TaskTracker(backend='database')
    
    return TaskTracker(backend=backend)

# Usage in views
from qm_app.services.task_tracker import get_task_tracker, TrackedTask

async def start_analysis(request):
    tracker = get_task_tracker()
    task_id = str(uuid.uuid4())
    
    async with TrackedTask(task_id, tracker) as task:
        # Your processing logic
        await task.update(50, "Halfway done")
    
    return JsonResponse({'task_id': task_id})
```

---

### Enhancement 4: Request Context Propagation

**Problem**: Losing request context in async operations

**Solution**: Context variables

```python
from contextvars import ContextVar
from typing import Optional

# Context variables
current_user: ContextVar[Optional['User']] = ContextVar('current_user', default=None)
current_request: ContextVar[Optional['HttpRequest']] = ContextVar('current_request', default=None)

# Middleware to set context
class AsyncContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    
    async def __call__(self, request):
        # Set context
        current_request.set(request)
        if request.user.is_authenticated:
            current_user.set(request.user)
        
        response = await self.get_response(request)
        
        # Clear context
        current_request.set(None)
        current_user.set(None)
        
        return response

# Usage in async functions
async def some_async_function():
    # Access request context without passing it
    user = current_user.get()
    request = current_request.get()
    
    if user:
        logger.info(f"User {user.username} performed action")
```

---

### Enhancement 5: Structured Logging for Async Operations

```python
import structlog
from contextvars import ContextVar

# Request ID context
request_id_var: ContextVar[Optional[str]] = ContextVar('request_id', default=None)

# Configure structlog
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ]
)

logger = structlog.get_logger()

# Middleware to set request ID
class RequestIDMiddleware:
    async def __call__(self, request):
        request_id = str(uuid.uuid4())
        request_id_var.set(request_id)
        
        # Bind to structlog context
        structlog.contextvars.bind_contextvars(request_id=request_id)
        
        response = await self.get_response(request)
        
        structlog.contextvars.unbind_contextvars("request_id")
        return response

# Usage
async def my_view(request):
    logger.info("processing_request", user_id=request.user.id)
    # Automatically includes request_id in logs
```

---

## Summary & Recommendations

### Immediate Actions (High Priority)

1. **Audit Async Views**
   - Identify views that don't need to be async
   - Convert unnecessary async views to sync
   - Batch `sync_to_async` calls where possible

2. **Standardize Task Tracking**
   - Implement unified `TaskTracker` service
   - Migrate all tracking to use common interface
   - Choose: Polling for simplicity, WebSocket for real-time

3. **Centralize Async Utilities**
   - Move async wrappers to `common.py`
   - Create `AsyncQuerySet` wrapper
   - Implement error handling decorators

### Medium-Term Improvements

4. **Migrate to Celery**
   - Replace background threads with Celery tasks
   - Implement proper task queue
   - Add retry logic and monitoring

5. **Upgrade Django**
   - Upgrade to Django 4.2+
   - Use native async ORM
   - Remove `sync_to_async` wrappers

6. **Implement Structured Logging**
   - Add request ID tracking
   - Use structlog for async operations
   - Centralize logging configuration

### Long-Term Enhancements

7. **API Standardization**
   - Implement Django REST Framework
   - Use serializers for validation
   - Standardize error responses

8. **Monitoring & Observability**
   - Add APM (Application Performance Monitoring)
   - Track async operation metrics
   - Monitor task queue health

9. **Testing Infrastructure**
   - Add async view tests
   - Mock external dependencies
   - Test task tracking implementations

---

## Conclusion

The current async implementation shows good understanding of Django's async capabilities but suffers from:

1. **Overuse of async** where sync would be simpler
2. **Fragmented task tracking** across multiple implementations
3. **Code duplication** in async wrappers and error handling

**Recommended Path Forward**:

1. Start with **unified task tracking** (biggest immediate impact)
2. **Audit and simplify** async views (reduce complexity)
3. **Migrate to Celery** for background tasks (proper architecture)
4. **Upgrade Django** and use native async ORM (long-term)

This will result in:
- ✅ Simpler, more maintainable code
- ✅ Better performance
- ✅ Consistent patterns across the codebase
- ✅ Easier debugging and monitoring
