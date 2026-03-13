"""
Unit tests for SimpleModelFactory V2 (multi-provider support).

Tests the unified name-based configuration system with support for:
- OpenRouter
- Azure OpenAI
- Vertex AI / Gemini
- Direct OpenAI

Design Reference: qm_app/services/shared/docs/GEMINI_VERTEX_AI_ENHANCEMENT.md
"""

import pytest
from pathlib import Path
from unittest.mock import patch
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.shared.models.agent_model_config import (
    load_model_profile,
    list_model_profile_names,
    ModelProfile,
)


class TestModelFactoryV2:
    """Test unified model factory with multi-provider support."""

    @pytest.fixture(autouse=True)
    def reset_factory(self):
        """Reset factory cache before each test."""
        SimpleModelFactory.reset_cache()
        yield

    def test_load_profile_by_name_azure(self):
        """Test loading Azure model profile by name."""
        profile = load_model_profile(name="azure/4o")
        assert profile.name == "azure/4o"
        assert profile.provider == "azure"
        assert profile.model == "gpt-4o"
        assert profile.base_url is not None
        assert profile.api_key is not None
        assert profile.api_version is not None

    def test_load_profile_by_name_openrouter(self):
        """Test loading OpenRouter model profile by name."""
        profile = load_model_profile(name="openrouter/claude-sonnet-4.5")
        assert profile.name == "openrouter/claude-sonnet-4.5"
        assert profile.provider == "openrouter"
        assert profile.model == "anthropic/claude-sonnet-4.5"
        assert profile.api_key is not None

    def test_create_azure_bundle(self):
        """Test creating Azure model bundle."""
        bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        assert bundle.model is not None
        assert bundle.temperature == 0.0
        assert bundle.include_usage is True
        assert "azure/" in bundle.model.model

    def test_create_openrouter_bundle(self):
        """Test creating OpenRouter model bundle."""
        bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")
        assert bundle.model is not None
        assert "openrouter/" in bundle.model.model

    @patch('os.environ', {})
    def test_create_vertex_ai_bundle_sets_env_vars(self):
        """Test that Vertex AI bundle creation sets required environment variables."""
        import os

        # Clear env vars first
        for key in ["VERTEX_PROJECT", "VERTEX_LOCATION", "GOOGLE_APPLICATION_CREDENTIALS"]:
            os.environ.pop(key, None)

        # Note: This will fail if VERTEX_AI_PROJECT_ID is not set in settings
        # In a real test environment, use a test config file with mock values
        try:
            bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")

            # Check environment variables were set
            assert "VERTEX_PROJECT" in os.environ
            assert "VERTEX_LOCATION" in os.environ
            assert "GOOGLE_APPLICATION_CREDENTIALS" in os.environ

            # Check model configuration
            assert bundle.model is not None
            assert "vertex_ai/" in bundle.model.model
        except ValueError as e:
            # If project_id or service_account_json_path not configured, skip test
            if "not resolved" in str(e):
                pytest.skip("Vertex AI configuration not set in environment")
            raise

    def test_list_model_names(self):
        """Test listing model configuration names."""
        names = SimpleModelFactory.list_model_names()
        assert isinstance(names, list)
        assert "azure/4o" in names
        assert "openrouter/claude-sonnet-4.5" in names
        assert "vertex_ai/gemini-2.5-pro" in names

    def test_invalid_name_raises_error(self):
        """Test that invalid name raises ValueError."""
        with pytest.raises(ValueError, match="not found"):
            SimpleModelFactory.create_model_bundle_v2(name="invalid-config-name")

    def test_profile_caching(self):
        """Test that profile caching works to avoid repeated file I/O."""
        # First call loads from file
        profile1 = load_model_profile(name="azure/4o")

        # Create bundle (should use cache)
        bundle1 = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

        # Second call should use cache
        bundle2 = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

        # Both should work
        assert bundle1.model is not None
        assert bundle2.model is not None

    def test_cache_reset_clears_profiles(self):
        """Test that reset_cache clears profile cache."""
        # Load a profile
        _ = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

        # Verify cache has entries
        assert len(SimpleModelFactory._cached_profiles) > 0

        # Reset cache
        SimpleModelFactory.reset_cache()

        # Verify cache is empty
        assert len(SimpleModelFactory._cached_profiles) == 0


class TestVertexAIModelFactory:
    """Test Vertex AI model bundle creation."""

    @pytest.fixture(autouse=True)
    def reset_factory(self):
        """Reset factory cache before each test."""
        SimpleModelFactory.reset_cache()
        yield

    def test_create_vertex_bundle_by_name(self):
        """Test creating Vertex AI bundle by name."""
        try:
            bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")
            assert bundle.model is not None
            assert "vertex_ai/" in bundle.model.model
        except ValueError as e:
            if "not resolved" in str(e):
                pytest.skip("Vertex AI configuration not set in environment")
            raise

    def test_vertex_profile_resolution(self):
        """Test Vertex AI profile field resolution."""
        try:
            profile = load_model_profile(name="vertex_ai/gemini-2.5-pro")
            assert profile.provider == "vertex_ai"
            assert profile.model == "gemini-2.5-pro"
            # These will be None if not configured, but we test structure
            assert hasattr(profile, 'project_id')
            assert hasattr(profile, 'service_account_json_path')
        except ValueError as e:
            if "not resolved" in str(e):
                pytest.skip("Vertex AI configuration not set in environment")
            raise

    def test_vertex_model_id_format(self):
        """Test that Vertex AI models get correct model ID prefix."""
        try:
            bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")
            assert bundle.model.model.startswith("vertex_ai/")
        except ValueError as e:
            if "not resolved" in str(e):
                pytest.skip("Vertex AI configuration not set in environment")
            raise


class TestProviderRouting:
    """Test provider-specific routing logic."""

    @pytest.fixture(autouse=True)
    def reset_factory(self):
        """Reset factory cache before each test."""
        SimpleModelFactory.reset_cache()
        yield

    def test_azure_provider_routing(self):
        """Test that Azure provider routes correctly."""
        bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        assert "azure/" in bundle.model.model

    def test_openrouter_provider_routing(self):
        """Test that OpenRouter provider routes correctly."""
        bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")
        assert "openrouter/" in bundle.model.model

    def test_provider_specific_model_id_prefix(self):
        """Test that provider-specific model IDs have correct prefixes."""
        azure_bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        openrouter_bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")

        assert azure_bundle.model.model.startswith("azure/")
        assert openrouter_bundle.model.model.startswith("openrouter/")


class TestConfigurationValidation:
    """Test configuration validation and error handling."""

    @pytest.fixture(autouse=True)
    def reset_factory(self):
        """Reset factory cache before each test."""
        SimpleModelFactory.reset_cache()
        yield

    def test_missing_name_field(self):
        """Test that missing name field raises ValueError."""
        # This would require a malformed config file
        # We can test this with a custom config path in integration tests
        pass

    def test_missing_model_field(self):
        """Test that missing model field raises ValueError."""
        # This would require a malformed config file
        # We can test this with a custom config path in integration tests
        pass

    def test_list_model_profile_names(self):
        """Test listing all model profile names."""
        names = list_model_profile_names()
        assert isinstance(names, list)
        assert len(names) > 0
        assert all(isinstance(name, str) for name in names)
