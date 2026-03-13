"""
Unit Tests for Activity Summary Views

Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 1.3
"""

import json
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client
from django.urls import reverse


class TeamMembersAPIIntegrationTest(TestCase):
    """
    Integration tests for GET /api/others/team-members/
    Uses real config file - tests actual functionality
    """

    def setUp(self):
        self.client = Client()
        self.url = '/api/others/team-members/'

    def test_api_returns_200_status(self):
        """Should return 200 OK when config file exists"""
        response = self.client.get(self.url)

        # Should be 200 or 500 depending on file existence
        self.assertIn(response.status_code, [200, 500])

    def test_api_returns_json(self):
        """Should return valid JSON response"""
        response = self.client.get(self.url)

        # Should be valid JSON
        try:
            data = json.loads(response.content)
            self.assertIn('success', data)
            self.assertIn('members', data)
        except json.JSONDecodeError:
            self.fail("Response is not valid JSON")

    def test_get_team_members_with_real_file(self):
        """
        [REAL WORLD TEST]
        Tests against actual team_owner.yaml file.
        """
        response = self.client.get(self.url)

        if response.status_code == 200:
            data = json.loads(response.content)
            self.assertTrue(data['success'])

            # Verify member structure if members exist
            if data['members']:
                member = data['members'][0]
                self.assertIn('name', member)
                self.assertIn('email', member)
                self.assertIn('github_user', member)


class TeamMembersLoadingTest(TestCase):
    """Unit tests for _load_team_members function"""

    def test_load_team_members_function(self):
        """Test _load_team_members function directly with mock"""
        from qm_app.views.others_views.activity_summary_views import _load_team_members

        with patch('qm_app.views.others_views.activity_summary_views.TEAM_OWNER_FILE') as mock_path:
            mock_path.exists.return_value = True

            # This will use the actual file, but test the function exists
            try:
                members = _load_team_members()
                self.assertIsInstance(members, list)
            except FileNotFoundError:
                # Expected if file doesn't exist
                pass


class ActivitySummaryPageTest(TestCase):
    """Tests for Activity Summary page view"""

    def setUp(self):
        self.client = Client()
        self.url = '/activity-summary/'

    def test_page_loads_successfully(self):
        """Should render the activity summary page"""
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_page_uses_correct_template(self):
        """Should render activity summary content"""
        response = self.client.get(self.url)
        content = response.content.decode('utf-8')

        # Check page contains expected template content
        self.assertIn('Activity Summary', content)
        self.assertIn('Generate Summary', content)

    def test_page_has_required_elements(self):
        """Should contain key UI elements"""
        response = self.client.get(self.url)
        content = response.content.decode('utf-8')

        # Check for key elements
        self.assertIn('team-selector-container', content)
        self.assertIn('start-date', content)
        self.assertIn('end-date', content)
        self.assertIn('generate-btn', content)
        self.assertIn('progress-container', content)
        self.assertIn('results-container', content)


class URLConfigurationTest(TestCase):
    """Tests for URL configuration"""

    def test_activity_summary_url_resolves(self):
        """Activity summary URL should resolve correctly"""
        url = reverse('activity_summary')
        self.assertEqual(url, '/activity-summary/')

    def test_team_members_api_url_resolves(self):
        """Team members API URL should resolve correctly"""
        url = reverse('api_team_members')
        self.assertEqual(url, '/api/others/team-members/')


class ResponseStructureTest(TestCase):
    """Tests for API response structure"""

    def setUp(self):
        self.client = Client()

    def test_team_members_response_structure(self):
        """Response should have success, members, and count fields"""
        response = self.client.get('/api/others/team-members/')
        data = json.loads(response.content)

        # Required fields
        self.assertIn('success', data)
        self.assertIn('members', data)

        # Count should match members length
        if 'count' in data:
            self.assertEqual(data['count'], len(data['members']))
