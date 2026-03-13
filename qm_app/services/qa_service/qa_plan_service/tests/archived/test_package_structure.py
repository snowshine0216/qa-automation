"""
Test Case: Directory Structure Validation

Validates that the expected directory structure is created correctly.
"""

import pytest
from pathlib import Path


@pytest.fixture
def package_root():
    """Fixture: Get package root directory."""
    return Path(__file__).parent.parent


def test_directory_structure_exists(package_root: Path):
    """
    Happy Path: Validate all planned directories exist.

    Checks that the directory structure from the design document is implemented.
    """
    expected_directories = [
        "agents",
        "orchestration",
        "storage",
        "models",
        "tools",
        "config",
        "tests",
        "docs",
    ]

    missing_dirs = []
    for dir_name in expected_directories:
        dir_path = package_root / dir_name
        if not dir_path.is_dir():
            missing_dirs.append(dir_name)

    assert not missing_dirs, f"Missing directories: {missing_dirs}"


def test_readme_exists(package_root: Path):
    """
    Happy Path: Verify README.md exists at package root.

    README provides quick start and service overview.
    """
    readme = package_root / "README.md"
    assert readme.exists(), "README.md not found"
    assert readme.stat().st_size > 0, "README.md is empty"


def test_prompt_templates_accessible(package_root: Path):
    """
    Happy Path: Verify prompt templates are accessible from shared location.

    Note: Prompts are stored in qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/
    """
    # Get the services directory (package_root = qa_plan_service, parent = qa_service, parent.parent = services)
    services_dir = package_root.parent.parent
    prompts_dir = services_dir / "prompt_templates" / "prompt_template_files" / "qa_plan_prompt"

    assert prompts_dir.exists(), f"Shared prompt templates directory not found: {prompts_dir}"
    assert prompts_dir.is_dir(), "qa_plan_prompt path is not a directory"
