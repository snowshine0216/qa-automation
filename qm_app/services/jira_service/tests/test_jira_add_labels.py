# qm_app/services/jira_service/tests/test_jira_add_labels.py
"""
Unit tests for adding labels to Jira issues.

Tests the add_labels_async() and add_labels_batch_async() methods
in JiraUpdateService.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch


class TestJiraAddLabels:
    """Tests for adding labels to Jira issues."""

    @pytest.fixture
    def jira_update_service(self):
        """Create JiraUpdateService instance with mocked Jira client."""
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService

        service = JiraUpdateService()
        service.get_jira_service = MagicMock()
        return service

    @pytest.mark.asyncio
    async def test_add_multiple_labels_success(self, jira_update_service):
        """Test successfully adding multiple labels to an issue."""
        # Mock issue with no existing labels
        mock_issue = MagicMock()
        mock_issue.fields.labels = []
        mock_issue.update = MagicMock()

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()

            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['xuyin_q1_rca', 'high_priority']
            )

        assert result == ['xuyin_q1_rca', 'high_priority']

    @pytest.mark.asyncio
    async def test_add_labels_some_already_exist(self, jira_update_service):
        """Test adding labels when some already exist."""
        # Mock issue with existing label
        mock_issue = MagicMock()
        mock_issue.fields.labels = ['xuyin_q1_rca', 'other_label']
        mock_issue.update = MagicMock()

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()

            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['xuyin_q1_rca', 'high_priority']  # xuyin_q1_rca already exists
            )

        # Should only return the newly added label
        assert result == ['high_priority']

    @pytest.mark.asyncio
    async def test_add_labels_all_already_exist(self, jira_update_service):
        """Test adding labels that all already exist."""
        # Mock issue with existing labels
        mock_issue = MagicMock()
        mock_issue.fields.labels = ['xuyin_q1_rca', 'high_priority']

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        result = await jira_update_service.add_labels_async(
            issue_key='BCVE-5106',
            labels=['xuyin_q1_rca', 'high_priority']
        )

        # Should return empty list (no new labels added)
        assert result == []

    @pytest.mark.asyncio
    async def test_add_labels_empty_list(self, jira_update_service):
        """Test adding empty labels list returns empty list."""
        result = await jira_update_service.add_labels_async(
            issue_key='BCVE-5106',
            labels=[]
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_add_labels_preserves_existing(self, jira_update_service):
        """Test adding labels preserves existing labels."""
        # Mock issue with existing labels
        mock_issue = MagicMock()
        mock_issue.fields.labels = ['existing_label_1', 'existing_label_2']
        mock_issue.update = MagicMock()

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_update = AsyncMock()
            mock_sync.return_value = mock_update

            await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['new_label_1', 'new_label_2']
            )

            # Verify the update was called with all labels
            mock_update.assert_called_once()
            call_kwargs = mock_update.call_args[1]
            labels = call_kwargs['fields']['labels']
            assert 'existing_label_1' in labels
            assert 'existing_label_2' in labels
            assert 'new_label_1' in labels
            assert 'new_label_2' in labels

    @pytest.mark.asyncio
    async def test_add_labels_jira_error(self, jira_update_service):
        """Test handling Jira API error."""
        jira_update_service.get_jira_service.return_value.issue.side_effect = Exception("Jira error")

        result = await jira_update_service.add_labels_async(
            issue_key='BCVE-5106',
            labels=['xuyin_q1_rca', 'high_priority']
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_add_labels_strips_whitespace(self, jira_update_service):
        """Test that labels with whitespace are trimmed."""
        mock_issue = MagicMock()
        mock_issue.fields.labels = []
        mock_issue.update = MagicMock()

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_update = AsyncMock()
            mock_sync.return_value = mock_update

            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['  label1  ', ' label2 ']
            )

            # Labels should be trimmed
            assert result == ['label1', 'label2']

    @pytest.mark.asyncio
    async def test_add_labels_ignores_empty_strings(self, jira_update_service):
        """Test that empty strings in labels list are ignored."""
        mock_issue = MagicMock()
        mock_issue.fields.labels = []
        mock_issue.update = MagicMock()

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_update = AsyncMock()
            mock_sync.return_value = mock_update

            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['label1', '', '  ', 'label2']
            )

            assert result == ['label1', 'label2']

    @pytest.mark.asyncio
    async def test_add_labels_none_labels_field(self, jira_update_service):
        """Test handling issue with None labels field."""
        mock_issue = MagicMock()
        mock_issue.fields.labels = None
        mock_issue.update = MagicMock()

        jira_update_service.get_jira_service.return_value.issue.return_value = mock_issue

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()

            result = await jira_update_service.add_labels_async(
                issue_key='BCVE-5106',
                labels=['new_label']
            )

        assert result == ['new_label']


class TestJiraAddLabelsBatch:
    """Tests for batch adding labels to Jira issues."""

    @pytest.fixture
    def jira_update_service(self):
        """Create JiraUpdateService instance with mocked Jira client."""
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService

        service = JiraUpdateService()
        service.get_jira_service = MagicMock()
        return service

    @pytest.mark.asyncio
    async def test_batch_add_labels_success(self, jira_update_service):
        """Test successfully adding labels to multiple issues in batch."""
        # Create mock issues
        mock_issue_1 = MagicMock()
        mock_issue_1.fields.labels = []
        mock_issue_1.update = MagicMock()

        mock_issue_2 = MagicMock()
        mock_issue_2.fields.labels = []
        mock_issue_2.update = MagicMock()

        # Configure mock to return different issues based on key
        def mock_issue_lookup(key):
            if key == 'BCVE-5106':
                return mock_issue_1
            return mock_issue_2

        jira_update_service.get_jira_service.return_value.issue.side_effect = mock_issue_lookup

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()

            updates = [
                ('BCVE-5106', ['label1', 'label2']),
                ('BCVE-5107', ['label3']),
            ]

            result = await jira_update_service.add_labels_batch_async(updates)

        assert 'BCVE-5106' in result
        assert 'BCVE-5107' in result
        assert result['BCVE-5106'] == ['label1', 'label2']
        assert result['BCVE-5107'] == ['label3']

    @pytest.mark.asyncio
    async def test_batch_add_labels_partial_failure(self, jira_update_service):
        """Test batch add with partial failures."""
        # First issue succeeds, second fails
        mock_issue_1 = MagicMock()
        mock_issue_1.fields.labels = []
        mock_issue_1.update = MagicMock()

        def mock_issue_lookup(key):
            if key == 'BCVE-5106':
                return mock_issue_1
            raise Exception("Jira API error")

        jira_update_service.get_jira_service.return_value.issue.side_effect = mock_issue_lookup

        with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
            mock_sync.return_value = AsyncMock()

            updates = [
                ('BCVE-5106', ['label1']),
                ('BCVE-5107', ['label2']),
            ]

            result = await jira_update_service.add_labels_batch_async(updates)

        assert result['BCVE-5106'] == ['label1']
        assert result['BCVE-5107'] == []  # Failed, returns empty list

    @pytest.mark.asyncio
    async def test_batch_add_labels_empty_updates(self, jira_update_service):
        """Test batch add with empty updates list."""
        result = await jira_update_service.add_labels_batch_async([])
        assert result == {}
