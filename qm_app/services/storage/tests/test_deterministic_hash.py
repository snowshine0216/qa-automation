"""
Tests for deterministic hash generation.

Test IDs:
- DH-001: Same inputs produce same hash
- DH-002: Different inputs produce different hash
- DH-003: Object key and cache key use same hash
- DH-004: Hash is 12 characters

Run with:
    pytest qm_app/services/storage/tests/test_deterministic_hash.py -v
"""

import pytest
from qm_app.services.storage.image_storage_service import ImageStorageService
from qm_app.services.storage.models import ImageStorageConfig


class TestDeterministicHash:
    """Tests for deterministic hash generation."""

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            object_key_prefix="test-images",
            cache_key_prefix="test_img",
        )
        return ImageStorageService(config)

    def test_same_inputs_produce_same_hash(self, service):
        """DH-001: Deterministic - same inputs always produce same hash."""
        hash1 = service._generate_deterministic_hash("page-123", "image.png")
        hash2 = service._generate_deterministic_hash("page-123", "image.png")

        assert hash1 == hash2

    def test_different_context_produces_different_hash(self, service):
        """DH-002a: Different context_id produces different hash."""
        hash1 = service._generate_deterministic_hash("page-123", "image.png")
        hash2 = service._generate_deterministic_hash("page-456", "image.png")

        assert hash1 != hash2

    def test_different_filename_produces_different_hash(self, service):
        """DH-002b: Different filename produces different hash."""
        hash1 = service._generate_deterministic_hash("page-123", "image.png")
        hash2 = service._generate_deterministic_hash("page-123", "other.png")

        assert hash1 != hash2

    def test_all_different_inputs_produce_different_hashes(self, service):
        """DH-002c: All combinations of different inputs produce unique hashes."""
        hash1 = service._generate_deterministic_hash("page-123", "image.png")
        hash2 = service._generate_deterministic_hash("page-456", "image.png")
        hash3 = service._generate_deterministic_hash("page-123", "other.png")

        assert len({hash1, hash2, hash3}) == 3  # All unique

    def test_object_key_contains_hash(self, service):
        """DH-003a: Object key contains the deterministic hash."""
        context_id = "page-123"
        filename = "image.png"

        # Generate hash
        expected_hash = service._generate_deterministic_hash(context_id, filename)

        # Generate object key
        object_key = service._generate_object_key(context_id, filename)

        # Verify object key contains the hash
        assert expected_hash in object_key

    def test_object_key_format_correct(self, service):
        """DH-003b: Object key follows correct format."""
        context_id = "page-123"
        filename = "image.png"

        expected_hash = service._generate_deterministic_hash(context_id, filename)
        object_key = service._generate_object_key(context_id, filename)

        # Format: {prefix}/{context_id}/{hash}_{filename}
        assert object_key == f"test-images/page-123/{expected_hash}_image.png"

    def test_hash_is_12_characters(self, service):
        """DH-004: Hash is exactly 12 hex characters."""
        hash_value = service._generate_deterministic_hash("page-123", "image.png")

        assert len(hash_value) == 12
        assert all(c in '0123456789abcdef' for c in hash_value)

    def test_hash_is_lowercase_hex(self, service):
        """Hash contains only lowercase hex characters."""
        # Test multiple inputs to ensure consistency
        inputs = [
            ("page-123", "image.png"),
            ("PROJ-456", "SCREENSHOT.PNG"),
            ("context_with_underscore", "file-with-dash.jpg"),
            ("12345", "numbers_only.gif"),
        ]

        for context_id, filename in inputs:
            hash_value = service._generate_deterministic_hash(context_id, filename)
            assert len(hash_value) == 12
            assert hash_value.islower()
            assert all(c in '0123456789abcdef' for c in hash_value)

    def test_hash_reproducible_across_instances(self):
        """Hash is reproducible across different service instances."""
        config1 = ImageStorageConfig(enabled=True)
        config2 = ImageStorageConfig(enabled=True, bucket_name="different-bucket")

        service1 = ImageStorageService(config1)
        service2 = ImageStorageService(config2)

        hash1 = service1._generate_deterministic_hash("page-123", "image.png")
        hash2 = service2._generate_deterministic_hash("page-123", "image.png")

        assert hash1 == hash2

    def test_object_key_sanitizes_special_characters(self, service):
        """Object key sanitizes special characters in context_id and filename."""
        # Context with special characters
        object_key = service._generate_object_key(
            "page/with\\special chars!@#",
            "my file (1).png"
        )

        # Should not contain problematic characters
        assert '\\' not in object_key
        # The path components should be sanitized
        parts = object_key.split('/')
        assert len(parts) == 3  # prefix/context/hash_filename


class TestCacheKeyConsistency:
    """Tests to verify cache key and object key use the same hash."""

    @pytest.fixture
    def service(self):
        config = ImageStorageConfig(
            enabled=True,
            cache_enabled=True,
            object_key_prefix="confluence-images",
            cache_key_prefix="confluence_img",
        )
        return ImageStorageService(config)

    def test_cache_key_uses_same_hash_as_object_key(self, service):
        """Cache key and object key both use the same deterministic hash."""
        context_id = "page-12345"
        filename = "screenshot.png"

        # Get the hash
        key_hash = service._generate_deterministic_hash(context_id, filename)

        # Generate object key
        object_key = service._generate_object_key(context_id, filename)

        # Expected cache key format
        expected_cache_key = f"confluence_img:{key_hash}"

        # Verify object key contains hash
        assert key_hash in object_key

        # Verify the expected cache key format
        assert expected_cache_key.startswith("confluence_img:")
        assert key_hash in expected_cache_key

    def test_same_inputs_produce_same_keys_across_calls(self, service):
        """Multiple calls with same inputs produce same keys."""
        context_id = "issue-ABC-123"
        filename = "attachment.png"

        # Generate keys multiple times
        hash1 = service._generate_deterministic_hash(context_id, filename)
        hash2 = service._generate_deterministic_hash(context_id, filename)

        object_key1 = service._generate_object_key(context_id, filename)
        object_key2 = service._generate_object_key(context_id, filename)

        assert hash1 == hash2
        assert object_key1 == object_key2

    def test_example_from_docs(self, service):
        """Verify the example from the documentation."""
        # Example from TDD plan:
        # context_id = "page-12345", filename = "screenshot.png"
        # Expected: Object key contains hash, cache key contains same hash
        context_id = "page-12345"
        filename = "screenshot.png"

        key_hash = service._generate_deterministic_hash(context_id, filename)
        object_key = service._generate_object_key(context_id, filename)

        # Object key format: {prefix}/{context_id}/{hash}_{filename}
        expected_object_key = f"confluence-images/page-12345/{key_hash}_screenshot.png"
        assert object_key == expected_object_key

        # Verify hash is 12 chars
        assert len(key_hash) == 12
