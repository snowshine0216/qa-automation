# File: qm_app/services/team_owner/tests/test_team_owner_service.py
"""
Unit tests for TeamOwnerService.

Tests cover:
- Loading owners from YAML
- Filtering available/OOO owners
- Manager lookup
- Search functionality
- Prompt formatting
- Cache management
"""

import pytest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))


class TestOwnerStatus:
    """Tests for OwnerStatus enum."""

    def test_from_string_none_returns_active(self):
        """Test that None returns ACTIVE status."""
        from qm_app.services.team_owner.models import OwnerStatus

        result = OwnerStatus.from_string(None)
        assert result == OwnerStatus.ACTIVE

    def test_from_string_out_of_office(self):
        """Test parsing 'Out of Office' string."""
        from qm_app.services.team_owner.models import OwnerStatus

        result = OwnerStatus.from_string("Out of Office")
        assert result == OwnerStatus.OUT_OF_OFFICE

    def test_from_string_case_insensitive(self):
        """Test case insensitive parsing."""
        from qm_app.services.team_owner.models import OwnerStatus

        result = OwnerStatus.from_string("OUT OF OFFICE")
        assert result == OwnerStatus.OUT_OF_OFFICE

        result = OwnerStatus.from_string("out of office")
        assert result == OwnerStatus.OUT_OF_OFFICE

    def test_from_string_unknown_returns_active(self):
        """Test that unknown status returns ACTIVE."""
        from qm_app.services.team_owner.models import OwnerStatus

        result = OwnerStatus.from_string("unknown")
        assert result == OwnerStatus.ACTIVE


class TestTeamOwnerDTO:
    """Tests for TeamOwnerDTO dataclass."""

    def test_from_yaml_dict_basic(self):
        """Test creating DTO from basic YAML data."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        yaml_data = {
            'name': 'John Doe',
            'email': 'john@example.com',
            'features': ['Feature A', 'Feature B']
        }

        dto = TeamOwnerDTO.from_yaml_dict(yaml_data)

        assert dto.name == 'John Doe'
        assert dto.email == 'john@example.com'
        assert dto.features == ['Feature A', 'Feature B']
        assert dto.status == OwnerStatus.ACTIVE
        assert dto.is_manager is False
        assert dto.github_user is None

    def test_from_yaml_dict_with_github_user(self):
        """Test creating DTO with github_user field."""
        from qm_app.services.team_owner.models import TeamOwnerDTO

        yaml_data = {
            'name': 'John Doe',
            'email': 'john@example.com',
            'github_user': 'johndoe_mstr',
            'features': ['Feature A']
        }

        dto = TeamOwnerDTO.from_yaml_dict(yaml_data)

        assert dto.github_user == 'johndoe_mstr'

    def test_from_yaml_dict_with_manager_flag(self):
        """Test creating DTO with manager flag."""
        from qm_app.services.team_owner.models import TeamOwnerDTO

        yaml_data = {
            'name': 'Manager',
            'email': 'manager@example.com',
            'manager': True,
            'features': []
        }

        dto = TeamOwnerDTO.from_yaml_dict(yaml_data)

        assert dto.is_manager is True

    def test_from_yaml_dict_with_ooo_status(self):
        """Test creating DTO with Out of Office status."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        yaml_data = {
            'name': 'OOO Owner',
            'email': 'ooo@example.com',
            'features': [],
            'status': 'Out of Office'
        }

        dto = TeamOwnerDTO.from_yaml_dict(yaml_data)

        assert dto.status == OwnerStatus.OUT_OF_OFFICE
        assert dto.is_available() is False

    def test_to_dict(self):
        """Test serialization to dictionary."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        dto = TeamOwnerDTO(
            name='John Doe',
            email='john@example.com',
            features=['Feature A'],
            status=OwnerStatus.ACTIVE,
            is_manager=True
        )

        result = dto.to_dict()

        assert result['name'] == 'John Doe'
        assert result['email'] == 'john@example.com'
        assert result['features'] == ['Feature A']
        assert result['status'] == 'active'
        assert result['is_manager'] is True
        assert result['github_user'] is None

    def test_to_dict_includes_github_user(self):
        """Test serialization includes github_user field."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        dto = TeamOwnerDTO(
            name='John Doe',
            email='john@example.com',
            features=['Feature A'],
            status=OwnerStatus.ACTIVE,
            is_manager=False,
            github_user='johndoe_mstr'
        )

        result = dto.to_dict()

        assert result['github_user'] == 'johndoe_mstr'

    def test_is_available_active(self):
        """Test is_available returns True for ACTIVE status."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        dto = TeamOwnerDTO(
            name='Active Owner',
            email='active@example.com',
            status=OwnerStatus.ACTIVE
        )

        assert dto.is_available() is True

    def test_is_available_ooo(self):
        """Test is_available returns False for OOO status."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        dto = TeamOwnerDTO(
            name='OOO Owner',
            email='ooo@example.com',
            status=OwnerStatus.OUT_OF_OFFICE
        )

        assert dto.is_available() is False


