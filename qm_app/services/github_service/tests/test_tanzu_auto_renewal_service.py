"""
Tests for Tanzu Auto-Renewal Service.
"""
import pytest
from datetime import date, timedelta
from unittest.mock import patch, AsyncMock, MagicMock

from django.test import TestCase
from asgiref.sync import async_to_sync

from qm_app.models import TanzuRegistration, TanzuRenewalHistory, TanzuRegistrationStatus
from qm_app.services.github_service.tanzu_auto_renewal_service import (
    TanzuAutoRenewalService,
    WhitelistEnvironment,
    RenewalResult,
)


class TestTanzuAutoRenewalService(TestCase):
    """Test cases for TanzuAutoRenewalService."""

    def setUp(self):
        """Set up test fixtures."""
        # Reset singleton for each test
        if TanzuAutoRenewalService in TanzuAutoRenewalService._instances:
            del TanzuAutoRenewalService._instances[TanzuAutoRenewalService]
        if TanzuAutoRenewalService in TanzuAutoRenewalService._initialized_flags:
            TanzuAutoRenewalService._initialized_flags[TanzuAutoRenewalService] = False

    @patch.object(TanzuAutoRenewalService, '__init__', lambda self: None)
    def test_build_environment_name(self):
        """Test environment name construction."""
        service = TanzuAutoRenewalService()
        service.env_prefix = 'mci-'
        service.env_suffix = '-dev'

        result = service.build_environment_name('u6btx')
        self.assertEqual(result, 'mci-u6btx-dev')

    @patch.object(TanzuAutoRenewalService, '__init__', lambda self: None)
    def test_build_environment_name_with_different_prefix(self):
        """Test environment name construction with different prefix/suffix."""
        service = TanzuAutoRenewalService()
        service.env_prefix = 'test-'
        service.env_suffix = '-stage'

        result = service.build_environment_name('abc123')
        self.assertEqual(result, 'test-abc123-stage')

    @patch.object(TanzuAutoRenewalService, '__init__', lambda self: None)
    @patch.object(TanzuAutoRenewalService, 'fetch_whitelist_async')
    def test_find_environment_in_whitelist_found(self, mock_fetch):
        """Test finding environment in whitelist."""
        mock_fetch.return_value = [
            WhitelistEnvironment(
                environment_name='mci-u6btx-dev',
                owner_team='BI-Integrations CTC',
                owner='Test User',
                email='test@example.com',
                expires='2026-02-21',
                description='Test environment',
            )
        ]

        service = TanzuAutoRenewalService()
        result = async_to_sync(
            service.find_environment_in_whitelist
        )('mci-u6btx-dev')

        self.assertIsNotNone(result)
        self.assertEqual(result.environment_name, 'mci-u6btx-dev')
        self.assertEqual(result.owner, 'Test User')
        self.assertEqual(result.email, 'test@example.com')

    @patch.object(TanzuAutoRenewalService, '__init__', lambda self: None)
    @patch.object(TanzuAutoRenewalService, 'fetch_whitelist_async')
    def test_find_environment_in_whitelist_not_found(self, mock_fetch):
        """Test finding non-existent environment in whitelist."""
        mock_fetch.return_value = [
            WhitelistEnvironment(
                environment_name='mci-other-dev',
                owner_team='Other Team',
                owner='Other User',
                email='other@example.com',
                expires='2026-02-21',
                description='Other environment',
            )
        ]

        service = TanzuAutoRenewalService()
        result = async_to_sync(
            service.find_environment_in_whitelist
        )('mci-u6btx-dev')

        self.assertIsNone(result)

    @patch.object(TanzuAutoRenewalService, '__init__', lambda self: None)
    def test_check_renewals_needed_filters_by_offset(self):
        """Test that only environments within offset are returned."""
        service = TanzuAutoRenewalService()
        service.offset_days = 7

        # Create an expiring environment (within offset)
        TanzuRegistration.objects.create(
            environment_name='mci-expiring-dev',
            environment_id='expiring',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
        )

        # Create a non-expiring environment (outside offset)
        TanzuRegistration.objects.create(
            environment_name='mci-notexpiring-dev',
            environment_id='notexpiring',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=30),
        )

        result = async_to_sync(service.check_renewals_needed)()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].environment_name, 'mci-expiring-dev')

    @patch.object(TanzuAutoRenewalService, '__init__', lambda self: None)
    def test_check_renewals_needed_includes_all_except_inactive(self):
        """Test that all registrations (ACTIVE, RENEWAL_FAILED, PENDING_RENEWAL) except INACTIVE are returned if expiring."""
        service = TanzuAutoRenewalService()
        service.offset_days = 7

        # 1. ACTIVE
        TanzuRegistration.objects.create(
            environment_name='mci-active-dev',
            environment_id='active',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
            status=TanzuRegistrationStatus.ACTIVE,
        )

        # 2. RENEWAL_FAILED
        TanzuRegistration.objects.create(
            environment_name='mci-failed-dev',
            environment_id='failed',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
            status=TanzuRegistrationStatus.RENEWAL_FAILED,
        )

        # 3. PENDING_RENEWAL
        TanzuRegistration.objects.create(
            environment_name='mci-pending-dev',
            environment_id='pending',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
            status=TanzuRegistrationStatus.PENDING_RENEWAL,
        )

        # 4. INACTIVE (should be excluded)
        TanzuRegistration.objects.create(
            environment_name='mci-inactive-dev',
            environment_id='inactive',
            owner_name='Test',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
            status=TanzuRegistrationStatus.INACTIVE,
        )

        result = async_to_sync(service.check_renewals_needed)()

        # Should find ACTIVE, RENEWAL_FAILED, PENDING_RENEWAL
        self.assertEqual(len(result), 3)
        found_names = [r.environment_name for r in result]
        self.assertIn('mci-active-dev', found_names)
        self.assertIn('mci-failed-dev', found_names)
        self.assertIn('mci-pending-dev', found_names)
        self.assertNotIn('mci-inactive-dev', found_names)

    def test_whitelist_environment_from_dict(self):
        """Test WhitelistEnvironment.from_dict factory method."""
        data = {
            'environmentName': 'mci-test-dev',
            'ownerTeam': 'Test Team',
            'owner': 'Test User',
            'email': 'test@example.com',
            'expires': '2026-12-31',
            'description': 'Test description',
        }

        env = WhitelistEnvironment.from_dict(data)

        self.assertEqual(env.environment_name, 'mci-test-dev')
        self.assertEqual(env.owner_team, 'Test Team')
        self.assertEqual(env.owner, 'Test User')
        self.assertEqual(env.email, 'test@example.com')
        self.assertEqual(env.expires, '2026-12-31')
        self.assertEqual(env.description, 'Test description')

    def test_renewal_result_to_dict(self):
        """Test RenewalResult.to_dict method."""
        result = RenewalResult(
            environment_name='mci-test-dev',
            success=True,
            status='pr_created',
            pr_url='https://github.com/test/pr/1',
            pr_number=1,
            new_expiry='2026-12-31',
        )

        result_dict = result.to_dict()

        self.assertEqual(result_dict['environment_name'], 'mci-test-dev')
        self.assertEqual(result_dict['success'], True)
        self.assertEqual(result_dict['status'], 'pr_created')
        self.assertEqual(result_dict['pr_url'], 'https://github.com/test/pr/1')
        self.assertEqual(result_dict['pr_number'], 1)
        self.assertEqual(result_dict['new_expiry'], '2026-12-31')


