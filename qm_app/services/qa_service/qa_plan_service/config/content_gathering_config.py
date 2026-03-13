"""
Content Gathering Configuration.

Frozen dataclass for Content Gathering Orchestrator configuration.
Internal configuration not exposed to LLM or external APIs.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 4
"""

from dataclasses import dataclass

from qm_app.services.configuration_service import ConfigurationService


def _get_qa_plan_section(config_service: ConfigurationService, section: str) -> dict:
    """
    Safely get a section from qa_plan configuration.

    Args:
        config_service: ConfigurationService instance
        section: Section name under qa_plan (e.g., "content_gathering")

    Returns:
        Configuration dict for the section, or empty dict if not found
    """
    config = config_service.get_config("qa_plan_service") or {}
    return config.get("qa_plan", {}).get(section, {})


@dataclass(frozen=True)
class ContentGatheringConfig:
    """
    Configuration for content gathering orchestrator.

    Design Decisions:
    - Uses frozen dataclass for internal config (per user rule: Dataclasses for internal configuration)
    - All timeouts and limits are configurable
    - Default values based on TDD design specifications
    """

    # Batch settings
    max_depth: int = 2  # Max iterations (0=user input only, 1=discover once, 2=expand)
    max_urls_per_batch: int = 20
    max_total_urls: int = 100

    # Timeouts
    fetch_timeout_seconds: int = 30
    total_timeout_seconds: int = 300  # 5 minutes max

    # Concurrency
    max_concurrent_jira: int = 5
    max_concurrent_github: int = 5
    max_concurrent_confluence: int = 5

    # Link discovery
    discover_prs_from_jira: bool = True
    discover_urls_from_confluence: bool = True
    high_signal_types: tuple[str, ...] = ("github_pr", "jira_url", "confluence_url")

    # Resilience
    retry_max_attempts: int = 3
    circuit_breaker_fail_max: int = 5
    circuit_breaker_reset_timeout: int = 30

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "ContentGatheringConfig":
        """
        Load from config/qa_plan_service.yaml.

        Expected YAML structure:
        qa_plan:
          content_gathering:
            max_depth: 2
            max_urls_per_batch: 20
            ...
        """
        content_gathering = _get_qa_plan_section(config_service, "content_gathering")

        # Extract nested sections with defaults
        concurrency = content_gathering.get("concurrency", {})
        link_discovery = content_gathering.get("link_discovery", {})
        resilience = content_gathering.get("resilience", {})

        return cls(
            # Batch settings
            max_depth=content_gathering.get("max_depth", 2),
            max_urls_per_batch=content_gathering.get("max_urls_per_batch", 20),
            max_total_urls=content_gathering.get("max_total_urls", 100),
            # Timeouts
            fetch_timeout_seconds=content_gathering.get("fetch_timeout_seconds", 30),
            total_timeout_seconds=content_gathering.get("total_timeout_seconds", 300),
            # Concurrency
            max_concurrent_jira=concurrency.get("jira", 5),
            max_concurrent_github=concurrency.get("github", 5),
            max_concurrent_confluence=concurrency.get("confluence", 5),
            # Link discovery
            discover_prs_from_jira=link_discovery.get("discover_prs_from_jira", True),
            discover_urls_from_confluence=link_discovery.get(
                "discover_urls_from_confluence", True
            ),
            high_signal_types=tuple(
                link_discovery.get("high_signal_types", ["github_pr", "jira_url"])
            ),
            # Resilience
            retry_max_attempts=resilience.get("retry_max_attempts", 3),
            circuit_breaker_fail_max=resilience.get("circuit_breaker_fail_max", 5),
            circuit_breaker_reset_timeout=resilience.get("circuit_breaker_reset_timeout", 30),
        )

    def validate(self) -> list[str]:
        """
        Validate configuration values.

        Returns:
            List of validation error messages (empty if valid)
        """
        errors: list[str] = []

        if self.max_depth < 0:
            errors.append("max_depth must be >= 0")
        if self.max_depth > 5:
            errors.append("max_depth should not exceed 5 to prevent deep crawling")

        if self.max_urls_per_batch < 1:
            errors.append("max_urls_per_batch must be >= 1")

        if self.max_total_urls < 1:
            errors.append("max_total_urls must be >= 1")

        if self.fetch_timeout_seconds < 1:
            errors.append("fetch_timeout_seconds must be >= 1")

        if self.total_timeout_seconds < self.fetch_timeout_seconds:
            errors.append("total_timeout_seconds must be >= fetch_timeout_seconds")

        return errors


__all__ = ["ContentGatheringConfig"]
