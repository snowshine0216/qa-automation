"""
Pytest configuration for GitHub service tests.

Registers custom markers and provides shared fixtures.
"""

import pytest


def pytest_configure(config):
    """Register custom pytest markers."""
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests (requires external services)"
    )

