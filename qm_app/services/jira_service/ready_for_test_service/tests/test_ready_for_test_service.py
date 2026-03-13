"""
Unit tests for Ready for Test Defect Monitor Service.

Tests defect search, analysis, and lifecycle management functionality.
"""

import json
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
from qm_app.services.jira_service.ready_for_test_service import ReadyForTestService
from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import (
    DefectAnalysis,
    ReadyForTestDefect,
    DefectSearchResult,
    DefectUpdateResult,
    BatchDefectUpdateResult,
    JiraUser
)
from qm_app.services.jira_service.models.jira_content_models import JiraContentExtraction


@pytest.fixture
def mock_config():
    """Mock configuration."""
    return {
        'base_jql': 'type = Defect AND status != Done',
        'ready_state_field': 'customfield_10091',
        'ready_state_yes_value': 'Yes',
        'ready_state_no_value': 'No',
        'done_status': 'Done',
        'mark_done_comment_template': 'Test Summary: {test_summary}\nTest Results: {test_results}',
        'reopen_comment_template': 'Reason: {reason}\nNext Steps: {next_steps}',
        'cache': {
            'enabled': True,
            'search_ttl': 300,
            'analysis_ttl': 3600,
            'key_prefix': 'ready_for_test:v1'
        },
        'batch_size': 20,
        'max_concurrent_analysis': 3,
        'max_concurrent_updates': 5,
        'llm': {
            'temperature': 0.1,
            'max_tokens': 2000,
            'model': 'gpt-4'
        }
    }


@pytest.fixture
def ready_for_test_service(mock_config):
    """Create ReadyForTestService instance with mocked dependencies."""
    with patch('qm_app.services.jira_service.ready_for_test_service.ConfigurationService') as mock_config_service:
        mock_config_instance = Mock()
        mock_config_instance.get_config.return_value = mock_config
        mock_config_service.return_value = mock_config_instance

        with patch('qm_app.services.jira_service.jira_content_service.LLMService'):
            with patch('qm_app.services.jira_service.jira_content_service.PromptTemplateService'):
                service = ReadyForTestService()
                service.config = mock_config
                return service


@pytest.fixture
def mock_jira_issue():
    """Create mock Jira issue."""
    issue = Mock()
    issue.key = 'BCVE-5106'
    issue.fields.summary = 'Test Defect'
    issue.fields.description = None
    issue.fields.status.name = 'In Progress'
    issue.fields.assignee.displayName = 'John Doe'
    issue.fields.assignee.name = 'jdoe'
    issue.fields.reporter.displayName = 'Jane Smith'
    issue.fields.reporter.name = 'jsmith'
    issue.fields.updated = '2024-01-01T12:00:00.000Z'

    # Mock ready state field
    ready_state_field = Mock()
    ready_state_field.value = 'Yes'
    setattr(issue.fields, 'customfield_10091', ready_state_field)

    return issue


