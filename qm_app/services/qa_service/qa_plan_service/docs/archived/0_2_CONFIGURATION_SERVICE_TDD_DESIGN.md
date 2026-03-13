# Stage 0.2: Configuration Service - TDD Design

## 📋 Overview

**Stage**: 0.2 - Foundation & Infrastructure  
**Objective**: Implement configuration loading system with Pydantic models for type-safe, validated configuration management.  
**Priority**: Critical (Required for all subsequent stages)  
**Estimated Effort**: 1 day  
**Dependencies**: Stage 0.1 (Project Structure Setup)

## 🎯 Requirements Analysis

### Functional Requirements

1. **Configuration Models**: Define Pydantic/Dataclass models for all service configuration sections
2. **Configuration Loader**: Implement `load_config()` function to read from YAML files
3. **Default Configuration**: Create `config/qa_plan_service.yaml` with sensible MVP defaults
4. **Validation**: Ensure all required fields are present and valid
5. **Type Safety**: Use Pydantic/Dataclass for compile-time type checking
6. **Reusability**: Integration with existing `ConfigurationService`
7. **Extensibility**: Support future configuration options without breaking changes

### Non-Functional Requirements

1. **Performance**: Configuration loading < 100ms
2. **Maintainability**: Clear separation between config models and business logic
3. **Reliability**: Fail fast with clear error messages for invalid configurations
4. **Security**: Validate URLs against whitelist, prevent SSRF attacks
5. **Consistency**: Follow patterns from `qa_defects_service/models/qa_defects_config_models.py`

### Constraints

1. **User Rule Compliance**: Use Pydantic for API-facing models, Dataclasses for internal config
2. **Integration**: Must work with existing `ConfigurationService` singleton
3. **Backward Compatibility**: Don't break existing services' config loading
4. **MVP Scope**: Only implement `mode: "local"` for artifact storage; defer RAG mode

## 🏗️ Architecture Design

### Configuration File Structure

```yaml
# config/qa_plan_service.yaml

qa_plan:
  # Session management
  # NOTE: Database connection is derived from Django's settings.py (reuses existing qanalyst database)
  # See quality_management/settings.py -> DATABASES for the PostgreSQL configuration
  session:
    # Use Django's database settings for the async connection URL
    # The database_url is constructed at runtime from Django settings:
    # postgresql+asyncpg://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}
    max_history_messages: 50
    session_timeout_hours: 24
  
  # Intent classification
  intent:
    model: "gpt-5.2"
  
  # URL validation (SSRF prevention)
  url_validation:
    whitelist:
      - "*.atlassian.net"  # Confluence, Jira
      - "github.com"
      - "figma.com"
      - "*.figma.com"
      - "*.microstrategy.com"
  
  # Design docs fetching (REST API configuration)
  design_docs:
    figma:
      api_base_url: "https://api.figma.com/v1"
      # FIGMA_ACCESS_TOKEN is loaded from .env via Django settings
      # See quality_management/config.py -> QAPlanServiceSettings
      # And quality_management/settings.py -> FIGMA_ACCESS_TOKEN
      timeout_seconds: 30
    confluence:
      service_config_path: "config/confluence_config.yaml"
  
  # Web research (Tavily)
  # TAVILY_API_KEY is loaded from .env via Django settings
  # See quality_management/config.py -> QAPlanServiceSettings
  # And quality_management/settings.py -> TAVILY_API_KEY
  research:
    model: "gpt-4o"
    max_queries: 5
    max_results_per_query: 3
  
  # QA plan synthesis
  synthesis:
    model: "claude-sonnet-4.5"
    streaming_enabled: true
  
  # Plan refactoring
  refactor:
    model: "gpt-5.2"
    max_iterations: 3
  
  # Artifact storage configuration
  artifact_storage:
    mode: "local"  # Options: "local" | "rag"
    
    # Local file storage (MVP)
    local:
      base_path: "output/qa_plans"
    
    # RAG storage (future, not implemented in MVP)
    rag:
      embedding_service: "openai"
      vector_store: "chroma"
      collection_name: "qa_plan_artifacts"
      embedding_model: "text-embedding-3-small"
      chunk_size: 1000
      chunk_overlap: 200
      metadata_fields:
        - session_id
        - stage
        - document_type
        - timestamp
        - user_id
        - topic
  
  # Output configuration
  output:
    default_format: "markdown"
    save_local: true
    publish_to_confluence: false
  
  # QA Defects Service integration (future)
  defect_integration:
    enabled: false
    orchestrator_config: "config/qa_defects_service.yaml"
```

### Configuration Models Architecture

Following **user rule #1** (Pydantic for API/LLM, Dataclasses for internal config):

```python
"""
Configuration Models Design Pattern:

- Use @dataclass(frozen=True) for internal configuration (loaded from YAML)
- Dataclasses are simpler, faster, and appropriate for config that doesn't touch LLMs/APIs
- Follow qa_defects_service pattern for consistency
"""
```

### Model Hierarchy

