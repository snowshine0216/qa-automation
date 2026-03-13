# Django Settings Best Practices

## Overview

This document analyzes the current `quality_management/settings.py` file, identifies flaws and anti-patterns, and provides recommendations for improvement using **django-environ** or **pydantic-settings**.

---

## Current State Analysis

### Summary of Flaws

| Category | Severity | Description |
|----------|----------|-------------|
| Type Safety | 🔴 High | Manual type casting everywhere (`int()`, `.lower() == 'true'`) |
| Validation | 🔴 High | No validation of environment variable values |
| Required vs Optional | 🔴 High | Inconsistent handling of required variables |
| Default Values | 🟠 Medium | Sensitive defaults in code (passwords, usernames) |
| Configuration Sprawl | 🟠 Medium | 500+ lines with mixed concerns |
| Boolean Parsing | 🟡 Low | Repeated `.lower() == 'true'` pattern |
| Documentation | 🟡 Low | No schema for required environment variables |

---

## Detailed Flaw Analysis

### 1. ❌ Manual Type Casting (Anti-Pattern)

**Current Implementation:**
```python
# settings.py - Lines 99-116, 370-385, etc.
'connect_timeout': int(os.environ.get('DB_CONNECT_TIMEOUT', '30')),
ABA_SQL_SERVER_LOGIN_TIMEOUT = int(os.environ.get('ABA_SQL_SERVER_LOGIN_TIMEOUT', '30'))
JWT_CREDENTIAL_EXPIRY_MINUTES = int(os.environ.get('JWT_CREDENTIAL_EXPIRY_MINUTES', 15))
```

**Problems:**
- No validation if the value is actually an integer
- Will crash with `ValueError` if user provides `"abc"` instead of `"30"`
- Inconsistent: some defaults are strings (`'30'`), others are integers (`15`)
- No range validation (what if someone sets timeout to `-1`?)

---

### 2. ❌ Inconsistent Boolean Parsing

**Current Implementation:**
```python
# Repeated 15+ times throughout the file
DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
LANGCHAIN_TRACING_V2 = os.environ.get('LANGCHAIN_TRACING_V2', 'true').lower() == 'true'
MINIO_SECURE = os.environ.get('MINIO_SECURE', 'false').lower() == 'true'
```

**Problems:**
- Boilerplate code repeated everywhere
- Only accepts `'true'` as truthy; `'yes'`, `'1'`, `'on'` will be treated as `False`
- Easy to make typos like `.lower() = 'true'` or forget `.lower()`

---

### 3. ❌ Required Variables Without Clear Contract

**Current Implementation:**
```python
# Lines 333-354, 387-400, 426-428
AZURE_4O_OPENAI_KEY = os.environ.get('AZURE_4O_OPENAI_KEY', None)
if AZURE_4O_OPENAI_KEY is None:
    raise ValueError('AZURE_4O_OPENAI_KEY is not set')

GITHUB_TOKEN = os.environ.get('GITHUB_PERSONAL_ACCESS_TOKEN', None)
if not GITHUB_TOKEN:
    raise ValueError('GITHUB_PERSONAL_ACCESS_TOKEN is not set')
```

**Problems:**
- 6 different places with `raise ValueError` pattern
- Error messages are scattered; developers must read entire file to know what's required
- No centralized documentation of required vs. optional variables
- Some use `if X is None:` while others use `if not X:` (inconsistent)

---

### 4. ❌ Sensitive Default Values in Code

**Current Implementation:**
```python
# Lines 100-101, 263-264, 287-289, 359
'USER': os.environ.get('DB_USER', 'postgres'),
'PASSWORD': os.environ.get('DB_PASSWORD', 'postgres'),

'username': os.environ.get('JENKINS_ANDROID_USERNAME', 'xuyin'),
'password': os.environ.get('JENKINS_ANDROID_PASSWORD', '1234'),

GRAPH_PWD = os.environ.get('GRAPH_PWD', 'newman1#')
```

