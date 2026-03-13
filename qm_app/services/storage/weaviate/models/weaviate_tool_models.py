"""Weaviate Tool I/O Models - Pydantic models for LLM tools."""

from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Optional, Dict, Any
from enum import Enum


# === Enums for Input Validation ===


class SourceType(str, Enum):
    """Valid source types for documents."""

    RCA = "RCA"
    QA_DOC = "QA_DOC"
    TEST_CASE = "TEST_CASE"
    DEFECT_PATTERN = "DEFECT_PATTERN"
    CONFLUENCE_PAGE = "CONFLUENCE_PAGE"
    JIRA_ISSUE = "JIRA_ISSUE"
    CUSTOM = "CUSTOM"


class PropertyDataType(str, Enum):
    """Valid Weaviate property data types."""

    TEXT = "TEXT"
    INT = "INT"
    NUMBER = "NUMBER"
    BOOLEAN = "BOOLEAN"
    DATE = "DATE"
    UUID = "UUID"
    BLOB = "BLOB"


# === Input Models ===


class PropertyDefinition(BaseModel):
    """
    Property definition for collection creation.

    Attributes:
        name: Property name (alphanumeric, no spaces)
        data_type: Weaviate data type
        vectorize: Whether to vectorize this property for semantic search
        description: Optional human-readable description
    """

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Property name (alphanumeric, no spaces)",
    )
    data_type: PropertyDataType = Field(
        default=PropertyDataType.TEXT,
        description="Data type: TEXT, INT, NUMBER, BOOLEAN, DATE, UUID, BLOB",
    )
    vectorize: bool = Field(
        default=True,
        description="Whether to vectorize this property for semantic search",
    )
    description: Optional[str] = Field(
        None,
        max_length=500,
        description="Optional property description",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate property name format."""
        if not v.replace("_", "").isalnum():
            raise ValueError("Property name must be alphanumeric (underscores allowed)")
        if v[0].isdigit():
            raise ValueError("Property name cannot start with a digit")
        return v


class CreateCollectionInput(BaseModel):
    """
    Input for create_collection tool.

    Attributes:
        collection_name: Name of collection to create (must start with uppercase)
        properties: List of property definitions for the schema
        description: Optional collection description
    """

    collection_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Name of the collection to create (must start with uppercase)",
    )
    properties: List[PropertyDefinition] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="List of property definitions for the schema",
    )
    description: Optional[str] = Field(
        None,
        max_length=500,
        description="Optional collection description",
    )

    @field_validator("collection_name")
    @classmethod
    def validate_collection_name(cls, v: str) -> str:
        """Validate collection name format."""
        if not v[0].isupper():
            raise ValueError("Collection name must start with uppercase letter")
        if not v.isalnum():
            raise ValueError("Collection name must be alphanumeric")
        return v

    @model_validator(mode="after")
    def validate_properties(self):
        """Ensure at least one TEXT property for vectorization."""
        text_props = [
            p for p in self.properties if p.data_type == PropertyDataType.TEXT
        ]
        if not text_props:
            raise ValueError("At least one TEXT property is required for vectorization")
        return self


class InsertDocumentInput(BaseModel):
    """
    Input for insert_document tool.

    Attributes:
        title: Document title (required, vectorized)
        content: Document content (required, vectorized)
        source_type: Source type identifier
        source_id: Unique source identifier
        collection_name: Target collection name
        metadata: Optional JSON metadata string
    """

    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Document title (will be vectorized)",
    )
    content: str = Field(
        ...,
        min_length=1,
        max_length=50000,
        description="Document content (will be vectorized for semantic search)",
    )
    source_type: SourceType = Field(
        ...,
        description="Source type: RCA, QA_DOC, TEST_CASE, DEFECT_PATTERN, etc.",
    )
    source_id: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Source identifier (e.g., JIRA-123, confluence-page-id)",
    )
    collection_name: str = Field(
        default="QADocuments",
        description="Target collection name",
    )
    extra_properties: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional collection-specific properties (category, severity, tags, etc.)",
    )


class BatchDocumentInput(BaseModel):
    """
    Single document for batch insertion.

    Attributes:
        title: Document title
        content: Document content
        source_type: Source type identifier
        source_id: Unique source identifier
        metadata: Optional JSON metadata
    """

    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1, max_length=50000)
    source_type: SourceType = Field(...)
    source_id: str = Field(..., min_length=1, max_length=200)
    extra_properties: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional collection-specific properties",
    )


class BatchInsertInput(BaseModel):
    """
    Input for batch_insert tool.

    Attributes:
        collection_name: Target collection name
        documents: List of documents to insert
    """

    collection_name: str = Field(
        default="QADocuments",
        description="Target collection",
    )
    documents: List[BatchDocumentInput] = Field(
        ...,
        min_length=1,
        max_length=500,
        description="List of documents to insert (max 500)",
    )


# === Output Models ===


class FailedDocumentInfo(BaseModel):
    """
    Information about a failed document insertion.

    Attributes:
        index: Document index in batch
        error_message: Error description
        document_id: Source document identifier if available
    """

    index: int = Field(..., ge=0, description="Document index in batch")
    error_message: str = Field(..., description="Error description")
    document_id: Optional[str] = Field(None, description="Source document identifier")


class CreateCollectionResult(BaseModel):
    """
    Result of create_collection tool.

    Attributes:
        success: Whether operation succeeded
        collection_name: Name of the collection
        created: True if newly created, False if already existed
        property_count: Number of properties in schema
        error_message: Error description if failed
    """

    success: bool = Field(..., description="Whether collection was created successfully")
    collection_name: str = Field(..., description="Name of the collection")
    created: bool = Field(..., description="True if created, False if already existed")
    property_count: int = Field(0, ge=0, description="Number of properties in schema")
    error_message: Optional[str] = Field(None, description="Error message if failed")


class InsertDocumentResult(BaseModel):
    """
    Result of insert_document tool.

    Attributes:
        success: Whether insertion succeeded
        uuid: Weaviate UUID of inserted document
        collection_name: Target collection name
        operation_time_ms: Operation duration in milliseconds
        error_message: Error description if failed
    """

    success: bool = Field(..., description="Whether insert succeeded")
    uuid: Optional[str] = Field(None, description="UUID of inserted document")
    collection_name: str = Field(..., description="Target collection")
    operation_time_ms: Optional[float] = Field(
        None,
        ge=0,
        description="Operation duration in milliseconds",
    )
    error_message: Optional[str] = Field(None, description="Error message if failed")


class BatchInsertResult(BaseModel):
    """
    Result of batch_insert tool.

    Attributes:
        success: Whether all insertions succeeded
        inserted_count: Number of successfully inserted documents
        failed_count: Number of failed insertions
        collection_name: Target collection name
        failed_documents: List of failed document details (max 10)
        operation_time_ms: Total operation duration
        error_message: General error message if batch failed
    """

    success: bool = Field(..., description="Whether all inserts succeeded")
    inserted_count: int = Field(0, ge=0, description="Number of documents inserted")
    failed_count: int = Field(0, ge=0, description="Number of failed inserts")
    collection_name: str = Field(..., description="Target collection")
    failed_documents: List[FailedDocumentInfo] = Field(
        default_factory=list,
        description="List of failed document details (max 10 shown)",
    )
    operation_time_ms: Optional[float] = Field(
        None,
        ge=0,
        description="Total operation duration in milliseconds",
    )
    error_message: Optional[str] = Field(None, description="Error message if batch failed")

    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        total = self.inserted_count + self.failed_count
        if total == 0:
            return 0.0
        return (self.inserted_count / total) * 100.0
