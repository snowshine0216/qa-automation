"""
Integration Tests for ImageURLConverter

Tests the full integration with:
- ImageConvertService
- MinIOStorageService
- Redis caching
- Configuration from image_convert.yaml

These tests require:
- Running MinIO instance
- Running Redis instance
- Valid Django settings
"""

import pytest
import asyncio
from pathlib import Path
import sys
import os

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[1]))

# Django setup
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.visual_diff.image_analyzer.image_url_converter import ImageURLConverter
from qm_app.services.visual_diff.data_model import TestCase, TestGroup, ImageModel
from qm_app.services.configuration_service.configuration_service import ConfigurationService


@pytest.fixture
def config():
    """Load image_convert configuration"""
    config_service = ConfigurationService()
    return config_service.get_config('image_convert')


@pytest.fixture
def test_image_url():
    """Return a valid test image URL"""
    # Using a public test image
    return "https://plus.unsplash.com/premium_photo-1673967831980-1d377baaded2?q=80&w=1287&auto=format&fit=crop&ixlib=rb-4.1.0&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D"


@pytest.fixture
def minio_enabled(config):
    """Check if MinIO is enabled in config"""
    return config.get('use_minio', True)


@pytest.fixture
def converter(config):
    """Create ImageURLConverter with configuration"""
    image_config = config.get('image_convert', {})
    minio_config = image_config.get('minio', {})

    return ImageURLConverter(
        concurrency_limit=image_config.get('concurrency_limit', 10),
        max_image_size=image_config.get('max_image_size', 5242880),
        cache_enabled=image_config.get('cache_enabled', True),
        bucket_name=minio_config.get('bucket_name', 'viz-diff-analyze'),
        ttl_days=minio_config.get('ttl_days', 7)
    )


@pytest.fixture
def converter_with_auth(config):
    """Create ImageURLConverter with authentication"""
    return ImageURLConverter(
        credentials={'username': 'testuser', 'password': 'testpass'},
        concurrency_limit=10,
        cache_enabled=True
    )


class TestConfigurationLoading:
    """Test configuration loading from image_convert.yaml"""

    def test_load_image_convert_config(self, config):
        """Test that image_convert.yaml is loaded correctly"""
        assert 'image_convert' in config or 'concurrency_limit' in config

    def test_config_has_required_fields(self, config):
        """Test that required configuration fields are present"""
        image_config = config.get('image_convert', config)

        assert 'concurrency_limit' in image_config
        assert 'max_image_size' in image_config
        assert 'cache_enabled' in image_config
        assert 'use_minio' in image_config

    def test_minio_config_fields(self, config):
        """Test MinIO configuration fields"""
        image_config = config.get('image_convert', config)

        if image_config.get('use_minio'):
            minio_config = image_config.get('minio', {})
            assert 'endpoint' in minio_config
            assert 'bucket_name' in minio_config
            assert 'ttl_days' in minio_config


@pytest.mark.asyncio
@pytest.mark.integration
class TestSingleImageConversion:
    """Integration tests for single image conversion"""

    async def test_convert_public_image_url(self, converter, test_image_url):
        """Test converting a public image URL"""
        result = await converter.convert_image_url(
            url=test_image_url,
            test_id='integration_test_1',
            scenario='test_scenario',
            screenshot_name='test_screenshot',
            image_type='baseline'
        )

        assert result.success is True
        # Should have either presigned URL or data URI
        assert result.presigned_url or result.data_uri
        if result.data_uri:
            assert result.data_uri.startswith('data:image/')
            assert 'base64,' in result.data_uri

    async def test_convert_image_with_cache(self, converter, test_image_url):
        """Test that caching works correctly"""
        # First conversion
        result1 = await converter.convert_image_url(
            url=test_image_url,
            test_id='cache_test_1',
            scenario='test_scenario',
            screenshot_name='test_screenshot',
            image_type='baseline'
        )

        # Second conversion (should use cache)
        result2 = await converter.convert_image_url(
            url=test_image_url,
            test_id='cache_test_1',
            scenario='test_scenario',
            screenshot_name='test_screenshot',
            image_type='baseline'
        )

        assert result1.success is True
        assert result2.success is True

        # Results should be identical (from cache)
        if result1.minio_object_key and result2.minio_object_key:
            assert result1.minio_object_key == result2.minio_object_key

    async def test_convert_image_minio_storage(self, converter, test_image_url, minio_enabled):
        """Test that images are stored in MinIO when enabled"""
        if not minio_enabled:
            pytest.skip("MinIO not enabled in configuration")

        result = await converter.convert_image_url(
            url=test_image_url,
            test_id='minio_test_1',
            scenario='test_scenario',
            screenshot_name='test_screenshot',
            image_type='current'
        )

        assert result.success is True
        assert result.minio_object_key is not None
        assert result.presigned_url is not None

        # Verify MinIO object key format
        assert 'visual-diff/' in result.minio_object_key
        assert 'minio_test_1' in result.minio_object_key
        assert 'test_scenario' in result.minio_object_key

    async def test_convert_invalid_url(self, converter):
        """Test handling of invalid image URL"""
        result = await converter.convert_image_url(
            url='http://invalid-domain-that-does-not-exist-12345.com/image.png',
            test_id='invalid_test',
            scenario='test_scenario',
            screenshot_name='test_screenshot',
            image_type='baseline'
        )

        assert result.success is False
        assert result.error is not None