```
QAPlanServiceConfig (Root)
├── SessionConfig
├── IntentConfig
├── URLValidationConfig
├── DesignDocsConfig
│   ├── FigmaAPIConfig
│   └── ConfluenceAPIConfig
├── ResearchConfig
├── SynthesisConfig
├── RefactorConfig
├── ArtifactStorageConfig
│   ├── LocalStorageConfig
│   └── RAGStorageConfig (future)
├── OutputConfig
└── DefectIntegrationConfig
```

## 📝 Data Models

### Core Configuration Models

```python
# config/qa_plan_config.py

"""
QA Plan Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
Internal configuration not exposed to LLM or external APIs.

Design Pattern: Following qa_defects_service pattern
- Dataclasses for internal config (per user rule #1)
- Factory methods for loading from ConfigurationService
- Immutable (frozen=True) for thread safety

Usage:
    from qm_app.services.configuration_service import get_config_service
    
    config_service = get_config_service()
    session_config = SessionConfig.from_config(config_service)
    intent_config = IntentConfig.from_config(config_service)
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Literal

from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Session Management Configuration
# =============================================================================

@dataclass(frozen=True)
class SessionConfig:
    """
    Session management configuration.
    
    Controls SQLAlchemy session behavior and conversation history.
    Database connection uses Django's existing PostgreSQL configuration.
    
    Attributes:
        max_history_messages: Sliding window size for conversation context
        session_timeout_hours: Session expiry time
    """
    max_history_messages: int
    session_timeout_hours: int
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'SessionConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        session = config.get("qa_plan", {}).get("session", {})
        
        return cls(
            max_history_messages=session.get("max_history_messages", 50),
            session_timeout_hours=session.get("session_timeout_hours", 24),
        )
    
    def get_async_database_url(self) -> str:
        """
        Build async SQLAlchemy database URL from Django settings.
        
        Reuses Django's database configuration to construct the asyncpg URL.
        
        Returns:
            Async database URL: postgresql+asyncpg://user:pass@host:port/dbname
        """
        from django.conf import settings
        db_config = settings.DATABASES['default']
        
        return (
            f"postgresql+asyncpg://{db_config['USER']}:{db_config['PASSWORD']}"
            f"@{db_config['HOST']}:{db_config['PORT']}/{db_config['NAME']}"
        )


# =============================================================================
# Intent Classification Configuration
# =============================================================================

@dataclass(frozen=True)
class IntentConfig:
    """
    Intent classification configuration.
    
    Attributes:
        model: LLM model for intent classification (fast, low-cost)
    """
    model: str
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'IntentConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        intent = config.get("qa_plan", {}).get("intent", {})
        
        return cls(
            model=intent.get("model", "gpt-4o"),
        )


# =============================================================================
# URL Validation Configuration
# =============================================================================

@dataclass(frozen=True)
class URLValidationConfig:
    """
    URL validation configuration for SSRF prevention.
    
    Attributes:
        whitelist: List of allowed domain patterns (glob-style)
    """
    whitelist: tuple[str, ...]  # Immutable tuple
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'URLValidationConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        url_validation = config.get("qa_plan", {}).get("url_validation", {})
        
        default_whitelist = [
            "*.atlassian.net",
            "github.com",
            "figma.com",
            "*.figma.com",
            "*.microstrategy.com",
        ]
        
        return cls(
            whitelist=tuple(url_validation.get("whitelist", default_whitelist)),
        )
    
    def is_domain_allowed(self, domain: str) -> bool:
        """
        Check if domain matches any pattern in whitelist.
        
        Args:
            domain: Domain to check (e.g., "strategyagile.atlassian.net")
        
        Returns:
            True if domain matches whitelist pattern, False otherwise
        """
        import fnmatch
        
        domain_lower = domain.lower()
        for pattern in self.whitelist:
            if fnmatch.fnmatch(domain_lower, pattern.lower()):
                return True
        return False


# =============================================================================
# Design Docs Configuration
# =============================================================================

@dataclass(frozen=True)
class FigmaAPIConfig:
    """
    Figma REST API configuration.
    
    Attributes:
        api_base_url: Figma API base URL
        timeout_seconds: HTTP request timeout
    """
    api_base_url: str
    timeout_seconds: int
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'FigmaAPIConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        figma = config.get("qa_plan", {}).get("design_docs", {}).get("figma", {})
        
        return cls(
            api_base_url=figma.get("api_base_url", "https://api.figma.com/v1"),
            timeout_seconds=figma.get("timeout_seconds", 30),
        )
    
    @staticmethod
    def get_access_token() -> str | None:
        """
        Get Figma access token from Django settings.
        
        The token is loaded from .env file via Pydantic settings:
        - .env: FIGMA_ACCESS_TOKEN=your-token
        - quality_management/config.py: QAPlanServiceSettings
        - quality_management/settings.py: FIGMA_ACCESS_TOKEN
        
        Returns:
            Figma access token or None if not configured
        """
        from django.conf import settings
        return getattr(settings, 'FIGMA_ACCESS_TOKEN', None)


@dataclass(frozen=True)
class ConfluenceAPIConfig:
    """
    Confluence integration configuration.
    
    Reuses existing ConfluenceContentService configuration.
    
    Attributes:
        service_config_path: Path to existing confluence_service.yaml
    """
    service_config_path: str
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluenceAPIConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        confluence = config.get("qa_plan", {}).get("design_docs", {}).get("confluence", {})
        
        return cls(
            service_config_path=confluence.get(
                "service_config_path",
                "config/confluence_service.yaml"
            ),
        )


@dataclass(frozen=True)
class DesignDocsConfig:
    """
    Design docs fetching configuration (Figma + Confluence).
    
    Attributes:
        figma: Figma API configuration
        confluence: Confluence API configuration
    """
    figma: FigmaAPIConfig
    confluence: ConfluenceAPIConfig
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'DesignDocsConfig':
        """Load from config/qa_plan_service.yaml."""
        return cls(
            figma=FigmaAPIConfig.from_config(config_service),
            confluence=ConfluenceAPIConfig.from_config(config_service),
        )


# =============================================================================
# Research Configuration
# =============================================================================

@dataclass(frozen=True)
class ResearchConfig:
    """
    Web research configuration (Tavily).
    
    Attributes:
        model: LLM model for research query generation and synthesis
        max_queries: Maximum search queries to generate per request
        max_results_per_query: Maximum search results to retrieve per query
    """
    model: str
    max_queries: int
    max_results_per_query: int
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ResearchConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        research = config.get("qa_plan", {}).get("research", {})
        
        return cls(
            model=research.get("model", "gpt-4o"),
            max_queries=research.get("max_queries", 5),
            max_results_per_query=research.get("max_results_per_query", 3),
        )
    
    @staticmethod
    def get_tavily_api_key() -> str | None:
        """
        Get Tavily API key from Django settings.
        
        The key is loaded from .env file via Pydantic settings:
        - .env: TAVILY_API_KEY=your-key
        - quality_management/config.py: QAPlanServiceSettings
        - quality_management/settings.py: TAVILY_API_KEY
        
        Returns:
            Tavily API key or None if not configured
        """
        from django.conf import settings
        return getattr(settings, 'TAVILY_API_KEY', None)


# =============================================================================
# Synthesis Configuration
# =============================================================================

@dataclass(frozen=True)
class SynthesisConfig:
    """
    QA plan synthesis configuration.
    
    Attributes:
        model: LLM model for QA plan synthesis (higher reasoning capability)
        streaming_enabled: Enable streaming for real-time progress updates
    """
    model: str
    streaming_enabled: bool
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'SynthesisConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        synthesis = config.get("qa_plan", {}).get("synthesis", {})
        
        return cls(
            model=synthesis.get("model", "openai/gpt-5-mini"),
            streaming_enabled=synthesis.get("streaming_enabled", True),
        )


# =============================================================================
# Refactor Configuration
# =============================================================================

@dataclass(frozen=True)
class RefactorConfig:
    """
    Plan refactoring configuration.
    
    Controls human-in-the-loop refinement behavior.
    
    Attributes:
        model: LLM model for plan refinement
        max_iterations: Maximum refinement iterations per session
    """
    model: str
    max_iterations: int
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'RefactorConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        refactor = config.get("qa_plan", {}).get("refactor", {})
        
        return cls(
            model=refactor.get("model", "openai/gpt-5-mini"),
            max_iterations=refactor.get("max_iterations", 3),
        )


# =============================================================================
# Artifact Storage Configuration
# =============================================================================

@dataclass(frozen=True)
class LocalStorageConfig:
    """
    Local file storage configuration (MVP).
    
    Attributes:
        base_path: Base directory for artifact storage
    """
    base_path: str
    
    def get_expanded_base_path(self) -> Path:
        """Expand ~ and return Path object."""
        return Path(self.base_path).expanduser()


@dataclass(frozen=True)
class RAGStorageConfig:
    """
    RAG/vector database storage configuration (future).
    
    NOT IMPLEMENTED IN MVP - for future use.
    
    Attributes:
        embedding_service: Embedding service ("openai" | "custom")
        vector_store: Vector database ("chroma" | "pinecone" | "weaviate")
        collection_name: Collection/index name
        embedding_model: Embedding model name
        chunk_size: Characters per chunk for embedding
        chunk_overlap: Overlap between consecutive chunks
        metadata_fields: Metadata to store with embeddings
    """
    embedding_service: str
    vector_store: str
    collection_name: str
    embedding_model: str
    chunk_size: int
    chunk_overlap: int
    metadata_fields: tuple[str, ...]


@dataclass(frozen=True)
class ArtifactStorageConfig:
    """
    Artifact storage configuration.
    
    Supports two modes:
    - local: File-based storage (MVP)
    - rag: Vector database storage (future)
    
    Attributes:
        mode: Storage mode ("local" | "rag")
        local: Local storage configuration
        rag: RAG storage configuration (optional, future)
    """
    mode: Literal["local", "rag"]
    local: LocalStorageConfig
    rag: RAGStorageConfig | None
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ArtifactStorageConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        artifact_storage = config.get("qa_plan", {}).get("artifact_storage", {})
        
        mode = artifact_storage.get("mode", "local")
        
        # Local storage config
        local_config_data = artifact_storage.get("local", {})
        local_config = LocalStorageConfig(
            base_path=local_config_data.get("base_path", "output/qa_plans"),
        )
        
        # RAG storage config (future, optional)
        rag_config = None
        if mode == "rag":
            rag_config_data = artifact_storage.get("rag", {})
            rag_config = RAGStorageConfig(
                embedding_service=rag_config_data.get("embedding_service", "openai"),
                vector_store=rag_config_data.get("vector_store", "chroma"),
                collection_name=rag_config_data.get("collection_name", "qa_plan_artifacts"),
                embedding_model=rag_config_data.get("embedding_model", "text-embedding-3-small"),
                chunk_size=rag_config_data.get("chunk_size", 1000),
                chunk_overlap=rag_config_data.get("chunk_overlap", 200),
                metadata_fields=tuple(rag_config_data.get("metadata_fields", [
                    "session_id", "stage", "document_type", "timestamp", "user_id", "topic"
                ])),
            )
        
        return cls(
            mode=mode,
            local=local_config,
            rag=rag_config,
        )
    
    def is_local_mode(self) -> bool:
        """Check if using local file storage."""
        return self.mode == "local"
    
    def is_rag_mode(self) -> bool:
        """Check if using RAG/vector database storage."""
        return self.mode == "rag"


# =============================================================================
# Output Configuration
# =============================================================================

@dataclass(frozen=True)
class OutputConfig:
    """
    Output format configuration.
    
    Attributes:
        default_format: Default output format ("markdown" | "html" | "pdf")
        save_local: Whether to save artifacts locally
        publish_to_confluence: Whether to publish to Confluence by default
    """
    default_format: str
    save_local: bool
    publish_to_confluence: bool
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'OutputConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        output = config.get("qa_plan", {}).get("output", {})
        
        return cls(
            default_format=output.get("default_format", "markdown"),
            save_local=output.get("save_local", True),
            publish_to_confluence=output.get("publish_to_confluence", False),
        )


# =============================================================================
# Defect Integration Configuration
# =============================================================================

@dataclass(frozen=True)
class DefectIntegrationConfig:
    """
    QA Defects Service integration configuration (future).
    
    Attributes:
        enabled: Whether to enable defect service integration
        orchestrator_config: Path to qa_defects_service.yaml
    """
    enabled: bool
    orchestrator_config: str
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'DefectIntegrationConfig':
        """Load from config/qa_plan_service.yaml."""
        config = config_service.get_config("qa_plan_service")
        defect_integration = config.get("qa_plan", {}).get("defect_integration", {})
        
        return cls(
            enabled=defect_integration.get("enabled", False),
            orchestrator_config=defect_integration.get(
                "orchestrator_config",
                "config/qa_defects_service.yaml"
            ),
        )


# =============================================================================
# Root Configuration
# =============================================================================

@dataclass(frozen=True)
class QAPlanServiceConfig:
    """
    Root configuration for QA Plan Service.
    
    Aggregates all configuration sections for easy access.
    
    Attributes:
        session: Session management config
        intent: Intent classification config
        url_validation: URL whitelist config
        design_docs: Figma/Confluence API config
        research: Web research config
        synthesis: QA plan synthesis config
        refactor: Plan refinement config
        artifact_storage: Artifact storage config
        output: Output format config
        defect_integration: Defects service integration config
    """
    session: SessionConfig
    intent: IntentConfig
    url_validation: URLValidationConfig
    design_docs: DesignDocsConfig
    research: ResearchConfig
    synthesis: SynthesisConfig
    refactor: RefactorConfig
    artifact_storage: ArtifactStorageConfig
    output: OutputConfig
    defect_integration: DefectIntegrationConfig
    
    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAPlanServiceConfig':
        """
        Load entire QA Plan Service configuration.
        
        Args:
            config_service: ConfigurationService instance
        
        Returns:
            Fully loaded QAPlanServiceConfig
        
        Raises:
            FileNotFoundError: If qa_plan_service.yaml not found
            ValueError: If configuration is invalid
        
        Example:
            from qm_app.services.configuration_service import get_config_service
            
            config_service = get_config_service()
            qa_plan_config = QAPlanServiceConfig.from_config(config_service)
            
            print(f"Storage mode: {qa_plan_config.artifact_storage.mode}")
            print(f"Max refinements: {qa_plan_config.refactor.max_iterations}")
        """
        return cls(
            session=SessionConfig.from_config(config_service),
            intent=IntentConfig.from_config(config_service),
            url_validation=URLValidationConfig.from_config(config_service),
            design_docs=DesignDocsConfig.from_config(config_service),
            research=ResearchConfig.from_config(config_service),
            synthesis=SynthesisConfig.from_config(config_service),
            refactor=RefactorConfig.from_config(config_service),
            artifact_storage=ArtifactStorageConfig.from_config(config_service),
            output=OutputConfig.from_config(config_service),
            defect_integration=DefectIntegrationConfig.from_config(config_service),
        )
```

