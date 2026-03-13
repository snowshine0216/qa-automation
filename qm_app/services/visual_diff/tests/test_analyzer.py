"""
Unit tests for VisualDiffAnalyzer

Tests the main analysis workflow including:
- Initialization
- Celery progress tracking
- Image conversion with progress callbacks
- AI analysis without DB save (Two-Phase Save Phase 1)
- Report generation and saving (Two-Phase Save Phase 2)
- Error handling
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.visual_diff.data_model import (
    JenkinsCredentials,
    TestGroup,
    TestCase,
    ImageModel,
    GroupAnalysisResult,
    AnalysisResult
)


@pytest.fixture
def mock_credentials():
    """Fixture for Jenkins credentials"""
    return JenkinsCredentials(
        username="test_user",
        password="test_token"
    )


@pytest.fixture
def mock_test_groups():
    """Fixture for test groups data"""
    return [
        TestGroup(
            group_name="Job1",
            group_url="http://jenkins/job/Job1",
            test_cases=[
                TestCase(
                    test_id="Test1",
                    scenario="Test Scenario 1",
                    test_url="http://jenkins/job1/test1",
                    match_result="Fail",
                    compare_result="Fail",
                    images=[
                        ImageModel(
                            screenshot_name="screenshot1.png",
                            baseline_image_url="http://jenkins/job1/test1/baseline.png",
                            current_image_url="http://jenkins/job1/test1/current.png",
                            mismatch_image_url="http://jenkins/job1/test1/mismatch.png"
                        )
                    ]
                ),
                TestCase(
                    test_id="Test2",
                    scenario="Test Scenario 2",
                    test_url="http://jenkins/job1/test2",
                    match_result="Fail",
                    compare_result="Fail",
                    images=[
                        ImageModel(
                            screenshot_name="screenshot2.png",
                            baseline_image_url="http://jenkins/job1/test2/baseline.png",
                            current_image_url="http://jenkins/job1/test2/current.png",
                            mismatch_image_url="http://jenkins/job1/test2/mismatch.png"
                        )
                    ]
                )
            ]
        ),
        TestGroup(
            group_name="Job2",
            group_url="http://jenkins/job/Job2",
            test_cases=[
                TestCase(
                    test_id="Test3",
                    scenario="Test Scenario 3",
                    test_url="http://jenkins/job2/test3",
                    match_result="Fail",
                    compare_result="Fail",
                    images=[
                        ImageModel(
                            screenshot_name="screenshot3.png",
                            baseline_image_url="http://jenkins/job2/test3/baseline.png",
                            current_image_url="http://jenkins/job2/test3/current.png",
                            mismatch_image_url="http://jenkins/job2/test3/mismatch.png"
                        )
                    ]
                )
            ]
        )
    ]


@pytest.fixture
def mock_celery_task():
    """Fixture for Celery task instance"""
    task = Mock()
    task.request = Mock()
    task.request.id = "test-task-123"
    task.update_state = Mock()
    return task


class TestVisualDiffAnalyzerInit:
    """Tests for VisualDiffAnalyzer initialization"""

    def test_init_default_params(self):
        """Test initialization with default parameters"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test"
        )

        assert analyzer.jenkins_url == "http://jenkins.example.com/view/test"
        assert analyzer.credentials is None
        assert analyzer.cache_enabled is True
        assert analyzer.concurrency_limit == 10
        assert analyzer.vision_model == "qwen/qwen3-vl-8b-instruct"
        assert analyzer.celery_task is None
        assert analyzer.task_id is not None

    def test_init_with_credentials(self, mock_credentials):
        """Test initialization with credentials"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            credentials=mock_credentials
        )

        assert analyzer.credentials == mock_credentials

    def test_init_with_celery_task(self, mock_celery_task):
        """Test initialization with Celery task"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task,
            task_id="custom-task-id"
        )

        assert analyzer.celery_task == mock_celery_task
        assert analyzer.task_id == "custom-task-id"

    def test_init_with_custom_params(self):
        """Test initialization with custom parameters"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            cache_enabled=False,
            concurrency_limit=5,
            vision_model="mistralai/mistral-small-3.1-24b-instruct"
        )

        assert analyzer.cache_enabled is False
        assert analyzer.concurrency_limit == 5
        assert analyzer.vision_model == "mistralai/mistral-small-3.1-24b-instruct"


class TestVisualDiffAnalyzerProgressTracking:
    """Tests for Celery progress tracking"""

    def test_update_celery_progress_with_task(self, mock_celery_task):
        """Test progress update with Celery task"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        analyzer._update_celery_progress("Test message", 50)

        mock_celery_task.update_state.assert_called_once_with(
            state='PROGRESS',
            meta={
                'progress': 50,
                'message': "Test message"
            }
        )

    def test_update_celery_progress_without_task(self):
        """Test progress update without Celery task (should not raise error)"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test"
        )

        # Should not raise any exception
        analyzer._update_celery_progress("Test message", 50)

    def test_update_celery_progress_with_custom_state(self, mock_celery_task):
        """Test progress update with custom state"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        analyzer._update_celery_progress("Task failed", 0, state='FAILURE')

        mock_celery_task.update_state.assert_called_once_with(
            state='FAILURE',
            meta={
                'progress': 0,
                'message': "Task failed"
            }
        )


