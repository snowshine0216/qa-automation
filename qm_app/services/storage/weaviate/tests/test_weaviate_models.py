"""Test model validation and type safety."""

import pytest
from pydantic import ValidationError

from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    PropertyDefinition,
    PropertyDataType,
    CreateCollectionInput,
    InsertDocumentInput,
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)


class TestPropertyDefinition:
    """Test PropertyDefinition validation."""

    def test_valid_property(self):
        """Happy: Valid property definition."""
        prop = PropertyDefinition(
            name="test_field",
            data_type=PropertyDataType.TEXT,
            vectorize=True,
            description="Test field",
        )
        assert prop.name == "test_field"
        assert prop.data_type == PropertyDataType.TEXT

    def test_invalid_name_with_spaces(self):
        """Negative: Property name cannot contain spaces."""
        with pytest.raises(ValidationError) as exc_info:
            PropertyDefinition(name="test field", data_type=PropertyDataType.TEXT)
        assert "alphanumeric" in str(exc_info.value)

    def test_invalid_name_starts_with_digit(self):
        """Negative: Property name cannot start with digit."""
        with pytest.raises(ValidationError):
            PropertyDefinition(name="1test", data_type=PropertyDataType.TEXT)

    def test_valid_name_with_underscore(self):
        """Edge: Underscores are allowed in property names."""
        prop = PropertyDefinition(
            name="test_field_name", data_type=PropertyDataType.TEXT
        )
        assert prop.name == "test_field_name"


class TestCreateCollectionInput:
    """Test CreateCollectionInput validation."""

    def test_valid_collection_input(self):
        """Happy: Valid collection creation input."""
        input_data = CreateCollectionInput(
            collection_name="TestCollection",
            properties=[
                PropertyDefinition(name="title", data_type=PropertyDataType.TEXT),
                PropertyDefinition(name="content", data_type=PropertyDataType.TEXT),
            ],
        )
        assert input_data.collection_name == "TestCollection"
        assert len(input_data.properties) == 2

    def test_collection_name_must_start_uppercase(self):
        """Negative: Collection name must start with uppercase."""
        with pytest.raises(ValidationError) as exc_info:
            CreateCollectionInput(
                collection_name="testCollection",
                properties=[
                    PropertyDefinition(name="field", data_type=PropertyDataType.TEXT)
                ],
            )
        assert "uppercase" in str(exc_info.value)

    def test_collection_name_too_short(self):
        """Negative: Collection name must be at least 2 characters."""
        with pytest.raises(ValidationError):
            CreateCollectionInput(
                collection_name="T",
                properties=[
                    PropertyDefinition(name="field", data_type=PropertyDataType.TEXT)
                ],
            )

    def test_requires_at_least_one_text_property(self):
        """Negative: Must have at least one TEXT property for vectorization."""
        with pytest.raises(ValidationError) as exc_info:
            CreateCollectionInput(
                collection_name="TestCollection",
                properties=[
                    PropertyDefinition(name="count", data_type=PropertyDataType.INT),
                ],
            )
        assert "TEXT property" in str(exc_info.value)


class TestInsertDocumentInput:
    """Test InsertDocumentInput validation."""

    def test_valid_document_input(self):
        """Happy: Valid document insert input."""
        input_data = InsertDocumentInput(
            title="Test Document",
            content="Document content",
            source_type=SourceType.TEST_CASE,
            source_id="TC-001",
            metadata='{"key": "value"}',
        )
        assert input_data.title == "Test Document"
        assert input_data.source_type == SourceType.TEST_CASE

    def test_invalid_json_metadata(self):
        """Negative: Metadata must be valid JSON."""
        with pytest.raises(ValidationError) as exc_info:
            InsertDocumentInput(
                title="Test",
                content="Content",
                source_type=SourceType.RCA,
                source_id="RCA-001",
                metadata="invalid json",
            )
        assert "JSON" in str(exc_info.value)

    def test_content_length_limits(self):
        """Edge: Content has maximum length."""
        with pytest.raises(ValidationError):
            InsertDocumentInput(
                title="Test",
                content="x" * 60000,  # Exceeds 50000 limit
                source_type=SourceType.RCA,
                source_id="RCA-001",
            )


class TestBatchInsertInput:
    """Test BatchInsertInput validation."""

    def test_valid_batch_input(self):
        """Happy: Valid batch insert input."""
        input_data = BatchInsertInput(
            collection_name="TestCollection",
            documents=[
                BatchDocumentInput(
                    title="Doc 1",
                    content="Content 1",
                    source_type=SourceType.TEST_CASE,
                    source_id="TC-001",
                ),
                BatchDocumentInput(
                    title="Doc 2",
                    content="Content 2",
                    source_type=SourceType.RCA,
                    source_id="RCA-001",
                ),
            ],
        )
        assert len(input_data.documents) == 2

    def test_batch_size_limit(self):
        """Negative: Batch size cannot exceed 500."""
        with pytest.raises(ValidationError):
            BatchInsertInput(
                documents=[
                    BatchDocumentInput(
                        title=f"Doc {i}",
                        content=f"Content {i}",
                        source_type=SourceType.TEST_CASE,
                        source_id=f"TC-{i:03d}",
                    )
                    for i in range(501)
                ]
            )

    def test_empty_batch_not_allowed(self):
        """Negative: Batch cannot be empty."""
        with pytest.raises(ValidationError):
            BatchInsertInput(documents=[])
