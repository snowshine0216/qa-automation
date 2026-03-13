# AWS Service - Backend Celery Task Refactoring

**Status**: Planned  
**Priority**: High  
**Related**: [Django Conventions](../../../../.cursor/rules/django-conventions.mdc), [Development Workflow](../../../../.cursor/rules/development-workflow.mdc), [Frontend Design](./FRONTEND_CELERY_INTEGRATION.md)

## Overview

This document describes the backend refactoring plan to migrate the AWS Helper Service from synchronous execution to Celery-based background task processing with HTTP polling for progress tracking. This follows the established patterns from the Visual Diff Service implementation.

For frontend integration details, see [FRONTEND_CELERY_INTEGRATION.md](./FRONTEND_CELERY_INTEGRATION.md).

---

## Current Implementation Status

### ✅ Completed Improvements (as of December 2025)

1. **Updated API Integration**: Migrated from Nexus to JFrog DevOps API with proper error handling
   ```python
   def get_latest_version(branch: str, service: str, session: requests.Session) -> str:
       """Uses DevOps API with timeout and structured error handling"""
   ```

2. **Enhanced Download Link Construction**: Supports multiple service types (web-dossier, collabservice-linux, prompt-templates)
   ```python
   def construct_download_link(branch: str, service: str, version: str) -> str:
       """Constructs JFrog download URLs with proper file extensions"""
   ```

3. **Improved Initialization**: Better error handling and progress reporting during setup
   ```python
   class AWSHelperService:
       def __init__(self, env_id, user, pwd, secret='', task_id=''):
           # Proper logging and error handling
           # WebSocket progress reporting via ProgressReporter
   ```

4. **Context Manager Support**: Added `__enter__` and `__exit__` for proper resource cleanup

5. **Unified Upgrade Pattern**: Generic `_upgrade_service_with_link()` method for both Library and Collaboration

### 🔴 Remaining Issues to Address

### 1. Synchronous Execution
The current `AWSHelperService` still executes long-running operations synchronously, blocking the web worker during:
- SSH connections setup (can take 10-30 seconds)
- Script copying (5-10 seconds per server)
- Upgrade operations (5-15 minutes per server)

### 2. No Retry Logic for External API Calls
While error handling improved, there's still no retry logic using `tenacity` for:
- DevOps API calls (`get_latest_version`)
- AWS API calls (`_get_environment_info`)
- HTTP requests in upgrade operations

### 3. No Celery State Integration
Progress reporting needs Celery task state integration for:
- HTTP API polling support
- Task result persistence in Redis
- Better error recovery and monitoring

### 4. No Input Validation
No DRF serializer validation for API request inputs.

### 5. Missing Rate Limiting
AWS operations are resource-intensive but have no rate limiting.

---

## Refactoring Plan

### File Structure (After Refactoring)

```
qm_app/services/aws_service/
├── __init__.py                 # Service exports
├── aws_helper.py               # Core service logic (refactored)
├── tasks.py                    # NEW: Celery tasks
├── serializers.py              # NEW: DRF request serializers
├── constants.py                # NEW: Configuration constants
├── docs/
│   ├── BACKEND_CELERY_REFACTORING.md   # This document
│   └── FRONTEND_CELERY_INTEGRATION.md  # Frontend design
└── scripts/
    └── ... (existing scripts)
```

---

## Implementation Details

### 1. Celery Tasks (`tasks.py`)

Create a new `tasks.py` file with Celery tasks for each AWS operation:

