"""Configuration dataclass models for RCA categorization system."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, List

from qm_app.services.configuration_service import ConfigurationService


@dataclass(frozen=True)
class QAAssistantJiraConfig:
    """Jira configuration for QA Assistant."""
    jql_template: str  # Configurable JQL with placeholders
    latest_status_field_id: str  # customfield_10050
    max_issues_to_analyze: int
    default_resolved_start_offset_days: int  # -1 for yesterday
    default_resolved_end_offset_days: int    # 0 for today

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantJiraConfig':
        """Load Jira configuration from ConfigurationService."""
        config = config_service.get_config("qa_assistant_service")
        jira = config.get("qa_assistant", {}).get("jira", {})
        return cls(
            jql_template=jira.get("jql_template", ""),
            latest_status_field_id=jira.get("latest_status_field_id", "customfield_10050"),
            max_issues_to_analyze=jira.get("max_issues_to_analyze", 50),
            default_resolved_start_offset_days=jira.get("default_resolved_start_offset_days", -1),
            default_resolved_end_offset_days=jira.get("default_resolved_end_offset_days", 0),
        )


@dataclass(frozen=True)
class QAAssistantBatchConfig:
    """Batch processing configuration."""
    batch_size: int  # Max 10 defects per LLM call
    max_concurrent_batches: int
    batch_timeout_minutes: int  # 10 min default
    max_retries_per_batch: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantBatchConfig':
        """Load batch configuration from ConfigurationService."""
        config = config_service.get_config("qa_assistant_service")
        batch = config.get("qa_assistant", {}).get("batch", {})
        return cls(
            batch_size=batch.get("batch_size", 10),
            max_concurrent_batches=batch.get("max_concurrent_batches", 5),
            batch_timeout_minutes=batch.get("batch_timeout_minutes", 10),
            max_retries_per_batch=batch.get("max_retries_per_batch", 3),
        )


@dataclass(frozen=True)
class QAAssistantLLMConfig:
    """LLM model configuration."""
    categorization_model: str
    evaluation_model: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantLLMConfig':
        """Load LLM configuration from ConfigurationService."""
        config = config_service.get_config("qa_assistant_service")
        llm = config.get("qa_assistant", {}).get("llm", {})
        return cls(
            categorization_model=llm.get("categorization_model", "azure/5.1"),
            evaluation_model=llm.get("evaluation_model", "azure/5.1"),
        )


@dataclass(frozen=True)
class QAAssistantOutputConfig:
    """Output configuration (DEPRECATED - use QAAssistantOutputConfigV2)."""
    output_directory: Path
    filename_prefix: str
    weaviate_collection_name: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantOutputConfig':
        """Load output configuration from ConfigurationService."""
        config = config_service.get_config("qa_assistant_service")
        output = config.get("qa_assistant", {}).get("output", {})

        # Construct dynamic default path: .../qa_assistant_agent/outputs
        # Assumes this file is in .../qa_assistant_agent/models/config_models.py
        base_dir = Path(__file__).resolve().parent.parent
        default_dir = base_dir / "outputs"

        configured_dir = output.get("output_directory")
        output_dir = Path(configured_dir) if configured_dir else default_dir

        return cls(
            output_directory=output_dir,
            filename_prefix=output.get("filename_prefix", "qa_assistant_analysis"),
            weaviate_collection_name=output.get("weaviate_collection_name", "RCAReports"),
        )


@dataclass(frozen=True)
class QAAssistantObservabilityConfig:
    """Langfuse observability configuration."""
    enable_langfuse_on_debug: bool  # True = enable when DEBUG=True

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantObservabilityConfig':
        """Load observability configuration from ConfigurationService."""
        config = config_service.get_config("qa_assistant_service")
        obs = config.get("qa_assistant", {}).get("observability", {})
        return cls(
            enable_langfuse_on_debug=obs.get("enable_langfuse_on_debug", True),
        )


@dataclass(frozen=True)
class QAAssistantEvaluationConfig:
    """Evaluation workflow configuration."""
    enable_evaluation: bool  # True = run evaluation workflow

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantEvaluationConfig':
        """Load evaluation configuration from ConfigurationService."""
        config = config_service.get_config("qa_assistant_service")
        eval_cfg = config.get("qa_assistant", {}).get("evaluation", {})
        return cls(
            enable_evaluation=eval_cfg.get("enable_evaluation", True),
        )


@dataclass(frozen=True)
class LangfuseConfig:
    """Langfuse observability configuration loaded from Django settings."""
    public_key: str
    secret_key: str
    base_url: str

    @classmethod
    def from_django_settings(cls) -> 'LangfuseConfig':
        """Load Langfuse configuration from Django settings.

        Returns:
            LangfuseConfig instance with credentials from Django settings

        Raises:
            AttributeError: If required settings are not configured
        """
        from django.conf import settings
        return cls(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            base_url=settings.LANGFUSE_BASE_URL,
        )


# =============================================================================
# New Configuration Models for RCA Search (v1.1)
# =============================================================================


@dataclass(frozen=True)
class RCARAGSearchSubtypeConfig:
    """Subtype configuration for RCA RAG search."""

    type: str                     # Subtype identifier (e.g., "rca_rag_search")
    collection_name: str          # Weaviate collection (default: RCAReports)
    default_alpha: float          # Default hybrid alpha (0.5)
    default_limit: int            # Default result limit (2)
    fusion_type: str              # Fusion algorithm (relative_score)


@dataclass(frozen=True)
class RCASearchConfig:
    """RAG Search configuration for RCA analysis.

    Supports subtype-based configuration for extensibility.
    Global settings (cache, evaluation) apply to all subtypes.
    """

    # Global settings
    cache_ttl_seconds: int        # Cache TTL for search results
    enable_evaluation_on_debug: bool  # Run metrics when DEBUG=True

    # Subtypes (list of typed search configurations)
    subtypes: List[RCARAGSearchSubtypeConfig] = field(default_factory=list)

    def get_subtype(self, type_name: str) -> Optional[RCARAGSearchSubtypeConfig]:
        """Get a specific subtype configuration by type name."""
        for subtype in self.subtypes:
            if subtype.type == type_name:
                return subtype
        return None

    def get_rca_rag_search_config(self) -> Optional[RCARAGSearchSubtypeConfig]:
        """Convenience method to get the RCA RAG search subtype."""
        return self.get_subtype("rca_rag_search")

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'RCASearchConfig':
        """Load RCA search configuration from YAML.

        Expected YAML structure:
            rag_search:
              cache_ttl_seconds: 300
              enable_evaluation_on_debug: true
              subtypes:
                - type: rca_rag_search
                  collection_name: RCAReports
                  default_alpha: 0.5
                  default_limit: 2
                  fusion_type: relative_score
        """
        config = config_service.get_config("qa_assistant_service")
        search = config.get("qa_assistant", {}).get("rag_search", {})

        # Parse subtypes
        subtypes_data = search.get("subtypes", [])
        subtypes = [
            RCARAGSearchSubtypeConfig(
                type=s.get("type", "rca_rag_search"),
                collection_name=s.get("collection_name", "RCAReports"),
                default_alpha=s.get("default_alpha", 0.5),
                default_limit=s.get("default_limit", 2),
                fusion_type=s.get("fusion_type", "relative_score"),
            )
            for s in subtypes_data
        ]

        # Provide default subtype if none defined
        if not subtypes:
            subtypes = [
                RCARAGSearchSubtypeConfig(
                    type="rca_rag_search",
                    collection_name="RCAReports",
                    default_alpha=0.5,
                    default_limit=2,
                    fusion_type="relative_score",
                )
            ]

        return cls(
            cache_ttl_seconds=search.get("cache_ttl_seconds", 300),
            enable_evaluation_on_debug=search.get("enable_evaluation_on_debug", True),
            subtypes=subtypes,
        )


@dataclass(frozen=True)
class OutputSubtypeConfig:
    """Subtype configuration for output destinations."""

    type: str                     # Output type identifier
    filename_prefix: str          # Filename prefix for reports
    weaviate_collection_name: Optional[str] = None  # Weaviate collection (for storage types)


@dataclass(frozen=True)
class QAAssistantOutputConfigV2:
    """Output configuration with typed output destinations.

    BREAKING CHANGE from QAAssistantOutputConfig:
    - output_directory remains at top level
    - filename_prefix and weaviate_collection_name moved to subtypes

    Migration Guide:
    - Old: output.filename_prefix -> use get_subtype("rca_analysis").filename_prefix
    - Old: output.weaviate_collection_name -> use get_subtype("rca_analysis").weaviate_collection_name
    """

    output_directory: Path
    subtypes: List[OutputSubtypeConfig] = field(default_factory=list)

    def get_subtype(self, type_name: str) -> Optional[OutputSubtypeConfig]:
        """Get a specific output subtype configuration by type name."""
        for subtype in self.subtypes:
            if subtype.type == type_name:
                return subtype
        return None

    def get_rca_analysis_config(self) -> Optional[OutputSubtypeConfig]:
        """Convenience method to get the RCA analysis output config."""
        return self.get_subtype("rca_analysis")

    def get_rca_rag_search_config(self) -> Optional[OutputSubtypeConfig]:
        """Convenience method to get the RCA RAG search output config."""
        return self.get_subtype("rca_rag_search")

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QAAssistantOutputConfigV2':
        """Load output configuration from YAML.

        Expected YAML structure:
            output:
              output_directory: "outputs"
              subtypes:
                - type: rca_analysis
                  filename_prefix: "qa_assistant_analysis"
                  weaviate_collection_name: "RCAReports"
                - type: rca_rag_search
                  filename_prefix: "rca_rag_search"
        """
        config = config_service.get_config("qa_assistant_service")
        output = config.get("qa_assistant", {}).get("output", {})

        # Construct dynamic default path
        base_dir = Path(__file__).resolve().parent.parent
        default_dir = base_dir / "outputs"

        configured_dir = output.get("output_directory")
        output_dir = Path(configured_dir) if configured_dir else default_dir

        # Parse subtypes
        subtypes_data = output.get("subtypes", [])
        subtypes = [
            OutputSubtypeConfig(
                type=s.get("type", "rca_analysis"),
                filename_prefix=s.get("filename_prefix", "qa_assistant_analysis"),
                weaviate_collection_name=s.get("weaviate_collection_name"),
            )
            for s in subtypes_data
        ]

        # Provide default subtypes if none defined (backward compatibility)
        if not subtypes:
            subtypes = [
                OutputSubtypeConfig(
                    type="rca_analysis",
                    filename_prefix="qa_assistant_analysis",
                    weaviate_collection_name="RCAReports",
                ),
                OutputSubtypeConfig(
                    type="rca_rag_search",
                    filename_prefix="rca_rag_search",
                    weaviate_collection_name=None,
                ),
            ]

        return cls(
            output_directory=output_dir,
            subtypes=subtypes,
        )
