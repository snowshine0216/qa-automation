# File: qm_app/services/team_owner/team_owner_service.py
"""
Team Owner Service

Centralized service for team owner operations.
Data source: YAML configuration (config/team_owner.yaml)
Uses ConfigurationService for loading and caching.

This service provides:
- Loading team owners from YAML configuration
- Filtering available/OOO owners
- Formatting owners for prompt template injection
- Search and lookup operations
- Cache management

Usage:
    from qm_app.services.team_owner import TeamOwnerService
    
    service = TeamOwnerService()
    
    # Get all owners
    owners = service.get_all_owners()
    
    # Get only available owners (excludes OOO)
    available = service.get_available_owners()
    
    # Get formatted string for LLM prompt
    prompt_context = service.format_owners_for_prompt()
"""

import sys
from pathlib import Path
from typing import List, Optional

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

from qm_app.services.configuration_service import ConfigurationService, get_config_service
from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus, validate_repo_format
from qm_app.utils.logger import app_logger as logger


class TeamOwnerService:
    """
    Centralized service for team owner operations.

    Data source: YAML configuration (config/team_owner.yaml)
    Uses ConfigurationService for loading and caching.
    """

    # Configuration key for team_owner.yaml
    CONFIG_NAME = "team_owner"

    def __init__(self):
        """Initialize with ConfigurationService."""
        self.config_service: ConfigurationService = get_config_service()
        self.logger = logger
        self._owners_cache: Optional[List[TeamOwnerDTO]] = None

    # =========================================================================
    # YAML-based Operations
    # =========================================================================

    def get_all_owners(self, use_cache: bool = False) -> List[TeamOwnerDTO]:
        """
        Load all team owners from config/team_owner.yaml.
        Uses ConfigurationService for YAML loading with caching.

        Args:
            use_cache: Whether to use cached owners (default: True)

        Returns:
            List of all TeamOwnerDTO objects
        """
        # Check internal cache first
        if use_cache and self._owners_cache is not None:
            self.logger.debug("Using internal owners cache")
            return self._owners_cache

        # Load from YAML via ConfigurationService
        yaml_data = self.config_service.get_config(self.CONFIG_NAME, use_cache=use_cache)

        if yaml_data is None:
            self.logger.warning(f"Failed to load {self.CONFIG_NAME}.yaml")
            return []

        # Parse YAML data into DTOs
        # The YAML file is a list of owner dictionaries directly
        owners = []
        if isinstance(yaml_data, list):
            for owner_data in yaml_data:
                try:
                    owner = TeamOwnerDTO.from_yaml_dict(owner_data)
                    owners.append(owner)
                except Exception as e:
                    self.logger.error(f"Error parsing owner data: {owner_data}, error: {e}")
        else:
            self.logger.warning(f"Unexpected YAML structure for {self.CONFIG_NAME}.yaml")

        # Cache the parsed owners
        self._owners_cache = owners
        self.logger.info(f"Loaded {len(owners)} team owners from YAML")

        return owners

    def get_available_owners(self) -> List[TeamOwnerDTO]:
        """
        Get team owners excluding those with 'Out of Office' status.

        Returns:
            List of TeamOwnerDTO objects with ACTIVE status
        """
        all_owners = self.get_all_owners()
        available = [owner for owner in all_owners if owner.is_available()]

        self.logger.debug(
            f"Available owners: {len(available)}/{len(all_owners)} "
            f"(excluded {len(all_owners) - len(available)} OOO owners)"
        )

        return available

    def get_out_of_office_owners(self) -> List[TeamOwnerDTO]:
        """
        Get team owners who are currently out of office.

        Returns:
            List of TeamOwnerDTO objects with OUT_OF_OFFICE status
        """
        all_owners = self.get_all_owners()
        ooo_owners = [owner for owner in all_owners if not owner.is_available()]

        self.logger.debug(f"Out of office owners: {len(ooo_owners)}")

        return ooo_owners

    def get_owner_by_name(self, name: str) -> Optional[TeamOwnerDTO]:
        """
        Get a specific team owner by name.

        Args:
            name: Team owner's name to search for (case-insensitive)

        Returns:
            TeamOwnerDTO if found, None otherwise
        """
        all_owners = self.get_all_owners()
        name_lower = name.lower().strip()

        for owner in all_owners:
            if owner.name.lower().strip() == name_lower:
                return owner

        self.logger.debug(f"Owner not found by name: {name}")
        return None

    def get_owner_by_email(self, email: str) -> Optional[TeamOwnerDTO]:
        """
        Get a specific team owner by email.

        Args:
            email: Team owner's email to search for (case-insensitive)

        Returns:
            TeamOwnerDTO if found, None otherwise
        """
        all_owners = self.get_all_owners()
        email_lower = email.lower().strip()

        for owner in all_owners:
            if owner.email.lower().strip() == email_lower:
                return owner

        self.logger.debug(f"Owner not found by email: {email}")
        return None

    def get_owner_by_github_user(self, github_user: str) -> Optional[TeamOwnerDTO]:
        """
        Get a specific team owner by GitHub username.

        Args:
            github_user: GitHub username to search for (case-insensitive)

        Returns:
            TeamOwnerDTO if found, None otherwise
        """
        all_owners = self.get_all_owners()
        github_user_lower = github_user.lower().strip()

        for owner in all_owners:
            if owner.github_user and owner.github_user.lower().strip() == github_user_lower:
                return owner

        self.logger.debug(f"Owner not found by GitHub user: {github_user}")
        return None

    def get_manager(self) -> Optional[TeamOwnerDTO]:
        """
        Get the team manager (owner with manager: true).
        Used as fallback when primary owner is Out of Office.

        Returns:
            TeamOwnerDTO with is_manager=True, or None if not found
        """
        all_owners = self.get_all_owners()

        for owner in all_owners:
            if owner.is_manager:
                self.logger.debug(f"Found manager: {owner.name}")
                return owner

        self.logger.warning("No manager found in team_owner.yaml")
        return None

    def format_owners_for_prompt(self, include_ooo_section: bool = True) -> str:
        """
        Format team owners for prompt template injection.

        This method generates a formatted string suitable for inclusion
        in LLM prompts, clearly separating available and OOO owners.

        Args:
            include_ooo_section: Whether to include OOO owners section (default: True)

        Returns:
            Formatted string for prompt template
        """
        available_owners = self.get_available_owners()
        ooo_owners = self.get_out_of_office_owners()
        manager = self.get_manager()

        lines = []

        # Available owners section
        lines.append("=== AVAILABLE TEAM OWNERS (ACTIVE) ===")
        for owner in available_owners:
            features_str = ", ".join(owner.features) if owner.features else "General"
            manager_marker = " [MANAGER]" if owner.is_manager else ""
            lines.append(f"- {owner.name} ({owner.email}): Features: {features_str}{manager_marker}")

        # Manager fallback section
        if manager:
            lines.append("")
            lines.append("=== TEAM MANAGER (FALLBACK FOR OOO) ===")
            lines.append(f"- {manager.name} ({manager.email}): This is the designated manager for fallback assignments")

        # Out of Office section
        if include_ooo_section and ooo_owners:
            lines.append("")
            lines.append("=== OUT OF OFFICE OWNERS (DO NOT ASSIGN) ===")
            for owner in ooo_owners:
                lines.append(f"- {owner.name} - Status: Out of Office (DO NOT ASSIGN TO THIS OWNER)")

            lines.append("")
            lines.append("IMPORTANT: Do NOT assign defects to any team owner listed in the \"OUT OF OFFICE\" section above.")
            lines.append("If the best-matching owner is Out of Office, assign to the MANAGER instead.")

        return "\n".join(lines)

    def search_owners(self, query: str) -> List[TeamOwnerDTO]:
        """
        Search team owners by name or email.

        Args:
            query: Search string to match against name or email (case-insensitive)

        Returns:
            List of matching TeamOwnerDTO objects
        """
        all_owners = self.get_all_owners()
        query_lower = query.lower().strip()

        if not query_lower:
            return all_owners

        matches = []
        for owner in all_owners:
            if query_lower in owner.name.lower() or query_lower in owner.email.lower():
                matches.append(owner)

        self.logger.debug(f"Search for '{query}' found {len(matches)} matches")

        return matches

    # =========================================================================
    # GitHub Repository Operations
    # =========================================================================

    def get_owners_by_repo(self, repo_name: str) -> List[TeamOwnerDTO]:
        """
        Get all team owners responsible for a specific repository.

        Returns ALL owners that have this repo in their github_repos list.
        When a repository is shared between multiple owners, all matching
        owners are returned.

        Args:
            repo_name: Repository name in 'org/repo' format (case-insensitive)

        Returns:
            List of TeamOwnerDTO objects that have this repo in their github_repos.
            Returns empty list if no owners found or invalid repo format.

        Example:
            >>> service.get_owners_by_repo('mstr-kiai/web-dossier')
            [<TeamOwnerDTO: Yaoli, Li>, <TeamOwnerDTO: Xue, Yin>, ...]  # All owners with this repo
        """
        if not repo_name:
            self.logger.debug("Empty repo_name provided to get_owners_by_repo")
            return []

        # Normalize repo_name to lowercase for case-insensitive comparison
        normalized_repo = repo_name.lower().strip()

        # Validate repo_name format after normalization
        if not validate_repo_format(normalized_repo):
            self.logger.debug(f"Invalid repo format: {repo_name}")
            return []

        # Load all owners and filter by repo
        all_owners = self.get_all_owners()
        matching_owners = [
            owner for owner in all_owners
            if normalized_repo in owner.github_repos
        ]

        self.logger.debug(
            f"Found {len(matching_owners)} owner(s) for repo '{repo_name}'"
        )

        return matching_owners

    def get_repos_for_owner(self, owner_identifier: str) -> List[str]:
        """
        Get all repositories assigned to a specific owner.

        Args:
            owner_identifier: Owner's name, email, or github_user

        Returns:
            List of repository names in 'org/repo' format, or empty list if not found
        """
        if not owner_identifier:
            return []

        identifier = owner_identifier.strip()

        # Try to find owner by name first
        owner = self.get_owner_by_name(identifier)
        if owner:
            self.logger.debug(f"Found owner by name '{identifier}', repos: {len(owner.github_repos)}")
            return owner.github_repos

        # Try by email
        owner = self.get_owner_by_email(identifier)
        if owner:
            self.logger.debug(f"Found owner by email '{identifier}', repos: {len(owner.github_repos)}")
            return owner.github_repos

        # Try by github_user
        owner = self.get_owner_by_github_user(identifier)
        if owner:
            self.logger.debug(f"Found owner by github_user '{identifier}', repos: {len(owner.github_repos)}")
            return owner.github_repos

        self.logger.debug(f"Owner not found for identifier: {identifier}")
        return []

    def get_all_repos(self, deduplicate: bool = True) -> List[str]:
        """
        Get all repositories across all team owners.

        Args:
            deduplicate: If True, return unique repos (default). If False, include duplicates.

        Returns:
            List of repository names in 'org/repo' format, sorted alphabetically.
        """
        all_owners = self.get_all_owners()
        all_repos = []

        for owner in all_owners:
            all_repos.extend(owner.github_repos)

        if deduplicate:
            # Return unique repos, sorted
            unique_repos = sorted(set(all_repos))
            self.logger.debug(f"All unique repos: {len(unique_repos)} (from {len(all_repos)} total)")
            return unique_repos
        else:
            # Return all repos including duplicates, sorted
            self.logger.debug(f"All repos (with duplicates): {len(all_repos)}")
            return sorted(all_repos)

    # =========================================================================
    # Cache Management
    # =========================================================================

    def reload_config(self) -> None:
        """
        Reload team_owner.yaml configuration.

        This will:
        1. Clear the internal owners cache
        2. Reload from ConfigurationService (bypassing its cache)
        3. Invalidate related caches in DefectOwnerAssignmentService
        """
        self.logger.info("Reloading team_owner configuration")

        # Clear internal cache
        self._owners_cache = None

        # Reload via ConfigurationService
        self.config_service.reload_config(self.CONFIG_NAME)

        # Re-load owners to populate cache
        owners = self.get_all_owners(use_cache=False)
        self.logger.info(f"Reloaded {len(owners)} team owners")

        # Invalidate related caches
        self.invalidate_cache()

    def invalidate_cache(self) -> None:
        """
        Invalidate all owner-related caches.

        This includes:
        1. Internal owners cache
        2. Owner context cache in DefectOwnerAssignmentService
        """
        # Clear internal cache
        self._owners_cache = None
        self.logger.info("Invalidated internal owners cache")

        # Also invalidate DefectOwnerAssignmentService cache
        try:
            from qm_app.services.jira_service.customer_defect_service.defect_owner_assignment_service import DefectOwnerAssignmentService
            assignment_service = DefectOwnerAssignmentService()
            assignment_service.invalidate_owner_context_cache()
            self.logger.info("Invalidated owner context cache in DefectOwnerAssignmentService")
        except Exception as e:
            self.logger.warning(f"Could not invalidate DefectOwnerAssignmentService cache: {e}")


