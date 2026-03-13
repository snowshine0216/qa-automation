"""
GitHub Base Service

Singleton base service implementing GitHub API connection management, authentication,
and common GitHub operations.
"""

import sys
import time
from pathlib import Path
from typing import Any, Dict
from django.conf import settings
from github import Github, GithubException

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[3]))


from qm_app.utils.logger import app_logger as logger


class GitHubBaseService:
    """
    Singleton GitHub API service for interacting with GitHub.
    Uses token authentication and implements connection reuse for better performance.
    """

    _instances = {}
    _initialized_flags = {}

    def __new__(cls):
        """Implement singleton pattern to ensure single instance per class."""
        if cls not in cls._instances:
            cls._instances[cls] = super().__new__(cls)
            cls._initialized_flags[cls] = False
        return cls._instances[cls]

    def __init__(self):
        """Initialize GitHub API client with token authentication."""
        if self._initialized_flags.get(self.__class__, False):
            return

        try:
            # Validate configuration
            self._validate_configuration()

            # Get GitHub token and base URL from settings
            github_token = getattr(settings, 'GITHUB_TOKEN', None)
            base_url = getattr(
                settings,
                'GITHUB_API_URL',
                'https://api.github.com'
            )

            # Initialize GitHub client
            self.github_client = Github(github_token, base_url=base_url)

            # Test connection
            user = self.github_client.get_user()
            logger.info(
                f"Successfully connected to GitHub API ({base_url}) "
                f"as user: {user.login}"
            )

            # Mark as initialized
            self._initialized_flags[self.__class__] = True
            self._created_at = time.time()
            self._operation_count = 0

        except GithubException as e:
            logger.error(f"Failed to initialize GitHub client: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error initializing GitHub client: {e}")
            raise

    def _validate_configuration(self) -> None:
        """Validate required GitHub configuration settings."""
        github_token = getattr(settings, 'GITHUB_TOKEN', None)

        if not github_token:
            raise ValueError("GITHUB_TOKEN is not set in Django settings")

        base_url = getattr(
            settings,
            'GITHUB_API_URL',
            'https://api.github.com'
        )

        if not base_url.startswith(('http://', 'https://')):
            raise ValueError(
                "GITHUB_API_URL must start with http:// or https://"
            )

    def get_github_client(self) -> Github:
        """
        Get the underlying GitHub client.

        Returns:
            Github: The GitHub API client instance
        """
        return self.github_client

    def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get usage statistics for monitoring purposes.

        Returns:
            Dictionary with:
            - operations_count: Total operations performed
            - duration_seconds: Time since initialization
            - operations_per_second: Average operation rate
            - is_initialized: Initialization status
        """
        if not hasattr(self, '_created_at') or not hasattr(self, '_operation_count'):
            return {'error': 'Statistics not available'}

        duration = time.time() - self._created_at
        return {
            'operations_count': self._operation_count,
            'duration_seconds': duration,
            'operations_per_second': (
                self._operation_count / duration if duration > 0 else 0
            ),
            'is_initialized': self._initialized_flags.get(self.__class__, False)
        }

    def close(self) -> None:
        """
        Close the GitHub connection and log usage statistics.
        Resets singleton state for this specific class.
        """
        try:
            if hasattr(self, 'github_client') and self.github_client:
                # Log usage statistics before closing
                if hasattr(self, '_created_at') and hasattr(self, '_operation_count'):
                    duration = time.time() - self._created_at
                    logger.info(
                        f"GitHub connection usage: {self._operation_count} operations "
                        f"over {duration:.2f} seconds"
                    )

                # Note: PyGithub doesn't have an explicit close() method
                # Connection cleanup is handled automatically
                logger.info("GitHub connection closed successfully")

                # Reset singleton state for this specific class
                self._initialized_flags[self.__class__] = False
                if self.__class__ in self._instances:
                    del self._instances[self.__class__]

        except Exception as e:
            logger.error(f"Error closing GitHub connection: {str(e)}")