```python
"""
Celery tasks for AWS Helper Service

This module provides Celery task implementations for AWS environment operations
with progress tracking via WebSocket and Celery state management.
"""

import asyncio
from celery import shared_task
from qm_app.services.aws_service.aws_helper import AWSHelperService
from qm_app.services.cache_service.cache_utils import safe_cache_set
from qm_app.utils.logger import aws_logger as logger


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    time_limit=1800,  # 30 minutes hard limit
    soft_time_limit=1500,  # 25 minutes soft limit
    queue='aws'  # Route to dedicated aws queue
)
def aws_update_hosts_task(
    self,
    env_id: str,
    username: str,
    password: str,
    api_key: str = None
):
    """
    Celery task for updating hosts file on AWS environment.
    Progress tracking via Celery state for HTTP polling.

    Args:
        self: Celery task instance (bound)
        env_id: AWS environment ID
        username: SSH username
        password: SSH password
        api_key: Optional AWS API key

    Returns:
        dict: Operation result with status and message

    Raises:
        Retries on failure up to 2 times with 30s delay
    """
    try:
        # Initialize task state
        self.update_state(
            state='PROGRESS',
            meta={'progress': 0, 'message': 'Initializing AWS connection...'}
        )

        logger.info(f"[{self.request.id}] Starting update_hosts for env-{env_id}")

        with AWSHelperService(
            env_id=env_id,
            user=username,
            pwd=password,
            secret=api_key,
            task_id=self.request.id,
            celery_task=self  # Pass task for progress updates
        ) as aws_service:
            result = aws_service.update_hosts()

        logger.info(f"[{self.request.id}] update_hosts completed successfully")

        # Cache result for quick retrieval (1 hour TTL)
        safe_cache_set(
            f'aws_task_result:{self.request.id}',
            result,
            timeout=3600
        )

        return result

    except Exception as exc:
        error_msg = str(exc)
        logger.error(f"[{self.request.id}] update_hosts failed: {error_msg}", exc_info=True)
        raise self.retry(exc=exc)


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    time_limit=3600,  # 1 hour hard limit
    soft_time_limit=3300,  # 55 minutes soft limit
    queue='aws'
)
def aws_upgrade_library_task(
    self,
    env_id: str,
    username: str,
    password: str,
    api_key: str = None,
    branch: str = 'm2021',
    download_link: str = None
):
    """
    Celery task for upgrading Library on AWS environment.

    Args:
        self: Celery task instance (bound)
        env_id: AWS environment ID
        username: SSH username
        password: SSH password
        api_key: Optional AWS API key
        branch: Nexus branch for latest version (default: m2021)
        download_link: Optional direct download link (overrides branch)

    Returns:
        dict: Operation result with status, message, and version info

    Raises:
        Retries on failure up to 2 times with 30s delay
    """
    try:
        self.update_state(
            state='PROGRESS',
            meta={'progress': 0, 'message': 'Initializing AWS connection...'}
        )

        logger.info(f"[{self.request.id}] Starting upgrade_library for env-{env_id}")

        with AWSHelperService(
            env_id=env_id,
            user=username,
            pwd=password,
            secret=api_key,
            task_id=self.request.id,
            celery_task=self
        ) as aws_service:
            # Note: upgrade methods now construct download links internally
            if download_link:
                result = aws_service._upgrade_service_with_link('library', download_link)
            else:
                result = aws_service.upgrade_library_with_latest_version(branch)

        logger.info(f"[{self.request.id}] upgrade_library completed successfully")

        safe_cache_set(
            f'aws_task_result:{self.request.id}',
            result,
            timeout=3600
        )

        return result

    except Exception as exc:
        error_msg = str(exc)
        logger.error(f"[{self.request.id}] upgrade_library failed: {error_msg}", exc_info=True)
        raise self.retry(exc=exc)


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    time_limit=3600,
    soft_time_limit=3300,
    queue='aws'
)
def aws_upgrade_collaboration_task(
    self,
    env_id: str,
    username: str,
    password: str,
    api_key: str = None,
    branch: str = 'm2021',
    download_link: str = None
):
    """
    Celery task for upgrading Collaboration Server on AWS environment.

    Args:
        self: Celery task instance (bound)
        env_id: AWS environment ID
        username: SSH username
        password: SSH password
        api_key: Optional AWS API key
        branch: Nexus branch for latest version (default: m2021)
        download_link: Optional direct download link (overrides branch)

    Returns:
        dict: Operation result with status, message, and version info

    Raises:
        Retries on failure up to 2 times with 30s delay
    """
    try:
        self.update_state(
            state='PROGRESS',
            meta={'progress': 0, 'message': 'Initializing AWS connection...'}
        )

        logger.info(f"[{self.request.id}] Starting upgrade_collaboration for env-{env_id}")

        with AWSHelperService(
            env_id=env_id,
            user=username,
            pwd=password,
            secret=api_key,
            task_id=self.request.id,
            celery_task=self
        ) as aws_service:
            # Note: upgrade methods now construct download links internally
            if download_link:
                result = aws_service._upgrade_service_with_link('collaboration', download_link)
            else:
                result = aws_service.upgrade_collaboration_with_latest_version(branch)

        logger.info(f"[{self.request.id}] upgrade_collaboration completed successfully")

        safe_cache_set(
            f'aws_task_result:{self.request.id}',
            result,
            timeout=3600
        )

        return result

    except Exception as exc:
        error_msg = str(exc)
        logger.error(f"[{self.request.id}] upgrade_collaboration failed: {error_msg}", exc_info=True)
        raise self.retry(exc=exc)
```

