# Logging Best Practices

> A comprehensive guide for implementing robust logging in the Quality Management application.

## Table of Contents

- [Overview](#overview)
- [Current Implementation Issues](#current-implementation-issues)
- [Recommended Architecture](#recommended-architecture)
- [Implementation Guide](#implementation-guide)
- [Configuration](#configuration)
- [Usage Patterns](#usage-patterns)
- [Migration Steps](#migration-steps)

---

## Overview

Effective logging is crucial for debugging, monitoring, and auditing application behavior. This document outlines the issues with the current logging implementation and provides best practices for a modern, production-ready logging solution.

### Recommended Stack

| Component | Current | Recommended |
|-----------|---------|-------------|
| Library | Python `logging` | `loguru` |
| Configuration | Hardcoded | Pydantic Settings |
| Rotation | Size-based | Time-based (daily) |
| Structure | Flat text | Structured (JSON-capable) |
| Output | Single file | Multiple targeted files |

---

## Current Implementation Issues

### 📍 File: `qm_app/utils/logger.py`

The current implementation has several issues that limit its effectiveness in a production environment:

### 1. Hardcoded Log Level ❌

**Problem:** Log level is fixed to `logging.INFO`, ignoring environment configuration.

```python
# Current (problematic)
def get_logger(name, level=logging.INFO):
    ...
```

**Impact:** Cannot adjust log verbosity per environment (dev/staging/prod) without code changes.

---

### 2. Unused Variable ❌

**Problem:** A timestamp variable is created but never used.

```python
# Line 49 - unused variable
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
logger = logging.getLogger(name)  # timestamp is never used
```

**Impact:** Code clutter, potential memory waste, suggests incomplete implementation.

---

### 3. Side Effects at Import Time ❌

**Problem:** The module modifies `.gitignore` when imported.

```python
# Executed on import - modifies filesystem
if 'logs/' not in gitignore_content:
    with open(GITIGNORE_PATH, 'a') as f:
        f.write('\n# Ignore logs directory\nlogs/\n')
```

**Impact:** 
- Unexpected file modifications
- Race conditions in multi-process scenarios
- Violates principle of least surprise

---

### 4. No Centralized Configuration ❌

**Problem:** Each logger is configured independently without a central configuration manager.

```python
# 20+ logger instances created at module level
app_logger = get_logger('qm_app')
jenkins_logger = get_logger('jenkins_service')
rally_logger = get_logger('rally_service')
# ... 17 more loggers
```

**Impact:**
- Inconsistent configuration across loggers
- Difficult to change global settings
- Memory overhead from many logger instances

---

### 5. No Log Separation by Severity ❌

**Problem:** All log levels go to the same file.

```python
# All logs in one file
log_file = LOGS_DIR / f"{name}.log"
```

**Impact:**
- Harder to find critical errors
- Slower debugging in production
- No priority-based retention policies

---

### 6. Size-Based Rotation Only ❌

**Problem:** Uses only size-based rotation, not time-based.

```python
file_handler = logging.handlers.RotatingFileHandler(
    log_file,
    maxBytes=5 * 1024 * 1024,  # 5MB
    backupCount=5,
)
```

**Impact:**
- Inconsistent log file boundaries
- Harder to correlate logs with specific dates
- Potential for very old logs if application is quiet

---

### 7. No Structured Logging ❌

**Problem:** Cannot attach metadata/context to log entries.

```python
# Current - flat string only
logger.info("User action completed")

# Needed - structured data
logger.info("User action completed", user_id=123, action="create")
```

**Impact:**
- Limited searchability
- Cannot filter by specific fields
- Poor integration with log aggregation tools (ELK, Datadog)

---

### 8. No Compression for Old Logs ❌

**Problem:** Backup log files are not compressed.

**Impact:**
- Unnecessary disk space usage
- Longer retention means more disk consumption

---

### 9. Handler Duplication Risk ❌

**Problem:** Current pattern of clearing handlers is fragile.

```python
if logger.handlers:
    logger.handlers.clear()  # Can cause race conditions
```

**Impact:**
- Potential for duplicate log entries
- Race conditions in multi-threaded applications

---

## Recommended Architecture

### Using `loguru` for Modern Logging

```python
"""
Logging Management Module
Provides structured logging with multiple output targets and configurable levels.
"""

import sys
import os
from typing import Optional
from loguru import logger


class LoggerManager:
    """
    Centralized Logger Manager
    
    Provides unified logging configuration and management.
    Supports file output, console output, and structured logging.
    """
    
    _initialized = False
    
    @classmethod
    def initialize(cls, log_dir: Optional[str] = None) -> None:
        """
        Initialize logging configuration.
        
        Args:
            log_dir: Log file directory. Defaults to project_root/logs.
        """
        if cls._initialized:
            return
        
        # Remove default handlers
        logger.remove()
        
        # Set log directory
        if log_dir is None:
            project_root = os.path.dirname(os.path.dirname(__file__))
            log_dir = os.path.join(project_root, "logs")
        
        # Ensure directory exists
        os.makedirs(log_dir, exist_ok=True)
        
        # Import settings (use your actual settings module)
        from quality_management.config import settings
        log_level = getattr(settings, 'LOG_LEVEL', 'INFO')
        
        # Console output with colors
        logger.add(
            sys.stdout,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                   "<level>{level: <8}</level> | "
                   "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
                   "<level>{message}</level>",
            level=log_level,
            colorize=True,
            backtrace=True,
            diagnose=True
        )
        
        # Application log file (daily rotation)
        logger.add(
            os.path.join(log_dir, "app_{time:YYYY-MM-DD}.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
            level=log_level,
            rotation="00:00",       # Rotate daily at midnight
            retention="30 days",    # Keep 30 days
            compression="zip",      # Compress old logs
            encoding="utf-8",
            backtrace=True,
            diagnose=True
        )
        
        # Error log file (longer retention)
        logger.add(
            os.path.join(log_dir, "error_{time:YYYY-MM-DD}.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
            level="ERROR",
            rotation="00:00",
            retention="90 days",    # Keep errors longer
            compression="zip",
            encoding="utf-8",
            backtrace=True,
            diagnose=True
        )
        
        # API-specific log file
        logger.add(
            os.path.join(log_dir, "api_{time:YYYY-MM-DD}.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {extra[api_name]} | {message}",
            level="INFO",
            rotation="00:00",
            retention="7 days",
            compression="zip",
            encoding="utf-8",
            filter=lambda record: "api_name" in record["extra"]
        )
        
        cls._initialized = True
        logger.info(f"Logging system initialized with level: {log_level}")
    
    @classmethod
    def get_logger(cls, name: str = None):
        """
        Get a configured logger instance.
        
        Args:
            name: Logger name for context.
            
        Returns:
            Configured logger instance.
        """
        if not cls._initialized:
            cls.initialize()
        
        if name:
            return logger.bind(name=name)
        return logger
```

---

## Configuration

### Environment-Based Configuration

```python
# quality_management/config.py
from pydantic_settings import BaseSettings


class LoggingSettings(BaseSettings):
    """Logging configuration settings."""
    
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "logs"
    LOG_ROTATION: str = "00:00"  # Daily at midnight
    LOG_RETENTION_DAYS: int = 30
    ERROR_LOG_RETENTION_DAYS: int = 90
    API_LOG_RETENTION_DAYS: int = 7
    ENABLE_COMPRESSION: bool = True
    ENABLE_CONSOLE: bool = True
    ENABLE_FILE: bool = True
    
    class Config:
        env_prefix = "LOGGING_"
```

### Environment Variables

```bash
# .env
LOGGING_LOG_LEVEL=DEBUG
LOGGING_LOG_DIR=/app/logs
LOGGING_LOG_RETENTION_DAYS=60
LOGGING_ERROR_LOG_RETENTION_DAYS=180
```

---

## Usage Patterns

### Basic Usage

```python
from qm_app.utils.logger import LoggerManager

# Get a named logger
logger = LoggerManager.get_logger("my_module")

# Basic logging
logger.info("Application started")
logger.warning("Configuration missing, using defaults")
logger.error("Failed to connect to database")
```

### Structured Logging with Context

```python
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger("user_service")

# Add context that persists across log calls
user_logger = logger.bind(user_id=12345, session_id="abc123")
user_logger.info("User logged in")
user_logger.info("User updated profile")

# Add temporary context for single log
logger.info("Order created", order_id="ORD-001", total=99.99)
```

### API Call Logging

```python
from qm_app.utils.logger import log_api_call

# Log successful API call
log_api_call(
    api_name="github_api",
    method="GET",
    url="https://api.github.com/repos/org/repo",
    status_code=200,
    response_time=156.3
)

# Log failed API call
log_api_call(
    api_name="github_api",
    method="POST",
    url="https://api.github.com/repos/org/repo/issues",
    status_code=403,
    response_time=89.1,
    error="Rate limit exceeded"
)
```

### Tool/Function Execution Logging

```python
from qm_app.utils.logger import log_tool_execution

# Log successful execution
log_tool_execution(
    tool_name="image_analyzer",
    input_data={"image_url": "https://example.com/img.png"},
    output_data={"match_score": 0.95},
    execution_time=1234.5
)

# Log failed execution
log_tool_execution(
    tool_name="image_analyzer",
    input_data={"image_url": "https://example.com/img.png"},
    error="Image URL not accessible",
    execution_time=500.0
)
```

---

## Migration Steps

### Phase 1: Install Dependencies (Done)

```bash
pip install loguru
# Add to requirements.txt
echo "loguru>=0.7.0" >> requirements.txt
```

### Phase 2: Create New Logger Module

1. Copy the recommended `LoggerManager` implementation
2. Update import paths for your settings module
3. Test locally with existing code

### Phase 3: Update Imports Gradually

```python
# Before
from qm_app.utils.logger import app_logger
app_logger.info("Hello")

# After
from qm_app.utils.logger import LoggerManager
logger = LoggerManager.get_logger("app")
logger.info("Hello")
```

### Phase 4: Remove Old Logger Instances

Deprecate the 20+ pre-created logger instances and encourage on-demand logger creation:

```python
# Old pattern (avoid)
from qm_app.utils.logger import jenkins_logger, rally_logger, jira_logger

# New pattern (preferred)
from qm_app.utils.logger import LoggerManager

class JenkinsService:
    def __init__(self):
        self.logger = LoggerManager.get_logger("jenkins_service")
```

---

## Log File Structure

After migration, your logs directory will be organized as follows:

```
logs/
├── app_2025-01-15.log       # General application logs
├── app_2025-01-14.log.zip   # Compressed previous day
├── error_2025-01-15.log     # Error-only logs
├── error_2025-01-14.log.zip
├── api_2025-01-15.log       # API call logs
└── api_2025-01-14.log.zip
```

---

## Comparison Summary

| Feature | Current (`logging`) | Recommended (`loguru`) |
|---------|---------------------|------------------------|
| Setup complexity | High (manual handlers) | Low (declarative) |
| Structured logging | No | Yes |
| Context binding | Manual | Built-in |
| Async support | Complex | Built-in |
| Exception tracing | Basic | Detailed |
| Log rotation | Size-based | Time-based |
| Compression | No | Yes |
| Colored output | Manual | Built-in |
| Performance | Good | Good |
| Configuration | Code-level | Settings-driven |

---

## References

- [Loguru Documentation](https://github.com/Delgan/loguru)
- [Python Logging Best Practices](https://docs.python.org/3/howto/logging-cookbook.html)
- [12-Factor App: Logs](https://12factor.net/logs)
