"""
Tests for skip_reason field and is_skipped computed property in ExtractedImage.

Test IDs:
- EI-001: New image has no skip_reason
- EI-002: Image with skip_reason set
- EI-003: with_skip_reason creates new instance
- EI-004: with_storage_info can set skip_reason
- EI-005: Skipped image has no base64_data_uri

Run with:
    pytest qm_app/services/storage/tests/test_extracted_image_skip_reason.py -v
"""

from qm_app.services.storage.models import ExtractedImage


class TestExtractedImageSkipReason:
    """Tests for skip_reason field and is_skipped computed property."""

    def test_new_image_has_no_skip_reason(self):
        """EI-001: New image has skip_reason=None and is_skipped=False."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        assert image.skip_reason is None
        assert image.is_skipped is False

    def test_image_with_skip_reason_is_skipped(self):
        """EI-002: Image with skip_reason set has is_skipped=True."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            skip_reason="size_exceeds_limit",
        )

        assert image.skip_reason == "size_exceeds_limit"
        assert image.is_skipped is True

    def test_with_skip_reason_creates_new_instance(self):
        """EI-003: with_skip_reason creates new instance, original unchanged."""
        original = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        skipped = original.with_skip_reason("network_timeout")

        # Original unchanged
        assert original.skip_reason is None
        assert original.is_skipped is False

        # New instance has skip_reason
        assert skipped.skip_reason == "network_timeout"
        assert skipped.is_skipped is True

        # Source URL preserved
        assert skipped.source_url == original.source_url
        assert skipped.filename == original.filename

    def test_with_storage_info_can_set_skip_reason(self):
        """EI-004: with_storage_info can set skip_reason."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
        )

        result = image.with_storage_info(skip_reason="download_failed")

        assert result.skip_reason == "download_failed"
        assert result.is_skipped is True

    def test_skipped_image_has_no_base64_data(self):
        """EI-005: Skipped image has no base64_data_uri."""
        image = ExtractedImage(
            source_url="https://example.com/large.png",
            filename="large.png",
            skip_reason="size_exceeds_limit",
        )

        assert image.has_base64_data is False
        assert image.is_skipped is True
        assert image.base64_data_uri is None

    def test_all_skip_reason_values(self):
        """Verify all documented skip_reason values work."""
        reasons = [
            "size_exceeds_limit",
            "network_timeout",
            "source_not_found",
            "storage_download_failed",
            "unsupported_content_type",
            "download_failed",
            "store_failed",
        ]

        for reason in reasons:
            image = ExtractedImage(
                source_url="https://example.com/image.png",
                skip_reason=reason,
            )
            assert image.skip_reason == reason
            assert image.is_skipped is True

    def test_image_with_base64_and_skip_reason_both_properties(self):
        """Image with both base64 and skip_reason has both properties true."""
        # This is an edge case - normally you wouldn't have both
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri="data:image/png;base64,abc...",
            skip_reason="some_warning",
        )

        assert image.has_base64_data is True
        assert image.is_skipped is True

    def test_with_skip_reason_preserves_other_fields(self):
        """with_skip_reason preserves all existing fields."""
        original = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            alt_text="Test image",
            content_type="image/png",
            minio_url="https://minio.example.com/bucket/key",
            object_key="bucket/key",
        )

        skipped = original.with_skip_reason("network_timeout")

        assert skipped.source_url == original.source_url
        assert skipped.filename == original.filename
        assert skipped.alt_text == original.alt_text
        assert skipped.content_type == original.content_type
        assert skipped.minio_url == original.minio_url
        assert skipped.object_key == original.object_key
        assert skipped.skip_reason == "network_timeout"

    def test_with_storage_info_preserves_skip_reason_if_not_overwritten(self):
        """with_storage_info preserves skip_reason if not explicitly set."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            skip_reason="existing_reason",
        )

        # Update with storage info but don't touch skip_reason
        updated = image.with_storage_info(
            object_key="new/object/key",
        )

        # skip_reason should be preserved
        assert updated.skip_reason == "existing_reason"
        assert updated.object_key == "new/object/key"

    def test_with_storage_info_can_overwrite_skip_reason(self):
        """with_storage_info can overwrite existing skip_reason."""
        image = ExtractedImage(
            source_url="https://example.com/image.png",
            filename="test.png",
            skip_reason="old_reason",
        )

        updated = image.with_storage_info(skip_reason="new_reason")

        assert updated.skip_reason == "new_reason"


class TestExtractedImageComputedProperties:
    """Test interaction between computed properties."""

    def test_is_stored_independent_of_skip_reason(self):
        """is_stored depends only on object_key, not skip_reason."""
        # Not stored, not skipped
        image1 = ExtractedImage(source_url="https://example.com/1.png")
        assert image1.is_stored is False
        assert image1.is_skipped is False

        # Not stored, skipped
        image2 = ExtractedImage(
            source_url="https://example.com/2.png",
            skip_reason="download_failed"
        )
        assert image2.is_stored is False
        assert image2.is_skipped is True

        # Stored, not skipped
        image3 = ExtractedImage(
            source_url="https://example.com/3.png",
            object_key="bucket/key"
        )
        assert image3.is_stored is True
        assert image3.is_skipped is False

        # Stored, skipped (edge case)
        image4 = ExtractedImage(
            source_url="https://example.com/4.png",
            object_key="bucket/key",
            skip_reason="some_warning"
        )
        assert image4.is_stored is True
        assert image4.is_skipped is True

    def test_needs_download_independent_of_skip_reason(self):
        """needs_download depends on object_key and base64, not skip_reason."""
        # Has object_key, no base64 -> needs download
        image1 = ExtractedImage(
            source_url="https://example.com/1.png",
            object_key="bucket/key"
        )
        assert image1.needs_download is True

        # Has object_key, no base64, but skipped -> still needs_download True
        # (computed property doesn't consider skip_reason)
        image2 = ExtractedImage(
            source_url="https://example.com/2.png",
            object_key="bucket/key",
            skip_reason="some_reason"
        )
        assert image2.needs_download is True

        # Has both -> no download needed
        image3 = ExtractedImage(
            source_url="https://example.com/3.png",
            object_key="bucket/key",
            base64_data_uri="data:image/png;base64,abc..."
        )
        assert image3.needs_download is False
