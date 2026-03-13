"""
quality_management/config.py

Pydantic settings classes for validated configuration.
All environment variable validation and type casting happens here.

Usage in settings.py:
    from . import config

    SECRET_KEY = config.core.SECRET_KEY
    DATABASES = {
        'default': {
            'NAME': config.database.NAME,
            ...
        }
    }
"""
from pathlib import Path
from typing import List, Optional
from pydantic import field_validator, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory for .env file location
BASE_DIR = Path(__file__).resolve().parent.parent


# =============================================================================
# Settings Classes
# =============================================================================

class CoreSettings(BaseSettings):
    """Core Django settings."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
    )

    SECRET_KEY: str  # Required - no default
    DEBUG: bool = False
    # Store as string to avoid JSON parsing issues with pydantic-settings v2
    ALLOWED_HOSTS: str = 'localhost,127.0.0.1'

    def get_allowed_hosts_list(self) -> List[str]:
        """Parse comma-separated string to list."""
        return [h.strip() for h in self.ALLOWED_HOSTS.split(',') if h.strip()]


class DatabaseSettings(BaseSettings):
    """PostgreSQL database configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='DB_',
        extra='ignore',
    )

    NAME: str = 'quality_management'
    USER: str = 'postgres'
    PASSWORD: SecretStr  # SecretStr hides value in logs
    HOST: str = 'db'
    PORT: int = 5432
    CONNECT_TIMEOUT: int = 30
    STATEMENT_TIMEOUT: int = 300000
    CONN_MAX_AGE: int = 300

    @field_validator('PORT')
    @classmethod
    def validate_port(cls, v):
        if not 1 <= v <= 65535:
            raise ValueError('Port must be between 1 and 65535')
        return v

    @field_validator('CONNECT_TIMEOUT', 'STATEMENT_TIMEOUT')
    @classmethod
    def validate_positive(cls, v):
        if v < 0:
            raise ValueError('Timeout values must be non-negative')
        return v


class RedisSettings(BaseSettings):
    """Redis configuration for cache and Celery."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    REDIS_URL: str = 'redis://redis:6379/0'
    REDIS_SOCKET_CONNECT_TIMEOUT: int = 15
    REDIS_SOCKET_TIMEOUT: int = 15
    REDIS_KEY_PREFIX: str = 'qm'
    REDIS_DEFAULT_TTL: int = 60 * 60 * 24 * 7  # 7 days


class LLMSettings(BaseSettings):
    """LLM/AI service settings (Azure OpenAI, LangChain, OpenRouter)."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # Required API keys
    AZURE_4O_OPENAI_KEY: SecretStr
    LANGCHAIN_API_KEY: SecretStr
    OPENROUTER_API_KEY: SecretStr

    # Azure OpenAI 4o configuration
    AZURE_4O_BASE_URL: str = 'https://test-ai.azure-api.net'
    AZURE_4O_MODEL: str = 'gpt-4o'
    AZURE_EMBEDDING_MODEL: str = 'text-embedding-3-small'
    AZURE_4O_API_VERSION: str = '2024-02-01'

    # Azure OpenAI 5.1 configuration
    AZURE_51_BASE_URL: str = ''
    AZURE_51_OPENAI_KEY: SecretStr
    AZURE_51_API_VERSION: str = '2025-01-01-preview'

    # Azure OpenAI 4.1 configuration
    AZURE_41_BASE_URL: str = ''
    AZURE_41_OPENAI_KEY: SecretStr
    AZURE_41_API_VERSION: str = '2025-01-01-preview'
    AZURE_EMBEDDING_MODEL_LARGE: str = 'sw-prod-text-embedding-3-large'
    AZURE_EMBEDDING_MODEL_SMALL: str = 'sw-prod-text-embedding-3-small'
    AZURE_41_DEPLOYMENT: str = 'gpt-4.1'

    # OpenRouter configuration
    OPENROUTER_BASE_URL: str = 'https://openrouter.ai/api/v1'

    # LangChain configuration
    LANGCHAIN_TRACING_V2: bool = False

    # Weaviate configuration
    WEAVIATE_URL: str = 'http://10.23.33.67:8081'

    # ========================================================================
    # Vertex AI / Gemini Configuration
    # ========================================================================

    VERTEX_AI_PROJECT_ID: str = ''
    """GCP Project ID for Vertex AI (e.g., 'my-gcp-project-123')"""

    VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH: str = '/app/config/gcp-service-account.json'
    """Path to mounted GCP service account JSON file (mounted via docker-compose)"""

    VERTEX_AI_LOCATION: str = 'us-central1'
    """Vertex AI region/location (default: us-central1)"""