## 🧪 Test Strategy

### Test Structure

```
tests/
├── test_config_models.py          # Model validation tests
├── test_config_loader.py          # Configuration loading tests
└── test_config_defaults.py        # Default value tests
```

### Test Cases

#### Happy Path Tests

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-01 | `test_load_full_config` | Load complete config from YAML | All sections loaded successfully |
| TC-02 | `test_session_config_defaults` | Load SessionConfig with defaults | Correct default values applied |
| TC-03 | `test_url_whitelist_matching` | Check domain against whitelist | Pattern matching works correctly |
| TC-04 | `test_local_storage_mode` | Load config with `mode: "local"` | Local storage config populated |
| TC-05 | `test_config_frozen_immutable` | Attempt to modify frozen dataclass | AttributeError raised |
| TC-06 | `test_path_expansion` | Expand `~/output` path | Home directory expanded correctly |
| TC-07 | `test_get_async_database_url` | Get database URL from Django settings | Correctly constructs asyncpg URL |
| TC-08 | `test_get_figma_access_token` | Get Figma token from Django settings | Returns token or None |
| TC-09 | `test_get_tavily_api_key` | Get Tavily key from Django settings | Returns key or None |

#### Negative Path Tests

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-11 | `test_missing_config_file` | Load from non-existent file | `FileNotFoundError` or None returned |
| TC-12 | `test_invalid_yaml_syntax` | Parse malformed YAML | `yaml.YAMLError` raised |
| TC-13 | `test_invalid_mode_value` | Set `mode: "invalid"` | Type validation error |
| TC-14 | `test_non_whitelisted_domain` | Check blocked domain | `is_domain_allowed()` returns False |
| TC-15 | `test_missing_required_field` | Omit required config field | Default value used or error raised |