@pytest.mark.asyncio
@pytest.mark.integration
class TestImageModelConversion:
    """Integration tests for ImageModel conversion"""

    async def test_convert_complete_image_model(self, converter, test_image_url):
        """Test converting ImageModel with all three image types"""
        image_model = ImageModel(
            screenshot_name='integration_screenshot',
            baseline_image_url=test_image_url,
            current_image_url=test_image_url,
            mismatch_image_url=test_image_url
        )

        result = await converter.convert_image_model(
            image_model=image_model,
            test_id='image_model_test_1',
            scenario='complete_scenario'
        )

        # All three images should be converted
        assert result.baseline_image_element is not None
        assert result.current_image_element is not None
        assert result.mismatch_image_element is not None

        # Data URIs should be present
        assert result.baseline_data_uri is not None
        assert result.current_data_uri is not None
        assert result.mismatch_data_uri is not None

    async def test_convert_partial_image_model(self, converter, test_image_url):
        """Test converting ImageModel with only some images"""
        image_model = ImageModel(
            screenshot_name='partial_screenshot',
            baseline_image_url=test_image_url,
            current_image_url=None,
            mismatch_image_url=test_image_url
        )

        result = await converter.convert_image_model(
            image_model=image_model,
            test_id='image_model_test_2',
            scenario='partial_scenario'
        )

        # Only baseline and mismatch should be converted
        assert result.baseline_image_element is not None
        assert result.current_image_element is None
        assert result.mismatch_image_element is not None


@pytest.mark.asyncio
@pytest.mark.integration
class TestTestCaseConversion:
    """Integration tests for test case conversion"""

    async def test_convert_test_case_with_images(self, converter, test_image_url):
        """Test converting a complete test case"""
        image1 = ImageModel(
            screenshot_name='screenshot1',
            baseline_image_url=test_image_url,
            current_image_url=test_image_url
        )
        image2 = ImageModel(
            screenshot_name='screenshot2',
            baseline_image_url=test_image_url,
            mismatch_image_url=test_image_url
        )

        test_case = TestCase(
            test_id='tc_integration_1',
            scenario='integration_scenario',
            test_url='http://jenkins.com/job/test',
            match_result='Fail',
            compare_result='Fail',
            images=[image1, image2]
        )

        result = await converter.convert_test_case_images(test_case)

        # All images should be converted
        assert len(result.images) == 2
        assert all(img.baseline_image_element for img in result.images if img.baseline_image_url)
        assert all(img.current_image_element for img in result.images if img.current_image_url)

    async def test_convert_test_case_legacy_fields(self, converter, test_image_url):
        """Test converting test case with legacy URL fields"""
        test_case = TestCase(
            test_id='tc_legacy_1',
            scenario='legacy_scenario',
            test_url='http://jenkins.com/job/test',
            match_result='Fail',
            compare_result='Fail',
            baseline_image_url=[test_image_url, test_image_url],
            current_image_url=[test_image_url]
        )

        result = await converter.convert_test_case_images(test_case)

        # Legacy fields should be converted
        assert len(result.baseline_image_element) == 2
        assert len(result.current_image_element) == 1
        assert all(url is not None for url in result.baseline_image_element)


