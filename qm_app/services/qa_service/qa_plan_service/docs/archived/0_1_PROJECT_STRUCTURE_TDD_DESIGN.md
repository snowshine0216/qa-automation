# Stage 0.1: Project Structure Setup - TDD Design

## 📋 Overview

**Stage**: 0.1 - Foundation & Infrastructure  
**Objective**: Establish foundational project structure, directory organization, and package configuration for the QA Plan Service.  
**Priority**: Critical (Must be completed before any other stages)  
**Estimated Effort**: 0.5 days

## 🎯 Requirements Analysis

### Functional Requirements
1. **Directory Structure**: Create a well-organized, modular directory structure following Django service patterns
2. **Package Initialization**: Set up proper Python package structure with `__init__.py` files
3. **Dependency Management**: Configure project dependencies via `pyproject.toml` [DONE]
4. **Import System**: Ensure all modules are importable and discoverable
5. **Documentation Foundation**: Establish docs folder structure for technical documentation

### Non-Functional Requirements
1. **Maintainability**: Clear separation of concerns across modules
2. **Scalability**: Structure supports future expansion (RAG mode, additional agents)
3. **Consistency**: Align with existing service patterns (e.g., `qa_defects_service`)
4. **Performance**: Minimal import overhead, lazy loading where appropriate

### Constraints
1. Must integrate into existing Django project structure
2. Must follow project conventions from `qa_defects_service` reference implementation
3. Must support both Python 3.11+ and dependency compatibility
4. Cannot break existing services or shared utilities

## 🏗️ Architecture Design

### Directory Structure

```
qm_app/services/qa_service/qa_plan_service/
├── __init__.py                    # Package initialization, exports main entry points
├── agents/                        # Agent implementations
│   ├── __init__.py               # Export all agents
│   ├── intent_agent.py           # Intent classification
│   ├── web_research_agent.py     # Tavily-based research
│   ├── design_doc_context_agent.py  # Figma/Confluence context
│   ├── dev_context_agent.py      # GitHub PR context
│   ├── qa_context_agent.py       # Jira QA context
│   ├── synthesis_agent.py        # QA Plan synthesis
│   ├── refactor_agent.py         # Plan refinement & editing
│   └── write_to_confluence_agent.py  # Confluence publishing
├── orchestration/                 # Orchestrator logic & workflows
│   ├── __init__.py               # Export orchestrators
│   ├── qa_plan_orchestrator.py   # Main orchestrator (intent routing)
│   ├── content_gathering_orchestrator.py  # Parallel context gathering
│   ├── session_manager.py        # SQLAlchemy session management
│   ├── conversation_manager.py   # State machine for conversation flow
│   ├── review_tracker.py         # Review artifact tracking
│   └── qa_plan_renderer.py       # Markdown rendering
├── storage/                       # Artifact storage services
│   ├── __init__.py               # Export storage factory
│   ├── artifact_storage_service.py  # Abstract interface
│   ├── local_file_storage.py     # Local file implementation (MVP)
│   ├── rag_storage.py            # RAG/vector DB implementation (future)
│   └── storage_factory.py        # Factory pattern for storage instantiation
├── models/                        # Pydantic models
│   ├── __init__.py               # Export all models
│   ├── intent.py                 # Intent classification models
│   ├── materials.py              # Material URLs and references
│   ├── qa_plan.py                # QA Plan output models
│   ├── conversation_state.py     # Session state tracking
│   ├── review.py                 # Review feedback models
│   └── config_models.py          # Configuration dataclasses (Stage 0.2)
├── tools/                         # Agent tools (REST APIs, function tools)
│   ├── __init__.py               # Export all tools
│   ├── url_validation_service.py  # URL whitelist validation
│   ├── tavily_tools.py           # Tavily search & crawl tools
│   ├── figma_tools.py            # Figma REST API tools
│   ├── confluence_tools.py       # Confluence read/write tools
│   ├── github_tools.py           # GitHub PR tools
│   ├── jira_tools.py             # Jira issue tools
│   └── plan_loader_tool.py       # QA Plan loading utility
├── config/                        # Configuration loading
│   ├── __init__.py               # Export config loaders
│   └── qa_plan_config.py         # Config models & loader (Stage 0.2)
├── tests/                         # Unit and integration tests
│   ├── __init__.py
│   ├── conftest.py               # Pytest fixtures
│   ├── test_config_loader.py     # Config loading tests (Stage 0.2)
│   ├── test_storage/             # Storage service tests
│   ├── test_agents/              # Agent unit tests
│   ├── test_orchestration/       # Orchestrator integration tests
│   ├── test_models/              # Model validation tests
│   └── test_tools/               # Tool unit tests
├── docs/                          # Design documents (already exists)
│   ├── 0_OVERALL_DESIGN.md
│   ├── IMPLEMENTATION_PLAN.md
│   ├── 0_1_PROJECT_STRUCTURE_TDD_DESIGN.md  # This file
│   ├── 0_2_CONFIGURATION_SERVICE_TDD_DESIGN.md  # Stage 0.2 design
│   └── [future stage designs]
└── README.md                      # Service overview and quick start
```