**Problems:**
- Sensitive credentials are hardcoded as defaults
- If `.env` file is missing, app runs with default credentials (security risk)
- Default passwords in source code (visible in git history forever)
- Some defaults look like real development credentials (`'xuyin'`, `'1234'`)

---

### 5. ❌ No URL Validation

**Current Implementation:**
```python
# Lines 262-291
'url': os.environ.get('JENKINS_WEB_URL', 'http://tec-l-1081462.labs.microstrategy.com:8080/'),
AZURE_4O_BASE_URL = os.environ.get('AZURE_4O_BASE_URL', 'https://test-ai.azure-api.net')
REDIS_URL = os.environ.get('REDIS_URL', 'redis://redis:6379/0')
```

**Problems:**
- No validation that URLs are properly formatted
- No validation of URL scheme (http vs https)
- If user provides `"not-a-url"`, the error only appears at runtime when the URL is used

---

### 6. ❌ Configuration Sprawl

**Current State:**
- 518 lines of settings
- Multiple domains mixed together:
  - Django core settings
  - Database configurations (PostgreSQL, MSSQL)
  - External services (Jenkins, JIRA, Confluence)
  - Storage (MinIO, S3)
  - Task queue (Celery)
  - AI/LLM settings (Azure OpenAI, OpenRouter)
  - Graph database (Neo4j)

**Problems:**
- Difficult to maintain and understand
- Hard to find specific settings
- No logical grouping or separation of concerns

---

## Solution 1: django-environ

### Installation

```bash
pip install django-environ
```

### Refactored Settings Example

```python
# settings.py
import environ
from pathlib import Path

# Initialize environ
env = environ.Env(
    # Default casting and values
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ['localhost', '127.0.0.1']),
    
    # Database settings with defaults
    DB_CONNECT_TIMEOUT=(int, 30),
    DB_STATEMENT_TIMEOUT=(int, 300000),
    DB_CONN_MAX_AGE=(int, 300),
    
    # Redis settings
    REDIS_URL=(str, 'redis://redis:6379/0'),
    
    # Boolean settings
    MINIO_SECURE=(bool, False),
    LANGCHAIN_TRACING_V2=(bool, False),
    
    # Timeouts
    ABA_SQL_SERVER_LOGIN_TIMEOUT=(int, 30),
    ABA_SQL_SERVER_QUERY_TIMEOUT=(int, 300),
    JWT_CREDENTIAL_EXPIRY_MINUTES=(int, 15),
)

# Read .env file
BASE_DIR = Path(__file__).resolve().parent.parent
environ.Env.read_env(BASE_DIR / '.env')

# Core Django settings
SECRET_KEY = env('SECRET_KEY')  # Will raise ImproperlyConfigured if not set
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env('ALLOWED_HOSTS')

# Database configuration using django-environ's db() helper
DATABASES = {
    'default': env.db('DATABASE_URL', default='postgres://postgres:postgres@db:5432/quality_management'),
}
# Add custom options
DATABASES['default']['OPTIONS'] = {
    'connect_timeout': env('DB_CONNECT_TIMEOUT'),
    'options': f"-c statement_timeout={env('DB_STATEMENT_TIMEOUT')}ms",
    'keepalives': 1,
    'keepalives_idle': 30,
    'keepalives_interval': 10,
    'keepalives_count': 5,
}
DATABASES['default']['CONN_MAX_AGE'] = env('DB_CONN_MAX_AGE')
DATABASES['default']['CONN_HEALTH_CHECKS'] = True

# Cache using django-environ's cache() helper
CACHES = {
    'default': env.cache('REDIS_URL'),
}

# Required API keys (will raise error if missing)
AZURE_4O_OPENAI_KEY = env('AZURE_4O_OPENAI_KEY')
LANGCHAIN_API_KEY = env('LANGCHAIN_API_KEY')
OPENROUTER_API_KEY = env('OPENROUTER_API_KEY')
GITHUB_TOKEN = env('GITHUB_PERSONAL_ACCESS_TOKEN')
JIRA_API_TOKEN = env('JIRA_API_TOKEN')
JFROG_USER = env('JFROG_USER')
JFROG_TOKEN = env('JFROG_TOKEN')

# Optional settings with defaults
AZURE_4O_BASE_URL = env('AZURE_4O_BASE_URL', default='https://test-ai.azure-api.net')
AZURE_4O_MODEL = env('AZURE_4O_MODEL', default='gpt-4o-2024-05-13')
```