class TestTeamOwnerService:
    """Tests for TeamOwnerService."""

    @pytest.fixture
    def mock_yaml_data(self):
        """Sample YAML data for testing."""
        return [
            {
                'name': 'Yaoli, Li',
                'email': 'yaolli@strategy.com',
                'github_user': 'yaolli_mstr',
                'features': ['Transaction', 'Backend features']
            },
            {
                'name': 'Lingping, Zhu',
                'manager': True,
                'email': 'lizhu@strategy.com',
                'github_user': 'lizhu_mstr',
                'features': ['iOS App', 'Other features']
            },
            {
                'name': 'Shuang, Wang',
                'email': 'shuanwang@strategy.com',
                'github_user': 'shuanwang_mstr',
                'features': ['Library Home Page', 'BIWeb'],
                'status': 'Out of Office'
            }
        ]

    @pytest.fixture
    def mock_service(self, mock_yaml_data):
        """Create a service with mocked ConfigurationService."""
        with patch('qm_app.services.team_owner.team_owner_service.get_config_service') as mock_get_config:
            mock_config_service = MagicMock()
            mock_config_service.get_config.return_value = mock_yaml_data
            mock_get_config.return_value = mock_config_service

            from qm_app.services.team_owner.team_owner_service import TeamOwnerService
            service = TeamOwnerService()
            service.config_service = mock_config_service

            return service

    def test_get_all_owners(self, mock_service, mock_yaml_data):
        """Test loading all team owners from YAML."""
        owners = mock_service.get_all_owners()

        assert len(owners) == 3
        assert owners[0].name == 'Yaoli, Li'
        assert owners[1].name == 'Lingping, Zhu'
        assert owners[2].name == 'Shuang, Wang'

    def test_get_available_owners_excludes_ooo(self, mock_service):
        """Test that OOO owners are excluded from available list."""
        available = mock_service.get_available_owners()

        # Should exclude Shuang, Wang who is OOO
        assert len(available) == 2
        names = [o.name for o in available]
        assert 'Shuang, Wang' not in names
        assert 'Yaoli, Li' in names
        assert 'Lingping, Zhu' in names

    def test_get_out_of_office_owners(self, mock_service):
        """Test retrieving only OOO owners."""
        ooo_owners = mock_service.get_out_of_office_owners()

        assert len(ooo_owners) == 1
        assert ooo_owners[0].name == 'Shuang, Wang'

    def test_get_owner_by_name(self, mock_service):
        """Test retrieving owner by name."""
        owner = mock_service.get_owner_by_name('Yaoli, Li')

        assert owner is not None
        assert owner.email == 'yaolli@strategy.com'

    def test_get_owner_by_name_case_insensitive(self, mock_service):
        """Test case insensitive name lookup."""
        owner = mock_service.get_owner_by_name('yaoli, li')

        assert owner is not None
        assert owner.name == 'Yaoli, Li'

    def test_get_owner_by_name_not_found(self, mock_service):
        """Test returns None when owner not found."""
        owner = mock_service.get_owner_by_name('Unknown Person')

        assert owner is None

    def test_get_owner_by_email(self, mock_service):
        """Test retrieving owner by email."""
        owner = mock_service.get_owner_by_email('lizhu@strategy.com')

        assert owner is not None
        assert owner.name == 'Lingping, Zhu'

    def test_get_manager(self, mock_service):
        """Test retrieving the team manager."""
        manager = mock_service.get_manager()

        assert manager is not None
        assert manager.name == 'Lingping, Zhu'
        assert manager.is_manager is True

    def test_get_owner_by_github_user(self, mock_service):
        """Test retrieving owner by GitHub username."""
        owner = mock_service.get_owner_by_github_user('yaolli_mstr')

        assert owner is not None
        assert owner.name == 'Yaoli, Li'
        assert owner.github_user == 'yaolli_mstr'

    def test_get_owner_by_github_user_case_insensitive(self, mock_service):
        """Test case insensitive GitHub user lookup."""
        owner = mock_service.get_owner_by_github_user('YAOLLI_MSTR')

        assert owner is not None
        assert owner.name == 'Yaoli, Li'

    def test_get_owner_by_github_user_not_found(self, mock_service):
        """Test returns None when GitHub user not found."""
        owner = mock_service.get_owner_by_github_user('unknown_user')

        assert owner is None

    def test_get_owner_by_github_user_none_handling(self, mock_service):
        """Test GitHub user lookup handles owners without github_user."""
        # Add an owner without github_user to test edge case
        from qm_app.services.team_owner.models import TeamOwnerDTO

        # Get all owners and add one without github_user
        owners = mock_service.get_all_owners()
        owner_without_github = TeamOwnerDTO(
            name='No GitHub',
            email='nogithub@example.com',
            features=['Test']
        )
        mock_service._owners_cache.append(owner_without_github)

        # Should not crash when searching
        owner = mock_service.get_owner_by_github_user('some_user')
        assert owner is None

    def test_search_owners(self, mock_service):
        """Test searching owners by name or email."""
        results = mock_service.search_owners('zhu')

        assert len(results) == 1
        assert results[0].name == 'Lingping, Zhu'

    def test_search_owners_by_email(self, mock_service):
        """Test searching owners by email."""
        results = mock_service.search_owners('strategy.com')

        # All owners have strategy.com email
        assert len(results) == 3

    def test_search_owners_empty_query(self, mock_service):
        """Test empty query returns all owners."""
        results = mock_service.search_owners('')

        assert len(results) == 3

    def test_format_owners_for_prompt(self, mock_service):
        """Test formatting team owners for prompt injection."""
        prompt = mock_service.format_owners_for_prompt()

        # Check available owners section
        assert '=== AVAILABLE TEAM OWNERS (ACTIVE) ===' in prompt
        assert 'Yaoli, Li' in prompt
        assert 'Lingping, Zhu' in prompt
        assert '[MANAGER]' in prompt

        # Check OOO section
        assert '=== OUT OF OFFICE OWNERS (DO NOT ASSIGN) ===' in prompt
        assert 'Shuang, Wang' in prompt
        assert 'DO NOT ASSIGN TO THIS OWNER' in prompt

        # Check manager fallback section
        assert '=== TEAM MANAGER (FALLBACK FOR OOO) ===' in prompt

    def test_format_owners_for_prompt_without_ooo_section(self, mock_service):
        """Test prompt formatting without OOO section."""
        prompt = mock_service.format_owners_for_prompt(include_ooo_section=False)

        assert '=== AVAILABLE TEAM OWNERS (ACTIVE) ===' in prompt
        assert '=== OUT OF OFFICE OWNERS (DO NOT ASSIGN) ===' not in prompt

    def test_cache_invalidation(self, mock_service):
        """Test cache invalidation."""
        # First load
        owners1 = mock_service.get_all_owners()
        assert mock_service._owners_cache is not None

        # Invalidate cache
        mock_service.invalidate_cache()
        assert mock_service._owners_cache is None


