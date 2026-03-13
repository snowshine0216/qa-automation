"""
Integration tests for RCA Automation
"""

import os
import django

# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

from django.test import TestCase
from django.test.client import Client


class RCAAutomationIntegrationTest(TestCase):
    """Integration tests for RCA automation APIs."""

    def setUp(self):
        """Set up test client."""
        self.client = Client()

    def test_generate_rca_single_endpoint(self):
        """Test single RCA generation endpoint."""
        response = self.client.post(
            '/api/jira/rca/generate/',
            data={'issue_key': 'BCVE-5106'},
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))

    def test_generate_rca_batch_endpoint(self):
        """Test batch RCA generation endpoint."""
        response = self.client.post(
            '/api/jira/rca/generate-batch/',
            data={'issue_keys': ['BCVE-1', 'BCVE-2']},
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertTrue(data.get('success'))
        self.assertIn('task_id', data)