**Note on Prompt Templates**: 
All Jinja2 prompt templates for this service are stored in the centralized prompt templates directory:
```
qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/
├── intent_classification_prompt.yaml
├── research_query_generation.yaml
├── research_synthesis.yaml
├── design_context_synthesis.yaml
├── dev_context_synthesis.yaml
├── qa_context_synthesis.yaml
├── qa_plan_synthesis.yaml
├── qa_plan_refactor.yaml
└── confluence_publish.yaml
```

This follows the project convention of using `Jinja2PromptTemplateService` for centralized prompt management.

### Package Initialization Strategy

Each `__init__.py` follows this pattern:

```python
"""
[Module Name]

[Brief description of module purpose]
"""

# Explicit exports (optional, for clarity)
__all__ = [
    "ClassName1",
    "ClassName2",
]

# Lazy imports to avoid circular dependencies
# Import only when needed in module scope
```

### Dependencies [DONE]

**Core Dependencies** (to be added in Stage 0.1):

```toml
[project.dependencies]
# Existing dependencies (already in project)
django = ">=4.2,<5.0"
pydantic = ">=2.0"
sqlalchemy = ">=2.0"
asyncpg = "*"  # PostgreSQL async driver

# New dependencies for QA Plan Service
openai-agents-python = "*"  # OpenAI Agents SDK (latest stable)
tavily-python = "*"  # Tavily search SDK
httpx = "*"  # Async HTTP client (for REST APIs)
aiofiles = "*"  # Async file I/O
jinja2 = "*"  # Already in project, ensure version >=3.0
```

**Dev Dependencies** (already in project):
- `pytest = "*"`
- `pytest-asyncio = "*"`
- `pytest-django = "*"`
- `pytest-cov = "*"`

## 📝 Data Models

### Package Metadata

```python
# qm_app/services/qa_service/qa_plan_service/__init__.py

"""
QA Plan Service

AI-powered QA Plan generation system with human-in-the-loop workflow.

Workflow Support:
- CREATE: Generate new QA plans from research and context
- EDIT: Modify existing QA plans
- UPDATE_TO_CONFLUENCE: Publish plans to Confluence

Architecture:
- Document-centric: Each stage produces separate artifacts (background, design, qa_plan, review)
- Storage-agnostic: Supports local file storage (MVP) and RAG/vector DB (future)
- Agent-based: Specialized agents for research, synthesis, refinement, publishing

Design References:
- docs/0_OVERALL_DESIGN.md: High-level architecture
- docs/IMPLEMENTATION_PLAN.md: Phased implementation plan
"""

__version__ = "0.1.0"
__author__ = "QualityTool Suite Team"

# Lazy imports - avoid importing everything at package level
# Modules should be imported when needed to prevent circular dependencies
```

## 🧪 Test Strategy

### Test Structure

```
tests/
├── conftest.py                    # Shared fixtures
│   ├── @pytest.fixture: tmp_storage_dir
│   ├── @pytest.fixture: mock_config_service
│   └── @pytest.fixture: sample_session_id
├── test_import_modules.py         # Import verification tests
├── test_package_structure.py      # Directory structure validation
└── test_dependencies.py           # Dependency resolution tests
```

### Test Cases

#### Happy Path Tests

| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| `test_import_all_modules` | Import all Python modules in package | All imports succeed without errors |
| `test_package_has_init_files` | Verify all directories have `__init__.py` | All package directories are discoverable |
| `test_directory_structure_exists` | Validate all planned directories exist | All directories created successfully |
| `test_dependencies_importable` | Import core dependencies | All dependencies resolve and import |

#### Negative Path Tests

| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| `test_no_circular_imports` | Attempt to import all modules in various orders | No `ImportError` due to circular dependencies |
| `test_missing_init_file_detection` | Temporarily remove an `__init__.py` | Test framework detects missing package files |
| `test_invalid_module_name_rejected` | Try importing non-existent module | Proper `ModuleNotFoundError` raised |

#### Edge Cases

| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| `test_empty_init_files_valid` | Verify empty `__init__.py` files work | Package structure remains valid |
| `test_lazy_import_performance` | Measure package import time | Package import completes in < 500ms |
| `test_module_reload_safety` | Reload modules multiple times | No state corruption or import errors |

### Test Implementation

```python
# tests/test_import_modules.py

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
    critical_imports = [
        "qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator",
        "qm_app.services.qa_service.qa_plan_service.agents.intent_agent",
        "qm_app.services.qa_service.qa_plan_service.models.intent",
        "qm_app.services.qa_service.qa_plan_service.storage.storage_factory",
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
    
    start = time.perf_counter()
    import qm_app.services.qa_service.qa_plan_service
    duration_ms = (time.perf_counter() - start) * 1000
    
    assert duration_ms < 500, f"Package import too slow: {duration_ms:.2f}ms (max: 500ms)"
```

```python
# tests/test_package_structure.py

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


def test_prompt_templates_accessible():
    """
    Happy Path: Verify prompt templates are accessible from shared location.
    
    Note: Prompts are stored in qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/
    """
    from pathlib import Path
    
    # Get the project root (go up from qa_plan_service to qm_app)
    package_root_parent = package_root.parent.parent.parent
    prompts_dir = package_root_parent / "prompt_templates" / "prompt_template_files" / "qa_plan_prompt"
    
    assert prompts_dir.exists(), f"Shared prompt templates directory not found: {prompts_dir}"
    assert prompts_dir.is_dir(), "qa_plan_prompt path is not a directory"
```

```python
# tests/test_dependencies.py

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
    Happy Path: Verify openai-agents-python SDK is installed.
    
    Critical dependency for all agent implementations.
    """
    try:
        import agents  # OpenAI Agents SDK
    except ImportError as e:
        pytest.fail(f"openai-agents-python not installed: {e}")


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
```

## 🔄 Integration Points

### With Existing Services

| Service | Integration Point | Usage |
|---------|------------------|--------|
| `ConfigurationService` | Load YAML configurations | Stage 0.2: Load `qa_plan_service.yaml` |
| `ConfluenceContentService` | Read/write Confluence pages | Stage 2.3, 6.1: Fetch pages, publish plans |
| `JiraContentService` | Extract Jira issue content | Stage 2.5: Fetch issues, test cases, QA context |
| `GitHubPRService` | Fetch GitHub PR data | Stage 2.4: Fetch PRs, code changes, reviews |
| `Jinja2PromptTemplateService` | Render prompt templates from `qa_plan_prompt/` | All agent stages: Load and render prompts from shared templates |

### With External Systems

| System | Access Method | Purpose |
|--------|--------------|---------|
| PostgreSQL | SQLAlchemy (async) | Session persistence (Stage 0.4) |
| Figma API | REST API (httpx) | Design context (Stage 2.3) |
| Tavily API | Tavily SDK | Web search & crawl (Stage 2.2) |
| OpenRouter | OpenAI Agents SDK | LLM inference for all agents |

## 🚀 Implementation Steps

### Step 1: Create Directory Structure

```bash
# Navigate to service root
cd qm_app/services/qa_service/

# Create qa_plan_service and subdirectories
mkdir -p qa_plan_service/{agents,orchestration,storage,models,tools,config,tests}

# Note: Prompt templates are stored in the centralized location:
# qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/
```

### Step 2: Initialize Python Packages

```bash
# Create __init__.py files
touch qa_plan_service/__init__.py
touch qa_plan_service/agents/__init__.py
touch qa_plan_service/orchestration/__init__.py
touch qa_plan_service/storage/__init__.py
touch qa_plan_service/models/__init__.py
touch qa_plan_service/tools/__init__.py
touch qa_plan_service/config/__init__.py
touch qa_plan_service/tests/__init__.py

# Note: Prompt templates will be stored in the shared location:
# qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/
```

### Step 3: Create Package Root `__init__.py`

```python
# qm_app/services/qa_service/qa_plan_service/__init__.py

"""
QA Plan Service

AI-powered QA Plan generation system with human-in-the-loop workflow.

Version: 0.1.0
Status: Foundation Setup (Stage 0.1)
"""

__version__ = "0.1.0"
__author__ = "QualityTool Suite Team"

# Package exports will be added in later stages as modules are implemented
```

### Step 4: Create Test Infrastructure