class TestTeamOwnerServiceIntegration:
    """
    Integration tests for TeamOwnerService.

    These tests use the actual configuration files and require
    Django to be properly configured.
    """

    @pytest.fixture
    def service(self):
        """Create service with real ConfigurationService."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except:
            pytest.skip("Django not configured")

        from qm_app.services.team_owner.team_owner_service import TeamOwnerService
        return TeamOwnerService()

    def test_configuration_service_integration(self, service):
        """Test integration with ConfigurationService."""
        owners = service.get_all_owners()

        # Should load owners from config/team_owner.yaml
        assert len(owners) > 0

        # Each owner should have required fields
        for owner in owners:
            assert owner.name
            assert owner.email
            assert isinstance(owner.features, list)

    def test_reload_config(self, service):
        """Test reloading configuration."""
        # Load initial owners
        initial_owners = service.get_all_owners()

        # Reload and verify
        service.reload_config()
        reloaded_owners = service.get_all_owners()

        assert len(reloaded_owners) == len(initial_owners)


# ============================================================================
# Tests for New GitHub Repos Functionality
# ============================================================================

class TestRepoFormatValidation:
    """Tests for repository format validation utility."""

    def test_validate_repo_format_valid_simple(self):
        """Test valid simple org/repo format."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('mstr-kiai/web-dossier') is True
        assert validate_repo_format('org/repo') is True

    def test_validate_repo_format_valid_with_special_chars(self):
        """Test valid format with allowed special characters."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('mstr_tech/viz-test_automation') is True
        assert validate_repo_format('org123/repo.config') is True

    def test_validate_repo_format_invalid_no_slash(self):
        """Test invalid format without slash."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('invalidformat') is False

    def test_validate_repo_format_invalid_multiple_slashes(self):
        """Test invalid format with multiple slashes."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('org/sub/repo') is False

    def test_validate_repo_format_invalid_empty(self):
        """Test invalid empty or None input."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('') is False
        assert validate_repo_format(None) is False

    def test_validate_repo_format_invalid_uppercase(self):
        """Test that uppercase is invalid (must be lowercase)."""
        from qm_app.services.team_owner.models import validate_repo_format
        assert validate_repo_format('MSTR-KIAI/Web-Dossier') is False

    def test_normalize_and_validate_repos_mixed(self):
        """Test normalization and validation with mixed input."""
        from qm_app.services.team_owner.models import normalize_and_validate_repos
        valid, invalid = normalize_and_validate_repos([
            'MSTR-KIAI/Web-Dossier',  # Valid but uppercase -> normalized
            'org/repo',                # Valid
            'invalid-no-slash',        # Invalid
            'too/many/slashes',        # Invalid
        ])
        assert valid == ['mstr-kiai/web-dossier', 'org/repo']
        assert invalid == ['invalid-no-slash', 'too/many/slashes']

    def test_normalize_and_validate_repos_empty_list(self):
        """Test normalization with empty list."""
        from qm_app.services.team_owner.models import normalize_and_validate_repos
        valid, invalid = normalize_and_validate_repos([])
        assert valid == []
        assert invalid == []

    def test_normalize_and_validate_repos_non_string(self):
        """Test normalization handles non-string values."""
        from qm_app.services.team_owner.models import normalize_and_validate_repos
        valid, invalid = normalize_and_validate_repos([123, 'valid/repo', None])
        assert valid == ['valid/repo']
        assert '123' in invalid