class LangfuseSettings(BaseSettings):
    """Langfuse observability platform configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='LANGFUSE_',
        extra='ignore',
    )

    SECRET_KEY: SecretStr
    PUBLIC_KEY: str
    BASE_URL: str = 'http://10.23.33.67:3000'


class GraphDBSettings(BaseSettings):
    """Neo4j graph database configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='GRAPH_',
        extra='ignore',
    )

    URI: str = 'neo4j://10.23.35.208:7687'
    USR: str = 'neo4j'
    PWD: SecretStr


class ExternalServicesSettings(BaseSettings):
    """External services: GitHub, JIRA, Confluence, JFrog."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # GitHub
    GITHUB_PERSONAL_ACCESS_TOKEN: SecretStr

    # JIRA / Confluence
    JIRA_SERVER: str = 'https://strategyagile.atlassian.net/jira'
    JIRA_EMAIL: str = 'xuyin@strategy.com'
    JIRA_API_TOKEN: SecretStr
    CONFLUENCE_SERVER: str = 'https://strategyagile.atlassian.net/confluence'

    # JFrog Artifactory
    JFROG_USER: str
    JFROG_TOKEN: SecretStr

    # JWT Security
    JWT_CREDENTIAL_EXPIRY_MINUTES: int = 15
    CREDENTIAL_CACHE_EXPIRY_SECONDS: int = 900

    @property
    def CONFLUENCE_API_TOKEN(self) -> SecretStr:
        """Confluence shares JIRA token."""
        return self.JIRA_API_TOKEN

    @property
    def CONFLUENCE_EMAIL(self) -> str:
        """Confluence shares JIRA email."""
        return self.JIRA_EMAIL


class ABASqlSettings(BaseSettings):
    """ABA SQL Server configuration with explicit env var mapping."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    ABA_SQL_SERVER: str = 'techsql2022.labs.microstrategy.com'
    ABA_SQL_SERVER_PORT: str = '1433'
    ABA_SQL_SERVER_DATABASE: str = 'POSTTESTDB'
    ABA_SQL_SERVER_USERNAME: str = 'POSTTESTDB'
    ABA_SQL_SERVER_PASSWORD: SecretStr
    ABA_SQL_SERVER_DRIVER: str = '{ODBC Driver 17 for SQL Server}'
    ABA_SQL_SERVER_LOGIN_TIMEOUT: int = 30
    ABA_SQL_SERVER_QUERY_TIMEOUT: int = 300
    ABA_SQL_SERVER_CONNECTION_TIMEOUT: int = 30


class ClientAutoDBSettings(BaseSettings):
    """Client Automation DB configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='CLIENT_AUTO_DB_',
        extra='ignore',
    )

    SERVER: Optional[str] = None
    PORT: str = '1433'
    DATABASE: Optional[str] = None
    USERNAME: Optional[str] = None
    PASSWORD: Optional[SecretStr] = None
    DRIVER: str = '{ODBC Driver 17 for SQL Server}'
    LOGIN_TIMEOUT: int = 30
    QUERY_TIMEOUT: int = 300
    CONNECTION_TIMEOUT: int = 30


class MinIOSettings(BaseSettings):
    """MinIO S3 storage configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='MINIO_',
        extra='ignore',
    )

    ENDPOINT: str = 'minio:9000'
    ACCESS_KEY: str = 'minioadmin'
    SECRET_KEY: SecretStr
    BUCKET_NAME: str = 'qanalyst-storage'
    TTL_DAYS: int = 7
    SECURE: bool = False

    # Service-specific buckets
    VISUAL_DIFF_BUCKET: str = 'visual-diff-images'
    TEST_REPORTS_BUCKET: str = 'test-reports'
    CONFLUENCE_BUCKET: str = 'confluence-screenshots'
    REFERENCE_IMAGES_BUCKET: str = 'visual-diff-reference'
    REFERENCE_IMAGES_TTL_DAYS: int = 30

    @field_validator('TTL_DAYS', 'REFERENCE_IMAGES_TTL_DAYS')
    @classmethod
    def validate_ttl(cls, v):
        if v < 1:
            raise ValueError('TTL must be at least 1 day')
        return v