---

### 2. DRF Serializers (`serializers.py`)

Create input validation serializers:

```python
"""
DRF Serializers for AWS Helper Service API validation
"""

from rest_framework import serializers


class AWSBaseRequestSerializer(serializers.Serializer):
    """Base serializer for AWS operations with common fields."""

    env_id = serializers.CharField(
        required=True,
        max_length=50,
        help_text="AWS environment ID (e.g., '12345')"
    )
    username = serializers.CharField(
        required=True,
        max_length=100,
        help_text="SSH username for AWS servers"
    )
    password = serializers.CharField(
        required=True,
        max_length=200,
        help_text="SSH password for AWS servers"
    )
    api_key = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        help_text="Optional AWS API key (uses default if not provided)"
    )

    def validate_env_id(self, value):
        """Validate environment ID format."""
        if not value.isalnum():
            raise serializers.ValidationError(
                "Environment ID must be alphanumeric"
            )
        return value


class AWSUpdateHostsRequestSerializer(AWSBaseRequestSerializer):
    """Serializer for update hosts operation."""
    pass  # Uses base fields only


class AWSUpgradeRequestSerializer(AWSBaseRequestSerializer):
    """Serializer for upgrade operations (Library/Collaboration)."""

    branch = serializers.CharField(
        max_length=50,
        default='m2021',
        required=False,
        help_text="Branch name for latest version (e.g., 'm2021', 'm2023', 'm2512', 'main')"
    )
    download_link = serializers.URLField(
        required=False,
        allow_blank=True,
        help_text="Direct download link (overrides branch if provided)"
    )

    def validate_download_link(self, value):
        """Validate download link is from trusted source."""
        if value:
            trusted_domains = [
                'jfrog.internal.microstrategy.com',
                'artifactory.microstrategy.com'
            ]
            if not any(domain in value for domain in trusted_domains):
                raise serializers.ValidationError(
                    f"Download link must be from trusted domains: {', '.join(trusted_domains)}"
                )
        return value

    def validate(self, data):
        """Cross-field validation."""
        # If download_link is provided, branch is ignored
        if data.get('download_link'):
            data.pop('branch', None)
        return data
```

---

### 3. Refactored AWS Helper (`aws_helper.py`)

Key changes to the existing service:

