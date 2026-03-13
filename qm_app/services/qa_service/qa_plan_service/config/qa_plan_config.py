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
from typing import TYPE_CHECKING, Literal

from qm_app.services.configuration_service import ConfigurationService

# Deferred import to avoid circular dependency at module load time
# The actual import happens inside is_domain_allowed() method
if TYPE_CHECKING:
    pass  # No type-only imports needed here


# =============================================================================
# Helper Functions (Pure, No Side Effects)
# =============================================================================

def _get_qa_plan_section(config_service: ConfigurationService, section: str) -> dict:
    """
    Safely get a section from qa_plan configuration.

    Args:
        config_service: ConfigurationService instance
        section: Section name under qa_plan (e.g., "session", "intent")

    Returns:
        Configuration dict for the section, or empty dict if not found
    """
    config = config_service.get_config("qa_plan_service") or {}
    return config.get("qa_plan", {}).get(section, {})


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
        session = _get_qa_plan_section(config_service, "session")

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
        intent = _get_qa_plan_section(config_service, "intent")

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
        whitelist: Tuple of allowed domain patterns (glob-style)
    """
    whitelist: tuple[str, ...]  # Immutable tuple

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'URLValidationConfig':
        """Load from config/qa_plan_service.yaml."""
        url_validation = _get_qa_plan_section(config_service, "url_validation")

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

        Delegates to pure function is_domain_whitelisted() for DRY principle.
        The pure function in url_validation_service.py is the canonical implementation.

        Args:
            domain: Domain to check (e.g., "strategyagile.atlassian.net")

        Returns:
            True if domain matches whitelist pattern, False otherwise
        """
        # Deferred import to avoid circular dependency
        # (url_validation_service imports URLValidationConfig)
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            is_domain_whitelisted,
        )

        return is_domain_whitelisted(domain, self.whitelist)


# =============================================================================
# Input Limits Configuration
# =============================================================================

@dataclass(frozen=True)
class InputLimitsConfig:
    """
    Input size limits for memory protection.

    Prevents memory spikes from large user inputs (e.g., massive log pastes).

    Attributes:
        max_user_input_bytes: Maximum user input size in bytes (default: 100KB)
        max_url_count: Maximum URLs to extract per request (default: 50)
    """
    max_user_input_bytes: int
    max_url_count: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'InputLimitsConfig':
        """Load from config/qa_plan_service.yaml."""
        limits = _get_qa_plan_section(config_service, "input_limits")

        return cls(
            max_user_input_bytes=limits.get("max_user_input_bytes", 100 * 1024),  # 100KB
            max_url_count=limits.get("max_url_count", 50),
        )

    @property
    def max_user_input_kb(self) -> float:
        """Maximum input size in kilobytes."""
        return self.max_user_input_bytes / 1024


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
        design_docs = _get_qa_plan_section(config_service, "design_docs")
        figma = design_docs.get("figma", {})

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
        service_config_path: Path to existing confluence_config.yaml
    """
    service_config_path: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'ConfluenceAPIConfig':
        """Load from config/qa_plan_service.yaml."""
        design_docs = _get_qa_plan_section(config_service, "design_docs")
        confluence = design_docs.get("confluence", {})

        return cls(
            service_config_path=confluence.get(
                "service_config_path",
                "config/confluence_config.yaml"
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
        research = _get_qa_plan_section(config_service, "research")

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
        synthesis = _get_qa_plan_section(config_service, "synthesis")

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
        refactor = _get_qa_plan_section(config_service, "refactor")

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


def _build_local_storage_config(artifact_storage: dict) -> LocalStorageConfig:
    """Build LocalStorageConfig from config dict."""
    local_config_data = artifact_storage.get("local", {})
    return LocalStorageConfig(
        base_path=local_config_data.get("base_path", "output/qa_plans"),
    )


def _build_rag_storage_config(artifact_storage: dict) -> RAGStorageConfig | None:
    """Build RAGStorageConfig from config dict if mode is 'rag'."""
    if artifact_storage.get("mode") != "rag":
        return None

    rag_config_data = artifact_storage.get("rag", {})
    default_metadata = [
        "session_id", "stage", "document_type",
        "timestamp", "user_id", "topic"
    ]

    return RAGStorageConfig(
        embedding_service=rag_config_data.get("embedding_service", "openai"),
        vector_store=rag_config_data.get("vector_store", "chroma"),
        collection_name=rag_config_data.get("collection_name", "qa_plan_artifacts"),
        embedding_model=rag_config_data.get("embedding_model", "text-embedding-3-small"),
        chunk_size=rag_config_data.get("chunk_size", 1000),
        chunk_overlap=rag_config_data.get("chunk_overlap", 200),
        metadata_fields=tuple(rag_config_data.get("metadata_fields", default_metadata)),
    )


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
        artifact_storage = _get_qa_plan_section(config_service, "artifact_storage")

        mode = artifact_storage.get("mode", "local")
        local_config = _build_local_storage_config(artifact_storage)
        rag_config = _build_rag_storage_config(artifact_storage)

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
        output = _get_qa_plan_section(config_service, "output")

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
        defect_integration = _get_qa_plan_section(config_service, "defect_integration")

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
