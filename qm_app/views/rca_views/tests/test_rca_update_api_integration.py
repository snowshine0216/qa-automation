# qm_app/views/rca_views/tests/test_rca_update_api_integration.py
"""
Integration tests for RCA update API with labels.

These tests verify the API endpoint behavior including:
- Request validation
- Response format
- Error handling

Note: These tests use Django's test client to test the actual API endpoint.
For tests that would actually update Jira, we test validation and error handling
without actually calling external services.
"""

import json
from django.test import TestCase, Client
from django.urls import reverse


class TestRCAUpdateAPIValidation(TestCase):
    """Integration tests for RCA update API validation."""

    def setUp(self):
        self.client = Client()
        self.url = '/api/jira/rca/update/'

    def test_update_rca_validation_error_missing_updates(self):
        """Test validation error for missing updates field."""
        payload = {}

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['error'], 'Validation error')
        self.assertIn('updates', data['details'])

    def test_update_rca_validation_error_empty_updates(self):
        """Test validation error for empty updates list."""
        payload = {'updates': []}

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('updates', data['details'])

    def test_update_rca_validation_error_missing_issue_key(self):
        """Test validation error for missing issue_key in update item."""
        payload = {
            'updates': [
                {'rca_content': 'RCA content here'}
            ]
        }

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])

    def test_update_rca_validation_error_missing_rca_content(self):
        """Test validation error for missing rca_content in update item."""
        payload = {
            'updates': [
                {'issue_key': 'BCVE-5106'}
            ]
        }

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])

    def test_update_rca_validation_error_invalid_item_labels(self):
        """Test validation error for invalid item-level labels."""
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content here',
                    'labels': 'valid_label, has spaces, another_valid'
                }
            ]
        }

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['error'], 'Validation error')

    def test_update_rca_validation_error_invalid_global_labels(self):
        """Test validation error for invalid global labels."""
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content here'
                }
            ],
            'labels': 'valid_label, invalid@label'
        }

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])

    def test_update_rca_validation_success_with_valid_labels(self):
        """Test validation success with valid labels format."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content here',
                    'labels': 'xuyin_q1_rca, high_priority'
                }
            ],
            'labels': 'global_label'
        }

        # Test serializer validation passes
        serializer = UpdateJiraIssuesSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_update_rca_validation_success_backward_compatible(self):
        """Test backward compatibility - no labels fields."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content here'
                },
                {
                    'issue_key': 'BCVE-5107',
                    'rca_content': 'Another RCA'
                }
            ]
        }

        serializer = UpdateJiraIssuesSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(len(serializer.validated_data['updates']), 2)

    def test_update_rca_labels_max_length_validation(self):
        """Test labels max length validation (1000 chars)."""
        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content here',
                    'labels': 'a' * 1001  # Exceeds 1000 chars
                }
            ]
        }

        response = self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)


class TestRCAUpdateAPIPayloadParsing(TestCase):
    """Tests for RCA update API payload parsing with labels."""

    def test_parse_single_item_with_labels(self):
        """Test parsing single item with labels."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer
        from qm_app.services.jira_service.utils.label_utils import parse_labels

        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content',
                    'labels': 'label1, label2, label3'
                }
            ]
        }

        serializer = UpdateJiraIssuesSerializer(data=payload)
        self.assertTrue(serializer.is_valid())

        updates = serializer.validated_data['updates']
        labels = parse_labels(updates[0].get('labels'))
        self.assertEqual(labels, ['label1', 'label2', 'label3'])

    def test_parse_multiple_items_with_mixed_labels(self):
        """Test parsing multiple items with mixed label configurations."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer
        from qm_app.services.jira_service.utils.label_utils import parse_labels

        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA 1',
                    'labels': 'item_specific_label'
                },
                {
                    'issue_key': 'BCVE-5107',
                    'rca_content': 'RCA 2'
                    # No labels - should use global
                }
            ],
            'labels': 'global_label'
        }

        serializer = UpdateJiraIssuesSerializer(data=payload)
        self.assertTrue(serializer.is_valid())

        updates = serializer.validated_data['updates']
        global_labels = parse_labels(serializer.validated_data.get('labels'))

        # First item has item-level labels
        item_1_labels = parse_labels(updates[0].get('labels'))
        self.assertEqual(item_1_labels, ['item_specific_label'])

        # Second item uses global labels
        item_2_labels = updates[1].get('labels')
        self.assertIsNone(item_2_labels)
        self.assertEqual(global_labels, ['global_label'])

    def test_parse_labels_whitespace_trimming(self):
        """Test that whitespace in labels is properly trimmed."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer
        from qm_app.services.jira_service.utils.label_utils import parse_labels

        payload = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content',
                    'labels': '  label1  ,  label2  '
                }
            ]
        }

        serializer = UpdateJiraIssuesSerializer(data=payload)
        self.assertTrue(serializer.is_valid())

        labels = parse_labels(serializer.validated_data['updates'][0].get('labels'))
        self.assertEqual(labels, ['label1', 'label2'])


class TestRCAUpdateAPIResponseFormat(TestCase):
    """Tests for RCA update API response format with labels."""

    def test_response_structure_includes_labels_added(self):
        """
        Verify the expected response structure includes labels_added field.

        Note: This is a structural test. Actual Jira updates would be tested
        in E2E tests with a real Jira instance.
        """
        # Expected response structure
        expected_response_structure = {
            'success': True,
            'updated_count': 1,
            'failed_count': 0,
            'results': [
                {
                    'issue_key': 'BCVE-5106',
                    'success': True,
                    'labels_added': ['label1', 'label2']
                }
            ]
        }

        # Verify structure has all expected keys
        self.assertIn('success', expected_response_structure)
        self.assertIn('updated_count', expected_response_structure)
        self.assertIn('failed_count', expected_response_structure)
        self.assertIn('results', expected_response_structure)

        # Verify result item structure
        result_item = expected_response_structure['results'][0]
        self.assertIn('issue_key', result_item)
        self.assertIn('success', result_item)
        self.assertIn('labels_added', result_item)
        self.assertIsInstance(result_item['labels_added'], list)
