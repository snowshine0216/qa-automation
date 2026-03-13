"""
Logging Management Module

Provides structured logging with multiple output targets and configurable levels.
Uses loguru for modern logging capabilities following best practices.

Features:
    - Environment-based configuration via Pydantic Settings
    - Time-based log rotation (daily at midnight)
    - Automatic compression of old logs
    - Separate log files for errors and API calls
    - Colored console output
    - Structured logging with context binding

Usage:
    from qm_app.utils.logger import LoggerManager, log_api_call, log_tool_execution

    # Get a named logger
    logger = LoggerManager.get_logger("my_module")
    logger.info("Application started")

    # Log with context
    logger.bind(user_id=123).info("User action completed")

    # Log API calls
    log_api_call("github_api", "GET", "https://api.github.com", 200, 150.0)
"""

import sys
import os
from typing import Optional
from loguru import logger
from pathlib import Path

# Base directory for log files
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class LoggerManager:
    """
    Centralized Logger Manager

    Provides unified logging configuration and management.
    Supports file output, console output, and structured logging.
    """

    _initialized = False
    _settings = None

    @classmethod
    def _get_settings(cls):
        """Lazy-load settings to avoid circular imports."""
        if cls._settings is None:
            try:
                from quality_management.config import logging as logging_settings
                cls._settings = logging_settings
            except ImportError:
                # Fallback defaults if settings not available
                class DefaultSettings:
                    LOG_LEVEL = 'INFO'
                    LOG_DIR = 'logs'
                    LOG_ROTATION = '00:00'
                    LOG_RETENTION_DAYS = 30
                    ERROR_LOG_RETENTION_DAYS = 90
                    API_LOG_RETENTION_DAYS = 7
                    ENABLE_COMPRESSION = True
                    ENABLE_CONSOLE = True
                    ENABLE_FILE = True
                cls._settings = DefaultSettings()
        return cls._settings

    @classmethod
    def initialize(cls, log_dir: Optional[str] = None) -> None:
        """
        Initialize logging configuration.

        Args:
            log_dir: Log file directory. Defaults to project_root/logs.
        """
        if cls._initialized:
            return

        settings = cls._get_settings()

        # Remove default handlers
        logger.remove()

        # Set log directory
        if log_dir is None:
            log_dir = os.path.join(BASE_DIR, settings.LOG_DIR)

        # Ensure directory exists
        os.makedirs(log_dir, exist_ok=True)

        log_level = settings.LOG_LEVEL
        compression = "zip" if settings.ENABLE_COMPRESSION else None

        # Console output with colors
        if settings.ENABLE_CONSOLE:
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

        if settings.ENABLE_FILE:
            # Application log file (daily rotation)
            # Note: Using static filename with rotation. Loguru will automatically
            # rename rotated files with timestamps (e.g., app.2025-12-20_00-00-00.log.zip)
            logger.add(
                os.path.join(log_dir, "app.log"),
                format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
                level=log_level,
                rotation=settings.LOG_ROTATION,
                retention=f"{settings.LOG_RETENTION_DAYS} days",
                compression=compression,
                encoding="utf-8",
                backtrace=True,
                diagnose=True
            )

            # Error log file (longer retention)
            logger.add(
                os.path.join(log_dir, "error.log"),
                format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
                level="ERROR",
                rotation=settings.LOG_ROTATION,
                retention=f"{settings.ERROR_LOG_RETENTION_DAYS} days",
                compression=compression,
                encoding="utf-8",
                backtrace=True,
                diagnose=True
            )

            # API-specific log file
            logger.add(
                os.path.join(log_dir, "api.log"),
                format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {extra[api_name]} | {message}",
                level="INFO",
                rotation=settings.LOG_ROTATION,
                retention=f"{settings.API_LOG_RETENTION_DAYS} days",
                compression=compression,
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
            Configured logger instance with optional name binding.
        """
        if not cls._initialized:
            cls.initialize()

        if name:
            return logger.bind(name=name)
        return logger

    @classmethod
    def reset(cls) -> None:
        """
        Reset the logger manager state.
        Useful for testing or reconfiguration.
        """
        cls._initialized = False
        cls._settings = None
        logger.remove()


def log_api_call(
    api_name: str,
    method: str,
    url: str,
    status_code: Optional[int] = None,
    response_time: Optional[float] = None,
    error: Optional[str] = None
) -> None:
    """
    Log API call with structured data.

    Args:
        api_name: Name of the API (e.g., 'github_api', 'jira_api')
        method: HTTP method (GET, POST, etc.)
        url: Request URL
        status_code: HTTP response status code
        response_time: Response time in milliseconds
        error: Error message if the call failed
    """
    if not LoggerManager._initialized:
        LoggerManager.initialize()

    api_logger = logger.bind(api_name=api_name)

    log_message = f"{method} {url}"
    if status_code:
        log_message += f" - {status_code}"
    if response_time:
        log_message += f" - {response_time:.2f}ms"
    if error:
        log_message += f" - ERROR: {error}"
        api_logger.error(log_message)
    else:
        api_logger.info(log_message)


def log_tool_execution(
    tool_name: str,
    input_data: dict,
    output_data: Optional[dict] = None,
    execution_time: Optional[float] = None,
    error: Optional[str] = None
) -> None:
    """
    Log tool/function execution with input/output data.

    Args:
        tool_name: Name of the tool or function
        input_data: Input parameters
        output_data: Output result (if successful)
        execution_time: Execution time in milliseconds
        error: Error message if execution failed
    """
    if not LoggerManager._initialized:
        LoggerManager.initialize()

    tool_logger = logger.bind(tool_name=tool_name)

    log_message = f"Tool execution: {tool_name}"
    if execution_time:
        log_message += f" - {execution_time:.2f}ms"

    if error:
        tool_logger.error(f"{log_message} - ERROR: {error}", input=input_data)
    else:
        tool_logger.info(f"{log_message} - SUCCESS", input=input_data, output=output_data)


def log_conversation(
    session_id: str,
    user_input: str,
    assistant_response: str,
    tools_used: Optional[list] = None
) -> None:
    """
    Log conversation exchange.

    Args:
        session_id: Unique session identifier
        user_input: User's input message
        assistant_response: Assistant's response
        tools_used: List of tools used during the response
    """
    if not LoggerManager._initialized:
        LoggerManager.initialize()

    conversation_logger = logger.bind(session_id=session_id)

    conversation_logger.info(
        "Conversation logged",
        user_input=user_input,
        assistant_response=assistant_response,
        tools_used=tools_used or []
    )


# Initialize logging manager on module load
LoggerManager.initialize()

# =============================================================================
# Backward Compatibility Layer
# =============================================================================
# These logger instances maintain backward compatibility with existing code.
# New code should use: LoggerManager.get_logger("name")

app_logger = LoggerManager.get_logger("qm_app")

# Additional utility loggers
api_logger = LoggerManager.get_logger("api")
tool_logger = LoggerManager.get_logger("tool")