class CelerySettings(BaseSettings):
    """Celery task queue configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='CELERY_',
        extra='ignore',
    )

    BROKER_URL: Optional[str] = None  # Falls back to REDIS_URL
    RESULT_BACKEND: Optional[str] = None  # Falls back to REDIS_URL

    # Task settings
    RESULT_EXPIRES: int = 60 * 60 * 24 * 7  # 7 days
    TASK_TIME_LIMIT: int = 60 * 60 * 2  # 2 hours
    TASK_SOFT_TIME_LIMIT: int = 60 * 60  # 1 hour

    # Worker settings
    WORKER_PREFETCH_MULTIPLIER: int = 1
    WORKER_MAX_TASKS_PER_CHILD: int = 100

    def get_broker_url(self, redis_url: str) -> str:
        """Return broker URL, falling back to Redis URL."""
        return self.BROKER_URL or redis_url

    def get_result_backend(self, redis_url: str) -> str:
        """Return result backend, falling back to Redis URL."""
        return self.RESULT_BACKEND or redis_url


class MiscSettings(BaseSettings):
    """Miscellaneous settings."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # ChromaDB
    CHROMA_HOST: str = '10.23.33.67'
    CHROMA_PORT: str = '8071'

    # ABA
    ABA_BASE_URL: str = 'http://testanalysis.labs.microstrategy.com/EcoOutput/'
    ABA_BASE_LINK: str = 'http://testanalysis.labs.microstrategy.com/EcoOutput/'
    ABA_ETL_START_BUILD_NUMBER: str = '11.5.0600.0000'

    # ETL
    ETL_STORED_PROCEDURE: str = 'dbo.spExecute_ETL'
    ETL_COMMAND_TIMEOUT: int = 300

    # AWS (optional)
    AWS_API_KEY: Optional[SecretStr] = None

    # Static file settings
    STATIC_URL: str = '/static/'
    MEDIA_URL: str = '/media/'


class LoggingSettings(BaseSettings):
    """Logging configuration settings."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='LOGGING_',
        extra='ignore',
    )

    LOG_LEVEL: str = 'INFO'
    LOG_DIR: str = 'logs'
    LOG_ROTATION: str = '00:00'  # Daily at midnight
    LOG_RETENTION_DAYS: int = 30
    ERROR_LOG_RETENTION_DAYS: int = 90
    API_LOG_RETENTION_DAYS: int = 7
    ENABLE_COMPRESSION: bool = True
    ENABLE_CONSOLE: bool = True
    ENABLE_FILE: bool = True

    @field_validator('LOG_LEVEL')
    @classmethod
    def validate_log_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'LOG_LEVEL must be one of {valid_levels}')
        return v.upper()

    @field_validator('LOG_RETENTION_DAYS', 'ERROR_LOG_RETENTION_DAYS', 'API_LOG_RETENTION_DAYS')
    @classmethod
    def validate_retention(cls, v):
        if v < 1:
            raise ValueError('Retention days must be at least 1')
        return v


class SecuritySettings(BaseSettings):
    """Security-related settings."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # HTTPS settings (only applied in production)
    SECURE_SSL_REDIRECT: bool = False
    SESSION_COOKIE_SECURE: bool = False
    CSRF_COOKIE_SECURE: bool = False

    # HSTS settings
    SECURE_HSTS_SECONDS: int = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS: bool = False
    SECURE_HSTS_PRELOAD: bool = False

    # Frame options
    X_FRAME_OPTIONS: str = 'SAMEORIGIN'


class QAPlanServiceSettings(BaseSettings):
    """QA Plan Service settings for external API integrations."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # Figma API (optional - for design document fetching)
    FIGMA_ACCESS_TOKEN: Optional[SecretStr] = None

    # Tavily API (optional - for web research)
    TAVILY_API_KEY: Optional[SecretStr] = None


class TanzuRenewalSettings(BaseSettings):
    """Tanzu environment auto-renewal configuration."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='TANZU_',
        extra='ignore',
    )

    TARGET_REPO: str = 'mstr-kiai/tanzu-whitelist'
    TARGET_BRANCH: str = 'm2021'
    TARGET_FILE_PATH: str = 'production/Tanzu_whitelist.json'
    RENEWAL_OFFSET_DAYS: int = 8
    RENEWAL_EXTENSION_DAYS: int = 60
    ENVIRONMENT_PREFIX: str = 'mci-'
    ENVIRONMENT_SUFFIX: str = '-dev'

    @field_validator('RENEWAL_OFFSET_DAYS', 'RENEWAL_EXTENSION_DAYS')
    @classmethod
    def validate_positive_days(cls, v):
        if v < 1:
            raise ValueError('Days must be at least 1')
        return v


# =============================================================================
# Instantiate Settings (Validation Happens Here!)
# =============================================================================
# This runs at module load time. If any required env var is missing,
# or if validation fails, Django will fail to start with a clear error.

core = CoreSettings()
database = DatabaseSettings()
redis = RedisSettings()
llm = LLMSettings()
langfuse = LangfuseSettings()
graph_db = GraphDBSettings()
external_services = ExternalServicesSettings()
aba_sql = ABASqlSettings()
client_auto_db = ClientAutoDBSettings()
minio = MinIOSettings()
logging = LoggingSettings()
celery = CelerySettings()
misc = MiscSettings()
security = SecuritySettings()
tanzu_renewal = TanzuRenewalSettings()
qa_plan_service = QAPlanServiceSettings()