class TestReadyForTestService:
    """Test ReadyForTestService class."""

    @pytest.mark.asyncio
    async def test_search_ready_defects_async_success(self, ready_for_test_service, mock_jira_issue):
        """Test successful defect search."""
        # Mock Jira client search
        mock_jira_client = Mock()
        mock_search = AsyncMock(return_value=[mock_jira_issue])
        mock_jira_client.search_issues = mock_search
        ready_for_test_service.get_jira_service = Mock(return_value=mock_jira_client)

        # Mock cache
        with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_get', return_value=None):
            with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_set'):
                result = await ready_for_test_service.search_ready_defects_async(
                    assignee='currentUser()',
                    ready_state='Yes'
                )

        assert isinstance(result, DefectSearchResult)
        assert result.total_count == 1
        assert len(result.defects) == 1
        assert result.defects[0].issue_key == 'BCVE-5106'
        assert result.defects[0].ready_state == 'Yes'

    @pytest.mark.asyncio
    async def test_search_ready_defects_async_cache_hit(self, ready_for_test_service):
        """Test defect search with cache hit."""
        cached_data = {
            'total_count': 2,
            'defects': [
                {
                    'issue_key': 'BCVE-5106',
                    'summary': 'Test 1',
                    'description': '',
                    'status': 'In Progress',
                    'assignee': 'John Doe',
                    'reporter': 'Jane Smith',
                    'ready_state': 'Yes',
                    'updated_date': '2024-01-01T12:00:00',
                    'jira_url': '',
                    'pr_urls': [],
                    'success': True,
                    'error_message': None
                }
            ]
        }

        with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_get', return_value=cached_data):
            result = await ready_for_test_service.search_ready_defects_async()

        assert result.cache_hit is True
        assert result.total_count == 2

    @pytest.mark.asyncio
    async def test_analyze_defect_async_success(self, ready_for_test_service):
        """Test successful defect analysis."""
        # Mock content extraction
        mock_content = JiraContentExtraction(
            issue_key='BCVE-5106',
            summary='Test Defect',
            description='Test description',
            comments=[],
            pr_urls=[],
            success=True
        )

        # Mock LLM response
        mock_llm_response = {
            'fix_summary': 'Fixed null pointer exception',
            'fix_details': ['Detail 1', 'Detail 2'],
            'influence_summary': 'Affects authentication module',
            'influenced_areas': ['Login', 'Session'],
            'test_suggestions': ['Test case 1', 'Test case 2'],
            'test_focus_areas': ['Authentication', 'Session management']
        }

        with patch.object(ready_for_test_service, 'extract_jira_content_async', return_value=mock_content):
            with patch.object(ready_for_test_service, 'prompt_service') as mock_prompt:
                with patch.object(ready_for_test_service, 'llm_service') as mock_llm:
                    mock_chain = Mock()
                    mock_prompt.load_prompt_template.return_value = mock_chain
                    mock_llm.get_llm.return_value = Mock()
                    mock_llm.async_cached_chain_invoke = AsyncMock(return_value=mock_llm_response)

                    with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_get', return_value=None):
                        with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_set'):
                            analysis = await ready_for_test_service.analyze_defect_async('BCVE-5106')

        assert isinstance(analysis, DefectAnalysis)
        assert analysis.issue_key == 'BCVE-5106'
        assert analysis.fix_summary == 'Fixed null pointer exception'
        assert len(analysis.test_suggestions) == 2
        assert analysis.success is True

    @pytest.mark.asyncio
    async def test_analyze_defect_async_cache_hit(self, ready_for_test_service):
        """Test defect analysis with cache hit."""
        cached_analysis = {
            'issue_key': 'BCVE-5106',
            'summary': 'Test',
            'fix_summary': 'Cached fix',
            'fix_details': [],
            'influence_summary': '',
            'influenced_areas': [],
            'test_suggestions': [],
            'test_focus_areas': [],
            'pr_count': 0,
            'comment_count': 0,
            'success': True,
            'error_message': None,
            'timestamp': datetime.now().isoformat()
        }

        with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_get', return_value=cached_analysis):
            analysis = await ready_for_test_service.analyze_defect_async('BCVE-5106')

        assert analysis.fix_summary == 'Cached fix'

    @pytest.mark.asyncio
    async def test_analyze_defect_async_extraction_failure(self, ready_for_test_service):
        """Test defect analysis when extraction fails."""
        mock_content = JiraContentExtraction(
            issue_key='BCVE-5106',
            summary='',
            description='',
            comments=[],
            pr_urls=[],
            success=False,
            error_message='Issue not found'
        )

        with patch.object(ready_for_test_service, 'extract_jira_content_async', return_value=mock_content):
            analysis = await ready_for_test_service.analyze_defect_async('BCVE-5106')

        assert analysis.success is False
        assert analysis.error_message == 'Issue not found'

    @pytest.mark.asyncio
    async def test_analyze_defects_batch_async(self, ready_for_test_service):
        """Test batch defect analysis."""
        mock_content = JiraContentExtraction(
            issue_key='BCVE-5106',
            summary='Test',
            description='Desc',
            comments=[],
            pr_urls=[],
            success=True
        )

        mock_llm_response = {
            'fix_summary': 'Fixed',
            'fix_details': [],
            'influence_summary': '',
            'influenced_areas': [],
            'test_suggestions': [],
            'test_focus_areas': []
        }

        with patch.object(ready_for_test_service, 'extract_jira_content_async', return_value=mock_content):
            with patch.object(ready_for_test_service, 'prompt_service'):
                with patch.object(ready_for_test_service, 'llm_service') as mock_llm:
                    mock_llm.get_llm.return_value = Mock()
                    mock_llm.async_cached_chain_invoke = AsyncMock(return_value=mock_llm_response)

                    with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_get', return_value=None):
                        with patch('qm_app.services.jira_service.ready_for_test_service.safe_cache_set'):
                            analyses = await ready_for_test_service.analyze_defects_batch_async(
                                ['BCVE-5106', 'BCVE-5107']
                            )

        assert len(analyses) == 2
        assert all(isinstance(a, DefectAnalysis) for a in analyses)

    @pytest.mark.asyncio
    async def test_mark_defects_done_batch_async(self, ready_for_test_service):
        """Test batch mark defects as done."""
        updates = [
            {'issue_key': 'BCVE-5106', 'test_summary': 'Tested', 'test_results': 'Passed'},
            {'issue_key': 'BCVE-5107', 'test_summary': 'Tested', 'test_results': 'Passed'}
        ]

        mock_result = DefectUpdateResult(
            issue_key='BCVE-5106',
            operation='mark_done',
            success=True,
            status_updated=True,
            comment_added=True
        )

        with patch('qm_app.services.jira_service.ready_for_test_service.JiraUpdateService') as mock_update_service:
            mock_service_instance = Mock()
            mock_service_instance.mark_defect_done_async = AsyncMock(return_value=mock_result)
            mock_update_service.return_value = mock_service_instance

            result = await ready_for_test_service.mark_defects_done_batch_async(updates)

        assert isinstance(result, BatchDefectUpdateResult)
        assert result.total_count == 2
        assert result.successful_count == 2

    @pytest.mark.asyncio
    async def test_reopen_defects_batch_async(self, ready_for_test_service):
        """Test batch reopen defects."""
        updates = [
            {'issue_key': 'BCVE-5106', 'reason': 'Still broken', 'next_steps': 'Fix'},
            {'issue_key': 'BCVE-5107', 'reason': 'Still broken', 'next_steps': 'Fix'}
        ]

        mock_result = DefectUpdateResult(
            issue_key='BCVE-5106',
            operation='reopen',
            success=True,
            comment_added=True,
            ready_state_updated=True,
            assignee_updated=True
        )

        with patch('qm_app.services.jira_service.ready_for_test_service.JiraUpdateService') as mock_update_service:
            mock_service_instance = Mock()
            mock_service_instance.reopen_defect_async = AsyncMock(return_value=mock_result)
            mock_update_service.return_value = mock_service_instance

            result = await ready_for_test_service.reopen_defects_batch_async(updates)

        assert isinstance(result, BatchDefectUpdateResult)
        assert result.total_count == 2
        assert result.successful_count == 2


