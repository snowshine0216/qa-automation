"""
Jira Activity Summary Configuration Models

Immutable dataclasses for loading Jira Activity Summary configuration from YAML.
These models provide type-safe access to configuration values with sensible defaults.

Configuration is loaded from: config/jira_service.yaml

Usage:
    from qm_app.services.configuration_service import ConfigurationService
    from qm_app.services.jira_service.models.jira_activity_config_models import (
        JiraActivityLLMConfig,
        JiraActivityJQLConfig,
        JiraActivityFetchingConfig,
        JiraActivityBatchingConfig,
    )

    config_service = ConfigurationService()
    llm_config = JiraActivityLLMConfig.from_config(config_service)
    jql_config = JiraActivityJQLConfig.from_config(config_service)
"""

from dataclasses import dataclass
from typing import Tuple, Optional

from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Configuration Model Constants
# =============================================================================

CONFIG_NAME = "jira_service"
CONFIG_ROOT = "jira_activity_summary"


# =============================================================================
# LLM Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityLLMConfig:
    """
    LLM configuration loaded from jira_service.yaml.

    Attributes:
        model: LLM model name (e.g., 'gpt-4o')
        max_input_tokens: Maximum input token limit for model
        safety_margin: Percentage of limit to use (e.g., 0.9 = 90%)
        prompt_overhead_tokens: Tokens reserved for prompt template
        effective_content_limit: Calculated max content tokens
        cache_prefix: Cache key prefix for LLM responses
        cache_ttl_seconds: Cache TTL in seconds
        max_concurrent_calls: Max concurrent LLM calls for parallel processing
    """
    model: str
    max_input_tokens: int
    safety_margin: float
    prompt_overhead_tokens: int
    effective_content_limit: int
    cache_prefix: str
    cache_ttl_seconds: int
    max_concurrent_calls: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityLLMConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityLLMConfig with values from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        llm_config = config.get(CONFIG_ROOT, {}).get("llm", {}) if config else {}

        return cls(
            model=llm_config.get("model", "gpt-4o"),
            max_input_tokens=llm_config.get("max_input_tokens", 8000),
            safety_margin=llm_config.get("safety_margin", 0.9),
            prompt_overhead_tokens=llm_config.get("prompt_overhead_tokens", 500),
            effective_content_limit=llm_config.get("effective_content_limit", 6700),
            cache_prefix=llm_config.get("cache_prefix", "jira_activity_summary"),
            cache_ttl_seconds=llm_config.get("cache_ttl_seconds", 3600),
            max_concurrent_calls=llm_config.get("max_concurrent_calls", 5),
        )

    def calculate_effective_limit(self) -> int:
        """
        Calculate effective content limit based on other parameters.

        Returns:
            Calculated effective content limit
        """
        return int(self.max_input_tokens * self.safety_margin - self.prompt_overhead_tokens)