class TestGitHubReposField:
    """Tests for github_repos field functionality."""

    @pytest.fixture
    def mock_yaml_data_with_repos(self):
        """Sample YAML data with github_repo field (mixed case for normalization test)."""
        return [
            {
                'name': 'Owner A',
                'email': 'a@example.com',
                'github_user': 'owner_a',
                'github_repo': ['ORG/Repo-1', 'org/repo-2', 'org/shared-repo'],  # Mixed case
                'features': ['Feature A']
            },
            {
                'name': 'Owner B',
                'email': 'b@example.com',
                'github_user': 'owner_b',
                'github_repo': ['org/repo-3', 'org/shared-repo'],  # shared-repo overlaps
                'features': ['Feature B']
            },
            {
                'name': 'Owner C',
                'email': 'c@example.com',
                'github_user': 'owner_c',
                'features': ['Feature C']
                # No github_repo - tests backward compatibility
            },
            {
                'name': 'Owner D',
                'email': 'd@example.com',
                'github_user': 'owner_d',
                'github_repo': ['valid/repo', 'invalid-no-slash'],  # Has invalid entry
                'features': ['Feature D']
            }
        ]

    @pytest.fixture
    def mock_service_with_repos(self, mock_yaml_data_with_repos):
        """Create a service with mocked ConfigurationService for repos testing."""
        with patch('qm_app.services.team_owner.team_owner_service.get_config_service') as mock_get_config:
            mock_config_service = MagicMock()
            mock_config_service.get_config.return_value = mock_yaml_data_with_repos
            mock_get_config.return_value = mock_config_service

            from qm_app.services.team_owner.team_owner_service import TeamOwnerService
            service = TeamOwnerService()
            service.config_service = mock_config_service

            return service

    def test_github_repos_parsing(self, mock_service_with_repos):
        """Verify github_repo is correctly parsed from YAML."""
        owners = mock_service_with_repos.get_all_owners()
        owner_a = next(o for o in owners if o.name == 'Owner A')

        # Should have 3 repos (all normalized to lowercase)
        assert len(owner_a.github_repos) == 3
        assert 'org/repo-1' in owner_a.github_repos  # Was 'ORG/Repo-1'

    def test_github_repos_normalized_lowercase(self, mock_service_with_repos):
        """Verify repos are normalized to lowercase during parsing."""
        owners = mock_service_with_repos.get_all_owners()
        owner_a = next(o for o in owners if o.name == 'Owner A')

        # Owner A has 'ORG/Repo-1' which should become 'org/repo-1'
        assert 'org/repo-1' in owner_a.github_repos
        assert 'ORG/Repo-1' not in owner_a.github_repos

    def test_github_repos_invalid_format_filtered(self, mock_service_with_repos):
        """Verify invalid format repos are filtered out with warning."""
        owners = mock_service_with_repos.get_all_owners()
        owner_d = next(o for o in owners if o.name == 'Owner D')

        # Owner D has 'invalid-no-slash' which should be filtered
        assert 'valid/repo' in owner_d.github_repos
        assert 'invalid-no-slash' not in owner_d.github_repos
        assert len(owner_d.github_repos) == 1

    def test_github_repos_default_empty_list(self, mock_service_with_repos):
        """Verify default empty list when github_repo not configured."""
        owners = mock_service_with_repos.get_all_owners()
        owner_c = next(o for o in owners if o.name == 'Owner C')

        # Owner C has no github_repo field
        assert owner_c.github_repos == []

    def test_to_dict_includes_github_repos(self, mock_service_with_repos):
        """Verify serialization includes github_repos field."""
        owners = mock_service_with_repos.get_all_owners()
        owner_a = next(o for o in owners if o.name == 'Owner A')

        result = owner_a.to_dict()

        assert 'github_repos' in result
        assert result['github_repos'] == owner_a.github_repos

    def test_get_owners_by_repo_single_match(self, mock_service_with_repos):
        """Test lookup returns single owner for unique repo."""
        # 'org/repo-1' only belongs to Owner A
        owners = mock_service_with_repos.get_owners_by_repo('org/repo-1')

        assert len(owners) == 1
        assert owners[0].name == 'Owner A'

    def test_get_owners_by_repo_returns_all_for_shared(self, mock_service_with_repos):
        """Test lookup returns ALL owners for shared repo."""
        # 'org/shared-repo' belongs to both Owner A and Owner B
        # Should return BOTH owners, not just one
        owners = mock_service_with_repos.get_owners_by_repo('org/shared-repo')

        assert len(owners) == 2
        owner_names = [o.name for o in owners]
        assert 'Owner A' in owner_names
        assert 'Owner B' in owner_names

    def test_get_owners_by_repo_case_insensitive(self, mock_service_with_repos):
        """Test case-insensitive repository lookup."""
        # Query 'ORG/REPO-1' should match 'org/repo-1'
        owners = mock_service_with_repos.get_owners_by_repo('ORG/REPO-1')

        assert len(owners) == 1
        assert owners[0].name == 'Owner A'

    def test_get_owners_by_repo_no_match(self, mock_service_with_repos):
        """Test empty result for unknown repository."""
        owners = mock_service_with_repos.get_owners_by_repo('unknown/repo')

        assert len(owners) == 0

    def test_get_owners_by_repo_invalid_format_returns_empty(self, mock_service_with_repos):
        """Test that invalid repo format returns empty list."""
        # Query 'invalid-no-slash' should return empty (format validation)
        owners = mock_service_with_repos.get_owners_by_repo('invalid-no-slash')

        assert len(owners) == 0

    def test_get_repos_for_owner_by_name(self, mock_service_with_repos):
        """Test getting repos by owner name."""
        repos = mock_service_with_repos.get_repos_for_owner('Owner A')

        assert len(repos) == 3
        assert 'org/repo-1' in repos

    def test_get_repos_for_owner_by_github_user(self, mock_service_with_repos):
        """Test getting repos by github username."""
        repos = mock_service_with_repos.get_repos_for_owner('owner_b')

        assert len(repos) == 2
        assert 'org/shared-repo' in repos

    def test_get_repos_for_owner_by_email(self, mock_service_with_repos):
        """Test getting repos by email."""
        repos = mock_service_with_repos.get_repos_for_owner('a@example.com')

        assert len(repos) == 3

    def test_get_repos_for_owner_not_found(self, mock_service_with_repos):
        """Test empty list for unknown owner."""
        repos = mock_service_with_repos.get_repos_for_owner('unknown_owner')

        assert repos == []

    def test_get_all_repos_deduplicated(self, mock_service_with_repos):
        """Test all repos with deduplication removes shared-repo duplicate."""
        repos = mock_service_with_repos.get_all_repos(deduplicate=True)

        # Should contain unique repos only
        # Owner A: org/repo-1, org/repo-2, org/shared-repo
        # Owner B: org/repo-3, org/shared-repo (duplicate)
        # Owner C: (none)
        # Owner D: valid/repo
        expected_unique = {'org/repo-1', 'org/repo-2', 'org/shared-repo', 'org/repo-3', 'valid/repo'}
        assert set(repos) == expected_unique
        assert len(repos) == len(expected_unique)

    def test_get_all_repos_with_duplicates(self, mock_service_with_repos):
        """Test all repos without deduplication includes duplicates."""
        repos = mock_service_with_repos.get_all_repos(deduplicate=False)

        # Should include 'org/shared-repo' twice
        assert repos.count('org/shared-repo') == 2
        # Total: Owner A (3) + Owner B (2) + Owner C (0) + Owner D (1) = 6
        assert len(repos) == 6


