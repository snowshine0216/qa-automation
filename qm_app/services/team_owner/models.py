# File: qm_app/services/team_owner/models.py
"""
Data models for the Team Owner Service.

Provides data transfer objects (DTOs) for team owner information
loaded from YAML configuration.
"""

import re
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum

# Module logger
logger = logging.getLogger(__name__)

# Regex pattern for validating org/repo format
# - org: alphanumeric, hyphens, underscores (1+ chars)
# - repo: alphanumeric, hyphens, underscores, dots (1+ chars)
REPO_FORMAT_PATTERN = re.compile(r'^[a-z0-9_-]+/[a-z0-9._-]+$')


def validate_repo_format(repo: str) -> bool:
    """
    Validate that a repository name follows the 'org/repo' format.

    Args:
        repo: Repository name to validate (should be lowercase)

    Returns:
        True if valid format, False otherwise

    Examples:
        >>> validate_repo_format('mstr-kiai/web-dossier')
        True
        >>> validate_repo_format('invalid-format')
        False
        >>> validate_repo_format('org/repo/extra')
        False
    """
    if not repo or not isinstance(repo, str):
        return False
    return bool(REPO_FORMAT_PATTERN.match(repo))


def normalize_and_validate_repos(repos: List[str]) -> Tuple[List[str], List[str]]:
    """
    Normalize repository names to lowercase and validate format.

    Args:
        repos: List of repository names from YAML

    Returns:
        Tuple of (valid_repos, invalid_repos)
        - valid_repos: Normalized lowercase repos that passed validation
        - invalid_repos: Original repos that failed validation

    Example:
        >>> normalize_and_validate_repos(['MSTR-KIAI/Web-Dossier', 'invalid'])
        (['mstr-kiai/web-dossier'], ['invalid'])
    """
    valid_repos = []
    invalid_repos = []

    for repo in repos:
        if not isinstance(repo, str):
            invalid_repos.append(str(repo))
            continue

        normalized = repo.lower().strip()
        if validate_repo_format(normalized):
            valid_repos.append(normalized)
        else:
            invalid_repos.append(repo)

    return valid_repos, invalid_repos


class OwnerStatus(Enum):
    """Team owner availability status."""
    ACTIVE = "active"
    OUT_OF_OFFICE = "out_of_office"

    @classmethod
    def from_string(cls, status_str: Optional[str]) -> 'OwnerStatus':
        """
        Convert string status to OwnerStatus enum.

        Args:
            status_str: Status string from YAML (e.g., "Out of Office")

        Returns:
            OwnerStatus enum value
        """
        if status_str is None:
            return cls.ACTIVE

        normalized = status_str.lower().strip().replace(" ", "_")
        if normalized == "out_of_office":
            return cls.OUT_OF_OFFICE

        return cls.ACTIVE


@dataclass
class TeamOwnerDTO:
    """
    Data Transfer Object for team owner information.

    Represents a team owner loaded from config/team_owner.yaml.

    Attributes:
        name: Team owner's display name
        email: Team owner's email address
        features: List of feature areas the owner is responsible for
        team_po: Optional team/PO information
        status: Owner availability status (default: ACTIVE)
        is_manager: Whether this owner is the fallback manager (default: False)
        github_user: Optional GitHub username for code contribution mapping
        github_repos: List of GitHub repositories in 'org/repo' format
    """
    name: str
    email: str
    features: List[str] = field(default_factory=list)
    team_po: Optional[str] = None
    status: OwnerStatus = OwnerStatus.ACTIVE
    is_manager: bool = False
    github_user: Optional[str] = None
    github_repos: List[str] = field(default_factory=list)

    @classmethod
    def from_yaml_dict(cls, data: Dict[str, Any]) -> 'TeamOwnerDTO':
        """
        Create TeamOwnerDTO from YAML dictionary.

        Args:
            data: Dictionary loaded from YAML containing owner data

        Returns:
            TeamOwnerDTO instance

        Example YAML structure:
            - name: "Lingping, Zhu"
              manager: true
              email: "lizhu@strategy.com"
              github_user: "lizhu_mstr"  # Optional GitHub username
              github_repo:  # Optional list of repos
                - "org/repo-1"
                - "org/repo-2"
              features:
                - iOS App
                - Other features
              status: "Out of Office"  # Optional
        """
        # Extract and normalize github_repos with validation
        raw_repos = data.get('github_repo', [])
        if raw_repos is None:
            raw_repos = []
        valid_repos, invalid_repos = normalize_and_validate_repos(raw_repos)

        # Log warning for invalid repos (but don't fail)
        if invalid_repos:
            logger.warning(
                f"Invalid repo format for owner '{data.get('name', 'unknown')}': "
                f"{invalid_repos}. Expected 'org/repo' format (lowercase)."
            )

        return cls(
            name=data.get('name', ''),
            email=data.get('email', ''),
            features=data.get('features', []),
            team_po=data.get('team_po'),
            status=OwnerStatus.from_string(data.get('status')),
            is_manager=data.get('manager', False),
            github_user=data.get('github_user'),
            github_repos=valid_repos,
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for serialization.

        Returns:
            Dictionary representation of the team owner
        """
        return {
            'name': self.name,
            'email': self.email,
            'features': self.features,
            'team_po': self.team_po,
            'status': self.status.value,
            'is_manager': self.is_manager,
            'github_user': self.github_user,
            'github_repos': self.github_repos,
        }

    def is_available(self) -> bool:
        """
        Check if owner is available for assignment.

        An owner is available if their status is ACTIVE
        (i.e., not Out of Office).

        Returns:
            True if owner is available, False otherwise
        """
        return self.status == OwnerStatus.ACTIVE

    def __str__(self) -> str:
        """String representation of the team owner."""
        status_str = " [OOO]" if not self.is_available() else ""
        manager_str = " [MANAGER]" if self.is_manager else ""
        return f"{self.name} ({self.email}){status_str}{manager_str}"

    def __repr__(self) -> str:
        """Detailed string representation."""
        return (
            f"TeamOwnerDTO(name='{self.name}', email='{self.email}', "
            f"status={self.status.value}, is_manager={self.is_manager})"
        )