```python
"""
AWS Helper Service - Refactored for Celery Integration

Changes:
1. Added tenacity retry for external API calls
2. Added Celery task progress integration
3. Improved error handling and logging
"""

import os
from pathlib import Path
from typing import Dict, Optional

import django
import requests
from django.conf import settings
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from qm_app.utils.logger import aws_logger as logger


# Configuration constants
AWS_API_URL = 'https://developer.customer.cloud.microstrategy.com/api/'
DEVOPS_API_URL = 'https://devops-api.internal.microstrategy.com/api/jfrog/versions/list'
JFROG_BASE_URL = 'https://jfrog.internal.microstrategy.com/artifactory/mstr-maven-dev-local/com/microstrategy/'

# Retry configuration
RETRY_ATTEMPTS = 3
RETRY_WAIT_MIN = 1
RETRY_WAIT_MAX = 10

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()


@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
    retry=retry_if_exception_type((requests.RequestException, ConnectionError)),
    reraise=True
)
def get_latest_version(branch: str, service: str, session: requests.Session = None) -> str:
    """
    Get the latest version from DevOps API with retry logic.

    Args:
        branch: MicroStrategy branch name (e.g., 'm2021', 'm2512')
        service: Service artifact name (e.g., 'web-dossier', 'collabservice-linux')
        session: Optional requests.Session for connection pooling

    Returns:
        Latest version string from the API

    Raises:
        requests.RequestException: For network/HTTP errors
        ValueError: For invalid API response format
        KeyError: If expected data is missing from response
    """
    params = {
        'group_id': f'com.microstrategy.{branch}',
        'artifact': service,
        'repos': 'mstr-maven-manifests-virtual',
        'last': 1
    }

    # Use provided session or create a new one
    http_session = session or requests.Session()
    close_session = session is None

    try:
        response = http_session.get(
            DEVOPS_API_URL,
            params=params,
            timeout=30
        )
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            raise ValueError(f'Expected dict response, got {type(data).__name__}')

        if 'results' not in data:
            raise KeyError(f'Missing "results" key in API response')

        results = data['results']
        if not results or not isinstance(results, list):
            raise ValueError(f'Invalid or empty results array: {results}')

        return results[0]

    except requests.HTTPError as e:
        logger.error(f'HTTP error fetching version for {service}/{branch}: {e.response.status_code}')
        raise
    except requests.RequestException as e:
        logger.error(f'Request failed for {service}/{branch}: {str(e)}')
        raise
    finally:
        if close_session:
            http_session.close()


class ProgressReporter:
    """
    Helper class to send progress updates via Celery task state.

    Supports progress reporting through Celery task state updates,
    which are retrieved via HTTP polling from the frontend.
    """

    def __init__(self, task_id: str, celery_task=None):
        """
        Initialize progress reporter.

        Args:
            task_id: Unique task identifier
            celery_task: Optional Celery task instance for state updates
        """
        self.task_id = task_id
        self.celery_task = celery_task

    def send_progress(self, message: str, progress: int = None, status: str = "running"):
        """
        Send progress update to Celery state for HTTP polling.

        Args:
            message: Progress message
            progress: Progress percentage (0-100)
            status: Status string ('running', 'completed', 'error')
        """
        logger.info(f"[{self.task_id}] {message}")

        # Update Celery task state for HTTP polling
        if self.celery_task:
            self.celery_task.update_state(
                state='PROGRESS',
                meta={
                    'progress': progress,
                    'message': message,
                    'status': status,
                    'task_id': self.task_id
                }
            )

    def send_completion(self, message: str, result: dict = None):
        """Send task completion message."""
        logger.info(f"[{self.task_id}] COMPLETED: {message}")
        # Completion is handled by Celery task return value

    def send_error(self, message: str, error: str = None):
        """Send task error message."""
        logger.error(f"[{self.task_id}] ERROR: {message}")
        # Error is handled by Celery task exception

    def _send_websocket_message(self, msg_type: str, data: dict):
        """Send message via WebSocket channel layer."""
        try:
            if self.channel_layer:
                async_to_sync(self.channel_layer.group_send)(
                    f"aws_task_{self.task_id}",
                    {"type": msg_type, **data}
                )
        except Exception as e:
            logger.warning(f"[{self.task_id}] WebSocket send failed: {e}")


class AWSHelperService:
    """
    AWS Helper Service with Celery integration and HTTP polling progress reporting.

    Usage:
        with AWSHelperService(env_id, user, pwd, secret, task_id, celery_task) as service:
            result = service.update_hosts()
    """

    def __init__(
        self,
        env_id: str,
        user: str,
        pwd: str,
        secret: str = '',
        task_id: str = '',
        celery_task=None  # NEW: Celery task for progress updates
    ):
        """
        Initialize AWS Helper Service.

        Args:
            env_id: AWS environment ID
            user: SSH username
            pwd: SSH password
            secret: AWS API key (uses settings.AWS_API_KEY if not provided)
            task_id: Unique task identifier
            celery_task: Optional Celery task instance for state updates
        """
        self.secret = secret or settings.AWS_API_KEY
        self.jfrog_user = settings.JFROG_USER
        self.jfrog_pwd = settings.JFROG_TOKEN
        self.env_id = env_id
        self.user = user
        self.pwd = pwd
        self.task_id = task_id or f"aws_task_{env_id}"
        self.celery_task = celery_task

        if not self.secret:
            logger.warning("No API key available! This will likely cause authentication failures.")

        self.url = f'https://env-{env_id}.customer.cloud.microstrategy.com/MicroStrategyLibrary'
        self.progress_reporter = ProgressReporter(self.task_id, celery_task)
        self.script_folder = Path(__file__).parent / 'scripts'
        self.remote_home_folder = '/home/mstr'
        self.remote_script_folder = self.remote_home_folder

        self.servers = {}
        self.sshs = []

        self._initialize()

    def _initialize(self):
        """Initialize connections with proper error handling."""
        self.progress_reporter.send_progress("Initializing AWS connection...", 5)

        try:
            self.progress_reporter.send_progress("Connecting to AWS API...", 10)
            self.servers = self._get_environment_info()

            if len(self.servers) == 0:
                raise ValueError('No servers found in the environment')

            self.progress_reporter.send_progress(
                f"Found {len(self.servers)} servers", 20
            )
            logger.info(f"[{self.task_id}] Retrieved servers: {list(self.servers.keys())}")

            self._setup_ssh_connections()
            self._copy_scripts()

        except Exception as e:
            error_msg = f"Initialization failed: {str(e)}"
            logger.error(f"[{self.task_id}] {error_msg}")
            self.progress_reporter.send_error(error_msg, str(e))
            raise

    @retry(
        stop=stop_after_attempt(RETRY_ATTEMPTS),
        wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
        retry=retry_if_exception_type((requests.RequestException, ConnectionError)),
        reraise=True
    )
    def _get_environment_info(self) -> Dict[str, str]:
        """
        Get environment information from AWS API with retry logic.

        Returns:
            Dict mapping server_id to public IP

        Raises:
            Exception: If API call fails after retries
        """
        aws_api_get_env_url = f'{AWS_API_URL}v2/environments/{self.env_id}'
        headers = {"x-api-key": self.secret, "Content-Type": "application/json"}

        logger.info(f"Making AWS API request to: {aws_api_get_env_url}")

        response = requests.get(aws_api_get_env_url, headers=headers, timeout=30)
        response.raise_for_status()

        response_data = response.json()
        if response_data.get('success') is False:
            raise Exception(f'API returned error: {response_data.get("error", "Unknown error")}')

        env_data = response_data.get('data')
        if not env_data:
            raise Exception('No environment data found in API response')

        server_list = env_data.get('instanceList', [])
        servers = {}

        for server in server_list:
            if not isinstance(server, dict):
                logger.warning(f"Invalid server entry: {server}")
                continue
            if server.get('instanceType') != 'EC2':
                logger.info(f"Skipping non-EC2 instance: {server}")
                continue

            server_id = server.get('instanceName')
            public_ip = server.get('instanceIP')

            if server_id and public_ip:
                servers[server_id] = public_ip
            else:
                logger.warning(f"Server missing id or publicIp: {server}")

        return servers

    # ... rest of methods remain similar but use self.progress_reporter
    # for progress updates with Celery integration
```