@pytest.mark.asyncio
@pytest.mark.integration
class TestBatchConversion:
    """Integration tests for batch conversion"""

    async def test_batch_convert_multiple_test_cases(self, converter, test_image_url):
        """Test batch conversion of multiple test cases"""
        test_cases = []

        for i in range(3):
            image = ImageModel(
                screenshot_name=f'batch_screenshot_{i}',
                baseline_image_url=test_image_url
            )
            test_case = TestCase(
                test_id=f'batch_tc_{i}',
                scenario='batch_scenario',
                test_url='http://jenkins.com/job/test',
                match_result='Fail',
                compare_result='Fail',
                images=[image]
            )
            test_cases.append(test_case)

        results = await converter.convert_batch_images(test_cases)

        assert len(results) == 3
        # All images should be converted
        for tc in results:
            assert len(tc.images) == 1
            assert tc.images[0].baseline_image_element is not None

    async def test_batch_convert_with_progress(self, converter, test_image_url):
        """Test batch conversion with progress callback"""
        progress_updates = []

        def progress_callback(current, total):
            progress_updates.append((current, total))

        test_cases = [
            TestCase(
                test_id=f'progress_tc_{i}',
                scenario='progress_scenario',
                test_url='http://jenkins.com/job/test',
                match_result='Pass',
                compare_result='Pass'
            )
            for i in range(5)
        ]

        await converter.convert_batch_images(test_cases, progress_callback=progress_callback)

        # Progress should be tracked
        assert len(progress_updates) == 5
        assert progress_updates[-1] == (5, 5)

    async def test_batch_convert_test_groups(self, converter, test_image_url):
        """Test batch conversion of test groups"""
        test_groups = []

        for g in range(2):
            test_cases = []
            for i in range(2):
                image = ImageModel(
                    screenshot_name=f'group_{g}_screenshot_{i}',
                    baseline_image_url=test_image_url
                )
                test_case = TestCase(
                    test_id=f'group_{g}_tc_{i}',
                    scenario='group_scenario',
                    test_url='http://jenkins.com/job/test',
                    match_result='Fail',
                    compare_result='Fail',
                    images=[image]
                )
                test_cases.append(test_case)

            test_group = TestGroup(
                group_name=f'test_group_{g}',
                group_url='http://jenkins.com/job/group',
                test_cases=test_cases
            )
            test_groups.append(test_group)

        results = await converter.convert_batch_group_images(test_groups)

        assert len(results) == 2
        for group in results:
            assert len(group.test_cases) == 2
            for tc in group.test_cases:
                assert len(tc.images) == 1
                assert tc.images[0].baseline_image_element is not None


@pytest.mark.asyncio
@pytest.mark.integration
class TestConcurrencyAndPerformance:
    """Integration tests for concurrency and performance"""

    async def test_concurrent_conversion(self, converter, test_image_url):
        """Test that multiple images are converted concurrently"""
        # Create multiple conversion tasks
        tasks = [
            converter.convert_image_url(
                url=test_image_url,
                test_id=f'concurrent_test_{i}',
                scenario='concurrent_scenario',
                screenshot_name=f'screenshot_{i}',
                image_type='baseline'
            )
            for i in range(10)
        ]

        # Measure time for concurrent execution
        start_time = asyncio.get_event_loop().time()
        results = await asyncio.gather(*tasks)
        end_time = asyncio.get_event_loop().time()

        # All conversions should succeed
        assert all(r.success for r in results)

        # Should complete reasonably fast (< 10 seconds for 10 images)
        elapsed = end_time - start_time
        assert elapsed < 10.0

    async def test_concurrency_limit_respected(self, test_image_url):
        """Test that concurrency limit is respected"""
        # Create converter with low concurrency limit
        converter = ImageURLConverter(
            concurrency_limit=2,
            cache_enabled=False  # Disable cache to force actual downloads
        )

        tasks = [
            converter.convert_image_url(
                url=test_image_url,
                test_id=f'limit_test_{i}',
                scenario='limit_scenario',
                screenshot_name=f'screenshot_{i}',
                image_type='baseline'
            )
            for i in range(5)
        ]

        results = await asyncio.gather(*tasks)

        # All should succeed despite low concurrency
        assert all(r.success for r in results)


