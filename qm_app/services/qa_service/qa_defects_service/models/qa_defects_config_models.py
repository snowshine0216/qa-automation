"""
QA Defects Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
These models are internal configuration and not exposed to LLM or external APIs.

Design Reference: docs/1_DESIGN_MODELS.md - Section 1

Usage:
    from qm_app.services.configuration_service import get_config_service

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)
    batch_config = QADefectsBatchConfig.from_config(config_service)
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# LLM Model Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsLLMConfig:
    """
    LLM model configuration for QA Defects Service.

    Loaded from config/qa_defects_service.yaml via ConfigurationService.

    Attributes:
        intent_model: Model for intent classification (small/fast)
        summarize_model_pr: Model for PR summarization
        summarize_model_issue: Model for issue summarization
        summarize_model_default: Fallback summarization model
        categorize_model: Model for upfront categorization
        synthesize_model: Model for final synthesis (higher reasoning)
    """
    intent_model: str
    summarize_model_pr: str
    summarize_model_issue: str
    summarize_model_default: str
    categorize_model: str
    synthesize_model: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsLLMConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        qa_defects = config.get("qa_defects", {})

        return cls(
            intent_model=qa_defects.get("intent", {}).get("model", "meta-llama/llama-3.3-70b-instruct"),
            summarize_model_pr=qa_defects.get("summarize", {}).get("model", {}).get("pr", "anthropic/claude-3.5-haiku"),
            summarize_model_issue=qa_defects.get("summarize", {}).get("model", {}).get("issue", "openai/gpt-5.2"),
            summarize_model_default=qa_defects.get("summarize", {}).get("model", {}).get("default", "openai/gpt-4o"),
            categorize_model=qa_defects.get("categorize", {}).get("model", "meta-llama/llama-3.3-70b-instruct"),
            synthesize_model=qa_defects.get("synthesize", {}).get("model", "openai/gpt-5.2"),
        )


# =============================================================================
# Batching Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsBatchConfig:
    """
    Batching configuration for QA Defects Service.

    Attributes:
        categorize_threshold: Issue count that triggers upfront categorization (default: 20)
        batch_size: Number of issues per batch for parallel processing (default: 10)
        max_concurrent_batches: Max concurrent batch operations (default: 5)
    """
    categorize_threshold: int
    batch_size: int
    max_concurrent_batches: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsBatchConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        batch = config.get("qa_defects", {}).get("batch", {})

        return cls(
            categorize_threshold=batch.get("categorize_threshold", 20),
            batch_size=batch.get("batch_size", 10),
            max_concurrent_batches=batch.get("max_concurrent_batches", 5),
        )


# =============================================================================
# Jira Constraints Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsJiraConfig:
    """
    Jira fetching configuration for QA Defects Service.

    Attributes:
        max_issues: Hard cap for JQL results (Scenario 3)
        max_prs_per_issue: Maximum PRs to fetch per issue
        allowed_domains: Allowed Jira domains (SSRF prevention)
    """
    max_issues: int
    max_prs_per_issue: int
    allowed_domains: tuple[str, ...]

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsJiraConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        jira = config.get("qa_defects", {}).get("jira", {})
        github = config.get("qa_defects", {}).get("github", {})

        return cls(
            max_issues=jira.get("max_issues", 50),
            max_prs_per_issue=github.get("max_prs_per_issue", 5),
            allowed_domains=tuple(jira.get("allowed_domains", ["strategyagile.atlassian.net"])),
        )

    def is_domain_allowed(self, domain: str) -> bool:
        """Check if a domain is in the allowlist (SSRF prevention)."""
        return domain.lower() in (d.lower() for d in self.allowed_domains)


# =============================================================================
# GitHub Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsGitHubConfig:
    """
    GitHub configuration for QA Defects Service.

    Loaded from config/qa_defects_service.yaml via ConfigurationService.

    Attributes:
        max_prs_per_issue: Maximum PRs to fetch per issue
        fetch_file_changes: Whether to fetch file change details
        include_patch: Whether to include patch content
        max_preview_lines: Max lines in file preview
        max_files_per_item: Max files to fetch per PR
        max_commits_per_pr: Max commits to fetch per PR
        exclude_authors: Authors to exclude from detailed file/commit fetching
        exclude_patterns: Glob patterns for files to completely exclude
        skip_details_patterns: Glob patterns for files to include metadata only (no patch)
    """
    max_prs_per_issue: int
    fetch_file_changes: bool
    include_patch: bool
    max_preview_lines: int
    max_files_per_item: int
    max_commits_per_pr: int
    exclude_authors: tuple[str, ...]
    exclude_patterns: tuple[str, ...]
    skip_details_patterns: tuple[str, ...]

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsGitHubConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        github = config.get("qa_defects", {}).get("github", {})
        file_changes = github.get("file_changes", {})

        # Default patterns to match FileChangesFetchConfig defaults if not specified
        default_exclude_patterns = (
            '*.lock',
            'package-lock.json',
            'yarn.lock',
            '*.min.js',
            '*.min.css',
            '*.map'
        )

        default_skip_details_patterns = (
            '*.md',
            '*.txt',
            '*.yaml'
        )

        return cls(
            max_prs_per_issue=github.get("max_prs_per_issue", 5),
            fetch_file_changes=file_changes.get("fetch_file_changes", True),
            include_patch=file_changes.get("include_patch", True),
            max_preview_lines=file_changes.get("max_preview_lines", 20),
            max_files_per_item=file_changes.get("max_files_per_item", 50),
            max_commits_per_pr=file_changes.get("max_commits_per_pr", 50),
            exclude_authors=tuple(file_changes.get("exclude_authors", [])),
            exclude_patterns=tuple(file_changes.get("exclude_patterns", default_exclude_patterns)),
            skip_details_patterns=tuple(file_changes.get("skip_details_patterns", default_skip_details_patterns)),
        )

    def to_file_changes_fetch_config(self):
        """
        Create a FileChangesFetchConfig from this configuration.

        This is a convenience method to create the config object expected by
        GitHubPRService.fetch_multiple_prs_async().

        Returns:
            FileChangesFetchConfig instance with values from this config.
        """
        from qm_app.services.github_service.models.models import FileChangesFetchConfig
        return FileChangesFetchConfig(
            fetch_file_changes=self.fetch_file_changes,
            include_patch=self.include_patch,
            max_preview_lines=self.max_preview_lines,
            max_files_per_item=self.max_files_per_item,
            max_commits_per_pr=self.max_commits_per_pr,
            exclude_authors=self.exclude_authors,
            exclude_patterns=self.exclude_patterns,
            skip_details_patterns=self.skip_details_patterns,
        )


# =============================================================================
# Raw Data Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsRawDataConfig:
    """
    Configuration for GitHub PR raw data handling.

    Controls how raw PR data is processed for LLM consumption, including
    chunking and oversized line handling.

    Attributes:
        include_pr_data: Whether to include pr_data reference (default: True)
        compute_token_count: Whether to compute token counts (default: True)
        auto_chunk: Whether to auto-chunk large PRs (default: True)
        max_chunk_tokens: Maximum tokens per chunk (default: 8000)
        chunk_overlap_tokens: Overlap between chunks (default: 200)
        oversized_line_strategy: How to handle lines exceeding token limit (default: truncate)
        oversized_line_context_chars: Chars to preserve when truncating (default: 500)
    """
    include_pr_data: bool = True  # Whether to include raw data reference
    compute_token_count: bool = True
    auto_chunk: bool = True
    max_chunk_tokens: int = 8000
    chunk_overlap_tokens: int = 200
    # Oversized line handling (addresses review feedback)
    oversized_line_strategy: str = "force_split"  # truncate, force_split, placeholder
    oversized_line_context_chars: int = 500

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "QADefectsRawDataConfig":
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        raw_data_config = config.get("qa_defects", {}).get("github", {}).get("raw_data", {})

        return cls(
            include_pr_data=raw_data_config.get("include_pr_data", True),
            compute_token_count=raw_data_config.get("compute_token_count", True),
            auto_chunk=raw_data_config.get("auto_chunk", True),
            max_chunk_tokens=raw_data_config.get("max_chunk_tokens", 8000),
            chunk_overlap_tokens=raw_data_config.get("chunk_overlap_tokens", 200),
            oversized_line_strategy=raw_data_config.get("oversized_line_strategy", "truncate"),
            oversized_line_context_chars=raw_data_config.get("oversized_line_context_chars", 500),
        )

    def get_oversized_strategy_enum(self):
        """Convert string strategy to OversizedLineStrategy enum."""
        from qm_app.services.github_service.utils.pr_data_chunker import (
            OversizedLineStrategy,
        )
        return OversizedLineStrategy(self.oversized_line_strategy)

# =============================================================================
# Report Rendering Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsReportConfig:
    """
    Report rendering configuration.

    Attributes:
        output_format: Output format ('markdown', 'json', 'html', 'csv')
        output_directory: Directory for report output (default: ~/Downloads)
        include_risk_emoji: Whether to include emoji in risk levels
        include_risk_matrix_table: Whether to include the risk matrix table
        include_grouped_recommendations: Whether to group recommendations by area
        max_defects_in_flat_view: Max defects before switching to categorized view
        filename_prefix: Prefix for generated report filenames
        include_timestamp_in_filename: Whether to include timestamp in filename
    """
    output_format: str  # "markdown" | "html" | "csv"
    output_directory: str  # Default: "~/Downloads"
    include_risk_emoji: bool
    include_risk_matrix_table: bool
    include_grouped_recommendations: bool
    max_defects_in_flat_view: int
    filename_prefix: str  # Default: "qa_risk_report"
    include_timestamp_in_filename: bool  # Default: True

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'QADefectsReportConfig':
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        report = config.get("qa_defects", {}).get("report", {})

        return cls(
            output_format=report.get("output_format", "markdown"),
            output_directory=report.get("output_directory", "~/Downloads"),
            include_risk_emoji=report.get("include_risk_emoji", True),
            include_risk_matrix_table=report.get("include_risk_matrix_table", True),
            include_grouped_recommendations=report.get("include_grouped_recommendations", True),
            max_defects_in_flat_view=report.get("max_defects_in_flat_view", 15),
            filename_prefix=report.get("filename_prefix", "qa_risk_report"),
            include_timestamp_in_filename=report.get("include_timestamp_in_filename", True),
        )

    def get_expanded_output_directory(self) -> Path:
        """Expand ~ to user home directory and return Path object."""
        return Path(self.output_directory).expanduser()

    def get_risk_emoji(self, level: str) -> str:
        """Get emoji for risk level if enabled."""
        if not self.include_risk_emoji:
            return ""
        emoji_map: Dict[str, str] = {
            "HIGH": "🔴",
            "MEDIUM": "🟡",
            "LOW": "🟢",
            "High": "🔴",
            "Medium": "🟡",
            "Low": "🟢",
        }
        return emoji_map.get(level, "⚪")


# =============================================================================
# Orchestration Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsOrchestrationConfig:
    """
    Orchestration-specific configuration for QA Defects Service.

    Centralizes thresholds and batch sizes for all orchestration phases.

    Attributes:
        categorize_threshold: Issue count that triggers upfront categorization (default: 20)
        schema_sample_threshold: Max titles before sampling for schema generation (default: 200)
        classification_batch_size: Max items per classification batch (default: 100)
        classify_max_concurrency: Max concurrent LLM requests for batch assignment (default: 5)
        analyze_max_concurrency: Max parallel LLM calls for defect analysis (default: 10)
        analyze_timeout_seconds: Timeout per defect analysis (default: 30)
        synthesis_chunk_size: Chunk size for map-reduce synthesis (default: 10)
        synthesis_max_chunks: Max parallel chunks for synthesis (default: 20)
        synthesis_max_categories_parallel: Max categories to synthesize in parallel (default: 5)
        analyze_max_description_chars: Max chars from issue description for LLM (default: 2000)
        analyze_max_comments: Max comments to include per issue for LLM (default: 10)
        analyze_max_pr_files: Max changed file details per PR for LLM (default: 20)
    """

    categorize_threshold: int
    schema_sample_threshold: int
    classification_batch_size: int
    classify_max_concurrency: int  # NEW: Phase 4 bounded concurrency
    analyze_max_concurrency: int
    analyze_timeout_seconds: int
    synthesis_chunk_size: int
    synthesis_max_chunks: int
    synthesis_max_categories_parallel: int  # v1.1: Max categories to synthesize in parallel
    # Phase 3.5: LLM Input Truncation Limits
    analyze_max_description_chars: int
    analyze_max_comments: int
    analyze_max_pr_files: int

    @classmethod
    def from_config(
        cls, config_service: ConfigurationService
    ) -> "QADefectsOrchestrationConfig":
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        qa_defects = config.get("qa_defects", {})
        batch = qa_defects.get("batch", {})
        orchestration = qa_defects.get("orchestration", {})

        return cls(
            categorize_threshold=batch.get("categorize_threshold", 20),
            schema_sample_threshold=orchestration.get("schema_sample_threshold", 200),
            classification_batch_size=orchestration.get(
                "classification_batch_size", 100
            ),
            classify_max_concurrency=orchestration.get("classify_max_concurrency", 5),
            analyze_max_concurrency=orchestration.get("analyze_max_concurrency", 10),
            analyze_timeout_seconds=orchestration.get("analyze_timeout_seconds", 30),
            synthesis_chunk_size=orchestration.get("synthesis_chunk_size", 10),
            synthesis_max_chunks=orchestration.get("synthesis_max_chunks", 20),
            synthesis_max_categories_parallel=orchestration.get(
                "synthesis_max_categories_parallel", 5
            ),
            # Phase 3.5: LLM Input Truncation Limits
            analyze_max_description_chars=orchestration.get(
                "analyze_max_description_chars", 2000
            ),
            analyze_max_comments=orchestration.get("analyze_max_comments", 10),
            analyze_max_pr_files=orchestration.get("analyze_max_pr_files", 20),
        )

    def should_classify(self, defect_count: int) -> bool:
        """Check if defect count exceeds categorize_threshold."""
        return defect_count >= self.categorize_threshold

    def should_use_map_reduce(self, summary_count: int) -> bool:
        """Check if summary count exceeds synthesis_chunk_size (needs map-reduce)."""
        return summary_count > self.synthesis_chunk_size


# =============================================================================
# Unified Context Configuration
# =============================================================================


@dataclass(frozen=True)
class QADefectsUnifiedContextConfig:
    """
    Configuration for unified defect context fetching.

    Controls behavior of fetch_defect_context_tool for joining Jira issues with PRs.

    Design Reference: docs/2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md

    Attributes:
        include_prs: Whether to fetch and join PR data by default (can be overridden per-call)
    """
    include_prs: bool

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "QADefectsUnifiedContextConfig":
        """Load from config/qa_defects_service.yaml."""
        config = config_service.get_config("qa_defects_service")
        unified_context_config = config.get("qa_defects", {}).get("unified_context", {})

        return cls(
            include_prs=unified_context_config.get("include_prs", True),
        )