---

### 4. Celery Configuration Updates

Add to `quality_management/settings.py`:

```python
# Task routing - add AWS queue
CELERY_TASK_ROUTES = {
    'qm_app.tasks.aba_tasks.*': {'queue': 'aba'},
    'qm_app.services.visual_diff.tasks.*': {'queue': 'visual_diff'},
    'qm_app.services.aws_service.tasks.*': {'queue': 'aws'},  # NEW
}

# Queue definitions
CELERY_TASK_QUEUES = {
    'default': {'exchange': 'default', 'routing_key': 'default'},
    'aba': {'exchange': 'aba', 'routing_key': 'aba'},
    'visual_diff': {'exchange': 'visual_diff', 'routing_key': 'visual_diff'},
    'aws': {'exchange': 'aws', 'routing_key': 'aws'},  # NEW
}
```

Update `docker-compose.yml`:

```yaml
celery:
  build: .
  command: celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff,aws
  # ... rest of configuration
```

---

### 5. API Views (`views.py`)

Create API endpoints for AWS operations:

```python
"""
API Views for AWS Helper Service
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from celery.result import AsyncResult

from qm_app.services.aws_service.tasks import (
    aws_update_hosts_task,
    aws_upgrade_library_task,
    aws_upgrade_collaboration_task
)
from qm_app.services.aws_service.serializers import (
    AWSUpdateHostsRequestSerializer,
    AWSUpgradeRequestSerializer
)
from qm_app.utils.logger import aws_logger as logger


def rate_limit(max_requests=3, window=300):
    """Rate limiting decorator for AWS operations (3 per 5 minutes)."""
    from django.core.cache import cache
    from functools import wraps

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            key = f"rate_limit:aws:{request.META.get('REMOTE_ADDR')}"
            count = cache.get(key, 0)

            if count >= max_requests:
                return JsonResponse(
                    {'error': 'Rate limit exceeded. Please try again later.'},
                    status=429
                )

            cache.set(key, count + 1, window)
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


@csrf_exempt
@require_http_methods(["POST"])
@rate_limit(max_requests=3, window=300)
def aws_update_hosts(request):
    """
    API endpoint to start update hosts operation.

    POST /api/aws/update-hosts/
    Body: {
        "env_id": "12345",
        "username": "mstr",
        "password": "secret",
        "api_key": "optional-key"
    }

    Returns:
        JSON: {"task_id": "uuid", "status": "PENDING"}
    """
    import json

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    serializer = AWSUpdateHostsRequestSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse({'errors': serializer.errors}, status=400)

    validated = serializer.validated_data

    # Start Celery task
    task = aws_update_hosts_task.delay(
        env_id=validated['env_id'],
        username=validated['username'],
        password=validated['password'],
        api_key=validated.get('api_key', '')
    )

    logger.info(f"Started update_hosts task {task.id} for env-{validated['env_id']}")

    return JsonResponse({
        'task_id': task.id,
        'status': 'PENDING',
        'message': 'Task queued successfully'
    })


@csrf_exempt
@require_http_methods(["POST"])
@rate_limit(max_requests=3, window=300)
def aws_upgrade_library(request):
    """
    API endpoint to start library upgrade operation.

    POST /api/aws/upgrade-library/
    """
    import json

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    serializer = AWSUpgradeRequestSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse({'errors': serializer.errors}, status=400)

    validated = serializer.validated_data

    task = aws_upgrade_library_task.delay(
        env_id=validated['env_id'],
        username=validated['username'],
        password=validated['password'],
        api_key=validated.get('api_key', ''),
        branch=validated.get('branch', 'm2021'),
        download_link=validated.get('download_link', '')
    )

    logger.info(f"Started upgrade_library task {task.id} for env-{validated['env_id']}")

    return JsonResponse({
        'task_id': task.id,
        'status': 'PENDING',
        'message': 'Task queued successfully'
    })


@csrf_exempt
@require_http_methods(["POST"])
@rate_limit(max_requests=3, window=300)
def aws_upgrade_collaboration(request):
    """
    API endpoint to start collaboration upgrade operation.

    POST /api/aws/upgrade-collaboration/
    """
    import json

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    serializer = AWSUpgradeRequestSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse({'errors': serializer.errors}, status=400)

    validated = serializer.validated_data

    task = aws_upgrade_collaboration_task.delay(
        env_id=validated['env_id'],
        username=validated['username'],
        password=validated['password'],
        api_key=validated.get('api_key', ''),
        branch=validated.get('branch', 'm2021'),
        download_link=validated.get('download_link', '')
    )

    logger.info(f"Started upgrade_collaboration task {task.id} for env-{validated['env_id']}")

    return JsonResponse({
        'task_id': task.id,
        'status': 'PENDING',
        'message': 'Task queued successfully'
    })


@require_http_methods(["GET"])
def aws_task_status(request, task_id):
    """
    Get the status of an AWS operation task.

    GET /api/aws/task-status/<task_id>/

    Returns:
        JSON: {
            "state": "PROGRESS|SUCCESS|FAILURE|PENDING",
            "progress": 0-100,
            "message": "Current operation...",
            "result": {...}  // Only on SUCCESS
        }
    """
    task = AsyncResult(task_id)

    response_data = {
        'state': task.state,
        'task_id': task_id
    }

    if task.state == 'PROGRESS':
        response_data.update({
            'progress': task.info.get('progress', 0),
            'message': task.info.get('message', ''),
            'status': task.info.get('status', 'running')
        })
    elif task.state == 'SUCCESS':
        response_data.update({
            'result': task.result,
            'progress': 100,
            'message': 'Operation completed successfully'
        })
    elif task.state == 'FAILURE':
        response_data.update({
            'error': str(task.info) if task.info else 'Unknown error',
            'progress': 0,
            'message': 'Operation failed'
        })
    else:  # PENDING
        response_data.update({
            'progress': 0,
            'message': 'Task is queued...'
        })

    return JsonResponse(response_data)
```

