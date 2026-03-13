"""
AWS Service Configuration Module

Centralized configuration for AWS Helper Service.
All configuration values are loaded from config/aws_service.yaml.
"""

from qm_app.services.configuration_service.configuration_service import ConfigurationService

# Initialize configuration service (singleton pattern)
_config_service = ConfigurationService()
_aws_config = _config_service.get_config('aws_service')

# ==============================================================================
# API Endpoints
# ==============================================================================
AWS_API_URL = _aws_config.get('api', {}).get(
    'aws_url', 'https://developer.customer.cloud.microstrategy.com/api/'
)
DEVOPS_API_URL = _aws_config.get('api', {}).get(
    'devops_url', 'https://devops-api.internal.microstrategy.com/api/jfrog/versions/list'
)
JFROG_BASE_URL = _aws_config.get('api', {}).get(
    'jfrog_base_url',
    'https://jfrog.internal.microstrategy.com/artifactory/mstr-maven-dev-local/com/microstrategy/'
)

# ==============================================================================
# Retry Configuration (for tenacity)
# ==============================================================================
RETRY_ATTEMPTS = _aws_config.get('retry', {}).get('attempts', 3)
RETRY_WAIT_MIN = _aws_config.get('retry', {}).get('wait_min', 1)
RETRY_WAIT_MAX = _aws_config.get('retry', {}).get('wait_max', 10)

# ==============================================================================
# Celery Task Timeouts
# ==============================================================================
TASK_TIME_LIMIT_UPDATE_HOSTS = _aws_config.get('celery', {}).get(
    'task_time_limit', {}
).get('update_hosts', 1800)  # 30 minutes

TASK_SOFT_TIME_LIMIT_UPDATE_HOSTS = _aws_config.get('celery', {}).get(
    'task_soft_time_limit', {}
).get('update_hosts', 1500)  # 25 minutes

TASK_TIME_LIMIT_UPGRADE = _aws_config.get('celery', {}).get(
    'task_time_limit', {}
).get('upgrade', 3600)  # 1 hour

TASK_SOFT_TIME_LIMIT_UPGRADE = _aws_config.get('celery', {}).get(
    'task_soft_time_limit', {}
).get('upgrade', 3300)  # 55 minutes

# ==============================================================================
# Rate Limiting
# ==============================================================================
RATE_LIMIT_MAX_REQUESTS = _aws_config.get('rate_limit', {}).get('max_requests', 10)
RATE_LIMIT_WINDOW = _aws_config.get('rate_limit', {}).get('window', 300)  # 5 minutes

# ==============================================================================
# Cache Settings
# ==============================================================================
TASK_RESULT_CACHE_TTL = _aws_config.get('cache', {}).get('task_result_ttl', 3600)  # 1 hour

# ==============================================================================
# Default Settings
# ==============================================================================
DEFAULT_BRANCH = _aws_config.get('defaults', {}).get('branch', 'm2021')

# ==============================================================================
# Security Settings
# ==============================================================================
TRUSTED_DOWNLOAD_DOMAINS = _aws_config.get('security', {}).get('trusted_download_domains', [
    'jfrog.internal.microstrategy.com',
    'artifactory.microstrategy.com'
])

# ==============================================================================
# Service Type Mappings
# ==============================================================================
SERVICE_ARTIFACT_NAMES = _aws_config.get('service', {}).get('artifact_names', {
    'library': 'web-dossier',
    'collaboration': 'collabservice-linux',
    'prompt': 'prompt-templates'
})

SERVICE_FILE_EXTENSIONS = _aws_config.get('service', {}).get('file_extensions', {
    'web-dossier': 'war',
    'collabservice-linux': 'tar.gz',
    'prompt-templates': 'tar.gz'
})

