# Migration Plan: Django Settings with pydantic-settings

> **Document Status**: Migration Plan  
> **Created**: 2025-12-18  
> **Target Files**:  
> - `quality_management/config.py` (new - Pydantic settings classes)
> - `quality_management/settings.py` (refactored)

---

## Overview

This document outlines the migration plan to refactor `settings.py` using `pydantic-settings` with a **separate file approach**, following the pattern:

```
quality_management/
├── config.py          # Pydantic settings classes (validation layer)
└── settings.py        # Django settings (imports from config.py)
```

### ⚠️ Critical Concept: Django Requires Module-Level Variables

> **Important**: Django reads `settings.py` and expects **module-level global variables** like `SECRET_KEY`, `DEBUG`, `DATABASES`, etc. You **cannot** replace `settings.py` entirely with Pydantic classes.

**Correct Pattern**: Use Pydantic to **validate** environment variables, then **assign** the validated values to Django's global variables.

```
┌─────────────────────────────────────────────────────────────────┐
│                        settings.py                               │
├─────────────────────────────────────────────────────────────────┤
│  1. Import Pydantic classes from config.py                       │
│  2. Instantiation happens in config.py at load time              │
│  3. Assign validated values to Django's global variables         │
└─────────────────────────────────────────────────────────────────┘
```

---

## Table of Contents