---

### 6. URL Configuration

The AWS URLs are already configured in `qm_app/urls/aws_urls.py`:

```python
"""
URL patterns for AWS Helper Service
Supports dashboard, WebSocket-based views, and Celery-based API endpoints
"""

from django.urls import path
from qm_app.views.aws_views.views import (
    aws_dashboard,
    AWSHostsView,
    AWSVersionBranchView,
    AWSVersionLinkView,
    # Celery-based API endpoints
    aws_update_hosts,
    aws_upgrade_library,
    aws_upgrade_collaboration,
    aws_task_status
)

app_name = 'aws'

urlpatterns = [
    # Dashboard (accessible at /aws/)
    path('', aws_dashboard, name='dashboard'),

    # WebSocket-based views (legacy, accessible at /aws/hosts/, etc.)
    path('hosts/', AWSHostsView.as_view(), name='hosts'),
    path('version/branch/', AWSVersionBranchView.as_view(), name='version_branch'),
    path('version/url/', AWSVersionLinkView.as_view(), name='version_url'),

    # Celery-based API endpoints (accessible at /api/aws/)
    # Task initiation endpoints
    path('update-hosts/', aws_update_hosts, name='update_hosts'),
    path('upgrade-library/', aws_upgrade_library, name='upgrade_library'),
    path('upgrade-collaboration/', aws_upgrade_collaboration, name='upgrade_collaboration'),

    # Task status endpoint
    path('task-status/<str:task_id>/', aws_task_status, name='task_status'),
]
```

