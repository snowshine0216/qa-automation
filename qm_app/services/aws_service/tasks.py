"""
Celery tasks for AWS Helper Service

This module provides Celery task implementations for AWS environment operations
with progress tracking via Celery state management and HTTP polling support.
"""

from celery import shared_task

from qm_app.services.aws_service.aws_helper import AWSHelperService
from qm_app.services.aws_service.config import (
    TASK_TIME_LIMIT_UPDATE_HOSTS,
    TASK_SOFT_TIME_LIMIT_UPDATE_HOSTS,
    TASK_TIME_LIMIT_UPGRADE,
    TASK_SOFT_TIME_LIMIT_UPGRADE,
    TASK_RESULT_CACHE_TTL
)
from qm_app.services.cache_service.cache_utils import safe_cache_set
from qm_app.utils.logger import app_logger as logger


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    time_limit=TASK_TIME_LIMIT_UPDATE_HOSTS,
    soft_time_limit=TASK_SOFT_TIME_LIMIT_UPDATE_HOSTS,
    queue='aws'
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
            secret=api_key or '',
            task_id=self.request.id,
            celery_task=self
        ) as aws_service:
            result = aws_service.update_hosts()

        logger.info(f"[{self.request.id}] update_hosts completed successfully")

        # Cache result for quick retrieval (1 hour TTL)
        safe_cache_set(
            f'aws_task_result:{self.request.id}',
            result,
            timeout=TASK_RESULT_CACHE_TTL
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
    time_limit=TASK_TIME_LIMIT_UPGRADE,
    soft_time_limit=TASK_SOFT_TIME_LIMIT_UPGRADE,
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
            secret=api_key or '',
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
            timeout=TASK_RESULT_CACHE_TTL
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
    time_limit=TASK_TIME_LIMIT_UPGRADE,
    soft_time_limit=TASK_SOFT_TIME_LIMIT_UPGRADE,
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
            secret=api_key or '',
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
            timeout=TASK_RESULT_CACHE_TTL
        )

        return result

    except Exception as exc:
        error_msg = str(exc)
        logger.error(f"[{self.request.id}] upgrade_collaboration failed: {error_msg}", exc_info=True)
        raise self.retry(exc=exc)
