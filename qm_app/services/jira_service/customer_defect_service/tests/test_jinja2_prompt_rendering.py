# File: qm_app/services/jira_service/customer_defect_service/tests/test_jinja2_prompt_rendering.py
"""
Tests for Jinja2 prompt template rendering with team owner context.

These tests verify that:
- OOO owners are properly marked in rendered prompts
- Manager fallback is correctly included
- Template renders with all available owners
- Dynamic context is correctly passed
"""

import pytest
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent.parent))


class TestJinja2PromptRendering:
    """Tests for Jinja2 prompt template rendering."""

    @pytest.fixture
    def mock_team_owners(self):
        """Sample team owners for testing."""
        return [
            {
                'name': 'Yaoli, Li',
                'email': 'yaolli@strategy.com',
                'features': ['Transaction', 'Backend features'],
                'status': 'active',
                'is_manager': False,
                'team_po': None
            },
            {
                'name': 'Lingping, Zhu',
                'email': 'lizhu@strategy.com',
                'features': ['iOS App', 'Other features'],
                'status': 'active',
                'is_manager': True,
                'team_po': None
            }
        ]

    @pytest.fixture
    def mock_ooo_owners(self):
        """Sample OOO owners for testing."""
        return [
            {
                'name': 'Shuang, Wang',
                'email': 'shuanwang@strategy.com',
                'features': ['Library Home Page', 'BIWeb'],
                'status': 'out_of_office',
                'is_manager': False,
                'team_po': None
            }
        ]

    @pytest.fixture
    def mock_manager(self):
        """Sample manager for testing."""
        return {
            'name': 'Lingping, Zhu',
            'email': 'lizhu@strategy.com',
            'features': ['iOS App', 'Other features'],
            'status': 'active',
            'is_manager': True,
            'team_po': None
        }

    def test_render_with_ooo_owners(self, mock_team_owners, mock_ooo_owners, mock_manager):
        """Test that OOO owners are properly marked in rendered prompt."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        context = {
            'team_owners': mock_team_owners,
            'ooo_owners': mock_ooo_owners,
            'manager': mock_manager,
            'defect_context': 'Issue Key: TEST-123\nSummary: Test defect',
            'qa_name_from_label': None
        }

        rendered = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        # Check OOO section exists
        assert 'OUT OF OFFICE OWNERS (DO NOT ASSIGN)' in rendered
        assert 'Shuang, Wang' in rendered
        assert 'DO NOT ASSIGN TO THIS OWNER' in rendered

    def test_render_with_all_available_owners(self, mock_team_owners, mock_manager):
        """Test prompt rendering with all owners available."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        context = {
            'team_owners': mock_team_owners,
            'ooo_owners': [],  # No OOO owners
            'manager': mock_manager,
            'defect_context': 'Issue Key: TEST-123\nSummary: Test defect',
            'qa_name_from_label': None
        }

        rendered = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        # Check available owners section
        assert 'AVAILABLE TEAM OWNERS (ACTIVE)' in rendered
        assert 'Yaoli, Li' in rendered
        assert 'Lingping, Zhu' in rendered

        # OOO section should not exist when no OOO owners
        assert 'OUT OF OFFICE OWNERS' not in rendered

    def test_render_without_ooo_section(self, mock_team_owners, mock_manager):
        """Test rendering when no owners are OOO."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        context = {
            'team_owners': mock_team_owners,
            'ooo_owners': [],
            'manager': mock_manager,
            'defect_context': 'Issue Key: TEST-123\nSummary: Test defect',
            'qa_name_from_label': None
        }

        rendered = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        # OOO section header should not be present (but template may mention OOO in instructions)
        assert 'OUT OF OFFICE OWNERS (DO NOT ASSIGN)' not in rendered

    def test_render_with_manager_section(self, mock_team_owners, mock_ooo_owners, mock_manager):
        """Test that manager is properly marked in rendered prompt."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        context = {
            'team_owners': mock_team_owners,
            'ooo_owners': mock_ooo_owners,
            'manager': mock_manager,
            'defect_context': 'Issue Key: TEST-123\nSummary: Test defect',
            'qa_name_from_label': None
        }

        rendered = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        # Check manager section
        assert 'TEAM MANAGER (FALLBACK FOR OOO)' in rendered
        assert 'designated manager for fallback assignments' in rendered

        # Check manager marker in available owners
        assert '[MANAGER]' in rendered

    def test_render_with_qa_name_from_label(self, mock_team_owners, mock_manager):
        """Test rendering with QA name from labels."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        context = {
            'team_owners': mock_team_owners,
            'ooo_owners': [],
            'manager': mock_manager,
            'defect_context': 'Issue Key: TEST-123\nSummary: Test defect',
            'qa_name_from_label': 'John Doe'
        }

        rendered = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        # Check QA name is included
        assert 'John Doe' in rendered
        assert 'HIGH PRIORITY MATCH' in rendered

    def test_ooo_fallback_to_manager(self, mock_team_owners, mock_ooo_owners, mock_manager):
        """Test that OOO fallback correctly references manager."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        context = {
            'team_owners': mock_team_owners,
            'ooo_owners': mock_ooo_owners,
            'manager': mock_manager,
            'defect_context': 'Issue Key: TEST-123\nSummary: Test defect',
            'qa_name_from_label': None
        }

        rendered = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        # Check fallback instruction
        assert 'assign to the MANAGER instead' in rendered

        # Check example with manager name
        assert 'Lingping, Zhu' in rendered


class TestDefectOwnerAssignmentServiceJinja2:
    """Tests for DefectOwnerAssignmentService Jinja2 integration."""

    def test_build_defect_context(self):
        """Test building defect context string."""
        import os
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
        try:
            django.setup()
        except Exception:
            pytest.skip("Django not configured")

        from qm_app.services.jira_service.customer_defect_service.defect_owner_assignment_service import DefectOwnerAssignmentService
        from qm_app.services.jira_service.models.jira_issue_model import JiraIssue

        service = DefectOwnerAssignmentService()

        jira_issue = JiraIssue(
            id='123',
            key='TEST-123',
            summary='Test defect summary',
            description='Test description',
            project='TestProject',
            components=['Component1', 'Component2'],
            labels=['label1', 'label2']
        )

        context = service._build_defect_context(jira_issue)

        assert 'Issue Key: TEST-123' in context
        assert 'Summary: Test defect summary' in context
        assert 'Description: Test description' in context
        assert 'Project: TestProject' in context
        assert 'Components: Component1, Component2' in context
        assert 'Labels: label1, label2' in context


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