class TestTeamOwnerDTOWithGitHubRepos:
    """Additional tests for TeamOwnerDTO with github_repos field."""

    def test_from_yaml_dict_with_github_repos(self):
        """Test creating DTO with github_repo field."""
        from qm_app.services.team_owner.models import TeamOwnerDTO

        yaml_data = {
            'name': 'John Doe',
            'email': 'john@example.com',
            'github_user': 'johndoe_mstr',
            'github_repo': ['mstr-kiai/web-dossier', 'mstr-tech/yati'],
            'features': ['Feature A']
        }

        dto = TeamOwnerDTO.from_yaml_dict(yaml_data)

        assert dto.github_repos == ['mstr-kiai/web-dossier', 'mstr-tech/yati']

    def test_from_yaml_dict_github_repo_none(self):
        """Test that None github_repo is handled gracefully."""
        from qm_app.services.team_owner.models import TeamOwnerDTO

        yaml_data = {
            'name': 'John Doe',
            'email': 'john@example.com',
            'github_repo': None,  # Explicitly None
            'features': []
        }

        dto = TeamOwnerDTO.from_yaml_dict(yaml_data)

        assert dto.github_repos == []

    def test_to_dict_includes_github_repos_empty(self):
        """Test serialization includes github_repos even when empty."""
        from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

        dto = TeamOwnerDTO(
            name='John Doe',
            email='john@example.com',
            features=['Feature A'],
            status=OwnerStatus.ACTIVE,
            is_manager=False
            # No github_repos specified - should default to empty list
        )

        result = dto.to_dict()

        assert 'github_repos' in result
        assert result['github_repos'] == []


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