class TestJiraBaseServiceMethods:
    """Test JiraBaseService methods for ready-for-test functionality."""

    @pytest.fixture
    def jira_base_service(self):
        """Create JiraBaseService instance with mocked Jira client."""
        with patch('qm_app.services.jira_service.jira_base_service.JIRA'):
            from qm_app.services.jira_service.jira_base_service import JiraBaseService
            service = JiraBaseService()
            return service

    def test_search_user_success_by_email(self, jira_base_service):
        """Test successful user search by email."""
        mock_user = Mock()
        mock_user.accountId = 'account-1'
        mock_user.name = None
        mock_user.displayName = 'John Doe'
        mock_user.emailAddress = 'john@example.com'

        jira_base_service._jira.search_users = Mock(return_value=[mock_user])

        user = jira_base_service.search_user('john@example.com')

        assert user is not None
        assert user.account_id == 'account-1'
        assert user.display_name == 'John Doe'
        assert user.email_address == 'john@example.com'

    def test_search_user_success_by_username(self, jira_base_service):
        """Test successful user search by username."""
        mock_user = Mock()
        mock_user.accountId = None
        mock_user.name = 'jdoe'
        mock_user.displayName = 'John Doe'
        mock_user.emailAddress = 'john@example.com'

        jira_base_service._jira.search_users = Mock(return_value=[mock_user])

        user = jira_base_service.search_user('jdoe')

        assert user is not None
        assert user.username == 'jdoe'
        assert user.display_name == 'John Doe'

    def test_search_user_not_found(self, jira_base_service):
        """Test user search when no user is found."""
        jira_base_service._jira.search_users = Mock(return_value=[])

        user = jira_base_service.search_user('nonexistent@example.com')

        assert user is None

    def test_search_user_empty_query(self, jira_base_service):
        """Test user search with empty query."""
        user = jira_base_service.search_user('')

        assert user is None

    def test_get_assignee_history_success(self, jira_base_service):
        """Test successful assignee history retrieval."""
        mock_history = Mock()
        mock_history.created = '2024-01-01T12:00:00.000Z'

        mock_item = Mock()
        mock_item.field = 'assignee'
        mock_item.fromString = 'old-user'
        mock_item.toString = 'new-user'

        mock_history.items = [mock_item]

        mock_changelog = Mock()
        mock_changelog.histories = [mock_history]

        mock_issue = Mock()
        mock_issue.changelog = mock_changelog

        jira_base_service._jira.issue = Mock(return_value=mock_issue)

        history = jira_base_service.get_assignee_history('BCVE-5106')

        assert len(history) == 1
        assert history[0]['from'] == 'old-user'
        assert history[0]['to'] == 'new-user'

    def test_get_previous_assignee_identifier_success(self, jira_base_service):
        """Test successful previous assignee retrieval."""
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser

        history = [
            {'from': 'user-1', 'to': 'user-2', 'when': datetime(2024, 1, 1)},
            {'from': 'user-2', 'to': 'user-3', 'when': datetime(2024, 1, 2)}
        ]

        mock_user = JiraUser(
            account_id='user-2-account',
            username='user-2',
            display_name='User Two',
            email_address='user2@example.com'
        )

        with patch.object(jira_base_service, 'get_assignee_history', return_value=history), \
                patch.object(jira_base_service, 'search_user', return_value=mock_user):
            prev_assignee = jira_base_service.get_previous_assignee_identifier('BCVE-5106')

        assert prev_assignee is not None
        assert isinstance(prev_assignee, JiraUser)
        assert prev_assignee.username == 'user-2'
        assert prev_assignee.identifier_for_jql == 'user-2'

    def test_get_previous_assignee_identifier_none_from(self, jira_base_service):
        """Test previous assignee when last change has from=None."""
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser

        history = [
            {'from': 'user-1', 'to': 'user-2', 'when': datetime(2024, 1, 1)},
            {'from': None, 'to': 'user-3', 'when': datetime(2024, 1, 2)}
        ]

        mock_user = JiraUser(
            account_id='user-1-account',
            username='user-1',
            display_name='User One',
            email_address='user1@example.com'
        )

        with patch.object(jira_base_service, 'get_assignee_history', return_value=history), \
                patch.object(jira_base_service, 'search_user', return_value=mock_user):
            prev_assignee = jira_base_service.get_previous_assignee_identifier('BCVE-5106')

        assert prev_assignee is not None
        assert isinstance(prev_assignee, JiraUser)
        assert prev_assignee.username == 'user-1'
        assert prev_assignee.identifier_for_jql == 'user-1'

    def test_get_previous_assignee_identifier_user_not_found(self, jira_base_service):
        """Test previous assignee when user cannot be found."""
        history = [
            {'from': 'user-1', 'to': 'user-2', 'when': datetime(2024, 1, 1)},
            {'from': 'user-2', 'to': 'user-3', 'when': datetime(2024, 1, 2)}
        ]

        with patch.object(jira_base_service, 'get_assignee_history', return_value=history), \
                patch.object(jira_base_service, 'search_user', return_value=None):
            prev_assignee = jira_base_service.get_previous_assignee_identifier('BCVE-5106')

        assert prev_assignee is None

    def test_reassign_issue_success(self, jira_base_service):
        """Test successful issue reassignment."""
        mock_issue = Mock()
        mock_issue.update = Mock()
        jira_base_service._jira.issue = Mock(return_value=mock_issue)

        result = jira_base_service.reassign_issue('BCVE-5106', 'user-account-id')

        assert result is True
        mock_issue.update.assert_called_once()

    def test_reassign_issue_fallback(self, jira_base_service):
        """Test issue reassignment with fallback to name format."""
        mock_issue = Mock()
        mock_issue.update = Mock(side_effect=[Exception('Error'), None])
        jira_base_service._jira.issue = Mock(return_value=mock_issue)

        result = jira_base_service.reassign_issue('BCVE-5106', 'username')

        assert result is True
        assert mock_issue.update.call_count == 2


