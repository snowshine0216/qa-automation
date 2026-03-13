"""
Unit Tests for ExtractedImage Pydantic Model.

Tests cover:
- URL validation (http, https, data URIs)
- Content type validation
- Base64 data URI validation
- Computed properties (is_stored, has_base64_data, needs_download)
- Frozen model update patterns (model_copy, with_storage_info)
- Serialization round-trip (model_dump, model_validate)

Run with:
    pytest qm_app/services/storage/tests/test_extracted_image_model.py -v

Design Reference:
    qm_app/services/storage/docs/IMAGE_STORAGE_ENHANCEMENT_TDD_PLAN.md - Section 5.2.6
"""

import pytest
from pydantic import ValidationError

from qm_app.services.storage.models.extracted_image import ExtractedImage


# =============================================================================
# URL Validation Tests
# =============================================================================


class TestExtractedImageURLValidation:
    """Test URL validation in ExtractedImage model."""

    def test_valid_http_url_accepted(self):
        """PM-001: Valid HTTP URL creates instance."""
        image = ExtractedImage(source_url="http://example.com/image.png")
        assert image.source_url == "http://example.com/image.png"

    def test_valid_https_url_accepted(self):
        """PM-001: Valid HTTPS URL creates instance."""
        image = ExtractedImage(source_url="https://example.com/image.png")
        assert image.source_url == "https://example.com/image.png"

    def test_invalid_url_rejected(self):
        """PM-002: Invalid URL raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(source_url="not-a-url")

        assert "Invalid URL format" in str(exc_info.value)

    def test_empty_url_rejected(self):
        """PM-002: Empty URL raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(source_url="")

        assert "source_url" in str(exc_info.value).lower()

    def test_data_uri_accepted_as_source(self):
        """PM-003: Data URI accepted as source_url."""
        image = ExtractedImage(
            source_url="data:image/png;base64,iVBORw0KGgo="
        )
        assert image.source_url.startswith("data:")

    def test_ftp_url_rejected(self):
        """FTP URLs should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(source_url="ftp://example.com/image.png")

        assert "Invalid URL format" in str(exc_info.value)


# =============================================================================
# Computed Properties Tests
# =============================================================================


class TestExtractedImageComputedProperties:
    """Test computed properties in ExtractedImage model."""

    def test_is_stored_false_when_no_object_key(self):
        """PM-004: is_stored is False when object_key is None."""
        image = ExtractedImage(source_url="https://example.com/1.png")
        assert image.is_stored is False

    def test_is_stored_true_when_has_object_key(self):
        """PM-004: is_stored is True when object_key is present."""
        image = ExtractedImage(
            source_url="https://example.com/2.png",
            object_key="images/test.png",
        )
        assert image.is_stored is True

    def test_has_base64_data_false_when_none(self):
        """PM-004: has_base64_data is False when base64_data_uri is None."""
        image = ExtractedImage(source_url="https://example.com/1.png")
        assert image.has_base64_data is False

    def test_has_base64_data_true_when_present(self):
        """PM-004: has_base64_data is True when base64_data_uri is present."""
        image = ExtractedImage(
            source_url="https://example.com/3.png",
            base64_data_uri="data:image/png;base64,iVBOR...",
        )
        assert image.has_base64_data is True

    def test_needs_download_false_when_not_stored(self):
        """PM-004: needs_download is False when not stored."""
        image = ExtractedImage(source_url="https://example.com/1.png")
        assert image.needs_download is False

    def test_needs_download_true_when_stored_without_base64(self):
        """PM-004: needs_download is True when stored but no base64."""
        image = ExtractedImage(
            source_url="https://example.com/2.png",
            object_key="images/test.png",
        )
        assert image.is_stored is True
        assert image.has_base64_data is False
        assert image.needs_download is True

    def test_needs_download_false_when_has_base64(self):
        """PM-004: needs_download is False when base64 is present."""
        image = ExtractedImage(
            source_url="https://example.com/3.png",
            object_key="images/test.png",
            base64_data_uri="data:image/png;base64,iVBOR...",
        )
        assert image.needs_download is False


# =============================================================================
# Frozen Model Update Tests
# =============================================================================


class TestExtractedImageFrozenUpdate:
    """Test frozen model update patterns."""

    def test_model_copy_creates_new_instance(self):
        """PM-005: model_copy creates new frozen instance."""
        image = ExtractedImage(source_url="https://example.com/image.png")
        updated = image.model_copy(update={"object_key": "new/key"})

        assert image is not updated
        assert image.object_key is None
        assert updated.object_key == "new/key"

    def test_with_storage_info_creates_updated_instance(self):
        """PM-006: with_storage_info creates updated instance."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        stored = image.with_storage_info(
            object_key="images/page-123/test.png",
            minio_url="https://minio.example.com/...",
            base64_data_uri="data:image/png;base64,iVBOR...",
            stored_at="2026-01-24T10:00:00Z",
            expires_at="2026-01-24T10:30:00Z",
        )

        assert stored.object_key == "images/page-123/test.png"
        assert stored.minio_url.startswith("https://")
        assert stored.base64_data_uri.startswith("data:")
        assert stored.filename == "test.png"  # Preserved
        assert stored.source_url == image.source_url  # Preserved

    def test_with_storage_info_preserves_unset_fields(self):
        """with_storage_info preserves fields not being updated."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="original.png",
            alt_text="Original alt text",
        )

        updated = image.with_storage_info(object_key="new/key")

        assert updated.filename == "original.png"
        assert updated.alt_text == "Original alt text"
        assert updated.object_key == "new/key"

    def test_with_storage_info_can_override_content_type(self):
        """with_storage_info can override content_type."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            content_type="image/png",
        )

        updated = image.with_storage_info(content_type="image/jpeg")

        assert updated.content_type == "image/jpeg"