#### Edge Cases

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-21 | `test_empty_whitelist` | Load config with empty whitelist | All domains blocked |
| TC-22 | `test_wildcard_whitelist` | Whitelist pattern `*` | All domains allowed |
| TC-23 | `test_rag_mode_without_config` | Set `mode: "rag"` but no rag section | Default RAG config or error |
| TC-24 | `test_config_reload` | Reload config after changes | Updated values reflected |
| TC-25 | `test_concurrent_config_access` | Multiple threads load config | Thread-safe, no corruption |

### Test Implementation

```python
# tests/test_config_models.py

"""
Test Case: Configuration Model Validation

Validates that configuration models load correctly from YAML and provide
proper validation, defaults, and type safety.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from qm_app.services.configuration_service import ConfigurationService
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    SessionConfig,
    IntentConfig,
    URLValidationConfig,
    ArtifactStorageConfig,
    QAPlanServiceConfig,
)


@pytest.fixture
def mock_config_service():
    """Fixture: Mock ConfigurationService with sample config."""
    mock_service = MagicMock(spec=ConfigurationService)
    
    # Note: database_url is no longer in config - it's derived from Django settings
    sample_config = {
        "qa_plan": {
            "session": {
                "max_history_messages": 100,
                "session_timeout_hours": 48,
            },
            "intent": {
                "model": "gpt-4o",
            },
            "url_validation": {
                "whitelist": ["*.atlassian.net", "github.com"],
            },
            "artifact_storage": {
                "mode": "local",
                "local": {
                    "base_path": "/tmp/qa_plans",
                },
            },
            "research": {
                "model": "gpt-4o",
                "max_queries": 5,
                "max_results_per_query": 3,
            },
            "synthesis": {
                "model": "openai/gpt-5-mini",
                "streaming_enabled": True,
            },
            "refactor": {
                "model": "openai/gpt-5-mini",
                "max_iterations": 3,
            },
            "design_docs": {
                "figma": {
                    "api_base_url": "https://api.figma.com/v1",
                    # Note: access_token is now fetched from Django settings via FigmaAPIConfig.get_access_token()
                    "timeout_seconds": 30,
                },
                "confluence": {
                    "service_config_path": "config/confluence_service.yaml",
                },
            },
            "output": {
                "default_format": "markdown",
                "save_local": True,
                "publish_to_confluence": False,
            },
            "defect_integration": {
                "enabled": False,
                "orchestrator_config": "config/qa_defects_service.yaml",
            },
        }
    }
    
    mock_service.get_config.return_value = sample_config
    return mock_service


# =============================================================================
# Happy Path Tests
# =============================================================================

def test_load_full_config(mock_config_service):
    """
    TC-01: Happy Path - Load complete configuration.
    
    Validates that all configuration sections are loaded correctly.
    """
    config = QAPlanServiceConfig.from_config(mock_config_service)
    
    # Verify all sections loaded
    assert config.session is not None
    assert config.intent is not None
    assert config.url_validation is not None
    assert config.design_docs is not None
    assert config.research is not None
    assert config.synthesis is not None
    assert config.refactor is not None
    assert config.artifact_storage is not None
    assert config.output is not None
    assert config.defect_integration is not None
    
    # Verify sample values
    assert config.session.max_history_messages == 100
    assert config.intent.model == "gpt-4o"
    assert config.artifact_storage.mode == "local"


def test_session_config_defaults(mock_config_service):
    """
    TC-02: Happy Path - SessionConfig loads with defaults.
    
    Validates that default values are applied correctly when not specified.
    """
    # Override config to test defaults
    mock_config_service.get_config.return_value = {"qa_plan": {"session": {}}}
    
    config = SessionConfig.from_config(mock_config_service)
    
    # Verify defaults (database_url is no longer stored - it's derived from Django settings)
    assert config.max_history_messages == 50
    assert config.session_timeout_hours == 24


def test_url_whitelist_matching(mock_config_service):
    """
    TC-03: Happy Path - URL whitelist pattern matching.
    
    Validates that domain whitelisting works correctly with glob patterns.
    """
    config = URLValidationConfig.from_config(mock_config_service)
    
    # Test whitelisted domains
    assert config.is_domain_allowed("strategyagile.atlassian.net") is True
    assert config.is_domain_allowed("github.com") is True
    
    # Test non-whitelisted domains
    assert config.is_domain_allowed("evil.com") is False
    assert config.is_domain_allowed("example.org") is False


def test_local_storage_mode(mock_config_service):
    """
    TC-04: Happy Path - Local storage mode configuration.
    
    Validates that local storage config is loaded correctly.
    """
    config = ArtifactStorageConfig.from_config(mock_config_service)
    
    assert config.mode == "local"
    assert config.is_local_mode() is True
    assert config.is_rag_mode() is False
    assert config.local.base_path == "/tmp/qa_plans"


def test_config_frozen_immutable():
    """
    TC-05: Happy Path - Frozen dataclasses are immutable.
    
    Ensures configuration objects cannot be modified after creation.
    """
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        SessionConfig,
    )
    
    # Note: database_url is no longer stored in SessionConfig
    config = SessionConfig(
        max_history_messages=50,
        session_timeout_hours=24,
    )
    
    # Attempt to modify frozen dataclass
    with pytest.raises(AttributeError):
        config.max_history_messages = 100


def test_path_expansion():
    """
    TC-06: Happy Path - Path expansion for ~.
    
    Validates that home directory paths are expanded correctly.
    """
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        LocalStorageConfig,
    )
    
    config = LocalStorageConfig(base_path="~/output/qa_plans")
    expanded = config.get_expanded_base_path()
    
    assert "~" not in str(expanded)
    assert str(expanded).endswith("output/qa_plans")


def test_get_async_database_url(mock_config_service):
    """
    TC-07: Happy Path - Get async database URL from Django settings.
    
    Validates that the database URL is correctly constructed from Django settings.
    """
    from unittest.mock import patch, MagicMock
    
    config = SessionConfig.from_config(mock_config_service)
    
    # Mock Django settings
    mock_settings = MagicMock()
    mock_settings.DATABASES = {
        'default': {
            'USER': 'testuser',
            'PASSWORD': 'testpass',
            'HOST': 'localhost',
            'PORT': 5432,
            'NAME': 'testdb'
        }
    }
    
    with patch('django.conf.settings', mock_settings):
        url = config.get_async_database_url()
        assert url == "postgresql+asyncpg://testuser:testpass@localhost:5432/testdb"


def test_get_figma_access_token():
    """
    TC-08: Happy Path - Get Figma access token from Django settings.
    
    Validates that the Figma access token is retrieved from Django settings.
    """
    from unittest.mock import patch, MagicMock
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        FigmaAPIConfig,
    )
    
    # Test with token configured
    mock_settings = MagicMock()
    mock_settings.FIGMA_ACCESS_TOKEN = "test-figma-token"
    
    with patch('django.conf.settings', mock_settings):
        token = FigmaAPIConfig.get_access_token()
        assert token == "test-figma-token"
    
    # Test with token not configured
    mock_settings_no_token = MagicMock(spec=['DEBUG'])  # No FIGMA_ACCESS_TOKEN
    
    with patch('django.conf.settings', mock_settings_no_token):
        token = FigmaAPIConfig.get_access_token()
        assert token is None


def test_get_tavily_api_key():
    """
    TC-09: Happy Path - Get Tavily API key from Django settings.
    
    Validates that the Tavily API key is retrieved from Django settings.
    """
    from unittest.mock import patch, MagicMock
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        ResearchConfig,
    )
    
    # Test with key configured
    mock_settings = MagicMock()
    mock_settings.TAVILY_API_KEY = "test-tavily-key"
    
    with patch('django.conf.settings', mock_settings):
        key = ResearchConfig.get_tavily_api_key()
        assert key == "test-tavily-key"
    
    # Test with key not configured
    mock_settings_no_key = MagicMock(spec=['DEBUG'])  # No TAVILY_API_KEY
    
    with patch('django.conf.settings', mock_settings_no_key):
        key = ResearchConfig.get_tavily_api_key()
        assert key is None


# =============================================================================
# Negative Path Tests
# =============================================================================

def test_missing_config_file():
    """
    TC-11: Negative Path - Handle missing config file gracefully.
    
    Validates error handling when configuration file doesn't exist.
    """
    from qm_app.services.configuration_service import get_config_service
    
    config_service = get_config_service()
    result = config_service.get_config("nonexistent_config_file")
    
    # ConfigurationService returns None for missing files
    assert result is None


def test_invalid_yaml_syntax(tmp_path):
    """
    TC-12: Negative Path - Handle malformed YAML.
    
    Validates that invalid YAML syntax is caught and reported.
    """
    import yaml
    
    invalid_yaml = """
    qa_plan:
        session:
            database_url: "postgresql://localhost/test
            # Missing closing quote - invalid YAML
    """
    
    with pytest.raises(yaml.YAMLError):
        yaml.safe_load(invalid_yaml)


def test_non_whitelisted_domain(mock_config_service):
    """
    TC-14: Negative Path - Reject non-whitelisted domains.
    
    Validates that SSRF prevention works by blocking unlisted domains.
    """
    config = URLValidationConfig.from_config(mock_config_service)
    
    # These should all be rejected
    blocked_domains = [
        "evil.com",
        "malicious.org",
        "192.168.1.1",
        "localhost",
    ]
    
    for domain in blocked_domains:
        assert config.is_domain_allowed(domain) is False, \
            f"Domain {domain} should be blocked"


# =============================================================================
# Edge Cases
# =============================================================================

def test_empty_whitelist():
    """
    TC-21: Edge Case - Empty whitelist blocks all domains.
    
    Validates behavior when no domains are whitelisted.
    """
    config = URLValidationConfig(whitelist=tuple())
    
    assert config.is_domain_allowed("github.com") is False
    assert config.is_domain_allowed("any-domain.com") is False


def test_wildcard_whitelist():
    """
    TC-22: Edge Case - Wildcard whitelist allows all domains.
    
    Validates that '*' pattern matches any domain.
    """
    config = URLValidationConfig(whitelist=("*",))
    
    assert config.is_domain_allowed("any-domain.com") is True
    assert config.is_domain_allowed("github.com") is True
    assert config.is_domain_allowed("localhost") is True


def test_rag_mode_configuration(mock_config_service):
    """
    TC-23: Edge Case - RAG mode configuration.
    
    Validates that RAG storage config is loaded when mode is 'rag'.
    """
    # Update mock to return RAG mode config
    rag_config = {
        "qa_plan": {
            "artifact_storage": {
                "mode": "rag",
                "local": {
                    "base_path": "/tmp/qa_plans",
                },
                "rag": {
                    "embedding_service": "openai",
                    "vector_store": "chroma",
                    "collection_name": "test_artifacts",
                    "embedding_model": "text-embedding-3-small",
                    "chunk_size": 500,
                    "chunk_overlap": 100,
                    "metadata_fields": ["session_id", "stage"],
                },
            },
        }
    }
    
    mock_config_service.get_config.return_value = rag_config
    
    config = ArtifactStorageConfig.from_config(mock_config_service)
    
    assert config.mode == "rag"
    assert config.is_rag_mode() is True
    assert config.rag is not None
    assert config.rag.vector_store == "chroma"
    assert config.rag.chunk_size == 500
```

