"""
Test Case: Module Import Verification

Validates that all modules in the QA Plan Service package can be imported
without errors, circular dependencies, or missing dependencies.
"""

import importlib
import pkgutil
import pytest
from pathlib import Path


def test_import_all_modules():
    """
    Happy Path: Import all Python modules in qa_plan_service package.

    Validates:
    - All modules are discoverable
    - No circular import errors
    - No missing dependencies
    - All __init__.py files are valid
    """
    package_path = Path(__file__).parent.parent
    package_name = "qm_app.services.qa_service.qa_plan_service"

    # Discover all modules
    discovered_modules = []
    for importer, modname, ispkg in pkgutil.walk_packages(
        path=[str(package_path)],
        prefix=f"{package_name}.",
    ):
        discovered_modules.append(modname)

    # Attempt to import all discovered modules
    errors = []
    for module_name in discovered_modules:
        try:
            importlib.import_module(module_name)
        except Exception as e:
            errors.append(f"{module_name}: {e}")

    assert not errors, f"Import errors:\n" + "\n".join(errors)
    assert len(discovered_modules) > 0, "No modules discovered (check package structure)"


def test_package_has_init_files():
    """
    Happy Path: Verify all package directories have __init__.py files.

    Ensures Python can discover all packages correctly.
    """
    package_root = Path(__file__).parent.parent

    expected_packages = [
        package_root,
        package_root / "agents",
        package_root / "orchestration",
        package_root / "storage",
        package_root / "models",
        package_root / "tools",
        package_root / "config",
        package_root / "tests",
    ]

    missing_init = []
    for package_dir in expected_packages:
        init_file = package_dir / "__init__.py"
        if not init_file.exists():
            missing_init.append(str(package_dir.relative_to(package_root)))

    assert not missing_init, f"Missing __init__.py in: {missing_init}"


def test_no_circular_imports():
    """
    Negative Path: Detect circular import dependencies.

    Attempts to import core modules in various orders to catch circular refs.
    """
    import sys

    # Clear module cache
    modules_to_clear = [
        key for key in sys.modules.keys()
        if "qa_plan_service" in key
    ]
    for mod in modules_to_clear:
        del sys.modules[mod]

    # Import in order most likely to cause circular issues
    # Note: At Stage 0.1, these modules are mostly empty, but we test the structure
    critical_imports = [
        "qm_app.services.qa_service.qa_plan_service",
        "qm_app.services.qa_service.qa_plan_service.agents",
        "qm_app.services.qa_service.qa_plan_service.models",
        "qm_app.services.qa_service.qa_plan_service.storage",
    ]

    errors = []
    for module_name in critical_imports:
        try:
            importlib.import_module(module_name)
        except ImportError as e:
            if "circular import" in str(e).lower():
                errors.append(f"{module_name}: {e}")

    assert not errors, f"Circular import detected:\n" + "\n".join(errors)


@pytest.mark.performance
def test_lazy_import_performance():
    """
    Edge Case: Measure package import time.

    Ensures lazy imports keep package initialization fast.
    """
    import time
    import sys

    # Clear module cache to get accurate timing
    modules_to_clear = [
        key for key in sys.modules.keys()
        if "qa_plan_service" in key
    ]
    for mod in modules_to_clear:
        del sys.modules[mod]

    start = time.perf_counter()
    import qm_app.services.qa_service.qa_plan_service
    duration_ms = (time.perf_counter() - start) * 1000

    assert duration_ms < 500, f"Package import too slow: {duration_ms:.2f}ms (max: 500ms)"