# =============================================================================
# Serialization Tests
# =============================================================================


class TestExtractedImageSerialization:
    """Test serialization and deserialization."""

    def test_serialization_round_trip(self):
        """PM-007: model_dump -> model_validate round-trip."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            object_key="images/test.png",
            content_type="image/png",
        )

        # Serialize
        data = image.model_dump()

        # Deserialize
        restored = ExtractedImage.model_validate(data)

        assert restored == image
        assert restored.source_url == image.source_url
        assert restored.object_key == image.object_key

    def test_serialization_includes_computed_fields(self):
        """Serialization includes computed field values."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            object_key="images/test.png",
        )

        data = image.model_dump()

        assert "is_stored" in data
        assert data["is_stored"] is True
        assert "has_base64_data" in data
        assert "needs_download" in data

    def test_serialization_with_all_fields(self):
        """Test serialization with all fields populated."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            alt_text="Test image",
            content_type="image/png",
            minio_url="https://minio.example.com/bucket/key",
            base64_data_uri="data:image/png;base64,iVBOR...",
            object_key="images/test.png",
            stored_at="2026-01-24T10:00:00Z",
            expires_at="2026-01-24T10:30:00Z",
            size_bytes=12345,
        )

        data = image.model_dump()
        restored = ExtractedImage.model_validate(data)

        assert restored == image
        assert restored.size_bytes == 12345


# =============================================================================
# Content Type Validation Tests
# =============================================================================


class TestExtractedImageContentTypeValidation:
    """Test content type validation."""

    def test_valid_content_types_accepted(self):
        """Valid image MIME types are accepted."""
        valid_types = [
            "image/png",
            "image/jpeg",
            "image/gif",
            "image/webp",
            "image/svg+xml",
        ]

        for content_type in valid_types:
            image = ExtractedImage(
                source_url="https://example.com/image",
                content_type=content_type,
            )
            assert image.content_type == content_type

    def test_none_content_type_accepted(self):
        """None content type is accepted (auto-detection)."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            content_type=None,
        )
        assert image.content_type is None

    def test_unknown_content_type_accepted(self):
        """Unknown content types are accepted (permissive validation)."""
        image = ExtractedImage(
            source_url="https://example.com/image",
            content_type="application/octet-stream",
        )
        assert image.content_type == "application/octet-stream"


# =============================================================================
# Base64 Data URI Validation Tests
# =============================================================================


class TestExtractedImageBase64Validation:
    """Test base64 data URI validation."""

    def test_valid_base64_uri_accepted(self):
        """Valid base64 data URI passes validation."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri="data:image/png;base64,iVBORw0KGgo=",
        )

        assert image.has_base64_data is True

    def test_invalid_base64_uri_rejected(self):
        """CD-004: Pydantic validates base64 data URI format."""
        with pytest.raises(ValidationError) as exc_info:
            ExtractedImage(
                source_url="https://example.com/image.png",
                base64_data_uri="not-a-valid-data-uri",
            )

        assert "base64_data_uri" in str(exc_info.value)

    def test_none_base64_uri_accepted(self):
        """None base64 data URI is accepted."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri=None,
        )
        assert image.base64_data_uri is None


# =============================================================================
# Size Bytes Tests
# =============================================================================


class TestExtractedImageSizeBytes:
    """Test size_bytes field."""

    def test_positive_size_accepted(self):
        """Positive size_bytes is accepted."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            size_bytes=12345,
        )
        assert image.size_bytes == 12345

    def test_zero_size_accepted(self):
        """Zero size_bytes is accepted."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            size_bytes=0,
        )
        assert image.size_bytes == 0

    def test_negative_size_rejected(self):
        """Negative size_bytes is rejected."""
        with pytest.raises(ValidationError):
            ExtractedImage(
                source_url="https://example.com/image.png",
                size_bytes=-1,
            )