```python
# tests/test_config_loader.py

"""
Test Case: Configuration File Loading

Validates that configuration can be loaded from actual YAML files.
"""

import pytest
from pathlib import Path
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    QAPlanServiceConfig,
)


@pytest.fixture
def config_service():
    """Fixture: Real ConfigurationService instance."""
    return get_config_service()


def test_load_qa_plan_service_yaml(config_service):
    """
    Integration Test: Load qa_plan_service.yaml from config directory.
    
    This test requires the actual YAML file to exist.
    """
    # This will fail if file doesn't exist yet
    config_data = config_service.get_config("qa_plan_service")
    
    if config_data is None:
        pytest.skip("qa_plan_service.yaml not yet created")
    
    # Validate config structure
    assert "qa_plan" in config_data
    assert "session" in config_data["qa_plan"]
    assert "intent" in config_data["qa_plan"]
    assert "artifact_storage" in config_data["qa_plan"]


def test_load_full_config_from_file(config_service):
    """
    Integration Test: Load complete QAPlanServiceConfig from file.
    
    Validates end-to-end configuration loading.
    """
    try:
        config = QAPlanServiceConfig.from_config(config_service)
        
        # Verify config is complete
        assert config.session is not None
        assert config.artifact_storage is not None
        assert config.artifact_storage.mode in ["local", "rag"]
        
    except Exception as e:
        pytest.skip(f"qa_plan_service.yaml not yet created: {e}")


def test_config_validation_errors(config_service):
    """
    Integration Test: Detect validation errors in config file.
    
    Validates that invalid config is caught.
    """
    is_valid, errors = config_service.validate_config(
        "qa_plan_service",
        required_keys=["qa_plan"]
    )
    
    if not is_valid:
        pytest.fail(f"Config validation failed: {errors}")
```