### Benefits of django-environ

| Feature | Benefit |
|---------|---------|
| Type casting | Automatic: `env('PORT')` returns int if declared as `int` |
| Required variables | Clear error: `ImproperlyConfigured: Set the X environment variable` |
| Boolean parsing | Supports `'true'`, `'yes'`, `'1'`, `'on'` (case-insensitive) |
| URL parsing | `env.db()`, `env.cache()`, `env.url()` for validated URLs |
| List parsing | `env.list('HOSTS')` parses `'a,b,c'` to `['a', 'b', 'c']` |
| JSON parsing | `env.json('CONFIG')` parses JSON strings |

---

## Solution 2: pydantic-settings (Recommended)

### Installation

```bash
pip install pydantic-settings
```

### ⚠️ Critical Concept: Django Requires Module-Level Variables

> **Important**: Django reads `settings.py` and expects **module-level global variables** like `SECRET_KEY`, `DEBUG`, `DATABASES`, etc. You **cannot** replace `settings.py` entirely with Pydantic classes.

**Correct Pattern**: Use Pydantic to **validate** environment variables, then **assign** the validated values to Django's global variables.

```
┌─────────────────────────────────────────────────────────────────┐
│                        settings.py                               │
├─────────────────────────────────────────────────────────────────┤
│  1. Define Pydantic classes (validation + type hints)           │
│  2. Instantiate at module load time                              │
│  3. Assign validated values to Django's global variables         │
└─────────────────────────────────────────────────────────────────┘
```

---

### Approach A: Single File (Recommended for Most Projects)

Keep everything in **one `settings.py` file** - simpler and easier to maintain.

