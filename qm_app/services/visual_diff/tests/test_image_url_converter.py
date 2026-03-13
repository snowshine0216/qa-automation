"""
Unit Tests for ImageURLConverter

Tests the image URL conversion logic with MinIO S3 storage integration.
Covers:
- Initialization and configuration
- Single image URL conversion
- ImageModel conversion (baseline, current, mismatch)
- Test case conversion
- Batch processing
- Authentication configuration
- Error handling
"""

import pytest
from unittest.mock import AsyncMock, Mock, patch
import asyncio

import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[1]))

from qm_app.services.visual_diff.image_analyzer.image_url_converter import ImageURLConverter
from qm_app.services.visual_diff.data_model import TestCase, TestGroup, ImageModel
from qm_app.services.image_convert_service.models import ImageConversionResult


class TestImageURLConverterInitialization:
    """Test ImageURLConverter initialization and configuration"""

    def test_init_with_defaults(self):
        """Test initialization with default parameters"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService'):
                converter = ImageURLConverter()

                assert converter.credentials is None
                assert converter.concurrency_limit == 10
                assert converter.max_image_size == 5 * 1024 * 1024

    def test_init_with_custom_params(self):
        """Test initialization with custom parameters"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert:
                mock_service = Mock()
                mock_convert.return_value = mock_service

                # Test that initialization succeeds with custom params
                ImageURLConverter(
                    credentials={'username': 'test', 'password': 'pass'},
                    concurrency_limit=20,
                    max_image_size=10 * 1024 * 1024,
                    cache_enabled=False,
                    bucket_name='custom-bucket',
                    ttl_days=14
                )

    def test_init_creates_storage_service(self):
        """Test that MinIOStorageService is initialized with correct parameters"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService') as mock_storage:
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService'):
                converter = ImageURLConverter(
                    bucket_name='test-bucket',
                    ttl_days=10
                )

                mock_storage.assert_called_once_with(
                    bucket_name='test-bucket',
                    ttl_days=10
                )

    def test_init_creates_image_convert_service(self):
        """Test that ImageConvertService is initialized correctly"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService') as mock_storage:
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert:
                storage_instance = Mock()
                mock_storage.return_value = storage_instance

                ImageURLConverter(
                    concurrency_limit=15,
                    cache_enabled=True
                )

                mock_convert.assert_called_once_with(
                    concurrency_limit=15,
                    cache_enabled=True,
                    storage_service=storage_instance
                )

    def test_configure_authentication_valid_credentials(self):
        """Test authentication configuration with valid credentials"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert:
                mock_service = Mock()
                mock_service.download_service = Mock()
                mock_service.download_service.auth_headers = {}
                mock_convert.return_value = mock_service

                ImageURLConverter(
                    credentials={'username': 'testuser', 'password': 'testpass'}
                )

                # Check that auth headers are set
                auth_headers = mock_service.download_service.auth_headers
                assert 'Authorization' in auth_headers
                assert auth_headers['Authorization'].startswith('Basic ')

    def test_configure_authentication_invalid_credentials(self):
        """Test authentication configuration with invalid credentials"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert:
                mock_service = Mock()
                mock_convert.return_value = mock_service

                # Should not raise error with invalid credentials format
                ImageURLConverter(credentials="invalid")

    def test_configure_authentication_missing_password(self):
        """Test authentication configuration with missing password"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert:
                mock_service = Mock()
                mock_convert.return_value = mock_service

                # Should initialize without error
                ImageURLConverter(credentials={'username': 'testuser'})


@pytest.mark.asyncio
class TestImageURLConversion:
    """Test single image URL conversion"""

    async def test_convert_image_url_success_with_all_params(self):
        """Test successful image conversion with all parameters"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                # Setup mocks
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                expected_result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/presigned/url',
                    data_uri='data:image/png;base64,abc123',
                    minio_object_key='visual-diff/test123/scenario1/screenshot_baseline.png'
                )
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=expected_result)

                converter = ImageURLConverter()
                result = await converter.convert_image_url(
                    url='http://jenkins.com/image.png',
                    test_id='test123',
                    scenario='scenario1',
                    screenshot_name='screenshot',
                    image_type='baseline'
                )

                assert result.success is True
                assert result.presigned_url == 'https://minio/presigned/url'
                assert result.data_uri == 'data:image/png;base64,abc123'
                assert result.minio_object_key == 'visual-diff/test123/scenario1/screenshot_baseline.png'

    async def test_convert_image_url_without_optional_params(self):
        """Test image conversion without optional MinIO parameters"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                expected_result = ImageConversionResult(
                    success=True,
                    data_uri='data:image/png;base64,abc123'
                )
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=expected_result)

                converter = ImageURLConverter()
                await converter.convert_image_url(url='http://jenkins.com/image.png')

                # Should call convert_and_store_image with None object_key
                call_args = mock_service_instance.convert_and_store_image.call_args
                assert call_args.kwargs['object_key'] is None
                assert call_args.kwargs['metadata'] is None

    async def test_convert_image_url_empty_url(self):
        """Test conversion with empty URL"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService'):
                converter = ImageURLConverter()
                result = await converter.convert_image_url(url='')

                assert result.success is False
                assert result.error == "No URL provided"

    async def test_convert_image_url_none_url(self):
        """Test conversion with None URL"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService'):
                converter = ImageURLConverter()
                result = await converter.convert_image_url(url=None)

                assert result.success is False
                assert result.error == "No URL provided"

    async def test_convert_image_url_builds_correct_object_key(self):
        """Test that object key is built correctly with MinIO path format"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService') as mock_storage:
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_storage.build_object_key = Mock(return_value='visual-diff/test/scenario/screen_current.png')

                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance
                mock_service_instance.convert_and_store_image = AsyncMock(
                    return_value=ImageConversionResult(success=True)
                )

                converter = ImageURLConverter()
                await converter.convert_image_url(
                    url='http://jenkins.com/image.png',
                    test_id='test',
                    scenario='scenario',
                    screenshot_name='screen',
                    image_type='current'
                )

                # Verify build_object_key was called with correct params
                mock_storage.build_object_key.assert_called_once_with(
                    'visual-diff',
                    'test',
                    'scenario',
                    'screen_current',
                    extension='png'
                )

    async def test_convert_image_url_failure(self):
        """Test handling of conversion failure"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                expected_result = ImageConversionResult(
                    success=False,
                    error='Download failed'
                )
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=expected_result)

                converter = ImageURLConverter()
                result = await converter.convert_image_url(url='http://jenkins.com/image.png')

                assert result.success is False
                assert result.error == 'Download failed'


@pytest.mark.asyncio
class TestImageModelConversion:
    """Test ImageModel conversion with baseline, current, and mismatch images"""

    async def test_convert_image_model_all_images(self):
        """Test converting ImageModel with all three image types"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                # Mock conversion results for each image type
                baseline_result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/baseline',
                    data_uri='data:image/png;base64,baseline',
                    minio_object_key='baseline.png'
                )
                current_result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/current',
                    data_uri='data:image/png;base64,current',
                    minio_object_key='current.png'
                )
                mismatch_result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/mismatch',
                    data_uri='data:image/png;base64,mismatch',
                    minio_object_key='mismatch.png'
                )

                mock_service_instance.convert_and_store_image = AsyncMock(
                    side_effect=[baseline_result, current_result, mismatch_result]
                )

                converter = ImageURLConverter()
                image_model = ImageModel(
                    screenshot_name='test_screenshot',
                    baseline_image_url='http://jenkins.com/baseline.png',
                    current_image_url='http://jenkins.com/current.png',
                    mismatch_image_url='http://jenkins.com/mismatch.png'
                )

                result = await converter.convert_image_model(
                    image_model=image_model,
                    test_id='test123',
                    scenario='scenario1'
                )

                # Verify all fields are populated
                assert result.baseline_image_element == 'https://minio/baseline'
                assert result.baseline_data_uri == 'data:image/png;base64,baseline'
                assert result.baseline_minio_key == 'baseline.png'

                assert result.current_image_element == 'https://minio/current'
                assert result.current_data_uri == 'data:image/png;base64,current'
                assert result.current_minio_key == 'current.png'

                assert result.mismatch_image_element == 'https://minio/mismatch'
                assert result.mismatch_data_uri == 'data:image/png;base64,mismatch'
                assert result.mismatch_minio_key == 'mismatch.png'

    async def test_convert_image_model_partial_images(self):
        """Test converting ImageModel with only some images present"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                baseline_result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/baseline',
                    data_uri='data:image/png;base64,baseline',
                    minio_object_key='baseline.png'
                )

                mock_service_instance.convert_and_store_image = AsyncMock(return_value=baseline_result)

                converter = ImageURLConverter()
                image_model = ImageModel(
                    screenshot_name='test_screenshot',
                    baseline_image_url='http://jenkins.com/baseline.png',
                    current_image_url=None,
                    mismatch_image_url=None
                )

                result = await converter.convert_image_model(
                    image_model=image_model,
                    test_id='test123',
                    scenario='scenario1'
                )

                # Only baseline should be populated
                assert result.baseline_image_element == 'https://minio/baseline'
                assert result.current_image_element is None
                assert result.mismatch_image_element is None

    async def test_convert_image_model_empty_image_model(self):
        """Test converting empty ImageModel"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService'):
                converter = ImageURLConverter()
                image_model = ImageModel(
                    screenshot_name='test_screenshot',
                    baseline_image_url=None,
                    current_image_url=None,
                    mismatch_image_url=None
                )

                result = await converter.convert_image_model(
                    image_model=image_model,
                    test_id='test123',
                    scenario='scenario1'
                )

                # All fields should remain None
                assert result.baseline_image_element is None
                assert result.current_image_element is None
                assert result.mismatch_image_element is None

    async def test_convert_image_model_parallel_execution(self):
        """Test that three images are converted in parallel"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                # Track call order with delays to verify parallelism
                call_order = []

                async def mock_convert(url, object_key=None, metadata=None):
                    call_order.append(url)
                    await asyncio.sleep(0.01)  # Small delay to simulate work
                    return ImageConversionResult(success=True, presigned_url=url)

                mock_service_instance.convert_and_store_image = mock_convert

                converter = ImageURLConverter()
                image_model = ImageModel(
                    screenshot_name='test_screenshot',
                    baseline_image_url='http://jenkins.com/baseline.png',
                    current_image_url='http://jenkins.com/current.png',
                    mismatch_image_url='http://jenkins.com/mismatch.png'
                )

                start = asyncio.get_event_loop().time()
                await converter.convert_image_model(
                    image_model=image_model,
                    test_id='test123',
                    scenario='scenario1'
                )
                end = asyncio.get_event_loop().time()

                # All three should be called
                assert len(call_order) == 3
                # Should complete faster than sequential (3 * 0.01 = 0.03s)
                assert (end - start) < 0.025  # Allow some overhead


@pytest.mark.asyncio
class TestTestCaseConversion:
    """Test test case image conversion"""

    async def test_convert_test_case_images_with_image_models(self):
        """Test converting test case with ImageModel objects"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/image',
                    data_uri='data:image/png;base64,data',
                    minio_object_key='image.png'
                )
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=result)

                converter = ImageURLConverter()

                image1 = ImageModel(
                    screenshot_name='screenshot1',
                    baseline_image_url='http://jenkins.com/baseline1.png'
                )
                image2 = ImageModel(
                    screenshot_name='screenshot2',
                    baseline_image_url='http://jenkins.com/baseline2.png'
                )

                test_case = TestCase(
                    test_id='test123',
                    scenario='scenario1',
                    test_url='http://jenkins.com/test',
                    match_result='Fail',
                    compare_result='Fail',
                    images=[image1, image2]
                )

                result_case = await converter.convert_test_case_images(test_case)

                assert len(result_case.images) == 2
                assert all(img.baseline_image_element == 'https://minio/image' for img in result_case.images)

    async def test_convert_test_case_images_legacy_fields(self):
        """Test converting test case with legacy URL fields"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                result = ImageConversionResult(
                    success=True,
                    presigned_url='https://minio/image',
                    data_uri='data:image/png;base64,data'
                )
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=result)

                converter = ImageURLConverter()

                test_case = TestCase(
                    test_id='test123',
                    scenario='scenario1',
                    test_url='http://jenkins.com/test',
                    match_result='Fail',
                    compare_result='Fail',
                    baseline_image_url=['http://jenkins.com/baseline1.png', 'http://jenkins.com/baseline2.png'],
                    current_image_url=['http://jenkins.com/current1.png']
                )

                result_case = await converter.convert_test_case_images(test_case)

                # Legacy fields should be converted
                assert len(result_case.baseline_image_element) == 2
                assert len(result_case.current_image_element) == 1
                assert all(url == 'https://minio/image' for url in result_case.baseline_image_element)

    async def test_convert_test_case_images_empty(self):
        """Test converting test case with no images"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService'):
                converter = ImageURLConverter()

                test_case = TestCase(
                    test_id='test123',
                    scenario='scenario1',
                    test_url='http://jenkins.com/test',
                    match_result='Pass',
                    compare_result='Pass'
                )

                result_case = await converter.convert_test_case_images(test_case)

                assert len(result_case.images) == 0
                assert len(result_case.baseline_image_element) == 0
                assert len(result_case.current_image_element) == 0