The URLs are included in `qm_app/urls/__init__.py` (NOT in main `urls.py` to avoid namespace conflicts):

```python
# In qm_app/urls/__init__.py
urlpatterns = (
    # ... other patterns
    [path('aws/', include(('qm_app.urls.aws_urls', 'aws'), namespace='aws'))] +  # AWS Dashboard & WebSocket views
    [path('api/aws/', include(('qm_app.urls.aws_urls', 'aws'), namespace='aws_api'))] +  # AWS Celery-based API endpoints
    # ... other patterns
)
```

**Important**: Do NOT add AWS URLs directly to `quality_management/urls.py` as this causes namespace conflicts (urls.W005 warning) since `qm_app.urls` is already included at multiple paths.

---

## Progress Tracking

### Progress Breakdown

| Step | Progress | Description |
|------|----------|-------------|
| **Initialization** | 0-5% | Task startup |
| **AWS API Connection** | 10% | Get environment info |
| **Server Discovery** | 20% | Parse server list |
| **SSH Setup** | 25-40% | Connect to each server |
| **Script Copy** | 40-50% | Copy scripts to servers |
| **Operation Execution** | 50-90% | Execute operation on each server |
| **Completion** | 100% | Operation finished |

---

## Benefits Over Current Implementation

| Aspect | Current | Refactored (Celery) |
|--------|---------|---------------------|
| **Execution** | Synchronous, blocks web worker | Asynchronous, background processing |
| **Retry Logic** | None | Tenacity with exponential backoff |
| **Progress** | No progress tracking | Celery state with HTTP polling |
| **Persistence** | Lost on restart | Redis-backed persistence |
| **Monitoring** | Manual logs | Flower dashboard + task state |
| **Scalability** | Single process | Distributed workers |
| **Input Validation** | None | DRF serializers |
| **Rate Limiting** | None | 3 requests per 5 minutes |