```python
"""
Django settings with pydantic-settings validation.
File: quality_management/settings.py
"""
from pathlib import Path
from typing import List
from pydantic import field_validator, AnyHttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

# =============================================================================
# STEP 1: Define Pydantic Settings Classes (Validation Layer)
# =============================================================================

class CoreSettings(BaseSettings):
    """Core Django settings with validation."""
    
    model_config = SettingsConfigDict(
        env_file='.env',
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
        if isinstance(v, str):
            return [h.strip() for h in v.split(',')]
        return v


class DatabaseSettings(BaseSettings):
    """PostgreSQL database settings."""
    
    model_config = SettingsConfigDict(
        env_file='.env',
        env_prefix='DB_',  # Reads DB_NAME, DB_USER, etc.
        extra='ignore',
    )
    
    NAME: str = 'quality_management'
    USER: str  # Required
    PASSWORD: str  # Required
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


class RedisSettings(BaseSettings):
    """Redis settings."""
    
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    
    REDIS_URL: str = 'redis://redis:6379/0'


class LLMSettings(BaseSettings):
    """LLM/AI service settings."""
    
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    
    # Required API keys (will fail at startup if missing)
    AZURE_4O_OPENAI_KEY: str
    LANGCHAIN_API_KEY: str
    OPENROUTER_API_KEY: str
    
    # Optional with defaults
    AZURE_4O_BASE_URL: str = 'https://test-ai.azure-api.net'
    AZURE_4O_MODEL: str = 'gpt-4o-2024-05-13'
    AZURE_EMBEDDING_MODEL: str = 'text-embedding-3-small'
    AZURE_4O_API_VERSION: str = '2024-02-01'
    LANGCHAIN_TRACING_V2: bool = False


class MinIOSettings(BaseSettings):
    """MinIO S3 storage settings."""
    
    model_config = SettingsConfigDict(
        env_file='.env',
        env_prefix='MINIO_',
        extra='ignore',
    )
    
    ENDPOINT: str = 'minio:9000'
    ACCESS_KEY: str  # Required
    SECRET_KEY: str  # Required
    BUCKET_NAME: str = 'qanalyst-storage'
    TTL_DAYS: int = 7
    SECURE: bool = False
    
    @field_validator('TTL_DAYS')
    @classmethod
    def validate_ttl(cls, v):
        if v < 1:
            raise ValueError('TTL must be at least 1 day')
        return v


# =============================================================================
# STEP 2: Instantiate Settings (Validation Happens Here!)
# =============================================================================
# This runs at module load time. If any required env var is missing,
# or if validation fails, Django will fail to start with a clear error.

_core = CoreSettings()
_db = DatabaseSettings()
_redis = RedisSettings()
_llm = LLMSettings()
_minio = MinIOSettings()


# =============================================================================
# STEP 3: Assign to Django's Global Variables
# =============================================================================
# Django expects these module-level variables. We assign validated values.

BASE_DIR = Path(__file__).resolve().parent.parent

# Core Django settings (from Pydantic)
SECRET_KEY = _core.SECRET_KEY
DEBUG = _core.DEBUG
ALLOWED_HOSTS = _core.ALLOWED_HOSTS

# Database configuration (from Pydantic)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': _db.NAME,
        'USER': _db.USER,
        'PASSWORD': _db.PASSWORD,
        'HOST': _db.HOST,
        'PORT': _db.PORT,
        'OPTIONS': {
            'connect_timeout': _db.CONNECT_TIMEOUT,
            'options': f"-c statement_timeout={_db.STATEMENT_TIMEOUT}ms",
            'keepalives': 1,
            'keepalives_idle': 30,
            'keepalives_interval': 10,
            'keepalives_count': 5,
        },
        'CONN_MAX_AGE': _db.CONN_MAX_AGE,
        'CONN_HEALTH_CHECKS': True,
    }
}

# Redis/Cache configuration (from Pydantic)
REDIS_URL = _redis.REDIS_URL
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'IGNORE_EXCEPTIONS': True,
            'SOCKET_CONNECT_TIMEOUT': 15,
            'SOCKET_TIMEOUT': 15,
        },
        'KEY_PREFIX': 'qm',
        'TIMEOUT': 60 * 60 * 24 * 7,
    }
}

# LLM settings (from Pydantic)
AZURE_4O_OPENAI_KEY = _llm.AZURE_4O_OPENAI_KEY
AZURE_4O_BASE_URL = _llm.AZURE_4O_BASE_URL
AZURE_4O_MODEL = _llm.AZURE_4O_MODEL
AZURE_EMBEDDING_MODEL = _llm.AZURE_EMBEDDING_MODEL
AZURE_4O_API_VERSION = _llm.AZURE_4O_API_VERSION
LANGCHAIN_API_KEY = _llm.LANGCHAIN_API_KEY
LANGCHAIN_TRACING_V2 = _llm.LANGCHAIN_TRACING_V2
OPENROUTER_API_KEY = _llm.OPENROUTER_API_KEY

# MinIO settings (from Pydantic)
MINIO_ENDPOINT = _minio.ENDPOINT
MINIO_ACCESS_KEY = _minio.ACCESS_KEY
MINIO_SECRET_KEY = _minio.SECRET_KEY
MINIO_BUCKET_NAME = _minio.BUCKET_NAME
MINIO_TTL_DAYS = _minio.TTL_DAYS
MINIO_SECURE = _minio.SECURE


# =============================================================================
# STEP 4: Regular Django Settings (No Pydantic Needed)
# =============================================================================
# These don't need environment variables, so keep them as regular settings.

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'channels',
    'rest_framework',
    'qm_app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# ... rest of Django settings
```

