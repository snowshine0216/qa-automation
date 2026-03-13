"""
Pytest configuration for Jira views tests.

Sets up Django environment before running tests.
"""

import os
import django


def pytest_configure(config):
    """Configure Django settings before running tests."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()