1. [Current State Analysis](#current-state-analysis)
2. [Target Architecture](#target-architecture)
3. [Settings Groups](#settings-groups)
4. [Migration Phases](#migration-phases)
5. [File Specifications](#file-specifications)
6. [Testing Strategy](#testing-strategy)
7. [Rollback Plan](#rollback-plan)

---

## Current State Analysis

### Current `settings.py` Stats
- **Total Lines**: 480
- **Environment Variables**: ~70+
- **Manual `os.environ.get()` calls**: ~60+
- **Manual type casting (`int()`)**: ~25+
- **Boolean parsing (`.lower() == 'true'`)**: ~15+
- **Required variable checks (`raise ValueError`)**: 7

### Key Issues to Resolve

| Issue | Count | Impact |
|-------|-------|--------|
| Manual type casting | 25+ | Type errors at runtime |
| Repeated boolean parsing | 15+ | Inconsistent parsing |
| Hardcoded sensitive defaults | 8 | Security risk |
| No URL validation | 10+ | Runtime failures |
| Scattered required checks | 7 | Poor developer experience |

---

## Target Architecture

### File Structure

```
quality_management/
├── __init__.py
├── config.py          # NEW: Pydantic settings classes
├── settings.py        # MODIFIED: Django settings using config.py
├── asgi.py
├── celery.py
├── urls.py
└── wsgi.py
```

### Data Flow

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│    .env file    │────▶│   config.py     │────▶│   settings.py   │
│                 │     │   (Pydantic)    │     │   (Django)      │
│  Environment    │     │   - Validation  │     │   - Module-level│
│  Variables      │     │   - Type casting│     │     globals     │
│                 │     │   - Defaults    │     │   - DATABASES   │
│                 │     │   - Grouping    │     │   - CACHES etc. │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

---

## Settings Groups

Based on the current `settings.py`, we'll organize settings into **10 logical groups**:

| # | Settings Class | Prefix | Description | Lines Covered |
|---|----------------|--------|-------------|---------------|
| 1 | `CoreSettings` | - | SECRET_KEY, DEBUG, ALLOWED_HOSTS | 33-41 |
| 2 | `DatabaseSettings` | `DB_` | PostgreSQL configuration | 96-120 |
| 3 | `RedisSettings` | `REDIS_` | Redis/Cache configuration | 123-141 |
| 4 | `LLMSettings` | - | Azure OpenAI, LangChain, OpenRouter | 300-322 |
| 5 | `GraphDBSettings` | `GRAPH_` | Neo4j configuration | 324-327 |
| 6 | `ABASqlServerSettings` | `ABA_SQL_` | ABA MSSQL configuration | 329-352 |
| 7 | `ClientAutoDBSettings` | `CLIENT_AUTO_DB_` | Client Automation DB | 342-352 |
| 8 | `ExternalServicesSettings` | - | GitHub, JIRA, Confluence, JFrog | 354-398 |
| 9 | `MinIOSettings` | `MINIO_` | S3 storage configuration | 406-420 |
| 10 | `CelerySettings` | `CELERY_` | Celery task queue | 423-480 |

---

## Migration Phases

### Phase 1: Preparation (30 min)

#### Tasks:
- [x] Install `pydantic-settings` (DONE)
- [] Create backup of current `settings.py`
- [] Create `config.py` file scaffold

#### Commands:
```bash
# Install pydantic-settings (done)
# pip install pydantic-settings

# Update requirements (done )
# echo "pydantic-settings>=2.0.0" >> requirements.txt

# Backup current settings
cp quality_management/settings.py quality_management/settings.py.backup
```

---

### Phase 2: Core Settings (45 min)

#### Target: `CoreSettings` + `DatabaseSettings` + `RedisSettings`

#### Step 2.1: Create `config.py` with Core Classes

```python
"""
quality_management/config.py
Pydantic settings classes for validated configuration.
"""
from pathlib import Path
from typing import List, Optional
from pydantic import field_validator, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory for .env file location
BASE_DIR = Path(__file__).resolve().parent.parent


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
    ALLOWED_HOSTS: List[str] = ['localhost', '127.0.0.1']
    
    @field_validator('ALLOWED_HOSTS', mode='before')
    @classmethod
    def parse_allowed_hosts(cls, v):
        """Parse comma-separated string to list."""
        if isinstance(v, str):
            return [h.strip() for h in v.split(',') if h.strip()]
        return v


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


# =============================================================================
# Instantiate Settings (Validation Happens Here!)
# =============================================================================
# This runs at module load time. If any required env var is missing,
# or if validation fails, Django will fail to start with a clear error.

core = CoreSettings()
database = DatabaseSettings()
redis = RedisSettings()
```

#### Step 2.2: Update `settings.py` Core Section

```python
"""
Django settings for quality_management project.
"""
from pathlib import Path

# Import validated configuration
from . import config

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# =============================================================================
# Core Django Settings (from Pydantic)
# =============================================================================
SECRET_KEY = config.core.SECRET_KEY
DEBUG = config.core.DEBUG
ALLOWED_HOSTS = config.core.ALLOWED_HOSTS

# =============================================================================
# Database Configuration (from Pydantic)
# =============================================================================
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config.database.NAME,
        'USER': config.database.USER,
        'PASSWORD': config.database.PASSWORD.get_secret_value(),
        'HOST': config.database.HOST,
        'PORT': config.database.PORT,
        'OPTIONS': {
            'connect_timeout': config.database.CONNECT_TIMEOUT,
            'options': f"-c statement_timeout={config.database.STATEMENT_TIMEOUT}ms",
            'keepalives': 1,
            'keepalives_idle': 30,
            'keepalives_interval': 10,
            'keepalives_count': 5,
        },
        'CONN_MAX_AGE': config.database.CONN_MAX_AGE,
        'CONN_HEALTH_CHECKS': True,
        'ATOMIC_REQUESTS': False,
        'AUTOCOMMIT': True,
    }
}

# =============================================================================
# Cache Configuration (from Pydantic)
# =============================================================================
REDIS_URL = config.redis.REDIS_URL

CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'IGNORE_EXCEPTIONS': True,
            'SOCKET_CONNECT_TIMEOUT': config.redis.REDIS_SOCKET_CONNECT_TIMEOUT,
            'SOCKET_TIMEOUT': config.redis.REDIS_SOCKET_TIMEOUT,
        },
        'KEY_PREFIX': config.redis.REDIS_KEY_PREFIX,
        'TIMEOUT': config.redis.REDIS_DEFAULT_TTL,
    }
}

# ... rest of Django settings
```

#### Validation Checkpoint Phase 2:
```bash
# Test Django can start
python manage.py check

# Test settings are accessible
python -c "from django.conf import settings; print(settings.SECRET_KEY[:5])"
```

---

### Phase 3: External Service Settings (1 hour)

#### Target: `LLMSettings` + `GraphDBSettings` + `ExternalServicesSettings`

#### Step 3.1: Add to `config.py`

```python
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
    
    # Azure OpenAI configuration
    AZURE_4O_BASE_URL: str = 'https://test-ai.azure-api.net'
    AZURE_4O_MODEL: str = 'gpt-4o-2024-05-13'
    AZURE_EMBEDDING_MODEL: str = 'text-embedding-3-small'
    AZURE_4O_API_VERSION: str = '2024-02-01'
    
    # LangChain configuration
    LANGCHAIN_TRACING_V2: bool = True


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


# Add to instantiation section:
llm = LLMSettings()
graph_db = GraphDBSettings()
external_services = ExternalServicesSettings()
```

#### Step 3.2: Update `settings.py`

```python
# =============================================================================
# LLM / AI Settings (from Pydantic)
# =============================================================================
AZURE_4O_OPENAI_KEY = config.llm.AZURE_4O_OPENAI_KEY.get_secret_value()
AZURE_4O_BASE_URL = config.llm.AZURE_4O_BASE_URL
AZURE_4O_MODEL = config.llm.AZURE_4O_MODEL
AZURE_EMBEDDING_MODEL = config.llm.AZURE_EMBEDDING_MODEL
AZURE_4O_API_VERSION = config.llm.AZURE_4O_API_VERSION
LANGCHAIN_TRACING_V2 = config.llm.LANGCHAIN_TRACING_V2
LANGCHAIN_API_KEY = config.llm.LANGCHAIN_API_KEY.get_secret_value()
OPENROUTER_API_KEY = config.llm.OPENROUTER_API_KEY.get_secret_value()

# =============================================================================
# Graph Database Settings (from Pydantic)
# =============================================================================
GRAPH_URI = config.graph_db.URI
GRAPH_USR = config.graph_db.USR
GRAPH_PWD = config.graph_db.PWD.get_secret_value()

# =============================================================================
# External Services Settings (from Pydantic)
# =============================================================================
GITHUB_TOKEN = config.external_services.GITHUB_PERSONAL_ACCESS_TOKEN.get_secret_value()

JIRA_SERVER = config.external_services.JIRA_SERVER
JIRA_EMAIL = config.external_services.JIRA_EMAIL
JIRA_API_TOKEN = config.external_services.JIRA_API_TOKEN.get_secret_value()

CONFLUENCE_SERVER = config.external_services.CONFLUENCE_SERVER
CONFLUENCE_API_TOKEN = config.external_services.CONFLUENCE_API_TOKEN.get_secret_value()
CONFLUENCE_EMAIL = config.external_services.CONFLUENCE_EMAIL

JFROG_USER = config.external_services.JFROG_USER
JFROG_TOKEN = config.external_services.JFROG_TOKEN.get_secret_value()

JWT_CREDENTIAL_EXPIRY_MINUTES = config.external_services.JWT_CREDENTIAL_EXPIRY_MINUTES
CREDENTIAL_CACHE_EXPIRY_SECONDS = config.external_services.CREDENTIAL_CACHE_EXPIRY_SECONDS
```

---

### Phase 4: SQL Server Settings (30 min)

#### Target: `ABASqlServerSettings` + `ClientAutoDBSettings`

#### Step 4.1: Add to `config.py`

```python
class ABASqlServerSettings(BaseSettings):
    """ABA SQL Server configuration."""
    
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_prefix='ABA_SQL_SERVER_',
        extra='ignore',
    )
    
    # Connection settings (note: no prefix after ABA_SQL_SERVER_)
    HOST: str = 'techsql2022.labs.microstrategy.com'  # Maps to ABA_SQL_SERVER
    PORT: str = '1433'
    DATABASE: str = 'POSTTESTDB'
    USERNAME: str = 'POSTTESTDB'
    PASSWORD: SecretStr
    DRIVER: str = '{ODBC Driver 17 for SQL Server}'
    
    # Timeout settings
    LOGIN_TIMEOUT: int = 30
    QUERY_TIMEOUT: int = 300
    CONNECTION_TIMEOUT: int = 30

    # Override the env_prefix for HOST which uses ABA_SQL_SERVER (no underscore suffix)
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )
    
    # Use explicit field mapping for non-standard env var names
    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        return (init_settings, env_settings, dotenv_settings, file_secret_settings)


# Alternative simpler approach - explicit env var names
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


# Add to instantiation section:
aba_sql = ABASqlSettings()
client_auto_db = ClientAutoDBSettings()
```

---

### Phase 5: Storage Settings (30 min)

#### Target: `MinIOSettings`

#### Step 5.1: Add to `config.py`

```python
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


# Add to instantiation section:
minio = MinIOSettings()
```

---

### Phase 6: Celery Settings (45 min)

#### Target: `CelerySettings`

#### Step 6.1: Add to `config.py`

```python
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


# Add to instantiation section:
celery = CelerySettings()
```

#### Step 6.2: Update `settings.py` Celery Section

```python
# =============================================================================
# Celery Configuration (from Pydantic)
# =============================================================================
CELERY_BROKER_URL = config.celery.get_broker_url(REDIS_URL)
CELERY_RESULT_BACKEND = config.celery.get_result_backend(REDIS_URL)

CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True

CELERY_RESULT_EXPIRES = config.celery.RESULT_EXPIRES
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = config.celery.TASK_TIME_LIMIT
CELERY_TASK_SOFT_TIME_LIMIT = config.celery.TASK_SOFT_TIME_LIMIT

CELERY_WORKER_PREFETCH_MULTIPLIER = config.celery.WORKER_PREFETCH_MULTIPLIER
CELERY_WORKER_MAX_TASKS_PER_CHILD = config.celery.WORKER_MAX_TASKS_PER_CHILD

# Task routing - kept as static config
CELERY_TASK_ROUTES = {
    'qm_app.tasks.aba_tasks.*': {'queue': 'aba'},
    'qm_app.services.visual_diff.tasks.visual_diff_analysis_task': {'queue': 'visual_diff'},
    'qm_app.services.aws_service.tasks.*': {'queue': 'aws'},
}

CELERY_TASK_QUEUES = {
    'default': {'exchange': 'default', 'routing_key': 'default'},
    'aba': {'exchange': 'aba', 'routing_key': 'aba'},
    'visual_diff': {'exchange': 'visual_diff', 'routing_key': 'visual_diff'},
    'aws': {'exchange': 'aws', 'routing_key': 'aws'},
}

CELERY_TASK_DEFAULT_QUEUE = 'default'
```

---

### Phase 7: Miscellaneous Settings (30 min)

#### Target: Remaining settings (Chroma, ABA, ETL, Security, etc.)

#### Step 7.1: Add to `config.py`

```python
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


# Add to instantiation section:
misc = MiscSettings()
security = SecuritySettings()
```

---

### Phase 8: Cleanup & Testing (1 hour)

#### Step 8.1: Remove Old Code

- [ ] Remove all `os.environ.get()` calls from `settings.py`
- [ ] Remove all `if X is None: raise ValueError()` blocks
- [ ] Remove `from dotenv import load_dotenv` and `load_dotenv()` call
- [ ] Remove manual type casting (`int()`, `.lower() == 'true'`)

#### Step 8.2: Update `.env.example`

Create or update `.env.example` with all required/optional variables documented.

#### Step 8.3: Test Commands

```bash
# 1. Check Django configuration
python manage.py check

# 2. Test database connection
python manage.py migrate --check

# 3. Run test suite
python manage.py test

# 4. Test settings access
python -c "
from django.conf import settings
print(f'DEBUG: {settings.DEBUG}')
print(f'ALLOWED_HOSTS: {settings.ALLOWED_HOSTS}')
print(f'DB: {settings.DATABASES[\"default\"][\"NAME\"]}')
print(f'AZURE_4O_MODEL: {settings.AZURE_4O_MODEL}')
"

# 5. Test Celery connection
celery -A quality_management inspect ping

# 6. Start development server
python manage.py runserver
```

---

## File Specifications

### Complete `config.py` Structure

```python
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
    # ... (as defined above)

class DatabaseSettings(BaseSettings):
    """PostgreSQL database configuration."""
    # ... (as defined above)

class RedisSettings(BaseSettings):
    """Redis configuration for cache and Celery."""
    # ... (as defined above)

class LLMSettings(BaseSettings):
    """LLM/AI service settings."""
    # ... (as defined above)

class GraphDBSettings(BaseSettings):
    """Neo4j graph database configuration."""
    # ... (as defined above)

class ExternalServicesSettings(BaseSettings):
    """External services: GitHub, JIRA, Confluence, JFrog."""
    # ... (as defined above)

class ABASqlSettings(BaseSettings):
    """ABA SQL Server configuration."""
    # ... (as defined above)

class ClientAutoDBSettings(BaseSettings):
    """Client Automation DB configuration."""
    # ... (as defined above)

class MinIOSettings(BaseSettings):
    """MinIO S3 storage configuration."""
    # ... (as defined above)

class CelerySettings(BaseSettings):
    """Celery task queue configuration."""
    # ... (as defined above)

class MiscSettings(BaseSettings):
    """Miscellaneous settings."""
    # ... (as defined above)

class SecuritySettings(BaseSettings):
    """Security-related settings."""
    # ... (as defined above)


# =============================================================================
# Instantiate Settings (Validation Happens Here!)
# =============================================================================

core = CoreSettings()
database = DatabaseSettings()
redis = RedisSettings()
llm = LLMSettings()
graph_db = GraphDBSettings()
external_services = ExternalServicesSettings()
aba_sql = ABASqlSettings()
client_auto_db = ClientAutoDBSettings()
minio = MinIOSettings()
celery = CelerySettings()
misc = MiscSettings()
security = SecuritySettings()
```

---

## Testing Strategy

### Unit Tests for Config

```python
# tests/test_config.py
import pytest
from unittest.mock import patch
from pydantic import ValidationError


class TestCoreSettings:
    """Test CoreSettings validation."""
    
    def test_missing_secret_key_raises_error(self):
        """SECRET_KEY is required."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                from quality_management.config import CoreSettings
                CoreSettings()
            assert 'SECRET_KEY' in str(exc_info.value)
    
    def test_debug_default_is_false(self):
        """DEBUG defaults to False."""
        with patch.dict('os.environ', {'SECRET_KEY': 'test-key'}):
            from quality_management.config import CoreSettings
            settings = CoreSettings()
            assert settings.DEBUG is False
    
    def test_allowed_hosts_parsed_from_string(self):
        """ALLOWED_HOSTS parses comma-separated string."""
        with patch.dict('os.environ', {
            'SECRET_KEY': 'test-key',
            'ALLOWED_HOSTS': 'host1,host2,host3'
        }):
            from quality_management.config import CoreSettings
            settings = CoreSettings()
            assert settings.ALLOWED_HOSTS == ['host1', 'host2', 'host3']


class TestDatabaseSettings:
    """Test DatabaseSettings validation."""
    
    def test_invalid_port_raises_error(self):
        """Port must be in valid range."""
        with patch.dict('os.environ', {
            'DB_PASSWORD': 'test',
            'DB_PORT': '99999'
        }):
            with pytest.raises(ValidationError) as exc_info:
                from quality_management.config import DatabaseSettings
                DatabaseSettings()
            assert 'Port must be between' in str(exc_info.value)
```

---

## Rollback Plan

If issues arise during migration:

### Quick Rollback (< 5 min)
```bash
# Restore backup
cp quality_management/settings.py.backup quality_management/settings.py

# Remove config.py
rm quality_management/config.py

# Restart server
python manage.py runserver
```

### Partial Rollback
If only some phases are causing issues, the modular design allows:

1. Comment out problematic settings class in `config.py`
2. Revert corresponding section in `settings.py` to use `os.environ.get()`
3. Keep working sections with Pydantic

---

## Migration Checklist

### Pre-Migration
- [x] Install `pydantic-settings>=2.0.0`
- [x] Backup `settings.py`
- [x] Ensure all environment variables are in `.env`
- [ ] Run existing test suite (baseline)

### During Migration
- [x] Phase 1: Preparation complete
- [x] Phase 2: Core + Database + Redis complete
- [x] Phase 3: LLM + Graph + External Services complete
- [x] Phase 4: SQL Server settings complete
- [x] Phase 5: MinIO settings complete
- [x] Phase 6: Celery settings complete
- [x] Phase 7: Misc settings complete
- [x] Phase 8: Cleanup complete

### Post-Migration
- [ ] All tests passing
- [x] Django can start without errors
- [ ] Celery workers can connect
- [x] Update `.env.example`
- [ ] Update README with new configuration approach
- [ ] Delete `settings.py.backup`

---

## Estimated Timeline

| Phase | Duration | Cumulative |
|-------|----------|------------|
| Phase 1: Preparation | 30 min | 30 min |
| Phase 2: Core Settings | 45 min | 1h 15min |
| Phase 3: External Services | 1 hour | 2h 15min |
| Phase 4: SQL Server | 30 min | 2h 45min |
| Phase 5: Storage | 30 min | 3h 15min |
| Phase 6: Celery | 45 min | 4h |
| Phase 7: Misc | 30 min | 4h 30min |
| Phase 8: Cleanup & Testing | 1 hour | **5h 30min** |

**Total Estimated Time: ~5-6 hours**

---

## Appendix: Benefits Summary

### Before Migration
```python
# Lots of repetitive, error-prone code
DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
DB_PORT = int(os.environ.get('DB_PORT', '5432'))
AZURE_4O_OPENAI_KEY = os.environ.get('AZURE_4O_OPENAI_KEY', None)
if AZURE_4O_OPENAI_KEY is None:
    raise ValueError('AZURE_4O_OPENAI_KEY is not set')
```

### After Migration
```python
# Clean, validated, type-safe
from . import config

DEBUG = config.core.DEBUG  # Already a bool
DB_PORT = config.database.PORT  # Already an int, validated
AZURE_4O_OPENAI_KEY = config.llm.AZURE_4O_OPENAI_KEY.get_secret_value()  # Required, hidden in logs
```

### Key Benefits
| Benefit | Description |
|---------|-------------|
| **Type Safety** | Full type hints with IDE autocomplete |
| **Validation** | Custom validators, range checks, URL validation |
| **Security** | `SecretStr` hides sensitive values in logs |
| **Organization** | Logical grouping by domain |
| **Documentation** | Self-documenting with field descriptions |
| **Testability** | Easy to mock settings in tests |
| **Error Messages** | Clear, detailed validation errors at startup |