@pytest.mark.asyncio
class TestBatchConversion:
    """Test batch conversion of multiple test cases and groups"""

    async def test_convert_batch_images(self):
        """Test batch conversion of multiple test cases"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                result = ImageConversionResult(success=True, presigned_url='https://minio/image')
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=result)

                converter = ImageURLConverter()

                test_cases = [
                    TestCase(
                        test_id=f'test{i}',
                        scenario='scenario1',
                        test_url='http://jenkins.com/test',
                        match_result='Fail',
                        compare_result='Fail',
                        images=[ImageModel(
                            screenshot_name=f'screen{i}',
                            baseline_image_url=f'http://jenkins.com/baseline{i}.png'
                        )]
                    )
                    for i in range(3)
                ]

                results = await converter.convert_batch_images(test_cases)

                assert len(results) == 3
                assert all(len(tc.images) == 1 for tc in results)

    async def test_convert_batch_images_with_progress_callback(self):
        """Test batch conversion with progress callback"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                result = ImageConversionResult(success=True)
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=result)

                converter = ImageURLConverter()

                progress_calls = []

                def progress_callback(current, total):
                    progress_calls.append((current, total))

                test_cases = [
                    TestCase(
                        test_id=f'test{i}',
                        scenario='scenario1',
                        test_url='http://jenkins.com/test',
                        match_result='Pass',
                        compare_result='Pass'
                    )
                    for i in range(3)
                ]

                await converter.convert_batch_images(test_cases, progress_callback=progress_callback)

                # Progress callback should be called for each test case
                assert len(progress_calls) == 3
                assert progress_calls[-1] == (3, 3)

    async def test_convert_batch_group_images(self):
        """Test batch conversion of test groups"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                result = ImageConversionResult(success=True)
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=result)

                converter = ImageURLConverter()

                test_groups = [
                    TestGroup(
                        group_name=f'group{i}',
                        group_url='http://jenkins.com/job',
                        test_cases=[
                            TestCase(
                                test_id=f'test{i}_{j}',
                                scenario='scenario1',
                                test_url='http://jenkins.com/test',
                                match_result='Pass',
                                compare_result='Pass'
                            )
                            for j in range(2)
                        ]
                    )
                    for i in range(2)
                ]

                results = await converter.convert_batch_group_images(test_groups)

                assert len(results) == 2
                assert all(len(group.test_cases) == 2 for group in results)

    async def test_convert_batch_group_images_with_progress_callback(self):
        """Test batch group conversion with progress callback"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                result = ImageConversionResult(success=True)
                mock_service_instance.convert_and_store_image = AsyncMock(return_value=result)

                converter = ImageURLConverter()

                progress_calls = []

                def progress_callback(current_group, total_groups, group_name):
                    progress_calls.append((current_group, total_groups, group_name))

                test_groups = [
                    TestGroup(
                        group_name=f'group{i}',
                        group_url='http://jenkins.com/job',
                        test_cases=[
                            TestCase(
                                test_id=f'test{i}',
                                scenario='scenario1',
                                test_url='http://jenkins.com/test',
                                match_result='Pass',
                                compare_result='Pass'
                            )
                        ]
                    )
                    for i in range(3)
                ]

                await converter.convert_batch_group_images(test_groups, progress_callback=progress_callback)

                # Progress callback should be called for each group
                assert len(progress_calls) == 3
                assert progress_calls[0] == (1, 3, 'group0')
                assert progress_calls[-1] == (3, 3, 'group2')


