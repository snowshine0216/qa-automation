"""
Test Case: Dependency Resolution

Validates that all required dependencies are installed and importable.
"""

import pytest


def test_dependencies_importable():
    """
    Happy Path: Import all core dependencies.

    Validates that dependencies from pyproject.toml are installed correctly.
    """
    dependencies = [
        "django",
        "pydantic",
        "sqlalchemy",
        "asyncpg",
        "httpx",
        "aiofiles",
        "jinja2",
        "pytest",
        "pytest_asyncio",
    ]

    missing = []
    for dep in dependencies:
        try:
            __import__(dep)
        except ImportError:
            missing.append(dep)

    assert not missing, f"Missing dependencies: {missing}"


def test_openai_agents_sdk_importable():
    """
    Happy Path: Verify openai-agents SDK is installed.

    Critical dependency for all agent implementations.
    """
    try:
        import agents  # OpenAI Agents SDK
    except ImportError as e:
        pytest.fail(f"openai-agents SDK not installed: {e}")


def test_tavily_sdk_importable():
    """
    Happy Path: Verify tavily-python SDK is installed.

    Required for web research agent.
    """
    try:
        import tavily
    except ImportError as e:
        pytest.fail(f"tavily-python not installed: {e}")


def test_pydantic_version_compatible():
    """
    Edge Case: Verify Pydantic v2+ is installed.

    Service requires Pydantic 2.0+ for advanced features.
    """
    import pydantic

    version_parts = pydantic.__version__.split(".")
    major_version = int(version_parts[0])

    assert major_version >= 2, f"Pydantic v2+ required, found v{pydantic.__version__}"