class TestTanzuRegistrationModel(TestCase):
    """Test cases for TanzuRegistration model."""

    def test_registration_creation(self):
        """Test that registration can be created with valid data."""
        registration = TanzuRegistration.objects.create(
            environment_name='mci-test-dev',
            environment_id='test',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=30),
        )

        self.assertIsNotNone(registration.id)
        self.assertEqual(registration.status, TanzuRegistrationStatus.ACTIVE)
        self.assertEqual(registration.renewal_count, 0)

    def test_mark_renewal_pending(self):
        """Test mark_renewal_pending method."""
        registration = TanzuRegistration.objects.create(
            environment_name='mci-pending-dev',
            environment_id='pending',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=30),
        )

        registration.mark_renewal_pending()

        registration.refresh_from_db()
        self.assertEqual(registration.status, TanzuRegistrationStatus.PENDING_RENEWAL)

    def test_mark_renewed(self):
        """Test mark_renewed method."""
        registration = TanzuRegistration.objects.create(
            environment_name='mci-renewed-dev',
            environment_id='renewed',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
        )

        new_expiry = date.today() + timedelta(days=65)
        registration.mark_renewed('https://github.com/test/pr/1', new_expiry)

        registration.refresh_from_db()
        self.assertEqual(registration.status, TanzuRegistrationStatus.ACTIVE)
        self.assertEqual(registration.current_expiry, new_expiry)
        self.assertEqual(registration.renewal_count, 1)
        self.assertIsNotNone(registration.last_renewed_at)
        self.assertEqual(registration.last_pr_url, 'https://github.com/test/pr/1')

    def test_deactivate(self):
        """Test deactivate method."""
        registration = TanzuRegistration.objects.create(
            environment_name='mci-deactivate-dev',
            environment_id='deactivate',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=30),
        )

        registration.deactivate()

        registration.refresh_from_db()
        self.assertEqual(registration.status, TanzuRegistrationStatus.INACTIVE)

    def test_string_representation(self):
        """Test __str__ method."""
        registration = TanzuRegistration.objects.create(
            environment_name='mci-str-dev',
            environment_id='str',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=30),
        )

        self.assertEqual(str(registration), 'mci-str-dev (active)')


