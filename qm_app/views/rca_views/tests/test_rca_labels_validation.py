# qm_app/views/rca_views/tests/test_rca_labels_validation.py
"""
Unit tests for labels validation in RCA update serializers.

Tests the RCAUpdateItemSerializer and UpdateJiraIssuesSerializer
label validation functionality.
"""

from django.test import TestCase


class TestRCAUpdateItemSerializerLabels(TestCase):
    """Tests for labels validation in RCAUpdateItemSerializer."""

    def test_valid_single_label(self):
        """Test valid single label."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'xuyin_q1_rca'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['labels'], 'xuyin_q1_rca')

    def test_valid_multiple_labels_comma_separated(self):
        """Test valid comma-separated labels."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'xuyin_q1_rca, high_priority, q1_2026'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_valid_labels_with_hyphen(self):
        """Test valid labels with hyphens."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'rca-2026-q1, feature-xyz'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_invalid_label_with_spaces_in_label(self):
        """Test invalid label with spaces within a label name."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'my label, valid_label'  # 'my label' is invalid
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('labels', serializer.errors)

    def test_invalid_label_with_special_chars(self):
        """Test invalid label with special characters."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'label@#$%, valid_label'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertFalse(serializer.is_valid())

    def test_optional_labels_null(self):
        """Test labels is optional - null value."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': None
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_optional_labels_missing(self):
        """Test labels is optional - field not provided."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here'
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_optional_labels_empty_string(self):
        """Test labels is optional - empty string."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': ''
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_labels_max_length(self):
        """Test labels max length validation (1000 chars total)."""
        from qm_app.views.rca_views.rca_automation_views import RCAUpdateItemSerializer

        data = {
            'issue_key': 'BCVE-5106',
            'rca_content': 'RCA content here',
            'labels': 'a' * 1001  # Exceeds 1000 char limit
        }
        serializer = RCAUpdateItemSerializer(data=data)
        self.assertFalse(serializer.is_valid())


class TestUpdateJiraIssuesSerializerLabels(TestCase):
    """Tests for labels validation in UpdateJiraIssuesSerializer."""

    def test_global_labels_valid(self):
        """Test valid global labels."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        data = {
            'updates': [
                {'issue_key': 'BCVE-5106', 'rca_content': 'RCA content'}
            ],
            'labels': 'global_label, batch_rca'
        }
        serializer = UpdateJiraIssuesSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['labels'], 'global_label, batch_rca')

    def test_global_labels_invalid(self):
        """Test invalid global labels."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        data = {
            'updates': [
                {'issue_key': 'BCVE-5106', 'rca_content': 'RCA content'}
            ],
            'labels': 'has spaces, invalid@label'
        }
        serializer = UpdateJiraIssuesSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('labels', serializer.errors)

    def test_global_labels_optional(self):
        """Test global labels is optional."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        data = {
            'updates': [
                {'issue_key': 'BCVE-5106', 'rca_content': 'RCA content'}
            ]
        }
        serializer = UpdateJiraIssuesSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_item_and_global_labels_both_valid(self):
        """Test both item-level and global labels are valid."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        data = {
            'updates': [
                {
                    'issue_key': 'BCVE-5106',
                    'rca_content': 'RCA content',
                    'labels': 'item_label_1, item_label_2'
                },
                {
                    'issue_key': 'BCVE-5107',
                    'rca_content': 'RCA content'
                    # No item-level labels, will use global
                }
            ],
            'labels': 'global_label'
        }
        serializer = UpdateJiraIssuesSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_backward_compatibility_no_labels(self):
        """Test backward compatibility - no labels in request."""
        from qm_app.views.rca_views.rca_automation_views import UpdateJiraIssuesSerializer

        data = {
            'updates': [
                {'issue_key': 'BCVE-5106', 'rca_content': 'RCA content'},
                {'issue_key': 'BCVE-5107', 'rca_content': 'Another RCA'}
            ]
        }
        serializer = UpdateJiraIssuesSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(len(serializer.validated_data['updates']), 2)


class TestParseLabelsFunctionality(TestCase):
    """Tests for parse_labels integration with serializers."""

    def test_parse_labels_whitespace_handling(self):
        """Test that whitespace around labels is properly handled."""
        from qm_app.services.jira_service.utils.label_utils import parse_labels

        result = parse_labels('  label1  ,  label2  ,  label3  ')
        self.assertEqual(result, ['label1', 'label2', 'label3'])

    def test_parse_labels_empty_labels_ignored(self):
        """Test that empty labels after split are ignored."""
        from qm_app.services.jira_service.utils.label_utils import parse_labels

        result = parse_labels('label1,,label2,,,label3')
        self.assertEqual(result, ['label1', 'label2', 'label3'])

    def test_validate_single_label_valid(self):
        """Test valid label validation."""
        from qm_app.services.jira_service.utils.label_utils import validate_single_label

        self.assertTrue(validate_single_label('xuyin_q1_rca'))
        self.assertTrue(validate_single_label('rca-2026-q1'))
        self.assertTrue(validate_single_label('LABEL123'))

    def test_validate_single_label_invalid(self):
        """Test invalid label validation."""
        from qm_app.services.jira_service.utils.label_utils import validate_single_label

        self.assertFalse(validate_single_label('has space'))
        self.assertFalse(validate_single_label('has@symbol'))
        self.assertFalse(validate_single_label('has.dot'))