---

### Approach B: Separate Config File (For Large Projects)

For very large projects, you can split Pydantic classes into a separate file:

```
quality_management/
├── config.py          # Pydantic settings classes
└── settings.py        # Django settings (imports from config.py)
```

**config.py** - Pydantic validation classes:
```python
"""
Environment configuration with Pydantic validation.
File: quality_management/config.py
"""
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CoreSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    
    SECRET_KEY: str
    DEBUG: bool = False
    ALLOWED_HOSTS: List[str] = ['localhost', '127.0.0.1']
    
    @field_validator('ALLOWED_HOSTS', mode='before')
    @classmethod
    def parse_allowed_hosts(cls, v):
        if isinstance(v, str):
            return [h.strip() for h in v.split(',')]
        return v


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_prefix='DB_', extra='ignore')
    
    NAME: str = 'quality_management'
    USER: str
    PASSWORD: str
    HOST: str = 'db'
    PORT: int = 5432
    CONNECT_TIMEOUT: int = 30
    STATEMENT_TIMEOUT: int = 300000
    CONN_MAX_AGE: int = 300


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    
    AZURE_4O_OPENAI_KEY: str
    LANGCHAIN_API_KEY: str
    OPENROUTER_API_KEY: str
    AZURE_4O_BASE_URL: str = 'https://test-ai.azure-api.net'
    AZURE_4O_MODEL: str = 'gpt-4o-2024-05-13'


# Instantiate once at module load
core = CoreSettings()
database = DatabaseSettings()
llm = LLMSettings()
```

**settings.py** - Django settings:
```python
"""
Django settings file.
File: quality_management/settings.py
"""
from pathlib import Path
from . import config  # Import validated config

BASE_DIR = Path(__file__).resolve().parent.parent

# Assign from validated Pydantic config to Django globals
SECRET_KEY = config.core.SECRET_KEY
DEBUG = config.core.DEBUG
ALLOWED_HOSTS = config.core.ALLOWED_HOSTS

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config.database.NAME,
        'USER': config.database.USER,
        'PASSWORD': config.database.PASSWORD,
        'HOST': config.database.HOST,
        'PORT': config.database.PORT,
        'OPTIONS': {
            'connect_timeout': config.database.CONNECT_TIMEOUT,
        },
        'CONN_MAX_AGE': config.database.CONN_MAX_AGE,
    }
}

AZURE_4O_OPENAI_KEY = config.llm.AZURE_4O_OPENAI_KEY
LANGCHAIN_API_KEY = config.llm.LANGCHAIN_API_KEY
OPENROUTER_API_KEY = config.llm.OPENROUTER_API_KEY

# Regular Django settings...
INSTALLED_APPS = [...]
MIDDLEWARE = [...]
```

---

### ❌ Anti-Pattern: Don't Do This!

```python
# ❌ WRONG - Django won't find the settings!
class Settings(BaseSettings):
    SECRET_KEY: str
    DEBUG: bool

settings = Settings()  # Django doesn't know about this!

# Django looks for: SECRET_KEY, DEBUG at module level
# But they're hidden inside settings.SECRET_KEY, settings.DEBUG
```

### ✅ Correct Pattern: Always assign to globals

```python
# ✅ CORRECT - Validate with Pydantic, assign to Django globals
class Settings(BaseSettings):
    SECRET_KEY: str
    DEBUG: bool

_settings = Settings()  # Pydantic validates

# Django expects module-level variables:
SECRET_KEY = _settings.SECRET_KEY  # ✅ Django finds this
DEBUG = _settings.DEBUG            # ✅ Django finds this
```

### Benefits of pydantic-settings