class TestTanzuRenewalHistoryModel(TestCase):
    """Test cases for TanzuRenewalHistory model."""

    def setUp(self):
        """Set up test registration."""
        self.registration = TanzuRegistration.objects.create(
            environment_name='mci-history-dev',
            environment_id='history',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
        )

    def test_history_creation(self):
        """Test that history can be created with valid data."""
        history = TanzuRenewalHistory.objects.create(
            registration=self.registration,
            previous_expiry=self.registration.current_expiry,
        )

        self.assertIsNotNone(history.id)
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(history.status, TanzuRenewalStatus.PENDING)

    def test_mark_completed(self):
        """Test mark_completed method."""
        history = TanzuRenewalHistory.objects.create(
            registration=self.registration,
            previous_expiry=self.registration.current_expiry,
        )

        new_expiry = date.today() + timedelta(days=65)
        history.mark_completed('https://github.com/test/pr/1', 1, new_expiry)

        history.refresh_from_db()
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(history.status, TanzuRenewalStatus.PR_CREATED)
        self.assertEqual(history.pr_url, 'https://github.com/test/pr/1')
        self.assertEqual(history.pr_number, 1)
        self.assertEqual(history.new_expiry, new_expiry)
        self.assertIsNotNone(history.completed_at)

    def test_mark_failed(self):
        """Test mark_failed method."""
        history = TanzuRenewalHistory.objects.create(
            registration=self.registration,
            previous_expiry=self.registration.current_expiry,
        )

        history.mark_failed('GitHub API error')

        history.refresh_from_db()
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(history.status, TanzuRenewalStatus.FAILED)
        self.assertEqual(history.error_message, 'GitHub API error')
        self.assertIsNotNone(history.completed_at)

    def test_mark_merged(self):
        """Test mark_merged method."""
        history = TanzuRenewalHistory.objects.create(
            registration=self.registration,
            previous_expiry=self.registration.current_expiry,
        )
        history.mark_merged()
        history.refresh_from_db()
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(history.status, TanzuRenewalStatus.PR_MERGED)
        self.assertIsNotNone(history.completed_at)

    def test_mark_closed(self):
        """Test mark_closed method."""
        history = TanzuRenewalHistory.objects.create(
            registration=self.registration,
            previous_expiry=self.registration.current_expiry,
        )
        history.mark_closed()
        history.refresh_from_db()
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(history.status, TanzuRenewalStatus.PR_CLOSED)
        self.assertIsNotNone(history.completed_at)


class TestTanzuAutoRenewalSync(TestCase):
    """Test cases for TanzuAutoRenewalService sync logic."""

    def setUp(self):
        self.service = TanzuAutoRenewalService()
        self.registration = TanzuRegistration.objects.create(
            environment_name='mci-sync-dev',
            environment_id='sync',
            owner_name='Test User',
            owner_email='test@example.com',
            current_expiry=date.today() + timedelta(days=5),
            status=TanzuRegistrationStatus.PENDING_RENEWAL,
        )
        from qm_app.models import TanzuRenewalStatus
        self.history = TanzuRenewalHistory.objects.create(
            registration=self.registration,
            previous_expiry=self.registration.current_expiry,
            status=TanzuRenewalStatus.PR_CREATED,
            pr_number=123,
            new_expiry=date.today() + timedelta(days=65),
            pr_url='https://github.com/test/pr/123'
        )

    @patch.object(TanzuAutoRenewalService, 'github_client')
    def test_sync_pr_status_merged(self, mock_github):
        """Test syncing a merged PR."""
        mock_repo = MagicMock()
        mock_pr = MagicMock()
        mock_pr.merged = True
        mock_pr.state = 'closed'
        mock_repo.get_pull.return_value = mock_pr
        mock_github.get_repo.return_value = mock_repo

        result = async_to_sync(self.service.sync_pr_status)(self.registration)

        self.assertEqual(result, 'merged')
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.status, TanzuRegistrationStatus.ACTIVE)
        self.assertEqual(self.registration.renewal_count, 1)

        self.history.refresh_from_db()
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(self.history.status, TanzuRenewalStatus.PR_MERGED)

    @patch.object(TanzuAutoRenewalService, 'github_client')
    def test_sync_pr_status_closed(self, mock_github):
        """Test syncing a closed (but not merged) PR."""
        mock_repo = MagicMock()
        mock_pr = MagicMock()
        mock_pr.merged = False
        mock_pr.state = 'closed'
        mock_repo.get_pull.return_value = mock_pr
        mock_github.get_repo.return_value = mock_repo

        result = async_to_sync(self.service.sync_pr_status)(self.registration)

        self.assertEqual(result, 'closed')
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.status, TanzuRegistrationStatus.RENEWAL_FAILED)

        self.history.refresh_from_db()
        from qm_app.models import TanzuRenewalStatus
        self.assertEqual(self.history.status, TanzuRenewalStatus.PR_CLOSED)

    @patch.object(TanzuAutoRenewalService, 'github_client')
    def test_sync_pr_status_open(self, mock_github):
        """Test syncing an open PR."""
        mock_repo = MagicMock()
        mock_pr = MagicMock()
        mock_pr.merged = False
        mock_pr.state = 'open'
        mock_repo.get_pull.return_value = mock_pr
        mock_github.get_repo.return_value = mock_repo

        result = async_to_sync(self.service.sync_pr_status)(self.registration)

        self.assertEqual(result, 'open')
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.status, TanzuRegistrationStatus.PENDING_RENEWAL)