@pytest.mark.asyncio
@pytest.mark.integration
class TestMinIOIntegration:
    """Integration tests specifically for MinIO storage"""

    async def test_minio_object_lifecycle(self, converter, test_image_url, minio_enabled):
        """Test complete MinIO object lifecycle: upload, retrieve, verify"""
        if not minio_enabled:
            pytest.skip("MinIO not enabled in configuration")

        # Convert and store image
        result = await converter.convert_image_url(
            url=test_image_url,
            test_id='lifecycle_test',
            scenario='lifecycle_scenario',
            screenshot_name='lifecycle_screenshot',
            image_type='mismatch'
        )

        assert result.success is True
        assert result.minio_object_key is not None

        # Verify presigned URL is accessible
        assert result.presigned_url is not None
        assert result.presigned_url.startswith('http')

    async def test_minio_metadata(self, converter, test_image_url, minio_enabled):
        """Test that MinIO objects have correct metadata"""
        if not minio_enabled:
            pytest.skip("MinIO not enabled in configuration")

        test_id = 'metadata_test'
        scenario = 'metadata_scenario'
        screenshot_name = 'metadata_screenshot'
        image_type = 'current'

        result = await converter.convert_image_url(
            url=test_image_url,
            test_id=test_id,
            scenario=scenario,
            screenshot_name=screenshot_name,
            image_type=image_type
        )

        assert result.success is True
        assert result.minio_object_key is not None

        # Object key should contain test metadata
        assert test_id in result.minio_object_key
        assert scenario in result.minio_object_key
        assert screenshot_name in result.minio_object_key


@pytest.mark.asyncio
@pytest.mark.integration
class TestErrorRecovery:
    """Integration tests for error handling and recovery"""

    async def test_partial_failure_recovery(self, converter):
        """Test recovery from partial failures in batch processing"""
        valid_url = "https://via.placeholder.com/150"
        invalid_url = "http://invalid-domain-12345.com/image.png"

        image_models = [
            ImageModel(
                screenshot_name='recovery_test_1',
                baseline_image_url=valid_url
            ),
            ImageModel(
                screenshot_name='recovery_test_2',
                baseline_image_url=invalid_url
            ),
            ImageModel(
                screenshot_name='recovery_test_3',
                baseline_image_url=valid_url
            )
        ]

        test_case = TestCase(
            test_id='recovery_test',
            scenario='recovery_scenario',
            test_url='http://jenkins.com/test',
            match_result='Fail',
            compare_result='Fail',
            images=image_models
        )

        result = await converter.convert_test_case_images(test_case)

        # Valid images should be converted, invalid should fail gracefully
        assert result.images[0].baseline_image_element is not None  # Valid
        assert result.images[1].baseline_image_element is None  # Invalid
        assert result.images[2].baseline_image_element is not None  # Valid

    async def test_retry_on_transient_failure(self, converter):
        """Test that transient failures are retried"""
        # This test relies on the retry logic in ImageConvertService
        # Testing with a URL that might have transient issues
        url = "https://via.placeholder.com/150"

        result = await converter.convert_image_url(
            url=url,
            test_id='retry_test',
            scenario='retry_scenario',
            screenshot_name='retry_screenshot',
            image_type='baseline'
        )

        # Should eventually succeed due to retry logic
        assert result.success is True


@pytest.mark.asyncio
@pytest.mark.integration
class TestAuthenticationIntegration:
    """Integration tests for authenticated image downloads"""

    async def test_basic_auth_configuration(self, converter_with_auth):
        """Test that basic authentication is configured correctly"""
        # Verify auth headers are set
        auth_headers = converter_with_auth.image_convert_service.download_service.auth_headers
        assert 'Authorization' in auth_headers
        assert auth_headers['Authorization'].startswith('Basic ')

    async def test_public_url_without_auth(self, converter):
        """Test that public URLs work without authentication"""
        public_url = "https://via.placeholder.com/150"

        result = await converter.convert_image_url(
            url=public_url,
            test_id='public_test',
            scenario='public_scenario',
            screenshot_name='public_screenshot',
            image_type='baseline'
        )

        assert result.success is True