@pytest.mark.asyncio
class TestErrorHandling:
    """Test error handling in image conversion"""

    async def test_convert_with_service_error(self):
        """Test handling of ImageConvertService errors"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                # Simulate service error
                mock_service_instance.convert_and_store_image = AsyncMock(
                    return_value=ImageConversionResult(
                        success=False,
                        error='Network timeout'
                    )
                )

                converter = ImageURLConverter()
                result = await converter.convert_image_url(url='http://jenkins.com/image.png')

                assert result.success is False
                assert result.error == 'Network timeout'

    async def test_convert_with_exception(self):
        """Test handling of unexpected exceptions"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                # Simulate exception
                mock_service_instance.convert_and_store_image = AsyncMock(
                    side_effect=Exception('Unexpected error')
                )

                converter = ImageURLConverter()

                with pytest.raises(Exception, match='Unexpected error'):
                    await converter.convert_image_url(url='http://jenkins.com/image.png')

    async def test_partial_failure_in_image_model(self):
        """Test handling of partial failures in ImageModel conversion"""
        with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.MinIOStorageService'):
            with patch('qm_app.services.visual_diff.image_analyzer.image_url_converter.ImageConvertService') as mock_convert_service:
                mock_service_instance = Mock()
                mock_convert_service.return_value = mock_service_instance

                # First call succeeds, second fails
                mock_service_instance.convert_and_store_image = AsyncMock(
                    side_effect=[
                        ImageConversionResult(success=True, presigned_url='https://minio/baseline'),
                        ImageConversionResult(success=False, error='Download failed'),
                        ImageConversionResult(success=True, presigned_url='https://minio/mismatch')
                    ]
                )

                converter = ImageURLConverter()
                image_model = ImageModel(
                    screenshot_name='test_screenshot',
                    baseline_image_url='http://jenkins.com/baseline.png',
                    current_image_url='http://jenkins.com/current.png',
                    mismatch_image_url='http://jenkins.com/mismatch.png'
                )

                result = await converter.convert_image_model(
                    image_model=image_model,
                    test_id='test123',
                    scenario='scenario1'
                )

                # Baseline and mismatch should succeed, current should fail
                assert result.baseline_image_element == 'https://minio/baseline'
                assert result.current_image_element is None  # Failed conversion
                assert result.mismatch_image_element == 'https://minio/mismatch'