class TestJiraUpdateServiceMethods:
    """Test JiraUpdateService methods for ready-for-test functionality."""

    @pytest.fixture
    def jira_update_service(self):
        """Create JiraUpdateService instance with mocked dependencies."""
        with patch('qm_app.services.jira_service.jira_update_service.JiraService.__init__'):
            from qm_app.services.jira_service.jira_update_service import JiraUpdateService
            service = JiraUpdateService()
            service.logger = Mock()
            return service

    @pytest.mark.asyncio
    async def test_mark_defect_done_async_success(self, jira_update_service):
        """Test successful mark defect as done."""
        mock_config = {
            'mark_done_comment_template': 'Summary: {test_summary}\nResults: {test_results}',
            'done_status': 'Done'
        }

        mock_issue = Mock()
        mock_issue.update = Mock()
        mock_jira_client = Mock()
        mock_jira_client.issue = Mock(return_value=mock_issue)

        jira_update_service.get_jira_service = Mock(return_value=mock_jira_client)
        jira_update_service.add_comment_async = AsyncMock(return_value=True)

        with patch('qm_app.services.jira_service.jira_update_service.ConfigurationService') as mock_config_service:
            mock_config_instance = Mock()
            mock_config_instance.get_config.return_value = mock_config
            mock_config_service.return_value = mock_config_instance

            with patch('qm_app.services.jira_service.jira_update_service.sync_to_async') as mock_sync:
                mock_sync.return_value = AsyncMock()

                result = await jira_update_service.mark_defect_done_async(
                    'BCVE-5106',
                    'Tested successfully',
                    'All tests passed'
                )

        assert isinstance(result, DefectUpdateResult)
        assert result.success is True
        assert result.status_updated is True
        assert result.comment_added is True

    @pytest.mark.asyncio
    async def test_reopen_defect_async_success(self, jira_update_service):
        """Test successful defect reopening."""
        mock_config = {
            'reopen_comment_template': 'Reason: {reason}\nSteps: {next_steps}',
            'ready_state_field': 'customfield_10091',
            'ready_state_no_value': 'No'
        }

        mock_issue = Mock()
        mock_issue.update = Mock()
        mock_jira_client = Mock()
        mock_jira_client.issue = Mock(return_value=mock_issue)

        jira_update_service.get_jira_service = Mock(return_value=mock_jira_client)
        jira_update_service.add_comment_async = AsyncMock(return_value=True)

        # Mock the parent class methods that are called via super()
        from qm_app.services.jira_service.ready_for_test_service.models.ready_for_test_models import JiraUser

        mock_prev_user = JiraUser(
            account_id='prev-user-account',
            username='prev-user',
            display_name='Previous User',
            email_address='prev@example.com'
        )

        with patch('qm_app.services.jira_service.jira_base_service.JiraBaseService.get_previous_assignee_identifier', return_value=mock_prev_user):
            with patch('qm_app.services.jira_service.jira_base_service.JiraBaseService.reassign_issue', return_value=True):
                with patch('qm_app.services.jira_service.jira_update_service.ConfigurationService') as mock_config_service:
                    mock_config_instance = Mock()
                    mock_config_instance.get_config.return_value = mock_config
                    mock_config_service.return_value = mock_config_instance

                    result = await jira_update_service.reopen_defect_async(
                        'BCVE-5106',
                        'Still broken',
                        'Investigate further',
                        reassign_to_previous=True
                    )

        assert isinstance(result, DefectUpdateResult)
        assert result.success is True
        assert result.comment_added is True
        assert result.ready_state_updated is True