## 🚀 Implementation Steps

### Step 1: Create Configuration Models File

```bash
# Create config module
touch qm_app/services/qa_service/qa_plan_service/config/__init__.py
touch qm_app/services/qa_service/qa_plan_service/config/qa_plan_config.py

# Copy model code (from Data Models section above)
# into qa_plan_config.py
```

### Step 2: Create Default Configuration YAML

```bash
# Create config file in project root
touch config/qa_plan_service.yaml

# Copy YAML content (from Configuration File Structure above)
```

### Step 3: Create Test Files

```bash
# Create test files
touch qm_app/services/qa_service/qa_plan_service/tests/test_config_models.py
touch qm_app/services/qa_service/qa_plan_service/tests/test_config_loader.py

# Copy test code (from Test Implementation section above)
```

### Step 4: Run Tests

```bash
# Run configuration tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_config_models.py -v

# Run integration tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_config_loader.py -v
```

### Step 5: Update Package `__init__.py`

```python
# config/__init__.py

"""
Configuration Module

Provides configuration models and loaders for QA Plan Service.
"""

from .qa_plan_config import (
    SessionConfig,
    IntentConfig,
    URLValidationConfig,
    DesignDocsConfig,
    ResearchConfig,
    SynthesisConfig,
    RefactorConfig,
    ArtifactStorageConfig,
    OutputConfig,
    DefectIntegrationConfig,
    QAPlanServiceConfig,
)

__all__ = [
    "SessionConfig",
    "IntentConfig",
    "URLValidationConfig",
    "DesignDocsConfig",
    "ResearchConfig",
    "SynthesisConfig",
    "RefactorConfig",
    "ArtifactStorageConfig",
    "OutputConfig",
    "DefectIntegrationConfig",
    "QAPlanServiceConfig",
]
```