| Feature | Benefit |
|---------|---------|
| Type safety | Full type hints with IDE autocomplete |
| Validation | Custom validators for business rules |
| Documentation | Self-documenting with field descriptions |
| Nested config | Organize settings into logical groups |
| Required fields | Fields without defaults are required |
| Default values | Clear distinction between required and optional |
| URL validation | Built-in URL types: `AnyHttpUrl`, `PostgresDsn`, `RedisDsn` |
| Testability | Easy to mock settings in tests |
| Error messages | Clear, detailed validation error messages |

---

## Comparison: django-environ vs pydantic-settings

| Aspect | django-environ | pydantic-settings |
|--------|---------------|-------------------|
| **Type Safety** | Basic casting | Full type hints + validation |
| **IDE Support** | Limited | Excellent (autocomplete, type checking) |
| **Nested Config** | No | Yes |
| **Custom Validation** | No | Yes (field_validator) |
| **Learning Curve** | Low | Medium |
| **Django Integration** | Native | Requires adapter |
| **Testing** | Standard | Easier mocking |
| **Documentation** | Env file only | Self-documenting models |
| **Best For** | Simple projects | Large, complex projects |

### Recommendation

For **quality_management** project with 500+ lines of settings and multiple external services:

**Use pydantic-settings** because:
1. Complex configuration with many domains (database, LLM, storage, CI/CD)
2. Need for custom validation (port ranges, TTL values, URL formats)
3. Better organization through nested settings classes
4. Team benefits from IDE autocomplete and type checking
5. Easier to test settings in isolation

---

## Migration Strategy

### Phase 1: Preparation (1-2 hours)
1. Install `pydantic-settings`
2. Create `settings/` directory structure
3. Create `.env.example` with all required variables

### Phase 2: Core Migration (2-3 hours)
1. Create `CoreSettings` class
2. Create `DatabaseSettings` class
3. Create `RedisSettings` class
4. Update main `settings.py` to use new classes

### Phase 3: External Services (2-3 hours)
1. Create `LLMSettings` class
2. Create `JenkinsSettings` class
3. Create `JiraConfluenceSettings` class
4. Create `MinIOSettings` class

### Phase 4: Celery & Remaining (1-2 hours)
1. Create `CelerySettings` class
2. Migrate remaining settings
3. Remove old `os.environ.get()` calls

### Phase 5: Testing & Documentation (1-2 hours)
1. Update tests to use new settings
2. Update `.env.example`
3. Document required vs optional variables

---

## Example .env.example File

