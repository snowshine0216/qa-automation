"""
Pytest configuration and shared fixtures for Visual Diff tests

Provides common fixtures for:
- Configuration loading
- Test data
- Mock objects
- Integration test setup
- Django database fixtures
"""

import pytest
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[1]))

# Django setup
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.visual_diff.data_model import TestCase, TestGroup, ImageModel


# ============================================================================
# Configuration Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def config_service():
    """Provide ConfigurationService instance"""
    return ConfigurationService()


@pytest.fixture(scope="session")
def image_convert_config(config_service):
    """Load image_convert.yaml configuration"""
    return config_service.get_config('image_convert')


@pytest.fixture
def concurrency_limit(image_convert_config):
    """Get concurrency limit from config"""
    return image_convert_config.get('image_convert', {}).get('concurrency_limit', 10)


@pytest.fixture
def max_image_size(image_convert_config):
    """Get max image size from config"""
    return image_convert_config.get('image_convert', {}).get('max_image_size', 5242880)


@pytest.fixture
def cache_enabled(image_convert_config):
    """Get cache enabled flag from config"""
    return image_convert_config.get('image_convert', {}).get('cache_enabled', True)


@pytest.fixture
def use_minio(image_convert_config):
    """Get MinIO enabled flag from config"""
    return image_convert_config.get('image_convert', {}).get('use_minio', False)


@pytest.fixture
def minio_config(image_convert_config):
    """Get MinIO configuration"""
    return image_convert_config.get('image_convert', {}).get('minio', {})


# ============================================================================
# Test Data Fixtures
# ============================================================================

@pytest.fixture
def sample_image_url():
    """Provide a sample public image URL for testing"""
    return "https://via.placeholder.com/150/FF0000/FFFFFF?text=Test"


@pytest.fixture
def sample_baseline_url():
    """Provide sample baseline image URL"""
    return "https://via.placeholder.com/150/0000FF/FFFFFF?text=Baseline"


@pytest.fixture
def sample_current_url():
    """Provide sample current image URL"""
    return "https://via.placeholder.com/150/00FF00/FFFFFF?text=Current"


@pytest.fixture
def sample_mismatch_url():
    """Provide sample mismatch image URL"""
    return "https://via.placeholder.com/150/FFFF00/000000?text=Mismatch"


@pytest.fixture
def invalid_image_url():
    """Provide an invalid image URL for error testing"""
    return "http://invalid-domain-that-does-not-exist-12345.com/image.png"


@pytest.fixture
def sample_credentials():
    """Provide sample authentication credentials"""
    return {
        'username': 'testuser',
        'password': 'testpassword'
    }


# ============================================================================
# Data Model Fixtures
# ============================================================================

@pytest.fixture
def sample_image_model(sample_baseline_url, sample_current_url, sample_mismatch_url):
    """Provide a sample ImageModel with all three image types"""
    return ImageModel(
        screenshot_name='sample_screenshot',
        baseline_image_url=sample_baseline_url,
        current_image_url=sample_current_url,
        mismatch_image_url=sample_mismatch_url
    )


@pytest.fixture
def sample_image_model_partial(sample_baseline_url):
    """Provide a sample ImageModel with only baseline image"""
    return ImageModel(
        screenshot_name='partial_screenshot',
        baseline_image_url=sample_baseline_url,
        current_image_url=None,
        mismatch_image_url=None
    )


@pytest.fixture
def sample_test_case(sample_image_model):
    """Provide a sample TestCase with images"""
    return TestCase(
        test_id='sample_test_123',
        scenario='sample_scenario',
        test_url='http://jenkins.com/job/sample_test',
        match_result='Fail',
        compare_result='Fail',
        images=[sample_image_model]
    )


@pytest.fixture
def sample_test_case_legacy(sample_baseline_url, sample_current_url):
    """Provide a sample TestCase with legacy URL fields"""
    return TestCase(
        test_id='legacy_test_456',
        scenario='legacy_scenario',
        test_url='http://jenkins.com/job/legacy_test',
        match_result='Fail',
        compare_result='Fail',
        baseline_image_url=[sample_baseline_url, sample_baseline_url],
        current_image_url=[sample_current_url]
    )


