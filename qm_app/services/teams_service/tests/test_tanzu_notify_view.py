# File: qm_app/services/teams_service/tests/test_tanzu_notify_view.py
"""
Unit Tests for POST /api/tanzu-renewal/notify Endpoint

Tests for TanzuRenewalNotifyView API endpoint.
"""

from unittest.mock import patch, AsyncMock, MagicMock
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuNotificationResult,
)


class TestTanzuRenewalNotifyView(SimpleTestCase):
    """Test POST /api/tanzu-renewal/notify endpoint."""

    def setUp(self):
        """Set up test client."""
        self.client = APIClient()
        self.url = '/api/tanzu-renewal/notify'

    def _make_valid_payload(self, dry_run=False, force_send=False):
        """Create a valid request payload for the notify endpoint."""
        return {
            "trigger_response": {
                "success": True,
                "triggered_at": "2026-02-08T10:00:00Z",
                "environments_checked": 2,
                "renewals_triggered": 2,
                "dry_run": dry_run,
                "details": [
                    {
                        "environment_name": "mci-u6btx-dev",
                        "success": True,
                        "status": "pr_created",
                        "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
                        "pr_number": 124,
                        "new_expiry": "2026-04-08",
                        "error_message": None,
                        "skipped": False,
                        "skip_reason": None,
                    },
                    {
                        "environment_name": "mci-ac4b2-prod",
                        "success": True,
                        "status": "pr_created",
                        "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/127",
                        "pr_number": 127,
                        "new_expiry": "2026-04-15",
                        "error_message": None,
                        "skipped": False,
                        "skip_reason": None,
                    },
                ],
            },
            "force_send": force_send,
        }

    def _make_failure_payload(self):
        """Create a payload with failure details."""
        return {
            "trigger_response": {
                "success": False,
                "triggered_at": "2026-02-08T10:00:00Z",
                "environments_checked": 1,
                "renewals_triggered": 0,
                "dry_run": False,
                "details": [
                    {
                        "environment_name": "mci-fail-dev",
                        "success": False,
                        "status": "failed",
                        "pr_url": None,
                        "pr_number": None,
                        "new_expiry": None,
                        "error_message": "GitHub API rate limit exceeded",
                        "skipped": False,
                        "skip_reason": None,
                    },
                ],
            },
        }

    # =========================================================================
    # Validation Tests
    # =========================================================================

    def test_invalid_request_returns_400(self):
        """
        GIVEN: Invalid request body (missing required fields)
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 400 with validation error
        """
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_empty_body_returns_400(self):
        """
        GIVEN: Empty request body
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 400
        """
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_missing_trigger_response_returns_400(self):
        """
        GIVEN: Request body without trigger_response
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 400 with validation error
        """
        response = self.client.post(
            self.url,
            {"force_send": True},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_invalid_detail_status_returns_400(self):
        """
        GIVEN: Request body with invalid status value
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 400
        """
        payload = self._make_valid_payload()
        payload["trigger_response"]["details"][0]["status"] = "invalid_status"

        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, 400)

    # =========================================================================
    # Success Flow Tests
    # =========================================================================

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_valid_request_returns_success(self, mock_get_service):
        """
        GIVEN: Valid TanzuNotifyRequest body
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 200 with success result
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            return_value=TanzuNotificationResult(
                success=True,
                success_cards_sent=1,
                failure_cards_sent=0,
                prs_notified=2,
                failures_notified=0,
                message="Sent 1 success card with 2 PRs",
            )
        )
        mock_get_service.return_value = mock_service

        response = self.client.post(
            self.url,
            self._make_valid_payload(),
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['success_cards_sent'], 1)
        self.assertEqual(data['prs_notified'], 2)
        self.assertEqual(data['message'], "Sent 1 success card with 2 PRs")

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_service_receives_correct_trigger_response(self, mock_get_service):
        """
        GIVEN: Valid request with 2 PRs
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Service receives parsed TanzuRenewalTriggerResponse
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            return_value=TanzuNotificationResult(success=True, message="OK")
        )
        mock_get_service.return_value = mock_service

        self.client.post(self.url, self._make_valid_payload(), format='json')

        mock_service.send_renewal_notification.assert_called_once()
        call_kwargs = mock_service.send_renewal_notification.call_args.kwargs
        trigger_resp = call_kwargs['trigger_response']
        self.assertEqual(trigger_resp.environments_checked, 2)
        self.assertEqual(len(trigger_resp.details), 2)
        self.assertFalse(call_kwargs['force_send'])

    # =========================================================================
    # Dry Run Tests
    # =========================================================================

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_dry_run_request_returns_skipped(self, mock_get_service):
        """
        GIVEN: Request with trigger_response.dry_run=True
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 200 with skipped_dry_run=True
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            return_value=TanzuNotificationResult(
                success=True,
                message="Dry run mode - notification skipped",
                skipped_dry_run=True,
            )
        )
        mock_get_service.return_value = mock_service

        response = self.client.post(
            self.url,
            self._make_valid_payload(dry_run=True),
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['skipped_dry_run'])

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_force_send_passed_to_service(self, mock_get_service):
        """
        GIVEN: Request with force_send=True
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Service receives force_send=True
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            return_value=TanzuNotificationResult(success=True, message="OK")
        )
        mock_get_service.return_value = mock_service

        self.client.post(
            self.url,
            self._make_valid_payload(dry_run=True, force_send=True),
            format='json',
        )

        call_kwargs = mock_service.send_renewal_notification.call_args.kwargs
        self.assertTrue(call_kwargs['force_send'])

    # =========================================================================
    # Failure Flow Tests
    # =========================================================================

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_failure_payload_returns_success(self, mock_get_service):
        """
        GIVEN: Payload with failure details
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 200 with failure card sent
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            return_value=TanzuNotificationResult(
                success=True,
                failure_cards_sent=1,
                failures_notified=1,
                message="Sent 1 failure card with 1 failures",
            )
        )
        mock_get_service.return_value = mock_service

        response = self.client.post(
            self.url,
            self._make_failure_payload(),
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['failure_cards_sent'], 1)
        self.assertEqual(data['failures_notified'], 1)

    # =========================================================================
    # Error Handling Tests
    # =========================================================================

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_service_exception_returns_500(self, mock_get_service):
        """
        GIVEN: Service raises unexpected exception
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 500 with error message
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            side_effect=Exception("Connection reset")
        )
        mock_get_service.return_value = mock_service

        response = self.client.post(
            self.url,
            self._make_valid_payload(),
            format='json',
        )

        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn("Connection reset", data['error'])

    @patch('qm_app.views.tanzu_renewal_views.get_tanzu_helper_notification_service')
    def test_response_includes_errors_from_service(self, mock_get_service):
        """
        GIVEN: Service returns result with errors
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Response includes errors list
        """
        mock_service = MagicMock()
        mock_service.send_renewal_notification = AsyncMock(
            return_value=TanzuNotificationResult(
                success=False,
                message="Partial failure",
                errors=["Failed to post success card"],
            )
        )
        mock_get_service.return_value = mock_service

        response = self.client.post(
            self.url,
            self._make_valid_payload(),
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(len(data['errors']), 1)
        self.assertIn("Failed to post success card", data['errors'][0])
