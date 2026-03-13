"""
Tests for Jira Copy Serializers

Tests the request/response serializers for Jira test set copy operations.

Design Reference:
    - qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md
"""
from django.test import TestCase

from qm_app.serializers.jira_serializers import (
    JiraCopyTestSetRequestSerializer,
    JiraCopyProgressSerializer,
    JiraCopyTaskStatusResponseSerializer
)


class TestJiraCopyTestSetRequestSerializer(TestCase):
    """Tests for request payload validation."""

    def test_valid_request_passes_validation(self):
        """
        GIVEN: Valid copy request data
        WHEN: Serializer validates the data
        THEN: Validation passes
        """
        data = {
            'filter_criteria': {'project': 'BL', 'sprint': 'Sprint 1'},
            'sprint_mapping': {'Sprint 1': 123, 'Sprint 2': 456},
            'target_release': {'id': 789, 'name': '26.01'}
        }

        serializer = JiraCopyTestSetRequestSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data['filter_criteria']['project'], 'BL')

    def test_missing_filter_criteria_fails(self):
        """
        GIVEN: Request data without filter_criteria
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'sprint_mapping': {'Sprint 1': 123},
            'target_release': {'name': '26.01'}
        }

        serializer = JiraCopyTestSetRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('filter_criteria', serializer.errors)

    def test_empty_sprint_mapping_fails(self):
        """
        GIVEN: Request data with empty sprint_mapping
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'filter_criteria': {'project': 'BL'},
            'sprint_mapping': {},
            'target_release': {'name': '26.01'}
        }

        serializer = JiraCopyTestSetRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('sprint_mapping', serializer.errors)

    def test_target_release_without_name_fails(self):
        """
        GIVEN: Request data with target_release missing 'name'
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'filter_criteria': {'project': 'BL'},
            'sprint_mapping': {'Sprint 1': 123},
            'target_release': {'id': 789}
        }

        serializer = JiraCopyTestSetRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('target_release', serializer.errors)

    def test_invalid_sprint_id_type_fails(self):
        """
        GIVEN: Sprint mapping with non-integer sprint ID
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'filter_criteria': {'project': 'BL'},
            'sprint_mapping': {'Sprint 1': 'invalid'},
            'target_release': {'name': '26.01'}
        }

        serializer = JiraCopyTestSetRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())

    def test_negative_sprint_id_fails(self):
        """
        GIVEN: Sprint mapping with negative sprint ID
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'filter_criteria': {'project': 'BL'},
            'sprint_mapping': {'Sprint 1': -5},
            'target_release': {'name': '26.01'}
        }

        serializer = JiraCopyTestSetRequestSerializer(data=data)
        self.assertFalse(serializer.is_valid())


class TestJiraCopyProgressSerializer(TestCase):
    """Tests for progress information serialization."""

    def test_valid_progress_serializes(self):
        """
        GIVEN: Valid progress data
        WHEN: Serializer serializes the data
        THEN: All fields are included
        """
        data = {
            'percent': 50.5,
            'stage': 'copying',
            'copied_count': 5,
            'total_count': 10,
            'message': 'Copying test sets...'
        }

        serializer = JiraCopyProgressSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data['percent'], 50.5)
        self.assertEqual(serializer.validated_data['copied_count'], 5)

    def test_minimal_progress_with_only_percent(self):
        """
        GIVEN: Progress data with only percent (no optional fields)
        WHEN: Serializer validates the data
        THEN: Validation passes
        """
        data = {'percent': 100.0}

        serializer = JiraCopyProgressSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    def test_missing_percent_fails(self):
        """
        GIVEN: Progress data without percent field
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'stage': 'copying',
            'message': 'In progress'
        }

        serializer = JiraCopyProgressSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('percent', serializer.errors)


class TestJiraCopyTaskStatusResponseSerializer(TestCase):
    """Tests for task status response serialization."""

    def test_success_response_with_progress(self):
        """
        GIVEN: Task status with progress
        WHEN: Serializer serializes the response
        THEN: All fields are correctly formatted
        """
        data = {
            'success': True,
            'task_id': 'celery-task-123',
            'job_id': 'job-uuid',
            'status': 'COPYING',
            'progress': {
                'percent': 75.0,
                'stage': 'copying',
                'copied_count': 7,
                'total_count': 10
            }
        }

        serializer = JiraCopyTaskStatusResponseSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertTrue(serializer.validated_data['success'])

    def test_completed_response_with_result(self):
        """
        GIVEN: Completed task status with result
        WHEN: Serializer serializes the response
        THEN: Result is included
        """
        data = {
            'success': True,
            'task_id': 'celery-task-123',
            'status': 'COMPLETED',
            'result': {
                'total_processed': 10,
                'successful_copies': 8,
                'failed_copies': 2
            }
        }

        serializer = JiraCopyTaskStatusResponseSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data['result']['successful_copies'], 8)

    def test_failed_response_with_error(self):
        """
        GIVEN: Failed task status with error
        WHEN: Serializer serializes the response
        THEN: Error is included
        """
        data = {
            'success': False,
            'task_id': 'celery-task-123',
            'status': 'FAILED',
            'error': 'Connection timeout to Jira API'
        }

        serializer = JiraCopyTaskStatusResponseSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertFalse(serializer.validated_data['success'])
        self.assertIn('timeout', serializer.validated_data['error'])

    def test_minimal_response_only_required_fields(self):
        """
        GIVEN: Response with only required fields
        WHEN: Serializer validates the data
        THEN: Validation passes
        """
        data = {
            'success': True,
            'task_id': 'celery-task-123',
            'status': 'PENDING'
        }

        serializer = JiraCopyTaskStatusResponseSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    def test_missing_success_field_fails(self):
        """
        GIVEN: Response without success field
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'task_id': 'celery-task-123',
            'status': 'RUNNING'
        }

        serializer = JiraCopyTaskStatusResponseSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('success', serializer.errors)

    def test_missing_task_id_field_fails(self):
        """
        GIVEN: Response without task_id field
        WHEN: Serializer validates the data
        THEN: Validation fails
        """
        data = {
            'success': True,
            'status': 'RUNNING'
        }

        serializer = JiraCopyTaskStatusResponseSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('task_id', serializer.errors)