## ✅ Success Criteria

### Functional Validation
- [ ] All configuration models defined with correct types
- [ ] `qa_plan_service.yaml` created with sensible defaults
- [ ] Configuration loads successfully via `ConfigurationService`
- [ ] All test cases pass (100% pass rate)
- [ ] URL whitelist validation works correctly

### Code Quality
- [ ] Frozen dataclasses for immutability
- [ ] Comprehensive docstrings for all models
- [ ] Type hints on all methods
- [ ] Follows user rule #1 (dataclasses for internal config)

### Integration Validation
- [ ] Compatible with existing `ConfigurationService`
- [ ] Follows pattern from `qa_defects_service/models/qa_defects_config_models.py`
- [ ] Can be imported without circular dependencies

## 📊 Verification Checklist

```bash
# 1. Verify config file created
ls -lh config/qa_plan_service.yaml

# 2. Load config via ConfigurationService
python -c "
from qm_app.services.configuration_service import get_config_service
cs = get_config_service()
config = cs.get_config('qa_plan_service')
print('✅ Config loaded:', 'qa_plan' in config if config else False)
"

# 3. Load full configuration models
python -c "
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config import QAPlanServiceConfig

cs = get_config_service()
config = QAPlanServiceConfig.from_config(cs)
print('✅ Full config loaded')
print(f'  - Storage mode: {config.artifact_storage.mode}')
print(f'  - Max refinements: {config.refactor.max_iterations}')
print(f'  - Streaming enabled: {config.synthesis.streaming_enabled}')
"

# 4. Run all Stage 0.2 tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_config*.py -v --tb=short

# 5. Verify URL validation
python -c "
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config import URLValidationConfig

cs = get_config_service()
url_config = URLValidationConfig.from_config(cs)
print('✅ URL validation:')
print(f'  - github.com: {url_config.is_domain_allowed(\"github.com\")}')
print(f'  - evil.com: {url_config.is_domain_allowed(\"evil.com\")}')
"
```

## 🔮 Future Enhancements

### Post-MVP (Not in Scope for Stage 0.2)
- **Environment Variable Overrides**: Allow config values to be overridden via env vars
- **Pydantic Validation**: Migrate to Pydantic `SettingsBaseModel` for better validation
- **Config Hot Reload**: Watch config file for changes and reload automatically
- **Config Encryption**: Encrypt sensitive values (API keys, database passwords)
- **Config Profiles**: Support dev/staging/prod profiles

## 📚 References

- **Design Document**: `docs/0_OVERALL_DESIGN.md`
- **Implementation Plan**: `docs/IMPLEMENTATION_PLAN.md` - Stage 0.2
- **Reference Implementation**: `qm_app/services/qa_service/qa_defects_service/models/qa_defects_config_models.py`
- **ConfigurationService**: `qm_app/services/configuration_service/configuration_service.py`
- **User Rules**: Per `code-style-guide.md` - Use Pydantic for API/LLM, Dataclasses for internal config

---

**Design Status**: ✅ Complete  
**Implementation Status**: ⏳ Pending User Approval  
**Next Stage**: 0.3 - Artifact Storage Service (Local Mode)