# Singleton instance
_team_owner_service: Optional[TeamOwnerService] = None


def get_team_owner_service() -> TeamOwnerService:
    """
    Get the global TeamOwnerService instance.

    Returns:
        TeamOwnerService singleton instance
    """
    global _team_owner_service
    if _team_owner_service is None:
        _team_owner_service = TeamOwnerService()
    return _team_owner_service


# Example usage and testing
if __name__ == "__main__":
    import os
    import django

    # Django setup
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

    print("=" * 70)
    print("Team Owner Service Test")
    print("=" * 70)

    service = TeamOwnerService()

    # Test get_all_owners
    print("\n1. All Team Owners:")
    all_owners = service.get_all_owners()
    for owner in all_owners:
        print(f"   {owner}")

    # Test get_available_owners
    print("\n2. Available Team Owners (Active):")
    available = service.get_available_owners()
    for owner in available:
        print(f"   {owner}")

    # Test get_out_of_office_owners
    print("\n3. Out of Office Team Owners:")
    ooo_owners = service.get_out_of_office_owners()
    for owner in ooo_owners:
        print(f"   {owner}")

    # Test get_manager
    print("\n4. Team Manager:")
    manager = service.get_manager()
    if manager:
        print(f"   {manager}")
    else:
        print("   No manager found")

    # Test format_owners_for_prompt
    print("\n5. Formatted for Prompt:")
    print("-" * 50)
    print(service.format_owners_for_prompt())
    print("-" * 50)

    # Test search_owners
    print("\n6. Search for 'zhu':")
    results = service.search_owners("zhu")
    for owner in results:
        print(f"   {owner}")

    print("\n" + "=" * 70)