---

## Implementation Checklist

### Phase 1: Core Refactoring
- [ ] Create `tasks.py` with Celery task definitions
- [ ] Create `serializers.py` with DRF request validators
- [ ] Add `@retry` decorator to external API calls in `aws_helper.py`
- [ ] Update `ProgressReporter` to support Celery task state
- [ ] Add `celery_task` parameter to `AWSHelperService.__init__`

### Phase 2: Configuration
- [ ] Update `settings.py` with AWS queue configuration
- [ ] Update `docker-compose.yml` to include `aws` queue
- [ ] Add AWS task routing to Celery configuration

### Phase 3: API Layer
- [ ] Create `views.py` with API endpoints
- [ ] Create `aws_urls.py` with URL patterns
- [ ] Add rate limiting to API endpoints
- [ ] Include AWS URLs in main URL configuration

### Phase 4: Testing
- [ ] Unit tests for Celery tasks
- [ ] Integration tests for API endpoints
- [ ] Test rate limiting behavior
- [ ] Test retry logic with mock failures

### Phase 5: Documentation
- [ ] Update API documentation
- [ ] Add usage examples
- [ ] Document WebSocket integration

---

## Running Celery Worker

### Development

```bash
# Start worker with AWS queue
celery -A quality_management worker --loglevel=info --concurrency=2 -Q aws

# Start worker with all queues
celery -A quality_management worker --loglevel=info --concurrency=4 -Q default,aba,visual_diff,aws

celery -A quality_management worker --loglevel=debug --concurrency=1 --pool=solo -Q visual_diff,aws
```

### Production (Docker)

```bash
# Start all services
docker-compose up -d

# Check Celery worker logs
docker-compose logs -f celery

# Check worker health
docker-compose exec celery celery -A quality_management inspect ping
```

---

## API Usage Examples

### Start Update Hosts

```bash
curl -X POST http://localhost:8000/api/aws/update-hosts/ \
  -H "Content-Type: application/json" \
  -d '{
    "env_id": "12345",
    "username": "mstr",
    "password": "secret123",
    "api_key": "your-api-key"
  }'

# Response
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "PENDING",
  "message": "Task queued successfully"
}
```

### Check Task Status

```bash
curl http://localhost:8000/api/aws/task-status/a1b2c3d4-e5f6-7890-abcd-ef1234567890/

# Response (in progress)
{
  "state": "PROGRESS",
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "progress": 45,
  "message": "Copying scripts to server 2/3...",
  "status": "running"
}

# Response (completed)
{
  "state": "SUCCESS",
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "progress": 100,
  "message": "Operation completed successfully",
  "result": {
    "status": "success",
    "message": "Hosts file updated"
  }
}
```

### Start Library Upgrade

```bash
# Using branch (latest version)
curl -X POST http://localhost:8000/api/aws/upgrade-library/ \
  -H "Content-Type: application/json" \
  -d '{
    "env_id": "12345",
    "username": "mstr",
    "password": "secret123",
    "branch": "m2021"
  }'

# Using direct download link
curl -X POST http://localhost:8000/api/aws/upgrade-library/ \
  -H "Content-Type: application/json" \
  -d '{
    "env_id": "12345",
    "username": "mstr",
    "password": "secret123",
    "download_link": "https://jfrog.internal.microstrategy.com/.../web-dossier-11.5.1200.01361.war"
  }'
```

---

## Related Documentation

- [Frontend Celery Integration](./FRONTEND_CELERY_INTEGRATION.md) - Complete frontend implementation guide
- [Django Conventions](../../../../.cursor/rules/django-conventions.mdc) - Project coding standards
- [Development Workflow](../../../../.cursor/rules/development-workflow.mdc) - Development process

---

## Next Steps

After completing the backend implementation:

1. Review the [Frontend Integration Guide](./FRONTEND_CELERY_INTEGRATION.md)
2. Implement frontend components for task monitoring
3. Test end-to-end integration
4. Deploy to staging environment
5. Gather user feedback