```python
# tests/conftest.py

"""
Pytest Configuration and Shared Fixtures

Provides reusable fixtures for QA Plan Service tests.
"""

import pytest
from pathlib import Path
from typing import Generator


@pytest.fixture
def package_root() -> Path:
    """Fixture: QA Plan Service package root directory."""
    return Path(__file__).parent.parent


@pytest.fixture
def tmp_storage_dir(tmp_path: Path) -> Path:
    """Fixture: Temporary directory for artifact storage tests."""
    storage_dir = tmp_path / "qa_plans"
    storage_dir.mkdir(parents=True, exist_ok=True)
    return storage_dir


@pytest.fixture
def sample_session_id() -> str:
    """Fixture: Sample session ID for testing."""
    return "test-session-abc-123"
```

### Step 5: Add Dependencies to `pyproject.toml` [DONE]

**Note**: This assumes project uses `pyproject.toml`. If using `requirements.txt`, adapt accordingly.

```toml
# Add to [project.dependencies]
openai-agents-python = "*"  # Latest stable version
tavily-python = "*"
httpx = "*"
aiofiles = "*"

# Ensure existing dependencies are present:
# django, pydantic>=2.0, sqlalchemy>=2.0, asyncpg, jinja2>=3.0
```

### Step 6: Create README.md

```markdown
# QA Plan Service

AI-powered QA Plan generation system with human-in-the-loop conversational workflow.

## Features

- **CREATE Workflow**: Generate comprehensive QA plans from research and context
- **EDIT Workflow**: Modify existing QA plans with targeted changes
- **UPDATE_TO_CONFLUENCE**: Publish plans to Confluence pages

## Architecture

- **Document-Centric**: Each stage produces trackable artifacts (background, design, qa_plan, review)
- **Storage-Agnostic**: Local file storage (MVP) and RAG/vector DB (future)
- **Agent-Based**: Specialized agents for research, synthesis, refinement, publishing

## Status

**Stage 0.1: Foundation Setup** (Current)
- ✅ Directory structure
- ✅ Package initialization
- ✅ Dependency configuration

See `docs/IMPLEMENTATION_PLAN.md` for full roadmap.

## Quick Start

```python
from qm_app.services.qa_service.qa_plan_service import __version__
print(f"QA Plan Service v{__version__}")
```

## Documentation

- [Overall Design](docs/0_OVERALL_DESIGN.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [TDD Designs](docs/)

## Testing

```bash
# Run all tests
pytest qm_app/services/qa_service/qa_plan_service/tests/

# Run import tests only
pytest qm_app/services/qa_service/qa_plan_service/tests/test_import_modules.py -v
```


### Step 7: Run Import Tests

```bash
# Install dependencies
pip install -e .

# Run Stage 0.1 tests
pytest qm_app/services/qa_service/qa_plan_service/tests/ -v --tb=short
```

## ✅ Success Criteria

### Functional Validation
- [ ] All directories created successfully
- [ ] All `__init__.py` files present
- [ ] `import qm_app.services.qa_service.qa_plan_service` succeeds
- [ ] All test modules pass (100% pass rate)
- [ ] Dependencies resolve without conflicts

### Code Quality
- [ ] No circular imports detected
- [ ] Package import time < 500ms
- [ ] All directories follow naming conventions
- [ ] README.md provides clear overview

### Integration Validation
- [ ] Compatible with existing service structure
- [ ] No conflicts with `qa_defects_service`
- [ ] Can import shared services (ConfigurationService, etc.)

## 📊 Verification Checklist

```bash
# 1. Verify directory structure
tree qm_app/services/qa_service/qa_plan_service/

# 2. Run import validation
python -c "import qm_app.services.qa_service.qa_plan_service; print('✅ Import successful')"

# 3. Run all Stage 0.1 tests
pytest qm_app/services/qa_service/qa_plan_service/tests/ -v

# 4. Verify dependencies installed
python -c "import agents, tavily, httpx, aiofiles; print('✅ Dependencies OK')"

# 5. Check for circular imports
python -m py_compile qm_app/services/qa_service/qa_plan_service/**/*.py
```

## 🔮 Future Enhancements


## 📚 References

- **Design Document**: `docs/0_OVERALL_DESIGN.md`
- **Implementation Plan**: `docs/IMPLEMENTATION_PLAN.md`
- **Reference Service**: `qm_app/services/qa_service/qa_defects_service/`
- **OpenAI Agents SDK**: https://github.com/openai/openai-agents-python
- **Tavily SDK**: https://docs.tavily.com/docs/python-sdk/getting-started

---

**Design Status**: ✅ Complete  
**Implementation Status**: ⏳ Pending User Approval  
**Next Stage**: 0.2 - Configuration Service