# =============================================================================
# JQL Templates Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityJQLConfig:
    """
    JQL query templates configuration loaded from jira_service.yaml.

    JQL templates use placeholders: {user_email}, {start_date}, {end_date}

    Attributes:
        non_customer_template: JQL template for non-customer issues (internal defects)
        customer_template: JQL template for customer issues
    """
    non_customer_template: str
    customer_template: str

    # Default JQL templates
    DEFAULT_NON_CUSTOMER_JQL = '''(
  (assignee = "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}")
  OR
  (reporter = "{user_email}" AND createdDate >= "{start_date}" AND createdDate <= "{end_date}")
)
AND type = Defect
AND "Affected Customers[Paragraph]" IS EMPTY'''

    DEFAULT_CUSTOMER_JQL = '''(
  assignee = "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}"
  OR
  text ~ "commentedBy" AND text ~ "{user_email}" AND updated >= "{start_date}" AND updated <= "{end_date}"
)
AND issuetype = Defect
AND "Affected Customers[Paragraph]" IS NOT EMPTY'''

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityJQLConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityJQLConfig with JQL templates from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        jql_config = config.get(CONFIG_ROOT, {}).get("jql_templates", {}) if config else {}

        return cls(
            non_customer_template=jql_config.get("non_customer", cls.DEFAULT_NON_CUSTOMER_JQL),
            customer_template=jql_config.get("customer", cls.DEFAULT_CUSTOMER_JQL),
        )

    def build_non_customer_jql(
        self,
        user_email: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Build non-customer JQL query with substituted values.

        Args:
            user_email: User's email address
            start_date: Start date in JQL format (YYYY-MM-DD)
            end_date: End date in JQL format (YYYY-MM-DD)

        Returns:
            Complete JQL query string
        """
        return self.non_customer_template.format(
            user_email=user_email,
            start_date=start_date,
            end_date=end_date
        )

    def build_customer_jql(
        self,
        user_email: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Build customer JQL query with substituted values.

        Args:
            user_email: User's email address
            start_date: Start date in JQL format (YYYY-MM-DD)
            end_date: End date in JQL format (YYYY-MM-DD)

        Returns:
            Complete JQL query string
        """
        return self.customer_template.format(
            user_email=user_email,
            start_date=start_date,
            end_date=end_date
        )


# =============================================================================
# Status Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityStatusConfig:
    """
    Issue status configuration loaded from jira_service.yaml.

    Attributes:
        closed_statuses: Tuple of status names considered as "closed"
        latest_status_field_id: Custom field ID for latest status (if available)
    """
    closed_statuses: Tuple[str, ...]
    latest_status_field_id: Optional[str]

    # Default closed statuses
    DEFAULT_CLOSED_STATUSES = ("Resolved", "Closed", "Done", "Verified", "Released")

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityStatusConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityStatusConfig with status configuration from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        status_config = config.get(CONFIG_ROOT, {}).get("status", {}) if config else {}

        closed_statuses = status_config.get("closed_statuses", list(cls.DEFAULT_CLOSED_STATUSES))

        return cls(
            closed_statuses=tuple(closed_statuses),
            latest_status_field_id=status_config.get("latest_status_field_id"),
        )

    def is_closed(self, status: str) -> bool:
        """
        Check if a status is considered closed.

        Args:
            status: Issue status string

        Returns:
            True if status is in closed_statuses
        """
        return status in self.closed_statuses


# =============================================================================
# Fetching Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityFetchingConfig:
    """
    Fetching configuration loaded from jira_service.yaml.

    Attributes:
        max_comments_per_issue: Maximum comments to fetch per issue
        max_description_length: Maximum description length for LLM context
        max_concurrent_requests: Maximum concurrent API requests
        activity_cache_ttl_seconds: Cache TTL for fetched activity data
    """
    max_comments_per_issue: int
    max_description_length: int
    max_comments_length: int
    max_concurrent_requests: int
    activity_cache_ttl_seconds: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityFetchingConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityFetchingConfig with fetching settings from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        fetch_config = config.get(CONFIG_ROOT, {}).get("fetching", {}) if config else {}

        return cls(
            max_comments_per_issue=fetch_config.get("max_comments_per_issue", 5),
            max_description_length=fetch_config.get("max_description_length", 2000),
            max_comments_length=fetch_config.get("max_comments_length", 1000),
            max_concurrent_requests=fetch_config.get("max_concurrent_requests", 5),
            activity_cache_ttl_seconds=fetch_config.get("activity_cache_ttl_seconds", 3600),
        )


# =============================================================================
# Batching Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityBatchingConfig:
    """
    Batching configuration loaded from jira_service.yaml.

    Attributes:
        max_issues_per_batch: Maximum issues per LLM call
        max_batches_warning: Log warning if batches exceed this count
        max_partial_summaries: Maximum partial summaries before truncation
    """
    max_issues_per_batch: int
    max_batches_warning: int
    max_partial_summaries: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityBatchingConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityBatchingConfig with batching settings from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        batching = config.get(CONFIG_ROOT, {}).get("batching", {}) if config else {}
        synthesis = batching.get("synthesis", {})

        return cls(
            max_issues_per_batch=batching.get("max_issues_per_batch", 30),
            max_batches_warning=batching.get("max_batches_warning", 10),
            max_partial_summaries=synthesis.get("max_partial_summaries", 20),
        )


# =============================================================================
# Time Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityTimeConfig:
    """
    Time/timezone configuration loaded from jira_service.yaml.

    Attributes:
        default_timezone: Default timezone for time range calculations
    """
    default_timezone: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityTimeConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityTimeConfig with time settings from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        defaults = config.get(CONFIG_ROOT, {}).get("defaults", {}) if config else {}

        return cls(
            default_timezone=defaults.get("timezone", "UTC"),
        )


# =============================================================================
# Prompt Template Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivityPromptConfig:
    """
    Prompt template configuration loaded from jira_service.yaml.

    Attributes:
        primary: Primary prompt template filename
        batch: Batch processing prompt template filename
        synthesis: Synthesis prompt template filename
    """
    primary: str
    batch: str
    synthesis: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivityPromptConfig':
        """
        Load from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivityPromptConfig with template names from YAML or defaults
        """
        config = config_service.get_config(CONFIG_NAME)
        templates = config.get(CONFIG_ROOT, {}).get("templates", {}) if config else {}

        # Handle case where templates is a string (legacy format)
        if isinstance(templates, str):
            return cls(
                primary=templates,
                batch="jira_activity_summary_batch.yaml",
                synthesis="jira_activity_summary_synthesis.yaml",
            )

        return cls(
            primary=templates.get("primary", "jira_activity_summary.yaml"),
            batch=templates.get("batch", "jira_activity_summary_batch.yaml"),
            synthesis=templates.get("synthesis", "jira_activity_summary_synthesis.yaml"),
        )


# =============================================================================
# Composite Configuration Model
# =============================================================================


@dataclass(frozen=True)
class JiraActivitySummaryConfig:
    """
    Composite configuration model containing all Jira Activity Summary settings.

    This is the primary configuration class to use in the service.
    It aggregates all individual configuration models for convenience.

    Usage:
        config_service = ConfigurationService()
        config = JiraActivitySummaryConfig.from_config(config_service)

        # Access individual configs
        jql = config.jql.build_non_customer_jql(email, start, end)
        is_closed = config.status.is_closed("Resolved")
        model = config.llm.model

    Attributes:
        llm: LLM configuration
        jql: JQL templates configuration
        status: Status configuration
        fetching: Fetching configuration
        batching: Batching configuration
        time: Time/timezone configuration
        prompts: Prompt template configuration
    """
    llm: JiraActivityLLMConfig
    jql: JiraActivityJQLConfig
    status: JiraActivityStatusConfig
    fetching: JiraActivityFetchingConfig
    batching: JiraActivityBatchingConfig
    time: JiraActivityTimeConfig
    prompts: JiraActivityPromptConfig

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'JiraActivitySummaryConfig':
        """
        Load all configuration from config/jira_service.yaml.

        Args:
            config_service: ConfigurationService instance

        Returns:
            JiraActivitySummaryConfig with all settings from YAML
        """
        return cls(
            llm=JiraActivityLLMConfig.from_config(config_service),
            jql=JiraActivityJQLConfig.from_config(config_service),
            status=JiraActivityStatusConfig.from_config(config_service),
            fetching=JiraActivityFetchingConfig.from_config(config_service),
            batching=JiraActivityBatchingConfig.from_config(config_service),
            time=JiraActivityTimeConfig.from_config(config_service),
            prompts=JiraActivityPromptConfig.from_config(config_service),
        )

    @classmethod
    def with_defaults(cls) -> 'JiraActivitySummaryConfig':
        """
        Create configuration with all default values (no YAML loading).

        Useful for testing or when YAML file is not available.

        Returns:
            JiraActivitySummaryConfig with default values
        """
        return cls(
            llm=JiraActivityLLMConfig(
                model="gpt-4o",
                max_input_tokens=8000,
                safety_margin=0.9,
                prompt_overhead_tokens=500,
                effective_content_limit=6700,
                cache_prefix="jira_activity_summary",
                cache_ttl_seconds=3600,
                max_concurrent_calls=5,
            ),
            jql=JiraActivityJQLConfig(
                non_customer_template=JiraActivityJQLConfig.DEFAULT_NON_CUSTOMER_JQL,
                customer_template=JiraActivityJQLConfig.DEFAULT_CUSTOMER_JQL,
            ),
            status=JiraActivityStatusConfig(
                closed_statuses=JiraActivityStatusConfig.DEFAULT_CLOSED_STATUSES,
                latest_status_field_id="customfield_10050",
            ),
            fetching=JiraActivityFetchingConfig(
                max_comments_per_issue=5,
                max_description_length=2000,
                max_comments_length=1000,
                max_concurrent_requests=5,
                activity_cache_ttl_seconds=3600,
            ),
            batching=JiraActivityBatchingConfig(
                max_issues_per_batch=30,
                max_batches_warning=10,
                max_partial_summaries=20,
            ),
            time=JiraActivityTimeConfig(
                default_timezone="UTC",
            ),
            prompts=JiraActivityPromptConfig(
                primary="jira_activity_summary.yaml",
                batch="jira_activity_summary_batch.yaml",
                synthesis="jira_activity_summary_synthesis.yaml",
            ),
        )