class TestVisualDiffAnalyzerWorkflow:
    """Tests for the complete analysis workflow"""

    @pytest.mark.asyncio
    async def test_analyze_no_test_groups(self, mock_celery_task):
        """Test analysis when no test groups are found"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        # Mock scraper to return empty list
        analyzer.scraper = AsyncMock()
        analyzer.scraper.scrape_test_report_grouped = AsyncMock(return_value=[])

        result = await analyzer.analyze()

        assert result['status'] == 'no_tests_found'
        assert result['test_groups'] == 0
        assert result['total_tests'] == 0

        # Verify failure state was set
        mock_celery_task.update_state.assert_called()
        failure_call = [call for call in mock_celery_task.update_state.call_args_list
                        if call[1].get('state') == 'FAILURE']
        assert len(failure_call) > 0

    @pytest.mark.asyncio
    async def test_analyze_success_workflow(self, mock_test_groups, mock_celery_task):
        """Test successful analysis workflow with Two-Phase Save"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        # Mock scraper
        analyzer.scraper = AsyncMock()
        analyzer.scraper.scrape_test_report_grouped = AsyncMock(return_value=mock_test_groups)

        # Mock converter
        analyzer.converter = AsyncMock()
        analyzer.converter.convert_batch_group_images = AsyncMock(
            return_value=mock_test_groups
        )

        # Mock processor - use test_group and test_case per data_model.py
        mock_group_results = [
            GroupAnalysisResult(
                test_group=mock_test_groups[0],
                analysis_results=[
                    AnalysisResult(test_case=mock_test_groups[0].test_cases[0], image_results=[]),
                    AnalysisResult(test_case=mock_test_groups[0].test_cases[1], image_results=[])
                ]
            ),
            GroupAnalysisResult(
                test_group=mock_test_groups[1],
                analysis_results=[
                    AnalysisResult(test_case=mock_test_groups[1].test_cases[0], image_results=[])
                ]
            )
        ]
        analyzer.processor = AsyncMock()
        analyzer.processor.process_test_groups = AsyncMock(return_value=mock_group_results)

        # Mock report generator
        mock_summary = Mock()
        mock_summary.failed_tests = 2
        mock_summary.passed_tests = 1
        mock_summary.total_differences = 5
        analyzer.report_generator = AsyncMock()
        analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=mock_summary)
        analyzer.report_generator.close = AsyncMock()

        # Mock database save functions (patch db_utils where they're imported from)
        with patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db') as mock_save_report, \
                patch('qm_app.services.visual_diff.db_utils.batch_save_analysis_results') as mock_batch_save:

            mock_save_report.return_value = 123  # report_id
            mock_batch_save.return_value = 3  # saved_count

            result = await analyzer.analyze(max_jobs=2)

        # Verify workflow steps
        analyzer.scraper.scrape_test_report_grouped.assert_called_once_with(
            view_url="http://jenkins.example.com/view/test",
            max_jobs=2
        )

        analyzer.converter.convert_batch_group_images.assert_called_once()

        # Verify Two-Phase Save: Phase 1 - Process without saving
        analyzer.processor.process_test_groups.assert_called_once()
        call_kwargs = analyzer.processor.process_test_groups.call_args[1]
        assert call_kwargs['cache_enabled'] is True
        assert call_kwargs['save_to_db'] is False
        assert 'progress_callback' in call_kwargs

        # Verify Two-Phase Save: Phase 2 - Save report then batch save tests
        mock_save_report.assert_called_once()
        mock_batch_save.assert_called_once()

        # Verify result structure
        assert result['status'] == 'success'
        assert result['report_id'] == 123
        assert result['saved_count'] == 3
        assert 'summary_report' in result
        assert 'group_analysis_results' in result

        # Verify progress updates were called
        assert mock_celery_task.update_state.call_count > 0

    @pytest.mark.asyncio
    async def test_analyze_db_save_failure(self, mock_test_groups, mock_celery_task):
        """Test analysis when database save fails"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        # Setup mocks
        analyzer.scraper = AsyncMock()
        analyzer.scraper.scrape_test_report_grouped = AsyncMock(return_value=mock_test_groups)
        analyzer.converter = AsyncMock()
        analyzer.converter.convert_batch_group_images = AsyncMock(return_value=mock_test_groups)
        analyzer.processor = AsyncMock()
        analyzer.processor.process_test_groups = AsyncMock(return_value=[])

        mock_summary = Mock()
        mock_summary.failed_tests = 2
        mock_summary.passed_tests = 1
        analyzer.report_generator = AsyncMock()
        analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=mock_summary)
        analyzer.report_generator.close = AsyncMock()

        # Mock database save to fail (patch db_utils where it's imported from)
        with patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db') as mock_save_report:
            mock_save_report.return_value = None  # Simulate failure

            result = await analyzer.analyze()

        # Should still return success but with warning
        assert result['status'] == 'success'
        assert result['report_id'] is None
        assert 'warning' in result
        assert 'database persistence failed' in result['warning']

    @pytest.mark.asyncio
    async def test_analyze_with_exception(self, mock_celery_task):
        """Test analysis with exception handling"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        # Mock scraper to raise exception
        analyzer.scraper = AsyncMock()
        analyzer.scraper.scrape_test_report_grouped = AsyncMock(
            side_effect=Exception("Test error")
        )
        analyzer.report_generator = AsyncMock()
        analyzer.report_generator.close = AsyncMock()

        with pytest.raises(Exception) as exc_info:
            await analyzer.analyze()

        assert str(exc_info.value) == "Test error"

        # Verify failure state was set
        failure_calls = [call for call in mock_celery_task.update_state.call_args_list
                         if call[1].get('state') == 'FAILURE']
        assert len(failure_calls) > 0