```bash
# =============================================================================
# Core Django Settings
# =============================================================================
SECRET_KEY=your-secret-key-here
DEBUG=false
ALLOWED_HOSTS=localhost,127.0.0.1

# =============================================================================
# Database Configuration (Required)
# =============================================================================
DB_NAME=quality_management
DB_USER=                    # Required
DB_PASSWORD=                # Required
DB_HOST=db
DB_PORT=5432
DB_CONNECT_TIMEOUT=30
DB_STATEMENT_TIMEOUT=300000
DB_CONN_MAX_AGE=300

# =============================================================================
# Redis Configuration
# =============================================================================
REDIS_URL=redis://redis:6379/0

# =============================================================================
# LLM / AI Services (Required)
# =============================================================================
AZURE_4O_OPENAI_KEY=           # Required
AZURE_4O_BASE_URL=https://test-ai.azure-api.net
AZURE_4O_MODEL=gpt-4o-2024-05-13
AZURE_EMBEDDING_MODEL=text-embedding-3-small
AZURE_4O_API_VERSION=2024-02-01

LANGCHAIN_API_KEY=          # Required
LANGCHAIN_TRACING_V2=true

OPENROUTER_API_KEY=         # Required

# =============================================================================
# Neo4j Graph Database
# =============================================================================
GRAPH_URI=neo4j://10.23.35.208:7687
GRAPH_USR=neo4j
GRAPH_PWD=                  # Required

# =============================================================================
# GitHub
# =============================================================================
GITHUB_PERSONAL_ACCESS_TOKEN=  # Required

# =============================================================================
# JIRA / Confluence
# =============================================================================
JIRA_SERVER=https://strategyagile.atlassian.net/jira
JIRA_EMAIL=your-email@company.com
JIRA_API_TOKEN=             # Required
JIRA_STATUS_UPDATES_ENABLED=true

# =============================================================================
# JFrog Artifactory
# =============================================================================
JFROG_USER=                 # Required
JFROG_TOKEN=                # Required

# =============================================================================
# MinIO S3 Storage
# =============================================================================
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=           # Required
MINIO_SECRET_KEY=           # Required
MINIO_BUCKET_NAME=qanalyst-storage
MINIO_TTL_DAYS=7
MINIO_SECURE=false

# =============================================================================
# Jenkins CI Servers (Required for CI integration)
# =============================================================================
JENKINS_WEB_URL=http://tec-l-1081462.labs.microstrategy.com:8080/
JENKINS_WEB_USERNAME=
JENKINS_WEB_PASSWORD=

# ... additional Jenkins servers

# =============================================================================
# ABA SQL Server
# =============================================================================
ABA_SQL_SERVER=techsql2022.labs.microstrategy.com
ABA_SQL_SERVER_PORT=1433
ABA_SQL_SERVER_DATABASE=POSTTESTDB
ABA_SQL_SERVER_USERNAME=
ABA_SQL_SERVER_PASSWORD=
```

---

## Validation Error Examples

### pydantic-settings Validation Error

```python
# When AZURE_4O_OPENAI_KEY is missing:
pydantic_core._pydantic_core.ValidationError: 1 validation error for LLMSettings
AZURE_4O_OPENAI_KEY
  Field required [type=missing, input_value={}, input_type=dict]
```

### Current Settings Error (Less Helpful)

```python
# Current implementation:
ValueError: AZURE_4O_OPENAI_KEY is not set
```

### pydantic Custom Validation Error

```python
# When DB_PORT is invalid:
pydantic_core._pydantic_core.ValidationError: 1 validation error for DatabaseSettings
PORT
  Value error, Port must be between 1 and 65535 [type=value_error, input_value=99999]
```

---

## Testing Settings

### With pydantic-settings

```python
# tests/conftest.py
import pytest
from unittest.mock import patch
from quality_management.settings.base import DatabaseSettings, LLMSettings

@pytest.fixture
def mock_database_settings():
    """Provide mock database settings for testing."""
    return DatabaseSettings(
        NAME='test_db',
        USER='test_user',
        PASSWORD='test_password',
        HOST='localhost',
        PORT=5432,
    )

@pytest.fixture
def mock_llm_settings():
    """Provide mock LLM settings for testing."""
    return LLMSettings(
        AZURE_4O_OPENAI_KEY='test-key',
        LANGCHAIN_API_KEY='test-key',
        OPENROUTER_API_KEY='test-key',
    )
```

---

## Conclusion

The current `settings.py` file has several flaws that make it:
- **Error-prone**: Manual type casting and validation
- **Insecure**: Hardcoded default credentials
- **Hard to maintain**: 500+ lines of mixed concerns
- **Poorly documented**: No clear schema for required variables

**Recommended Solution**: Migrate to **pydantic-settings** for:
- Strong type safety and validation
- Self-documenting configuration classes
- Better organization through nested settings
- Improved developer experience with IDE support
- Easier testing through mockable settings

**Estimated Migration Time**: 8-12 hours for full migration

---

## Related Documentation

- [django-environ Documentation](https://django-environ.readthedocs.io/)
- [pydantic-settings Documentation](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Django Settings Best Practices](https://docs.djangoproject.com/en/5.1/topics/settings/)
- [12-Factor App Configuration](https://12factor.net/config)
