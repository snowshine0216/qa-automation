"""
Customer Defect Configuration Model

Provides configuration management for the customer defect automation workflow.
Loads configuration from YAML file and provides validation.
"""

from dataclasses import dataclass, asdict
from typing import List, Dict, Any
from pathlib import Path
import yaml


@dataclass
class CustomerDefectConfig:
    """
    Configuration for customer defect processing.

    This configuration controls all aspects of the customer defect automation,
    including which projects to monitor, release versions to track, date thresholds,
    and caching behavior.

    Attributes:
        project_keys: List of Jira project keys to monitor (e.g., ["BI-Framework CTC"])
        unscheduled_releases: List of release names for unscheduled defects (e.g., ["Unscheduled", "EMPTY"])
        urgent_research_release: Release name for urgent research defects
        future_release_versions: List of future release versions to track
        urgent_research_no_update_days: Days without updates to flag stale defects
        rca_tracking_start_date: Fixed start date for RCA tracking (YYYY-MM-DD)
        rca_lookback_months: How many months back to check resolved defects
        timezone: Timezone for date calculations (default: UTC)
        affected_customers_field: Jira field name for affected customers
        latest_status_field: Jira field name for latest status
        release_field: Jira field name for release
        created_field_id: Custom field ID for sorting
        updated_field: Field name for last update timestamp
        batch_size: Number of issues to process in a batch
        max_concurrent: Maximum concurrent operations
        enable_cache: Enable/disable Redis caching
        search_cache_ttl: Cache TTL for search results (seconds)
        assignment_cache_ttl: Cache TTL for LLM assignments (seconds)
        owner_context_cache_ttl: Cache TTL for owner context (seconds)
    """

    # Project configuration
    project_keys: List[str]

    # Release configuration
    unscheduled_releases: List[str]
    urgent_research_release: str
    future_release_versions: List[str]

    # Date thresholds
    urgent_research_no_update_days: int
    rca_tracking_start_date: str
    rca_lookback_months: int
    timezone: str = "UTC"

    # Field configuration
    affected_customers_field: str = "affected customers[paragraph]"
    latest_status_field: str = "Latest Status[Paragraph]"
    release_field: str = "Release[Version Picker (single version)]"
    created_field_id: str = "cf[10422]"
    updated_field: str = "updated"

    # Processing rules
    batch_size: int = 1000000000
    max_concurrent: int = 10

    # Cache configuration
    enable_cache: bool = False
    search_cache_ttl: int = 3600  # 1 hour
    assignment_cache_ttl: int = 3600  # 1 hour
    owner_context_cache_ttl: int = 86400  # 24 hours

    @classmethod
    def from_yaml(cls, yaml_path: str) -> 'CustomerDefectConfig':
        """
        Load configuration from YAML file.

        Args:
            yaml_path: Path to YAML configuration file

        Returns:
            CustomerDefectConfig instance

        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config is invalid
        """
        config_path = Path(yaml_path)

        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {yaml_path}")

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)

            # Create instance from YAML data
            config = cls(**config_data)

            # Validate the configuration
            errors = config.validate()
            if errors:
                error_msg = "\n".join(errors)
                raise ValueError(f"Configuration validation failed:\n{error_msg}")

            return config

        except yaml.YAMLError as e:
            raise ValueError(f"Failed to parse YAML configuration: {e}")
        except TypeError as e:
            raise ValueError(f"Invalid configuration structure: {e}")

    @classmethod
    def from_default(cls) -> 'CustomerDefectConfig':
        """
        Load configuration from default location.

        Returns:
            CustomerDefectConfig instance from default config file
        """
        # Get the project root directory
        current_file = Path(__file__)
        project_root = current_file.parent.parent.parent.parent.parent
        default_config_path = project_root / "config" / "customer_defect_config.yaml"

        return cls.from_yaml(str(default_config_path))

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert configuration to dictionary.

        Returns:
            Dictionary representation of the configuration
        """
        return asdict(self)

    def validate(self) -> List[str]:
        """
        Validate configuration and return list of errors.

        Validates:
        - Timezone is valid
        - Date format is correct (YYYY-MM-DD)
        - Numeric values are in valid ranges
        - Required lists are not empty

        Returns:
            List of error messages (empty if valid)
        """
        errors = []

        # Validate timezone
        try:
            import pytz
            pytz.timezone(self.timezone)
        except pytz.exceptions.UnknownTimeZoneError:
            errors.append(f"Invalid timezone: {self.timezone}")
        except ImportError:
            errors.append("pytz library not installed. Required for timezone validation.")

        # Validate date format for RCA tracking start date
        try:
            from datetime import datetime
            datetime.strptime(self.rca_tracking_start_date, "%Y-%m-%d")
        except ValueError:
            errors.append(
                f"Invalid date format for rca_tracking_start_date: {self.rca_tracking_start_date}. "
                f"Expected YYYY-MM-DD"
            )

        # Validate numeric ranges
        if self.urgent_research_no_update_days < 1:
            errors.append("urgent_research_no_update_days must be at least 1")

        if self.rca_lookback_months < 1:
            errors.append("rca_lookback_months must be at least 1")

        if self.batch_size < 1:
            errors.append("batch_size must be at least 1")

        if self.max_concurrent < 1:
            errors.append("max_concurrent must be at least 1")

        # Validate cache TTL values
        if self.search_cache_ttl < 0:
            errors.append("search_cache_ttl must be non-negative")

        if self.assignment_cache_ttl < 0:
            errors.append("assignment_cache_ttl must be non-negative")

        if self.owner_context_cache_ttl < 0:
            errors.append("owner_context_cache_ttl must be non-negative")

        # Validate required lists are not empty
        if not self.project_keys:
            errors.append("project_keys cannot be empty")

        if not self.unscheduled_releases:
            errors.append("unscheduled_releases cannot be empty")

        if not self.urgent_research_release:
            errors.append("urgent_research_release cannot be empty")

        if not self.future_release_versions:
            errors.append("future_release_versions cannot be empty")

        # Validate field names are not empty
        if not self.affected_customers_field:
            errors.append("affected_customers_field cannot be empty")

        if not self.latest_status_field:
            errors.append("latest_status_field cannot be empty")

        if not self.release_field:
            errors.append("release_field cannot be empty")

        if not self.created_field_id:
            errors.append("created_field_id cannot be empty")

        if not self.updated_field:
            errors.append("updated_field cannot be empty")

        return errors

    def __str__(self) -> str:
        """String representation of the configuration."""
        return (
            f"CustomerDefectConfig(\n"
            f"  Projects: {len(self.project_keys)} projects\n"
            f"  Unscheduled Releases: {', '.join(self.unscheduled_releases)}\n"
            f"  Urgent Research: {self.urgent_research_release}\n"
            f"  Future Releases: {', '.join(self.future_release_versions)}\n"
            f"  RCA Tracking: {self.rca_tracking_start_date} ({self.rca_lookback_months} months)\n"
            f"  Timezone: {self.timezone}\n"
            f"  Cache Enabled: {self.enable_cache}\n"
            f")"
        )


# Example usage and testing
if __name__ == "__main__":
    # Test loading from default configuration
    try:
        config = CustomerDefectConfig.from_default()
        print("Configuration loaded successfully:")
        print(config)
        print("\nConfiguration dictionary:")
        print(config.to_dict())

    except Exception as e:
        print(f"Error loading configuration: {e}")