class TestVisualDiffAnalyzerProgressCallbacks:
    """Tests for progress callbacks"""

    @pytest.mark.asyncio
    async def test_image_conversion_progress_callback(self, mock_test_groups, mock_celery_task):
        """Test image conversion progress callback"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        analyzer.scraper = AsyncMock()
        analyzer.scraper.scrape_test_report_grouped = AsyncMock(return_value=mock_test_groups)

        # Mock converter to capture progress callback
        captured_callback = None

        async def mock_convert(*args, **kwargs):
            nonlocal captured_callback
            captured_callback = kwargs.get('progress_callback')
            return mock_test_groups

        analyzer.converter = AsyncMock()
        analyzer.converter.convert_batch_group_images = mock_convert
        analyzer.processor = AsyncMock()
        analyzer.processor.process_test_groups = AsyncMock(return_value=[])
        analyzer.report_generator = AsyncMock()
        analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=Mock())
        analyzer.report_generator.close = AsyncMock()

        with patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db', return_value=1), \
                patch('qm_app.services.visual_diff.db_utils.batch_save_analysis_results', return_value=0):
            await analyzer.analyze()

        # Verify callback was passed
        assert captured_callback is not None

        # Test callback
        mock_celery_task.update_state.reset_mock()
        captured_callback(5, 10)  # current=5, total=10

        # Verify progress was updated (30-55% range, 50% of 10 = 30 + 12.5 = 42.5)
        assert mock_celery_task.update_state.called
        call_meta = mock_celery_task.update_state.call_args[1]['meta']
        assert 30 <= call_meta['progress'] <= 55

    @pytest.mark.asyncio
    async def test_ai_analysis_progress_callback(self, mock_test_groups, mock_celery_task):
        """Test AI analysis progress callback"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test",
            celery_task=mock_celery_task
        )

        analyzer.scraper = AsyncMock()
        analyzer.scraper.scrape_test_report_grouped = AsyncMock(return_value=mock_test_groups)
        analyzer.converter = AsyncMock()
        analyzer.converter.convert_batch_group_images = AsyncMock(return_value=mock_test_groups)

        # Mock processor to capture progress callback
        captured_callback = None

        async def mock_process(*args, **kwargs):
            nonlocal captured_callback
            captured_callback = kwargs.get('progress_callback')
            return []

        analyzer.processor = AsyncMock()
        analyzer.processor.process_test_groups = mock_process
        analyzer.report_generator = AsyncMock()
        analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=Mock())
        analyzer.report_generator.close = AsyncMock()

        with patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db', return_value=1), \
                patch('qm_app.services.visual_diff.db_utils.batch_save_analysis_results', return_value=0):
            await analyzer.analyze()

        # Verify callback was passed
        assert captured_callback is not None

        # Test callback
        mock_celery_task.update_state.reset_mock()
        captured_callback(8, 10)  # current=8, total=10

        # Verify progress was updated (55-80% range, 80% of 10 = 55 + 20 = 75)
        assert mock_celery_task.update_state.called
        call_meta = mock_celery_task.update_state.call_args[1]['meta']
        assert 55 <= call_meta['progress'] <= 80


class TestVisualDiffAnalyzerContextManager:
    """Tests for async context manager"""

    @pytest.mark.asyncio
    async def test_context_manager_enter_exit(self):
        """Test async context manager enter and exit"""
        analyzer = VisualDiffAnalyzer(
            jenkins_url="http://jenkins.example.com/view/test"
        )

        # Mock scraper
        mock_scraper = AsyncMock()
        mock_scraper.__aenter__ = AsyncMock(return_value=mock_scraper)
        mock_scraper.__aexit__ = AsyncMock(return_value=None)

        with patch('qm_app.services.visual_diff.main.VisualDiffWebScraper', return_value=mock_scraper):
            async with analyzer as ctx:
                assert ctx == analyzer
                assert analyzer.scraper == mock_scraper

            # Verify scraper was closed
            mock_scraper.__aexit__.assert_called_once()
