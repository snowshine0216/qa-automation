"""
Unit tests for ConfigurationService

Run with: python manage.py test qm_app.services.configuration_service.test_configuration_service
"""

import unittest
from pathlib import Path
# Django setup for standalone testing
import sys
import os
import django

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.services.configuration_service import get_config_service


class TestConfigurationService(unittest.TestCase):
    """Test cases for ConfigurationService."""

    def setUp(self):
        """Set up test fixtures."""
        self.service = get_config_service()
        # Clear cache before each test
        self.service.clear_cache()

    def test_singleton_pattern(self):
        """Test that ConfigurationService follows singleton pattern."""
        service1 = get_config_service()
        service2 = get_config_service()
        self.assertIs(service1, service2)

    def test_list_available_configs(self):
        """Test listing available configuration files."""
        configs = self.service.list_available_configs()
        self.assertIsInstance(configs, list)
        self.assertGreater(len(configs), 0)
        # Check for known configs
        self.assertIn('analyzer_config', configs)
        self.assertIn('customer_defect_config', configs)
        self.assertIn('visual_model', configs)

    def test_get_config_success(self):
        """Test successfully loading a configuration."""
        config = self.service.get_config('analyzer_config')
        self.assertIsNotNone(config)
        self.assertIsInstance(config, dict)
        self.assertIn('analyzer', config) 

    def test_get_config_not_found(self):
        """Test loading a non-existent configuration."""
        config = self.service.get_config('nonexistent_config')
        self.assertIsNone(config)

    def test_get_value_nested(self):
        """Test getting nested values with dot notation."""
        # Test valid nested key
        model = self.service.get_value(
            'analyzer_config',
            'analyzer.openrouter.model'
        )
        self.assertIsNotNone(model)
        self.assertIsInstance(model, str)

        # Test another nested key
        timeout = self.service.get_value(
            'analyzer_config',
            'analyzer.scraper.timeout'
        )
        self.assertIsNotNone(timeout)
        self.assertEqual(timeout, 30000)

    def test_get_value_with_default(self):
        """Test getting value with default fallback."""
        # Non-existent key should return default
        value = self.service.get_value(
            'analyzer_config',
            'nonexistent.key',
            default='default_value'
        )
        self.assertEqual(value, 'default_value')

        # Non-existent config should return default
        value = self.service.get_value(
            'nonexistent_config',
            'any.key',
            default='fallback'
        )
        self.assertEqual(value, 'fallback')

    def test_config_caching(self):
        """Test configuration caching mechanism."""
        # Load config (should cache it)
        config1 = self.service.get_config('analyzer_config', use_cache=True)
        self.assertIsNotNone(config1)

        # Load again (should use cache)
        config2 = self.service.get_config('analyzer_config', use_cache=True)
        self.assertIs(config1, config2)  # Should be the same object

        # Load without cache
        config3 = self.service.get_config('analyzer_config', use_cache=False)
        self.assertEqual(config1, config3)  # Same content
        # Note: config3 might be the same object due to re-caching

    def test_reload_config(self):
        """Test reloading configuration."""
        # Load config
        config1 = self.service.get_config('analyzer_config')
        self.assertIsNotNone(config1)

        # Reload config
        config2 = self.service.reload_config('analyzer_config')
        self.assertIsNotNone(config2)
        self.assertEqual(config1, config2)

    def test_clear_cache(self):
        """Test clearing the configuration cache."""
        # Load some configs
        self.service.get_config('analyzer_config')
        self.service.get_config('visual_model')

        # Clear cache
        self.service.clear_cache()

        # Configs should still be loadable
        config = self.service.get_config('analyzer_config')
        self.assertIsNotNone(config)

    def test_validate_config_valid(self):
        """Test validating a valid configuration."""
        is_valid, errors = self.service.validate_config('analyzer_config')
        self.assertTrue(is_valid)
        self.assertEqual(len(errors), 0)

    def test_validate_config_with_required_keys(self):
        """Test validating configuration with required keys."""
        # Valid required keys
        is_valid, errors = self.service.validate_config(
            'analyzer_config',
            required_keys=['analyzer']
        )
        self.assertTrue(is_valid)
        self.assertEqual(len(errors), 0)

        # Invalid required keys
        is_valid, errors = self.service.validate_config(
            'analyzer_config',
            required_keys=['nonexistent_key']
        )
        self.assertFalse(is_valid)
        self.assertGreater(len(errors), 0)

    def test_validate_config_not_found(self):
        """Test validating a non-existent configuration."""
        is_valid, errors = self.service.validate_config('nonexistent_config')
        self.assertFalse(is_valid)
        self.assertGreater(len(errors), 0)

    def test_get_config_info(self):
        """Test getting configuration metadata."""
        info = self.service.get_config_info('analyzer_config')
        self.assertIsInstance(info, dict)
        self.assertEqual(info['name'], 'analyzer_config')
        self.assertTrue(info['exists'])
        self.assertIn('file_path', info)
        self.assertIn('size_bytes', info)
        self.assertIn('top_level_keys', info)
        self.assertIn('analyzer', info['top_level_keys'])

    def test_get_config_info_not_found(self):
        """Test getting info for non-existent configuration."""
        info = self.service.get_config_info('nonexistent_config')
        self.assertIsInstance(info, dict)
        self.assertEqual(info['name'], 'nonexistent_config')
        self.assertFalse(info['exists'])

    def test_analyzer_config_structure(self):
        """Test specific structure of analyzer_config."""
        config = self.service.get_config('analyzer_config')
        self.assertIsNotNone(config)

        # Check main sections
        self.assertIn('analyzer', config)
        analyzer = config['analyzer']

        # Check subsections
        self.assertIn('openrouter', analyzer)
        self.assertIn('azure_openai', analyzer)
        self.assertIn('scraper', analyzer)
        self.assertIn('screenshot', analyzer)
        self.assertIn('classification', analyzer)

        # Check specific values
        self.assertIsNotNone(analyzer['openrouter']['model'])
        self.assertIsNotNone(analyzer['scraper']['timeout'])

    def test_customer_defect_config_structure(self):
        """Test specific structure of customer_defect_config."""
        config = self.service.get_config('customer_defect_config')
        self.assertIsNotNone(config)

        # Check required keys
        self.assertIn('project_keys', config)
        self.assertIn('timezone', config)
        self.assertIn('batch_size', config)

        # Check types
        self.assertIsInstance(config['project_keys'], list)
        self.assertIsInstance(config['timezone'], str)
        self.assertIsInstance(config['batch_size'], int)

    def test_visual_model_config_structure(self):
        """Test specific structure of visual_model."""
        config = self.service.get_config('visual_model')
        self.assertIsNotNone(config)

        # Check required keys
        self.assertIn('base_url', config)
        self.assertIn('models', config)

        # Check types
        self.assertIsInstance(config['base_url'], str)
        self.assertIsInstance(config['models'], list)

        # Check models structure
        if config['models']:
            model = config['models'][0]
            self.assertIn('name', model)
            self.assertIn('price', model)


if __name__ == '__main__':

    try:
        django.setup()
    except Exception as e:
        print(f"Warning: Django setup failed: {e}")

    # Run tests
    unittest.main()