@pytest.fixture
def sample_test_group(sample_test_case):
    """Provide a sample TestGroup with test cases"""
    test_case_2 = TestCase(
        test_id='sample_test_124',
        scenario='sample_scenario',
        test_url='http://jenkins.com/job/sample_test_2',
        match_result='Pass',
        compare_result='Pass'
    )

    return TestGroup(
        group_name='Sample Test Group',
        group_url='http://jenkins.com/job/sample_group',
        test_cases=[sample_test_case, test_case_2]
    )


@pytest.fixture
def multiple_test_cases(sample_baseline_url):
    """Provide multiple test cases for batch testing"""
    test_cases = []
    for i in range(5):
        image = ImageModel(
            screenshot_name=f'screenshot_{i}',
            baseline_image_url=sample_baseline_url
        )
        test_case = TestCase(
            test_id=f'batch_test_{i}',
            scenario='batch_scenario',
            test_url=f'http://jenkins.com/job/batch_test_{i}',
            match_result='Fail',
            compare_result='Fail',
            images=[image]
        )
        test_cases.append(test_case)
    return test_cases


@pytest.fixture
def multiple_test_groups(sample_baseline_url):
    """Provide multiple test groups for batch group testing"""
    test_groups = []
    for g in range(3):
        test_cases = []
        for i in range(2):
            image = ImageModel(
                screenshot_name=f'group_{g}_screenshot_{i}',
                baseline_image_url=sample_baseline_url
            )
            test_case = TestCase(
                test_id=f'group_{g}_test_{i}',
                scenario=f'group_{g}_scenario',
                test_url=f'http://jenkins.com/job/group_{g}_test_{i}',
                match_result='Fail',
                compare_result='Fail',
                images=[image]
            )
            test_cases.append(test_case)

        test_group = TestGroup(
            group_name=f'Test Group {g}',
            group_url=f'http://jenkins.com/job/group_{g}',
            test_cases=test_cases
        )
        test_groups.append(test_group)
    return test_groups


# ============================================================================
# Pytest Configuration
# ============================================================================

def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test (requires external services)"
    )
    config.addinivalue_line(
        "markers", "unit: mark test as unit test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )


def pytest_collection_modifyitems(config, items):
    """Auto-mark tests based on their names"""
    for item in items:
        # Auto-mark integration tests
        if "integration" in item.nodeid.lower():
            item.add_marker(pytest.mark.integration)

        # Auto-mark slow tests
        if "batch" in item.nodeid.lower() or "performance" in item.nodeid.lower():
            item.add_marker(pytest.mark.slow)


# ============================================================================
# Test Environment Helpers
# ============================================================================

@pytest.fixture
def skip_if_no_minio(use_minio):
    """Skip test if MinIO is not enabled"""
    if not use_minio:
        pytest.skip("MinIO not enabled in configuration")


@pytest.fixture
def skip_if_no_redis():
    """Skip test if Redis is not available"""
    try:
        from django.core.cache import cache
        cache.set('test_key', 'test_value', 1)
        cache.get('test_key')
    except Exception:
        pytest.skip("Redis not available")


# ============================================================================
# Progress Tracking Helpers
# ============================================================================

class ProgressTracker:
    """Helper class to track progress in tests"""

    def __init__(self):
        self.updates = []

    def callback(self, current, total, *args):
        """Record progress update"""
        self.updates.append((current, total) + args)

    def get_updates(self):
        """Get all recorded updates"""
        return self.updates

    def get_last_update(self):
        """Get the last progress update"""
        return self.updates[-1] if self.updates else None

    def reset(self):
        """Reset progress tracking"""
        self.updates = []


@pytest.fixture
def progress_tracker():
    """Provide a progress tracker for batch operations"""
    return ProgressTracker()
