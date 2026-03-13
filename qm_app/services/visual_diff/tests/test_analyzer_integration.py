"""
Integration tests for VisualDiffAnalyzer workflow

Tests the end-to-end analysis workflow with mocked external dependencies:
- Jenkins scraping
- Image conversion
- AI analysis
- Report generation and database saving
"""

import pytest
from unittest.mock import AsyncMock, patch, Mock
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.visual_diff.data_model import (
    JenkinsCredentials,
    TestGroup,
    TestCase,
    ImageAnalysisResult,
    GroupAnalysisResult,
    AnalysisResult,
    SummaryReport
)


@pytest.fixture
def jenkins_credentials():
    """Fixture for Jenkins credentials"""
    return JenkinsCredentials(
        username="integration_test_user",
        password="integration_test_token"
    )


@pytest.fixture
def sample_test_data():
    """Fixture for sample test data"""
    return [
        TestGroup(
            group_name="AndroidAcceptanceTest_Job1",
            group_url="http://jenkins/job1",
            test_cases=[
                TestCase(
                    test_id="test1",
                    scenario="testLoginScreen",
                    test_url="http://jenkins/job1/test1",
                    match_result="Fail",
                    compare_result="Fail",
                    group_name="AndroidAcceptanceTest_Job1"
                ),
                TestCase(
                    test_id="test2",
                    scenario="testDashboard",
                    test_url="http://jenkins/job1/test2",
                    match_result="Pass",
                    compare_result="Pass",
                    group_name="AndroidAcceptanceTest_Job1"
                )
            ]
        ),
        TestGroup(
            group_name="AndroidAcceptanceTest_Job2",
            group_url="http://jenkins/job2",
            test_cases=[
                TestCase(
                    test_id="test3",
                    scenario="testSettings",
                    test_url="http://jenkins/job2/test1",
                    match_result="Fail",
                    compare_result="Fail",
                    group_name="AndroidAcceptanceTest_Job2"
                )
            ]
        )
    ]


@pytest.fixture
def mock_analysis_results(sample_test_data):
    """Fixture for mock analysis results"""
    from qm_app.services.visual_diff.data_model import ImageModel

    # Create mock image models
    image_model_1 = ImageModel(
        screenshot_name="screenshot1.png",
        baseline_image_url="http://jenkins/job1/test1/before.png",
        current_image_url="http://jenkins/job1/test1/after.png"
    )
    image_model_2 = ImageModel(
        screenshot_name="screenshot2.png",
        baseline_image_url="http://jenkins/job1/test2/before.png",
        current_image_url="http://jenkins/job1/test2/after.png"
    )
    image_model_3 = ImageModel(
        screenshot_name="screenshot3.png",
        baseline_image_url="http://jenkins/job2/test1/before.png",
        current_image_url="http://jenkins/job2/test1/after.png"
    )

    return [
        GroupAnalysisResult(
            test_group=sample_test_data[0],
            analysis_results=[
                AnalysisResult(
                    test_case=sample_test_data[0].test_cases[0],
                    image_results=[
                        ImageAnalysisResult(
                            image_model=image_model_1,
                            raw_response='{"differences": "Layout change detected"}',
                            total_differences=1,
                            test_likely_passed=False
                        )
                    ],
                    total_differences=1,
                    test_likely_passed=False
                ),
                AnalysisResult(
                    test_case=sample_test_data[0].test_cases[1],
                    image_results=[
                        ImageAnalysisResult(
                            image_model=image_model_2,
                            raw_response='{"differences": "No differences"}',
                            total_differences=0,
                            test_likely_passed=True
                        )
                    ],
                    total_differences=0,
                    test_likely_passed=True
                )
            ],
            total_tests=2,
            total_differences=1,
            tests_with_issues=1,
            tests_passed=1
        ),
        GroupAnalysisResult(
            test_group=sample_test_data[1],
            analysis_results=[
                AnalysisResult(
                    test_case=sample_test_data[1].test_cases[0],
                    image_results=[
                        ImageAnalysisResult(
                            image_model=image_model_3,
                            raw_response='{"differences": "Color mismatch"}',
                            total_differences=1,
                            test_likely_passed=False
                        )
                    ],
                    total_differences=1,
                    test_likely_passed=False
                )
            ],
            total_tests=1,
            total_differences=1,
            tests_with_issues=1,
            tests_passed=0
        )
    ]


