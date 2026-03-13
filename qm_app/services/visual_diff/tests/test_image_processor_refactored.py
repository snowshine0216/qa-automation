"""
Integration Tests for Refactored ImageProcessor

Tests the integration between ImageProcessor and VisionAPIService:
- process_image_model()
- process_test_case()
- process_batch()
- process_test_groups()
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from qm_app.services.visual_diff.data_model import (
    ImageModel,
    TestCase,
    TestGroup,
    ReportType,
    SeverityLevel
)
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor


@pytest.fixture
def mock_vision_api_service():
    """Mock VisionAPIService for testing"""
    with patch('qm_app.services.visual_diff.image_analyzer.image_processor.VisionAPIService') as mock:
        # Create instance mock
        instance = AsyncMock()
        mock.return_value = instance

        # Configure analyze_images response
        instance.analyze_images = AsyncMock(return_value={
            'raw_response': {
                'choices': [{
                    'message': {
                        'content': '''{
                            "differences": [
                                {
                                    "category": "LAYOUT_SHIFT",
                                    "confidence": 0.9,
                                    "location_description": "Button moved 10px",
                                    "summary": "Layout shift detected"
                                }
                            ],
                            "total_differences": 1,
                            "severity": "MEDIUM",
                            "test_likely_passed": false,
                            "needs_human_review": true
                        }'''
                    }
                }]
            }
        })

        yield instance


@pytest.fixture
def sample_image_model():
    """Create sample ImageModel for testing"""
    return ImageModel(
        screenshot_name="test_panel.png",
        baseline_image_element="data:image/png;base64,baseline",
        current_image_element="data:image/png;base64,current",
        mismatch_image_element="data:image/png;base64,mismatch"
    )


@pytest.fixture
def sample_test_case(sample_image_model):
    """Create sample TestCase for testing"""
    return TestCase(
        test_id="TEST-001",
        scenario="Login Test",
        test_url="http://example.com",
        match_result="FAIL",
        compare_result="FAIL",
        images=[sample_image_model],
        report_type=ReportType.EXTENT_REPORT
    )


@pytest.mark.asyncio
class TestImageProcessorIntegration:
    """Integration tests for ImageProcessor with VisionAPIService"""

    async def test_initialization(self, mock_vision_api_service):
        """Test ImageProcessor initializes with VisionAPIService"""
        processor = ImageProcessor(
            vision_model="qwen/qwen3-vl-8b-instruct",
            cache_enabled=True
        )

        assert processor.vision_model == "qwen/qwen3-vl-8b-instruct"
        assert processor.cache_enabled is True
        assert processor.vision_api_service is not None

    async def test_process_image_model_success(self, mock_vision_api_service, sample_image_model):
        """Test successful image processing via VisionAPIService"""
        processor = ImageProcessor(cache_enabled=False)

        result = await processor.process_image_model(
            test_id="TEST-001",
            scenario="Login Test",
            image_model=sample_image_model
        )

        # Verify VisionAPIService was called
        mock_vision_api_service.analyze_images.assert_called_once()

        # Verify result structure
        assert result.image_model == sample_image_model
        assert result.total_differences == 1
        assert result.severity == SeverityLevel.MEDIUM
        assert result.test_likely_passed is False
        assert result.needs_human_review is True
        assert result.error_message is None

    async def test_process_image_model_with_error(self, mock_vision_api_service, sample_image_model):
        """Test image processing handles VisionAPIService errors"""
        processor = ImageProcessor(cache_enabled=False)

        # Configure mock to raise exception
        mock_vision_api_service.analyze_images = AsyncMock(
            side_effect=RuntimeError("API timeout")
        )

        result = await processor.process_image_model(
            test_id="TEST-001",
            scenario="Login Test",
            image_model=sample_image_model
        )

        # Verify error handling
        assert result.error_message is not None
        assert "API timeout" in result.error_message
        assert result.severity == SeverityLevel.HIGH
        assert result.test_likely_passed is None

    async def test_process_image_model_missing_mismatch(self, mock_vision_api_service):
        """Test image processing with missing mismatch image"""
        processor = ImageProcessor(cache_enabled=False)

        image_model = ImageModel(
            screenshot_name="test_panel.png",
            baseline_image_element="data:image/png;base64,baseline",
            current_image_element="data:image/png;base64,current",
            mismatch_image_element=None  # Missing
        )

        result = await processor.process_image_model(
            test_id="TEST-001",
            scenario="Login Test",
            image_model=image_model
        )

        # Verify error handling
        assert result.error_message is not None
        assert "No mismatch image available" in result.error_message
        assert mock_vision_api_service.analyze_images.call_count == 0

    async def test_process_test_case_success(self, mock_vision_api_service, sample_test_case):
        """Test test case processing aggregates image results"""
        processor = ImageProcessor(cache_enabled=False)

        result = await processor.process_test_case(sample_test_case)

        # Verify aggregation
        assert result.test_case == sample_test_case
        assert len(result.image_results) == 1
        assert result.total_differences == 1
        assert result.severity == SeverityLevel.MEDIUM
        assert result.test_likely_passed is False
        assert result.needs_human_review is True

    async def test_process_test_case_with_cache(self, mock_vision_api_service, sample_test_case):
        """Test test case processing with cache enabled"""
        processor = ImageProcessor(cache_enabled=True)

        with patch('qm_app.services.visual_diff.db_utils.get_analysis_result_from_db') as mock_db:
            # Mock DB cache miss first time
            mock_db.return_value = None

            result = await processor.process_test_case(sample_test_case, cache_enabled=True)

            # Verify DB was checked
            mock_db.assert_called_once()
            assert mock_vision_api_service.analyze_images.call_count == 1
            assert result is not None

    async def test_process_test_case_cache_hit(self, mock_vision_api_service, sample_test_case):
        """Test test case processing with cache hit"""
        processor = ImageProcessor(cache_enabled=True)

        # Create mock cached result
        from qm_app.services.visual_diff.data_model import AnalysisResult
        cached_result = AnalysisResult(
            test_case=sample_test_case,
            image_results=[],
            differences=[],
            total_differences=0,
            severity=SeverityLevel.LOW,
            test_likely_passed=True,
            needs_human_review=False,
            vision_model="qwen/qwen3-vl-8b-instruct",
            vision_analysis_time=0,
            raw_response="cached"
        )

        with patch('qm_app.services.visual_diff.db_utils.get_analysis_result_from_db') as mock_db:
            mock_db.return_value = cached_result

            result = await processor.process_test_case(sample_test_case, cache_enabled=True)

            # Verify cache was used (no API call)
            mock_db.assert_called_once()
            assert mock_vision_api_service.analyze_images.call_count == 0
            assert result.raw_response == "cached"

    async def test_process_batch(self, mock_vision_api_service):
        """Test batch processing of multiple test cases"""
        processor = ImageProcessor(cache_enabled=False, concurrency_limit=2)

        # Create multiple test cases
        test_cases = []
        for i in range(3):
            image_model = ImageModel(
                screenshot_name=f"panel_{i}.png",
                baseline_image_element=f"data:image/png;base64,baseline{i}",
                current_image_element=f"data:image/png;base64,current{i}",
                mismatch_image_element=f"data:image/png;base64,mismatch{i}"
            )

            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="FAIL",
                compare_result="FAIL",
                images=[image_model],
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

        # Track progress
        progress_calls = []

        def progress_callback(current, total, result):
            progress_calls.append((current, total))

        results = await processor.process_batch(
            test_cases,
            cache_enabled=False,
            progress_callback=progress_callback
        )

        # Verify results
        assert len(results) == 3
        assert all(r.total_differences == 1 for r in results)
        assert len(progress_calls) == 3
        assert progress_calls[-1] == (3, 3)

        # Verify API was called for each image
        assert mock_vision_api_service.analyze_images.call_count == 3

    async def test_process_test_groups(self, mock_vision_api_service):
        """Test processing test groups with statistics calculation"""
        processor = ImageProcessor(cache_enabled=False)

        # Create test group
        test_cases = []
        for i in range(5):
            image_model = ImageModel(
                screenshot_name=f"panel_{i}.png",
                baseline_image_element=f"data:image/png;base64,baseline{i}",
                current_image_element=f"data:image/png;base64,current{i}",
                mismatch_image_element=f"data:image/png;base64,mismatch{i}"
            )

            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="FAIL",
                compare_result="FAIL",
                images=[image_model],
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

        test_group = TestGroup(
            group_name="Login Tests",
            group_url="http://example.com/job/login-tests",
            test_cases=test_cases
        )

        # Track progress
        progress_calls = []

        def progress_callback(group_idx, total_groups, group_result):
            progress_calls.append((group_idx, total_groups))

        group_results = await processor.process_test_groups(
            [test_group],
            cache_enabled=False,
            progress_callback=progress_callback
        )

        # Verify group results
        assert len(group_results) == 1
        group_result = group_results[0]

        assert group_result.test_group == test_group
        assert group_result.total_tests == 5
        assert len(group_result.analysis_results) == 5
        assert group_result.total_differences == 5  # 1 per test
        assert group_result.tests_with_issues == 5  # All failed
        assert group_result.tests_passed == 0
        assert group_result.overall_severity == SeverityLevel.MEDIUM  # 100% MEDIUM (0 HIGH) → MEDIUM

        # Verify progress tracking
        assert len(progress_calls) == 1
        assert progress_calls[0] == (1, 1)

    async def test_concurrency_control(self, mock_vision_api_service):
        """Test concurrency is properly controlled"""
        processor = ImageProcessor(cache_enabled=False, concurrency_limit=2)

        # Track concurrent calls
        concurrent_calls = []
        max_concurrent = 0

        async def mock_analyze(*args, **kwargs):
            concurrent_calls.append(1)
            current = len(concurrent_calls)
            nonlocal max_concurrent
            max_concurrent = max(max_concurrent, current)

            # Simulate API delay
            await asyncio.sleep(0.1)

            concurrent_calls.pop()

            return {
                'raw_response': {
                    'choices': [{
                        'message': {
                            'content': '{"differences": [], "total_differences": 0, "severity": "LOW", "test_likely_passed": true}'
                        }
                    }]
                }
            }

        mock_vision_api_service.analyze_images = mock_analyze

        # Create multiple test cases
        test_cases = []
        for i in range(5):
            image_model = ImageModel(
                screenshot_name=f"panel_{i}.png",
                baseline_image_element=f"data:image/png;base64,baseline{i}",
                current_image_element=f"data:image/png;base64,current{i}",
                mismatch_image_element=f"data:image/png;base64,mismatch{i}"
            )

            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="PASS",
                compare_result="PASS",
                images=[image_model],
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

        await processor.process_batch(test_cases, cache_enabled=False)

        # Verify concurrency was limited
        assert max_concurrent <= 2


@pytest.mark.asyncio
class TestImageProcessorAnalysisModes:
    """Tests for ImageProcessor with different analysis modes."""

    async def test_initialization_with_standard_mode(self, mock_vision_api_service):
        """Test processor initializes with standard mode by default."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            mock_config.return_value = {'use_jinja_template': True}

            processor = ImageProcessor(vision_model='gpt-4-vision')

            assert processor.analysis_mode == 'standard'
            assert processor.feature_context is None

    async def test_initialization_with_regression_mode(self, mock_vision_api_service):
        """Test processor initializes with regression mode."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            mock_config.return_value = {'use_jinja_template': True}

            processor = ImageProcessor(
                vision_model='gpt-4-vision',
                analysis_mode='regression'
            )

            assert processor.analysis_mode == 'regression'

    async def test_initialization_with_feature_change_mode(self, mock_vision_api_service):
        """Test processor initializes with feature_change mode and context."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            mock_config.return_value = {'use_jinja_template': True}

            from qm_app.services.visual_diff.data_model import FeatureChangeContext
            feature_ctx = FeatureChangeContext(
                change_description="New button design",
                reference_image_urls=["data:image/png;base64,abc"]
            )

            processor = ImageProcessor(
                vision_model='gpt-4-vision',
                analysis_mode='feature_change',
                feature_context=feature_ctx
            )

            assert processor.analysis_mode == 'feature_change'
            assert processor.feature_context is not None
            assert processor.feature_context.change_description == "New button design"

    async def test_build_dynamic_context_standard(self, mock_vision_api_service):
        """Test _build_dynamic_context returns None for standard mode."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            mock_config.return_value = {'use_jinja_template': True}

            processor = ImageProcessor(vision_model='gpt-4', analysis_mode='standard')
            ctx = processor._build_dynamic_context()

            assert ctx is None

    async def test_build_dynamic_context_regression(self, mock_vision_api_service):
        """Test _build_dynamic_context calls create_regression_context."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            with patch('qm_app.services.visual_diff.image_analyzer.image_processor.create_regression_context') as mock_create_ctx:
                from unittest.mock import MagicMock
                mock_config.return_value = {'use_jinja_template': True}
                mock_ctx = MagicMock()
                mock_create_ctx.return_value = mock_ctx

                processor = ImageProcessor(vision_model='gpt-4', analysis_mode='regression')
                ctx = processor._build_dynamic_context()

                mock_create_ctx.assert_called_once_with()
                assert ctx == mock_ctx

    async def test_prepare_images_list_standard(self, mock_vision_api_service, sample_image_model):
        """Test _prepare_images_list for standard mode."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            mock_config.return_value = {'use_jinja_template': True}

            processor = ImageProcessor(vision_model='gpt-4', use_mismatch_image=False)
            images = processor._prepare_images_list(sample_image_model)

            # Should include baseline and current only
            assert len(images) == 2

    async def test_prepare_images_list_feature_change_adds_reference(self, mock_vision_api_service, sample_image_model):
        """Test _prepare_images_list adds reference images for feature_change mode."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            mock_config.return_value = {'use_jinja_template': True}

            from qm_app.services.visual_diff.data_model import FeatureChangeContext
            feature_ctx = FeatureChangeContext(
                change_description="Test",
                reference_image_urls=["data:ref1", "data:ref2"]
            )

            processor = ImageProcessor(
                vision_model='gpt-4',
                analysis_mode='feature_change',
                feature_context=feature_ctx,
                use_mismatch_image=False
            )
            images = processor._prepare_images_list(sample_image_model)

            # Should include baseline, current, plus 2 reference images
            assert len(images) == 4
            assert "data:ref1" in images
            assert "data:ref2" in images

    async def test_legacy_mode_loads_old_prompts(self, mock_vision_api_service):
        """Test processor loads legacy prompts when Jinja2 is disabled."""
        with patch('qm_app.services.visual_diff.image_analyzer.image_processor.get_template_config') as mock_config:
            with patch('qm_app.services.visual_diff.image_analyzer.image_processor.load_prompts') as mock_load:
                mock_config.return_value = {'use_jinja_template': False}
                mock_load.return_value = ('prompt1', 'prompt2', 'prompt3')

                processor = ImageProcessor(vision_model='gpt-4')

                assert processor.use_jinja_templates is False
                mock_load.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