class TestAPIViews:
    """Test API view functions."""

    @pytest.fixture
    def mock_request(self):
        """Create mock Django request."""
        request = Mock()
        request.GET = {}
        request.body = b'{}'
        return request

    @pytest.mark.asyncio
    async def test_search_user_view_success_by_email(self, mock_request):
        """Test successful user search by email API."""
        mock_request.GET = {'query': 'john@example.com'}
        mock_user = JiraUser(account_id='acc-1', username=None, display_name='John', email_address='john@example.com')

        with patch('qm_app.views.jira_views.ready_for_test_views.JiraBaseService') as mock_base:
            mock_service = Mock()
            mock_service.search_user.return_value = mock_user
            mock_base.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import search_user_view
            response = await search_user_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data['displayName'] == 'John'
        assert data['emailAddress'] == 'john@example.com'

    @pytest.mark.asyncio
    async def test_search_user_view_success_by_username(self, mock_request):
        """Test successful user search by username API."""
        mock_request.GET = {'query': 'jdoe'}
        mock_user = JiraUser(account_id=None, username='jdoe', display_name='John Doe', email_address='john@example.com')

        with patch('qm_app.views.jira_views.ready_for_test_views.JiraBaseService') as mock_base:
            mock_service = Mock()
            mock_service.search_user.return_value = mock_user
            mock_base.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import search_user_view
            response = await search_user_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data['username'] == 'jdoe'
        assert data['displayName'] == 'John Doe'

    @pytest.mark.asyncio
    async def test_search_user_view_missing_query(self, mock_request):
        """Test user search API with missing query parameter."""
        mock_request.GET = {}

        from qm_app.views.jira_views.ready_for_test_views import search_user_view
        response = await search_user_view(mock_request)

        assert response.status_code == 400
        data = json.loads(response.content)
        assert 'error' in data
        assert 'query' in data['error'].lower()

    @pytest.mark.asyncio
    async def test_search_user_view_not_found(self, mock_request):
        """Test user search API when user is not found."""
        mock_request.GET = {'query': 'nonexistent@example.com'}

        with patch('qm_app.views.jira_views.ready_for_test_views.JiraBaseService') as mock_base:
            mock_service = Mock()
            mock_service.search_user.return_value = None
            mock_base.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import search_user_view
            response = await search_user_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data is None

    @pytest.mark.asyncio
    async def test_search_ready_defects_view_success(self, mock_request):
        """Test successful defect search API."""
        mock_request.GET = {'assignee': 'currentUser()', 'ready_state': 'Yes'}

        mock_result = DefectSearchResult(
            total_count=1,
            defects=[
                ReadyForTestDefect(
                    issue_key='BCVE-5106',
                    summary='Test',
                    description='Desc',
                    status='In Progress',
                    assignee='John',
                    reporter='Jane',
                    ready_state='Yes',
                    updated_date=datetime.now()
                )
            ],
            jql_query='test query'
        )

        with patch('qm_app.views.jira_views.ready_for_test_views.ReadyForTestService') as mock_service_class:
            mock_service = Mock()
            mock_service.search_ready_defects_async = AsyncMock(return_value=mock_result)
            mock_service_class.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import search_ready_defects_view
            response = await search_ready_defects_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data['total_count'] == 1

    @pytest.mark.asyncio
    async def test_analyze_defect_view_success(self, mock_request):
        """Test successful defect analysis API."""
        mock_request.body = json.dumps({'issue_key': 'BCVE-5106', 'use_cache': True}).encode()

        mock_analysis = DefectAnalysis(
            issue_key='BCVE-5106',
            summary='Test',
            fix_summary='Fixed',
            influence_summary='Affects auth',
            test_suggestions=['Test 1'],
            pr_count=0,
            comment_count=0,
            success=True
        )

        with patch('qm_app.views.jira_views.ready_for_test_views.ReadyForTestService') as mock_service_class:
            mock_service = Mock()
            mock_service.analyze_defect_async = AsyncMock(return_value=mock_analysis)
            mock_service_class.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import analyze_defect_view
            response = await analyze_defect_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data['issue_key'] == 'BCVE-5106'
        assert data['success'] is True

    @pytest.mark.asyncio
    async def test_analyze_defect_view_missing_key(self, mock_request):
        """Test defect analysis API with missing issue_key."""
        mock_request.body = json.dumps({'use_cache': True}).encode()

        from qm_app.views.jira_views.ready_for_test_views import analyze_defect_view
        response = await analyze_defect_view(mock_request)

        assert response.status_code == 400
        data = json.loads(response.content)
        assert 'error' in data

    @pytest.mark.asyncio
    async def test_mark_defect_done_view_success(self, mock_request):
        """Test successful mark defect as done API."""
        mock_request.body = json.dumps({
            'issue_key': 'BCVE-5106',
            'test_summary': 'Tested',
            'test_results': 'Passed'
        }).encode()

        mock_result = DefectUpdateResult(
            issue_key='BCVE-5106',
            operation='mark_done',
            success=True,
            status_updated=True,
            comment_added=True
        )

        with patch('qm_app.views.jira_views.ready_for_test_views.JiraUpdateService') as mock_update_service_class:
            mock_service = Mock()
            mock_service.mark_defect_done_async = AsyncMock(return_value=mock_result)
            mock_update_service_class.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import mark_defect_done_view
            response = await mark_defect_done_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data['success'] is True
        assert data['operation'] == 'mark_done'

    @pytest.mark.asyncio
    async def test_reopen_defect_view_success(self, mock_request):
        """Test successful defect reopen API."""
        mock_request.body = json.dumps({
            'issue_key': 'BCVE-5106',
            'reason': 'Still broken',
            'next_steps': 'Fix',
            'reassign_to_previous': True
        }).encode()

        mock_result = DefectUpdateResult(
            issue_key='BCVE-5106',
            operation='reopen',
            success=True,
            comment_added=True,
            ready_state_updated=True,
            assignee_updated=True
        )

        with patch('qm_app.views.jira_views.ready_for_test_views.JiraUpdateService') as mock_update_service_class:
            mock_service = Mock()
            mock_service.reopen_defect_async = AsyncMock(return_value=mock_result)
            mock_update_service_class.return_value = mock_service

            from qm_app.views.jira_views.ready_for_test_views import reopen_defect_view
            response = await reopen_defect_view(mock_request)

        assert response.status_code == 200
        data = json.loads(response.content)
        assert data['success'] is True
        assert data['operation'] == 'reopen'
        assert data['assignee_updated'] is True