@pytest.fixture
def mock_summary_report():
    """Fixture for mock summary report"""
    return SummaryReport(
        report_url="http://jenkins.example.com/view/AndroidTests",
        total_analyzed=3,
        total_differences_found=3,
        tests_with_issues=2,
        tests_passed=1,
        total_groups=2
    )


class TestVisualDiffAnalyzerIntegration:
    """Integration tests for complete analysis workflow"""

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_complete_analysis_workflow(
        self,
        jenkins_credentials,
        sample_test_data,
        mock_analysis_results,
        mock_summary_report
    ):
        """Test complete end-to-end analysis workflow"""
        jenkins_url = "http://jenkins.example.com/view/AndroidTests"

        # Create analyzer with Celery task mock
        mock_celery_task = Mock()
        mock_celery_task.request = Mock()
        mock_celery_task.request.id = "integration-test-123"
        mock_celery_task.update_state = Mock()

        analyzer = VisualDiffAnalyzer(
            jenkins_url=jenkins_url,
            credentials=jenkins_credentials,
            cache_enabled=True,
            concurrency_limit=5,
            vision_model="qwen/qwen3-vl-8b-instruct",
            celery_task=mock_celery_task
        )

        # Mock all external dependencies
        with patch('qm_app.services.visual_diff.main.VisualDiffWebScraper') as MockScraper, \
                patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db') as mock_save_report, \
                patch('qm_app.services.visual_diff.db_utils.batch_save_analysis_results') as mock_batch_save:

            # Setup scraper mock
            mock_scraper = AsyncMock()
            mock_scraper.__aenter__ = AsyncMock(return_value=mock_scraper)
            mock_scraper.__aexit__ = AsyncMock()
            mock_scraper.scrape_test_report_grouped = AsyncMock(return_value=sample_test_data)
            MockScraper.return_value = mock_scraper

            # Setup converter mock
            analyzer.converter.convert_batch_group_images = AsyncMock(
                return_value=sample_test_data
            )

            # Setup processor mock
            analyzer.processor.process_test_groups = AsyncMock(
                return_value=mock_analysis_results
            )

            # Setup report generator mock
            analyzer.report_generator.generate_grouped_statistics = AsyncMock(
                return_value=mock_summary_report
            )
            analyzer.report_generator.close = AsyncMock()

            # Setup database mocks
            mock_save_report.return_value = 456  # report_id
            mock_batch_save.return_value = 3  # saved 3 test analyses

            # Run analysis
            async with analyzer:
                result = await analyzer.analyze(max_jobs=2)

            # Verify workflow execution order
            mock_scraper.scrape_test_report_grouped.assert_called_once_with(
                view_url=jenkins_url,
                max_jobs=2
            )

            analyzer.converter.convert_batch_group_images.assert_called_once()

            analyzer.processor.process_test_groups.assert_called_once()
            process_kwargs = analyzer.processor.process_test_groups.call_args[1]
            assert process_kwargs['cache_enabled'] is True
            # assert process_kwargs['save_to_db'] is False  # Two-Phase Save Phase 1

            analyzer.report_generator.generate_grouped_statistics.assert_called_once()

            mock_save_report.assert_called_once()  # Two-Phase Save Phase 2 - save report
            mock_batch_save.assert_called_once()  # Two-Phase Save Phase 2 - batch save tests

            # Verify result structure
            assert result['status'] == 'success'
            assert result['report_id'] == 456
            assert result['saved_count'] == 3
            assert result['summary_report'] == mock_summary_report
            assert len(result['group_analysis_results']) == 2

            # Verify Celery progress tracking
            assert mock_celery_task.update_state.call_count >= 5

            # Verify specific progress milestones
            progress_calls = [call[1]['meta']['progress']
                              for call in mock_celery_task.update_state.call_args_list]
            assert 10 in progress_calls  # Scraping
            assert 30 in progress_calls  # Converting
            assert 55 in progress_calls  # Analyzing
            assert 80 in progress_calls  # Generating report
            assert 100 in progress_calls  # Completed

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_with_progress_callbacks(
        self,
        jenkins_credentials,
        sample_test_data
    ):
        """Test workflow with progress callbacks invoked"""
        jenkins_url = "http://jenkins.example.com/view/AndroidTests"

        mock_celery_task = Mock()
        mock_celery_task.request = Mock()
        mock_celery_task.request.id = "callback-test-456"
        mock_celery_task.update_state = Mock()

        analyzer = VisualDiffAnalyzer(
            jenkins_url=jenkins_url,
            credentials=jenkins_credentials,
            celery_task=mock_celery_task
        )

        # Track progress callback invocations
        conversion_callbacks = []
        analysis_callbacks = []

        async def mock_convert_with_callback(test_groups, progress_callback=None):
            # Simulate progress updates
            if progress_callback:
                for i in range(1, 4):
                    progress_callback(i, 3)
                    conversion_callbacks.append((i, 3))
            return test_groups

        async def mock_process_with_callback(test_groups, cache_enabled=True, progress_callback=None):
            # Simulate progress updates
            if progress_callback:
                for i in range(1, 3):
                    progress_callback(i, 2)
                    analysis_callbacks.append((i, 2))
            return []

        with patch('qm_app.services.visual_diff.main.VisualDiffWebScraper') as MockScraper, \
                patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db', return_value=1), \
                patch('qm_app.services.visual_diff.db_utils.batch_save_analysis_results', return_value=0):

            mock_scraper = AsyncMock()
            mock_scraper.__aenter__ = AsyncMock(return_value=mock_scraper)
            mock_scraper.__aexit__ = AsyncMock()
            mock_scraper.scrape_test_report_grouped = AsyncMock(return_value=sample_test_data)
            MockScraper.return_value = mock_scraper

            analyzer.converter.convert_batch_group_images = mock_convert_with_callback
            analyzer.processor.process_test_groups = mock_process_with_callback
            analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=Mock())
            analyzer.report_generator.close = AsyncMock()

            async with analyzer:
                await analyzer.analyze()

            # Verify callbacks were invoked
            assert len(conversion_callbacks) == 3
            assert len(analysis_callbacks) == 2

            # Verify progress updates from callbacks
            progress_values = [call[1]['meta']['progress']
                               for call in mock_celery_task.update_state.call_args_list]

            # Should have progress in 30-55% range (conversion)
            conversion_progress = [p for p in progress_values if 30 <= p <= 55]
            assert len(conversion_progress) >= 3

            # Should have progress in 55-80% range (analysis)
            analysis_progress = [p for p in progress_values if 55 <= p <= 80]
            assert len(analysis_progress) >= 2

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_two_phase_save_integrity(
        self,
        jenkins_credentials,
        sample_test_data,
        mock_analysis_results
    ):
        """Test Two-Phase Save maintains data integrity"""
        jenkins_url = "http://jenkins.example.com/view/AndroidTests"

        analyzer = VisualDiffAnalyzer(
            jenkins_url=jenkins_url,
            credentials=jenkins_credentials
        )

        with patch('qm_app.services.visual_diff.main.VisualDiffWebScraper') as MockScraper, \
                patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db') as mock_save_report, \
                patch('qm_app.services.visual_diff.db_utils.batch_save_analysis_results') as mock_batch_save:

            # Setup mocks
            mock_scraper = AsyncMock()
            mock_scraper.__aenter__ = AsyncMock(return_value=mock_scraper)
            mock_scraper.__aexit__ = AsyncMock()
            mock_scraper.scrape_test_report_grouped = AsyncMock(return_value=sample_test_data)
            MockScraper.return_value = mock_scraper

            analyzer.converter.convert_batch_group_images = AsyncMock(return_value=sample_test_data)
            analyzer.processor.process_test_groups = AsyncMock(return_value=mock_analysis_results)
            analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=Mock())
            analyzer.report_generator.close = AsyncMock()

            # Mock database operations
            report_id = 789
            mock_save_report.return_value = report_id
            mock_batch_save.return_value = 3

            async with analyzer:
                result = await analyzer.analyze()

            # Verify Two-Phase Save order
            # 1. Report should be saved first
            mock_save_report.assert_called_once()

            # 2. Batch save should be called after report save
            mock_batch_save.assert_called_once()

            # 3. Verify all test analyses are flattened and passed to batch_save
            batch_save_args = mock_batch_save.call_args[0]
            analysis_results = batch_save_args[0]
            passed_report_id = batch_save_args[1]

            # Should have all 3 test analyses (2 from Job1, 1 from Job2)
            assert len(analysis_results) == 3
            assert passed_report_id == report_id

            # Verify result contains proper report_id
            assert result['report_id'] == report_id
            assert result['saved_count'] == 3

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_handles_partial_failures(
        self,
        jenkins_credentials,
        sample_test_data
    ):
        """Test workflow gracefully handles partial failures"""
        jenkins_url = "http://jenkins.example.com/view/AndroidTests"

        analyzer = VisualDiffAnalyzer(
            jenkins_url=jenkins_url,
            credentials=jenkins_credentials
        )

        with patch('qm_app.services.visual_diff.main.VisualDiffWebScraper') as MockScraper, \
                patch('qm_app.services.visual_diff.db_utils.save_analysis_report_to_db') as mock_save_report:

            # Setup mocks
            mock_scraper = AsyncMock()
            mock_scraper.__aenter__ = AsyncMock(return_value=mock_scraper)
            mock_scraper.__aexit__ = AsyncMock()
            mock_scraper.scrape_test_report_grouped = AsyncMock(return_value=sample_test_data)
            MockScraper.return_value = mock_scraper

            analyzer.converter.convert_batch_group_images = AsyncMock(return_value=sample_test_data)
            analyzer.processor.process_test_groups = AsyncMock(return_value=[])
            analyzer.report_generator.generate_grouped_statistics = AsyncMock(return_value=Mock())
            analyzer.report_generator.close = AsyncMock()

            # Simulate database save failure
            mock_save_report.return_value = None

            async with analyzer:
                result = await analyzer.analyze()

            # Should still return success but with warning
            assert result['status'] == 'success'
            assert result['report_id'] is None
            assert 'warning' in result
            assert 'database persistence failed' in result['warning']

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_workflow_error_propagation(self, jenkins_credentials):
        """Test workflow properly propagates errors"""
        jenkins_url = "http://jenkins.example.com/view/AndroidTests"

        analyzer = VisualDiffAnalyzer(
            jenkins_url=jenkins_url,
            credentials=jenkins_credentials
        )

        with patch('qm_app.services.visual_diff.main.VisualDiffWebScraper') as MockScraper:
            # Setup scraper to raise exception
            mock_scraper = AsyncMock()
            mock_scraper.__aenter__ = AsyncMock(return_value=mock_scraper)
            mock_scraper.__aexit__ = AsyncMock()
            mock_scraper.scrape_test_report_grouped = AsyncMock(
                side_effect=Exception("Jenkins connection failed")
            )
            MockScraper.return_value = mock_scraper

            analyzer.report_generator.close = AsyncMock()

            # Should raise exception
            with pytest.raises(Exception) as exc_info:
                async with analyzer:
                    await analyzer.analyze()

            assert "Jenkins connection failed" in str(exc_info.value)
