"""
AWS Helper Service - Refactored for Celery Integration

Changes:
1. Added tenacity retry for external API calls
2. Added Celery task progress integration
3. Improved error handling and logging
4. Migrated to config module for configuration
"""

import os
from pathlib import Path
from typing import Dict, Optional
import django
import requests
from django.conf import settings
from qm_app.utils.retry import (
    sync_circuit_breaker,
    external_api_breaker,
    create_retry_decorator,
)

from qm_app.utils.logger import app_logger as logger
from qm_app.services.aws_service.config import (
    AWS_API_URL,
    DEVOPS_API_URL,
    JFROG_BASE_URL,
    RETRY_ATTEMPTS,
    RETRY_WAIT_MIN,
    RETRY_WAIT_MAX
)

# Create custom retry decorator matching existing config
aws_retry = create_retry_decorator(
    max_attempts=RETRY_ATTEMPTS,
    min_wait=float(RETRY_WAIT_MIN),
    max_wait=float(RETRY_WAIT_MAX),
    jitter=1.0,
    exception_types=(requests.RequestException, ConnectionError),
)

# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()


@sync_circuit_breaker(external_api_breaker)
@aws_retry
def get_latest_version(
    branch: str = 'm2021',
    service: str = 'web-dossier',
    session: Optional[requests.Session] = None
) -> str:
    """
    Get the latest version from DevOps API.

    Args:
        branch: MicroStrategy branch name (e.g., 'm2021', 'm2512')
        service: Service artifact name (e.g., 'web-dossier', 'collabservice-linux')
        session: Optional requests.Session for connection pooling and performance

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
    close_session = session is None  # Only close if we created it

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
            raise KeyError(f'Missing "results" key in API response: {list(data.keys())}')

        results = data['results']
        if not results or not isinstance(results, list):
            raise ValueError(f'Invalid or empty results array: {results}')

        return results[0]

    except requests.HTTPError as e:
        logger.error(f'HTTP error fetching version for {service}/{branch}: {e.response.status_code} - {e.response.text}')
        raise
    except requests.RequestException as e:
        logger.error(f'Request failed for {service}/{branch}: {str(e)}')
        raise
    except (ValueError, KeyError) as e:
        logger.error(f'Invalid API response for {service}/{branch}: {str(e)}')
        raise
    finally:
        if close_session:
            http_session.close()


def construct_download_link(
    branch: str,
    service: str,
    version: str
) -> str:
    """
    Construct the download link for a given service and version.

    Args:
        branch: MicroStrategy branch name (e.g., 'm2021', 'm2512')
        service: Service artifact name (e.g., 'web-dossier', 'collabservice-linux')
        version: Specific version string

    Returns:
        Download URL string
    https://jfrog.internal.microstrategy.com/artifactory/mstr-maven-dev-local/com/microstrategy/m2512/web-dossier/11.5.1200.01361/web-dossier-11.5.1200.01361.war
    https://jfrog.internal.microstrategy.com/artifactory/mstr-maven-dev-local/com/microstrategy/m2512/collabservice-linux/11.5.1200.00077/collabservice-linux-11.5.1200.00077.zip
    https://jfrog.internal.microstrategy.com/artifactory/mstr-maven-dev-local/com/microstrategy/m2512/prompt-templates/11.5.1200.00077/prompt-templates-11.5.1200.00077.zip

    """
    file_patterns = {
        'web-dossier': 'web-dossier-{version}.war',
        'collabservice-linux': 'collabservice-linux-{version}.zip',
        'prompt-templates': 'prompt-templates-{version}.zip'
    }

    if service not in file_patterns:
        raise ValueError(f"Unknown service: {service}")

    file_name = file_patterns[service].format(version=version)
    download_link = f"{JFROG_BASE_URL}{branch}/{service}/{version}/{file_name}"
    return download_link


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

    def send_progress(self, message: str, progress: Optional[int] = None, status: str = "running"):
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
            try:
                self.celery_task.update_state(
                    state='PROGRESS',
                    meta={
                        'progress': progress,
                        'message': message,
                        'status': status,
                        'task_id': self.task_id
                    }
                )
            except Exception as e:
                logger.warning(f"[{self.task_id}] Failed to update Celery state: {str(e)}")

    def send_completion(self, message: str, result: Optional[Dict] = None):
        """Send task completion message."""
        logger.info(f"[{self.task_id}] COMPLETED: {message}")

    def send_error(self, message: str, error: Optional[str] = None):
        """Send task error message."""
        logger.error(f"[{self.task_id}] ERROR: {message}")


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
        celery_task=None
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

        # Initialize SSH connections and servers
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

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit with proper cleanup"""
        self.close_session()

    @sync_circuit_breaker(external_api_breaker)
    @aws_retry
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
        if response.status_code != 200:
            logger.error(f"AWS API request failed - Status: {response.status_code}, URL: {aws_api_get_env_url}, Response: {response.text}")
            raise Exception(f'Failed to get environment info: HTTP {response.status_code} - {response.text}')

        response_data = response.json()
        if response_data.get('success') is False:
            raise Exception(f'API returned error: {response_data.get("error", "Unknown error")}')

        env_data = response_data.get('data')
        if not env_data:
            raise Exception('No environment data found in API response')

        def _get_instances():
            """Helper to extract instances from different possible keys"""
            try:
                return env_data.get('instanceList', [])
            except Exception:
                raise Exception('No instanceList found in environment data')
        server_list = _get_instances()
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

    def _copy_scripts(self):
        """Copy necessary scripts to all servers"""
        self.progress_reporter.send_progress("Copying scripts to servers...", 40)

        try:
            for i, ssh_server in enumerate(self.sshs, 1):
                progress = 40 + (10 * i / len(self.sshs))
                self.progress_reporter.send_progress(f"Copying scripts to server {i}/{len(self.sshs)}...", int(progress))
                ssh_server.copy(str(self.script_folder), self.remote_home_folder)
        except Exception as e:
            self.progress_reporter.send_error(f"Failed to copy scripts: {str(e)}", str(e))
            raise
        self.progress_reporter.send_progress("Scripts copied successfully", 50)

    def _setup_ssh_connections(self):
        """Setup SSH connections to all servers"""
        from qm_app.utils.ssh_client import SshClient  # Import locally to avoid circular imports

        self.progress_reporter.send_progress("Setting up SSH connections...", 30)

        try:
            self.sshs = []
            for i, (server_id, server_ip) in enumerate(self.servers.items(), 1):
                progress = 30 + (20 * i / len(self.servers))
                self.progress_reporter.send_progress(f"Connecting to server {server_id} ({server_ip})...", int(progress))
                ssh_client = SshClient(server_ip, self.user, self.pwd)
                self.sshs.append(ssh_client)

            self.progress_reporter.send_progress("SSH connections established", 40)
        except Exception as e:
            self.progress_reporter.send_error(f"SSH connection error: {str(e)}", str(e))
            raise

    def update_hosts(self):
        """Update hosts file"""
        self.progress_reporter.send_progress("Starting hosts file update...", 10)

        try:
            # Update hosts file on each server
            for i, ssh_client in enumerate(self.sshs, 1):
                progress = 10 + (80 * i / len(self.sshs))
                self.progress_reporter.send_progress(f"Updating hosts file on server {i}/{len(self.sshs)}...", int(progress))

                response = ssh_client.execute_command(f'sh {self.remote_script_folder}/update_hosts.sh')
                exit_code = response.get('exit_code')
                stderr = response.get('stderr', '')

                if exit_code != 0:
                    error_detail = stderr or response.get('stdout', '') or 'No error output captured'
                    raise Exception(f'Failed to update hosts on server {i} (exit_code={exit_code}): {error_detail}')

            self.progress_reporter.send_completion("Hosts file updated successfully on all servers")
            return {"status": "success", "message": "Hosts file updated"}

        except Exception as e:
            self.progress_reporter.send_error(f"Failed to update hosts: {str(e)}", str(e))
            raise

    def upgrade_library_with_latest_version(self, branch: str = 'm2021'):
        """Upgrade library with latest version from branch"""
        download_link = self._construct_service_download_link('web-dossier', branch)
        return self._upgrade_service_with_link('library', download_link)

    # def upgrade_library_with_link(self, link: str):
    #     """Upgrade library using provided download link"""
    #     return self._upgrade_service_with_link('library', link)

    def upgrade_collaboration_with_latest_version(self, branch: str = 'm2021'):
        """Upgrade collaboration with latest version from branch"""
        download_link = self._construct_service_download_link('collabservice-linux', branch)
        logger.info(f"Upgrading collaboration with link: {download_link}")
        return self._upgrade_service_with_link('collaboration', download_link)

    # def upgrade_collaboration_with_link(self, link: str):
    #     """Upgrade collaboration using provided download link"""
    #     return self._upgrade_serice_with_link('collaboration', link)

    def _construct_service_download_link(self, service: str, branch: str = 'm2021'):
        """Generic method to upgrade a component with latest version from branch"""

        self.progress_reporter.send_progress(f"Getting latest {service} version from branch {branch}...", 10)

        try:
            latest_version = get_latest_version(branch=branch, service=service)
            self.progress_reporter.send_progress(f"Latest version for {service} on branch {branch} is {latest_version}", 30)
            download_link = construct_download_link(branch=branch, service=service, version=latest_version)
            self.progress_reporter.send_progress(f"Constructed download link: {download_link}", 50)
            return download_link
        except Exception as e:
            self.progress_reporter.send_error(f"Failed to upgrade {service}: {str(e)}", str(e))
            raise

    def _upgrade_service_with_link(self, service: str, link: str):
        """Generic method to upgrade a component using provided download link"""
        service_configs = {
            'library': {
                'script': 'upgrade_library.sh',
                'success_message': 'Tomcat started'
            },
            'collaboration': {
                'script': 'upgrade_collaboration.sh',
                'success_message': 'Collaboration Server is started'
            }
        }

        if service not in service_configs:
            raise ValueError(f"Unknown service: {service}")

        config = service_configs[service]
        self.progress_reporter.send_progress(f"Starting {service} upgrade...", 40)
        try:
            for i, ssh_client in enumerate(self.sshs, 1):
                progress = 40 + (50 * i / len(self.sshs))
                self.progress_reporter.send_progress(f"Upgrading {service} on server {i}/{len(self.sshs)}...", int(progress))

                cmd = f'sh {self.remote_script_folder}/{config["script"]} {link} {self.jfrog_user} {self.jfrog_pwd}'
                logger.debug(f"[{self.task_id}] Executing command on server {i}: {cmd[:100]}...")

                response = ssh_client.execute_command(cmd)

                # Log response details for debugging
                exit_code = response.get('exit_code')
                stdout = response.get('stdout', '')
                stderr = response.get('stderr', '')

                logger.debug(f"[{self.task_id}] Server {i} exit_code: {exit_code}")
                logger.debug(f"[{self.task_id}] Server {i} stdout length: {len(stdout)}")
                if stderr:
                    logger.warning(f"[{self.task_id}] Server {i} stderr: {stderr[:500]}")

                if exit_code != 0:
                    error_detail = stderr or stdout or 'No error output captured'
                    raise Exception(f'Failed to upgrade {service} on server {i} (exit_code={exit_code}): {error_detail}')

                if config['success_message'] not in stdout:
                    # Log last 1000 chars of stdout for debugging
                    logger.warning(f"[{self.task_id}] Server {i} stdout (last 1000 chars): {stdout[-1000:]}")
                    raise Exception(
                        f'Failed to upgrade {service} on server {i}: '
                        f'"{config["success_message"]}" not found in output. '
                        f'Last output: {stdout[-200:] if stdout else "empty"}'
                    )

            self.progress_reporter.send_completion(f"{service} upgraded successfully on all servers")
            return {"status": "success", "message": f"{service} upgraded successfully"}
        except Exception as e:
            self.progress_reporter.send_error(f"Failed to upgrade {service}: {str(e)}", str(e))
            raise

    def close_session(self):
        """Close SSH sessions"""
        try:
            for ssh in self.sshs:
                ssh.close()
            self.progress_reporter.send_completion("Sessions closed")
        except Exception as e:
            logger.error(f"Error closing sessions: {str(e)}")
